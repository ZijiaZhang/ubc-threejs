import * as T from 'three';
import { solarShader } from './solar-field.js';
import { FullScreenQuad, Pass } from 'three/addons/postprocessing/Pass.js';

function target(w=1,h=1) {
  return new T.WebGLRenderTarget(w,h,{type:T.HalfFloatType,depthBuffer:false});
}
function program(uniforms, source) {
  return new FullScreenQuad(new T.ShaderMaterial({
    depthTest:false,depthWrite:false,uniforms,
    vertexShader:`varying vec2 uv0;
      void main(){uv0=uv; gl_Position=vec4(position.xy,0.,1.);}`,
    fragmentShader:'varying vec2 uv0;\n'+source,
  }));
}

const rays = /* glsl */`
  uniform mat4 unproject;
  uniform vec3 eye, sunDir;
  uniform sampler2D sceneZ;
  uniform float late, dark;
  vec3 toSurface(vec2 uv){
    vec4 p = unproject * vec4(uv*2.-1.,texture2D(sceneZ,uv).x*2.-1.,1.);
    return p.xyz/p.w;
  }
`;

// Interleave the samples along each view ray. A camera-relative ray avoids
// subtracting large world coordinates when standing at the edge of campus.
const air = rays + solarShader + /* glsl */`
  uniform bool fixedLighting;
  uniform mat4 nearAtlas,farAtlas;
  uniform sampler2D solarDepth;
  uniform float phase, cascadeEnd;
  uniform vec3 viewForward;
  void main() {
    vec3 v = toSurface(uv0);
    float distanceToSurface = length(v);
    if (dark>.5) { gl_FragColor=vec4(0.,0.,0.,distanceToSurface); return; }
    vec3 ray = v / distanceToSurface;
    float crossover = cascadeEnd / max(.01,dot(viewForward,ray));
    float distanceInAir = min(65.,distanceToSurface);
    float stepSize=distanceInAir/24.;
    float seed=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715)))+phase);
    vec3 fromA=(nearAtlas*vec4(eye,1.)).xyz, stepA=mat3(nearAtlas)*ray;
    vec3 fromB=(farAtlas*vec4(eye,1.)).xyz, stepB=mat3(farAtlas)*ray;
    float integral=0.;
    for(int i=0;i<24;i++) {
      float t=(float(i)+seed)*stepSize;
      vec3 q=t<crossover ? fromA+stepA*t : fromB+stepB*t;
      float vis=fixedLighting ? solarVisibility(eye+ray*t,vec3(0.,1.,0.))
                              : step(q.z-.000012,textureLod(solarDepth,q.xy,0.).x);
      integral+=vis*exp(-.019*t);
    }
    float mu=max(dot(ray,sunDir),0.);
    float forward=.12+.26*mu*mu+1.5*pow(mu,9.)+2.8*pow(mu,55.);
    vec3 tint=mix(vec3(1.,.84,.62),vec3(1.,.415,.129),late);
    vec3 inscatter=integral*stepSize*forward*tint*mix(.00162,.0036,late);
    gl_FragColor=vec4(inscatter,distanceToSurface);
  }
`;

const temporal = rays + /* glsl */`
  uniform sampler2D hdr, atmosphere, history;
  uniform float historyWeight;
  uniform mat4 previous;
  uniform vec2 invSize, jitterDelta, sampleOffset;
  uniform vec2 depthRange;
  // Blend only rays that reach a similar depth, especially beside trunks.
  vec3 upsample(float metres) {
    vec2 res=vec2(textureSize(atmosphere,0));
    vec2 p=uv0*res-.5;
    vec2 uv=(floor(p)+.5)/res, f=fract(p);
    vec4 total=vec4(0.);
    for(int j=0;j<2;j++) for(int i=0;i<2;i++) {
      vec2 at=vec2(float(i),float(j));
      vec4 v=texture2D(atmosphere,uv+at/res);
      vec2 b=mix(1.-f,f,at);
      float error=(v.a-metres)/(.32+.065*metres);
      total+=vec4(v.rgb,1.)*b.x*b.y/(1.+error*error);
    }
    return total.rgb/max(.013,total.a);
  }
  vec3 opponent(vec3 c) {
    return vec3(dot(c,vec3(.25,.5,.25)),(c.r-c.b)*.5,(2.*c.g-c.r-c.b)*.25);
  }
  vec3 rgb(vec3 c) { return vec3(c.x+c.y-c.z,c.x+c.z,c.x-c.y-c.z); }
  vec3 radianceAt(vec2 uv) {
    vec3 value=texture2D(hdr,uv).rgb;
    // An invalid sample must not spread through history and the bloom pyramid.
    if (any(isnan(value)) || any(isinf(value))) return vec3(.06);
    return clamp(value,0.,64.);
  }
  void main() {
    vec3 v=toSurface(uv0);
    float d=length(v);
    vec3 L=upsample(d);
    float towards=max(0.,dot(v/d,sunDir));
    // A small intense source, only where the ray reaches the HDR sky.
    float depth=texture2D(sceneZ,uv0).r;
    if (dark<.5 && depth>=.9999999) L+=mix(vec3(1.,.84,.56),vec3(1.,.41,.128),late)*(
      9.*smoothstep(.999974,.999993,towards)+1.25*pow(towards,420.));
    vec3 c=radianceAt(uv0);
    vec3 now=c+L;
    // The history lives on the unjittered pixel grid. Work relative to the
    // current eye so far-away world coordinates do not create false motion.
    vec4 prior=previous*vec4(v,1.);
    if (historyWeight>0. && prior.w>0.) {
      vec2 uv=prior.xy/prior.w*.5+.5-jitterDelta;
      vec2 edge=min(uv,1.-uv);
      if (all(greaterThanEqual(edge,vec2(0.)))) {
        float travel=length((uv-uv0)/invSize);
        float moving=smoothstep(.025,.85,travel);
        vec4 old=texture2D(history,mix(uv0,uv,smoothstep(.002,.05,travel)));
        float blend=historyWeight;
        vec3 retained=old.rgb;
        if (moving>0.) {
          // A moving silhouette may expose a new surface. Limit the previous
          // colour to this neighbourhood, then reject mismatched depths.
          vec3 lo=opponent(c),hi=lo;
          for(int i=0;i<4;i++) {
            vec2 e=i<2?vec2(invSize.x,0.):vec2(0.,invSize.y);
            vec3 n=opponent(radianceAt(uv0+((i%2)==0?e:-e)));
            lo=min(lo,n); hi=max(hi,n);
          }
          vec3 margin=(hi-lo)*.06+vec3(.002)+L.g*.20;
          vec3 limited=rgb(clamp(opponent(old.rgb-L),lo-margin,hi+margin))+L;
          float dz=abs(old.a-prior.w)/(.06+.036*prior.w);
          float confidence=1.-smoothstep(.3,1.,dz);
          float fast=smoothstep(1.,14.,travel);
          float clipWeight=smoothstep(.025,.42,travel);
          retained=mix(retained,max(vec3(0.),limited),clipWeight);
          float movingWeight=mix(.82,.54,fast)*mix(.38,1.,confidence);
          blend=mix(blend,min(blend,movingWeight),moving);
          // Reconstruct the centre of the pixel when a moving edge needs
          // fresh colour. A rejected sample should not show the raw jitter.
          float rebuild=moving*(.42+.55*(1.-confidence));
          now=mix(c,radianceAt(uv0-sampleOffset),rebuild)+L;
        }
        // At rest jitter deliberately samples both sides of a leaf or a
        // window mullion. Integrate that coverage including sky scattering,
        // even if the depth toggles between a few metres and infinity.
        // Compress highlights during the blend to tame single bright taps.
        vec3 result=mix(sqrt(max(now,vec3(0.))),sqrt(max(retained,vec3(0.))),blend);
        now=result*result;
      }
    }
    float axial=1./mix(depthRange.x,depthRange.y,depth);
    gl_FragColor=vec4(now,axial);
  }
`;

const meter = /* glsl */`
  uniform sampler2D image, lastReading;
  uniform float dt, valid;
  void main(){
    float energy=0., total=0.;
    for(int j=0;j<14;j++) for(int i=0;i<24;i++){
      vec2 at=vec2(float(i),float(j));
      vec2 coord=(at+.5+.32*sin(at.yx*4.47))/vec2(24.,14.);
      vec4 p=texture2D(image,coord);
      float w=exp(-5.*dot(coord-.5,coord-.5))*(p.a>500.?.22:1.);
      energy+=w*log2(clamp(dot(p.rgb,vec3(.2126,.7152,.0722)),.014,1.8));
      total+=w;
    }
    float target=clamp(exp2((log2(.128)-energy/total)*.38),.82,1.52);
    float old=texture2D(lastReading,vec2(.5)).r;
    float damp=exp(-dt*(old>target?3.3:1.55));
    gl_FragColor=vec4(vec3(mix(target,old,damp*valid)),1.);
  }
`;

// Accumulate scene-linear light before the bloom and display curve. Resolve
// reprojection from scene depth; dynamic objects rely on local colour bounds.
export class Atmosphere extends Pass {
  constructor(camera, sun, ao, output) {
    super();
    this.camera=camera;
    this.sun=sun;
    this.ao=ao;
    this.temporal=true;
    this.history=[target(),target()];
    this.readings=[target(),target()];
    this.fog=target();
    this.phase=0;
    this.offset=new T.Vector2();
    this.lastVP=new T.Matrix4();
    const u=this.u={};
    for(const name of ['hdr','history','image','lastReading','sceneZ','solarDepth','reading'])
      u[name]={value:null};
    Object.assign(u,{
      ...sun.userData.solar,fixedLighting:{value:false},
      eye:{value:camera.position},sunDir:{value:sun.position},
      viewForward:{value:new T.Vector3()},cascadeEnd:{value:0},
      nearAtlas:{value:sun.shadow.getMatrix(0)},farAtlas:{value:sun.shadow.getMatrix(1)},
      unproject:{value:new T.Matrix4()}, previous:{value:new T.Matrix4()},
      invSize:{value:new T.Vector2()},atmosphere:{value:this.fog.texture},
      phase:{value:0},dt:{value:0},late:{value:0},dark:{value:0},valid:{value:0},historyWeight:{value:0},
      depthRange:{value:new T.Vector2(1/camera.near,1/camera.far)},jitterDelta:{value:new T.Vector2()},
      sampleOffset:{value:new T.Vector2()},
    });
    this.air=program(u,air);
    this.resolve=program(u,temporal);
    this.adapt=program(u,meter);
    this.copy=program(u,'uniform sampler2D image; void main(){gl_FragColor=vec4(texture2D(image,uv0).rgb,1.);}');
    output.uniforms.reading=u.reading;
    output.uniforms.invSize=u.invSize;
    output.material.fragmentShader=output.material.fragmentShader
      .replace('uniform sampler2D tDiffuse;', 'uniform sampler2D tDiffuse, reading; uniform vec2 invSize;')
      .replace('// tone mapping', `
        vec3 sides = texture2D(tDiffuse,vUv+vec2(invSize.x,0.)).rgb
          +texture2D(tDiffuse,vUv-vec2(invSize.x,0.)).rgb
          +texture2D(tDiffuse,vUv+vec2(0.,invSize.y)).rgb
          +texture2D(tDiffuse,vUv-vec2(0.,invSize.y)).rgb;
        vec3 delta=gl_FragColor.rgb-.25*sides;
        vec3 bound=.085*gl_FragColor.rgb;
        gl_FragColor.rgb += clamp(delta*.30,-bound,bound);
        vec2 lens=vUv-.5;
        gl_FragColor.rgb *= texture2D(reading,vec2(.5)).r*(1.-.38*dot(lens,lens));
      `);
  }
  reset() {
    this.u.valid.value=0;
    this.resetHistory();
  }
  resetHistory() {
    this.u.historyWeight.value=0;
    this.u.jitterDelta.value.set(0,0);
    this.u.phase.value=0;
    this.phase=0;
    this.offset.set(0,0);
  }
  setSize(w,h) {
    for(const rt of this.history) rt.setSize(w,h);
    this.fog.setSize(Math.ceil(w/2),Math.ceil(h/2));
    this.u.invSize.value.set(1/w,1/h);
    this.resetHistory();
  }
  start() {
    if (!this.temporal) return;
    const p=this.camera.projectionMatrix, size=this.u.invSize.value;
    const i=this.phase%8;
    this.phase++;
    this.u.phase.value=(i*.618034)%1;
    p.elements[8]+=((i*5)%8-3.5)*.225*size.x;
    p.elements[9]+=([2,5,0,6,3,7,1,4][i]-3.5)*.225*size.y;
    this.u.jitterDelta.value.set(p.elements[8],p.elements[9]).sub(this.offset).multiplyScalar(.5);
    this.offset.set(p.elements[8],p.elements[9]);
    this.u.sampleOffset.value.copy(this.offset).multiplyScalar(.5);
    this.camera.projectionMatrixInverse.copy(p).invert();
  }
  render(renderer, write, read, dt) {
    const u=this.u, camera=this.camera;
    // Match SunLightShadow's two-cascade split in view space. Change to
    // the outer atlas tile halfway through the overlap of the two maps.
    const near=camera.near, far=Math.min(camera.far,this.sun.shadow.camera.far);
    const split=(near+far)*.25+Math.sqrt(near*far)*.5;
    u.cascadeEnd.value=split-.05*(split-near);
    camera.getWorldDirection(u.viewForward.value);
    u.unproject.value.copy(camera.matrixWorld).setPosition(0,0,0).multiply(camera.projectionMatrixInverse);
    u.previous.value.makeTranslation(camera.position).premultiply(this.lastVP);
    u.hdr.value=read.texture;
    u.sceneZ.value=this.ao.beautyRenderTarget.depthTexture;
    u.fixedLighting.value=!this.sun.castShadow;
    u.solarDepth.value=this.sun.shadow.map?.depthTexture ?? null;
    u.dark.value=this.sun.userData.night ? 1 : 0;
    u.late.value=this.sun.position.y<.4 ? 1:0;
    u.dt.value=Math.min(.12,dt);
    u.history.value=this.history[0].texture;
    u.lastReading.value=this.readings[0].texture;
    renderer.setRenderTarget(this.fog);
    this.air.render(renderer);
    renderer.setRenderTarget(this.history[1]);
    this.resolve.render(renderer);
    u.image.value=this.history[1].texture;
    renderer.setRenderTarget(this.readings[1]);
    this.adapt.render(renderer);
    u.reading.value=this.readings[1].texture;
    renderer.setRenderTarget(write);
    this.copy.render(renderer);
    this.readings.reverse();
    this.history.reverse();
    this.lastVP.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse);
    u.valid.value=1;
    // Give the first samples equal weight, then keep a bounded history.
    u.historyWeight.value=this.temporal ? Math.min(.95,this.phase/(this.phase+1)) : 0;
  }
}
