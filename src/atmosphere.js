import * as T from 'three';
import { FullScreenQuad, Pass } from 'three/addons/postprocessing/Pass.js';
import { features } from './features.js';
import { AIM, BINS, CLOSES, FALL, GREY, LAMP, LEAST, LOW, MOST, NEAR, OPENS, PLACES, SPAN, STEP, compensation, haste, inside, limits, share } from './eyes.js';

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
const air = rays + /* glsl */`
  uniform mat4 nearAtlas,farAtlas;
  uniform sampler2D solarDepth;
  uniform float phase, cascadeEnd;
  uniform vec3 viewForward;
  void main() {
    vec3 v = toSurface(uv0);
    float distanceToSurface = length(v);
    if (dark>.5 || cascadeEnd<=0.) { gl_FragColor=vec4(0.,0.,0.,distanceToSurface); return; }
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
      float vis=step(q.z-.000012,textureLod(solarDepth,q.xy,0.).x);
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
    float depth=texture2D(sceneZ,uv0).r;
    #ifdef MOBILE_LAYERS
    vec3 L=layerLight(uv0,depth);
    float visibility=layerVisibility(uv0,depth);
    #else
    float visibility=1.;
    vec3 L=upsample(d);
    float towards=max(0.,dot(v/d,sunDir));
    // A small intense source, only where the ray reaches the HDR sky.
    if (dark<.5 && depth>=.9999999) L+=mix(vec3(1.,.84,.56),vec3(1.,.41,.128),late)*(
      9.*smoothstep(.999974,.999993,towards)+1.25*pow(towards,420.));
    #endif
    vec3 c=radianceAt(uv0)*visibility;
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
            vec3 n=opponent(radianceAt(uv0+((i%2)==0?e:-e))*visibility);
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
          now=mix(c,radianceAt(uv0-sampleOffset)*visibility,rebuild)+L;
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
  uniform float dt, valid, share, haste;
  uniform vec4 compensation, limits;
  const vec3 k=vec3(.2126,.7152,.0722);
  // The colour at one of the places of eyes.js, and how much it counts
  vec4 glance(int i) {
    vec2 coord=fract(.5+float(i)*vec2(${STEP}));
    vec4 p=textureLod(image,coord,0.);
    if (any(isnan(p.rgb)) || any(isinf(p.rgb))) return vec4(0.);
    // weigh() of eyes.js
    vec2 off=coord-vec2(.5,${AIM});
    return vec4(p.rgb,exp(-${FALL.toFixed(3)}*dot(off,off)));
  }
  void main(){
    // average() of eyes.js
    float bins[${BINS}], total=0., below=0., sum=0.;
    for (int k=0;k<${BINS};k++) bins[k]=0.;
    for (int i=0;i<${PLACES};i++) {
      vec4 p=glance(i);
      float at=clamp((log2(max(dot(p.rgb,k),1.e-6))+${(-LOW).toFixed(1)})*${(BINS/SPAN).toFixed(6)}-.5,0.,${BINS-1.001});
      int n=int(at);
      float over=(at-float(n))*p.a;
      bins[n]+=p.a-over;
      bins[n+1]+=over;
      total+=p.a;
    }
    for (int k=0;k<${BINS};k++) {
      float above=below+bins[k];
      sum+=max(0.,min(above,${MOST}*total)-max(below,${LEAST}*total))*(float(k)+.5);
      below=above;
    }
    float energy=total>0. ? ${LOW.toFixed(1)}+${(SPAN/BINS/(MOST-LEAST)).toFixed(6)}*sum/total : ${GREY.toFixed(4)};
    // respond() of eyes.js
    float dark=${GREY.toFixed(4)}-energy, awake=smoothstep(0.,1.,(dark-limits.z)/(limits.w-limits.z));
    float target=exp2(clamp(compensation.x+compensation.y*dark+compensation.w*max(0.,dark-compensation.z),limits.x,limits.y));
    // The colour of the light, from what is about as bright as most of the
    // picture. The greyer a thing, the more it tells.
    vec4 seen=vec4(0.);
    // A third of the places is enough, and the first ones fill the frame as well.
    if (awake>0.) for (int i=0;i<${PLACES/3};i++) {
      vec4 p=glance(i);
      float y=max(dot(p.rgb,k),1.e-6), x=y*exp2(-energy), most=max(p.r,max(p.g,p.b));
      float near=2.*x/(1.+x*x), grey=min(p.r,min(p.g,p.b))/max(most,1.e-6);
      seen+=vec4(p.rgb/y,1.)*p.a*near*near*grey*grey;
    }
    vec3 tinge=seen.a>1.e-6 ? clamp(seen.rgb/seen.a,.4,1.8) : vec3(1.);
    // LAMP of eyes.js: red and blue in stops over green
    vec2 tint=-share*log2(tinge.rb/tinge.g), limit=vec2(-tint.y,-${LAMP}*tint.x);
    vec2 bent=exp2(clamp(tint,min(limit,0.),max(limit,0.)));
    vec3 white=vec3(bent.x,1.,bent.y);
    white/=dot(white,k);
    vec3 now=vec3(white.rb,awake);
    vec4 old=texture2D(lastReading,vec2(.5));
    // pace() of eyes.js, in even steps of stops
    float stops=log2(target/max(old.r,1.e-3)), pace=(stops<0. ? ${CLOSES.toFixed(2)} : ${OPENS.toFixed(2)})/max(${NEAR.toFixed(2)},abs(stops))+haste;
    gl_FragColor=valid>.5 ? vec4(target*exp2(-stops*exp(-dt*pace)),mix(now,old.gba,exp(-dt*(1.55+haste)))) : vec4(target,now);
  }
`;

// The mobile renderer can opt into either pass independently of the
// desktop atmosphere. All history stays on the GPU and belongs to one view.
export class TemporalHistory {
  constructor(camera,u={},layers=null) {
    this.camera=camera;
    this.history=[target(),target()];
    this.phase=0;
    this.offset=new T.Vector2();
    this.lastVP=new T.Matrix4();
    this.u=u;
    Object.assign(u,{
      history:{value:null},hdr:{value:null},sceneZ:{value:null},
      unproject:{value:new T.Matrix4()},previous:{value:new T.Matrix4()},
      invSize:{value:new T.Vector2()},phase:{value:0},historyWeight:{value:0},
      depthRange:{value:new T.Vector2(1/camera.near,1/camera.far)},jitterDelta:{value:new T.Vector2()},
      sampleOffset:{value:new T.Vector2()},
    });
    this.setLayers(layers);
  }
  // Resolve depth-dependent lighting on the same jittered sample as the
  // colour. Switching layers replaces only the shader, not the two HDR buffers.
  setLayers(layers) {
    if (this.resolve) {
      this.resolve.material.dispose();
      this.resolve.dispose();
    }
    const {source='',uniforms={}}=layers??{};
    this.resolve=program(layers ? {...this.u,...uniforms} : this.u,source+temporal);
    if (layers) this.resolve.material.defines.MOBILE_LAYERS=1;
    this.resetHistory();
  }
  resetHistory() {
    this.u.historyWeight.value=0;
    this.u.jitterDelta.value.set(0,0);
    this.u.phase.value=0;
    this.phase=0;
    this.offset.set(0,0);
    this.u.sampleOffset.value.set(0,0);
  }
  setSize(w,h) {
    for(const rt of this.history) rt.setSize(w,h);
    this.u.invSize.value.set(1/w,1/h);
    this.resetHistory();
  }
  start() {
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

  prepare(color,depth) {
    const u=this.u,camera=this.camera;
    u.unproject.value.copy(camera.matrixWorld).setPosition(0,0,0).multiply(camera.projectionMatrixInverse);
    u.previous.value.makeTranslation(camera.position).premultiply(this.lastVP);
    u.hdr.value=color;
    u.sceneZ.value=depth;
    u.history.value=this.history[0].texture;
  }
  render(renderer,accumulate=true) {
    renderer.setRenderTarget(this.history[1]);
    this.resolve.render(renderer);
    this.history.reverse();
    this.lastVP.multiplyMatrices(this.camera.projectionMatrix,this.camera.matrixWorldInverse);
    this.u.historyWeight.value=accumulate ? Math.min(.95,this.phase/(this.phase+1)) : 0;
    return this.history[0].texture;
  }
  dispose() {
    for (const rt of this.history) rt.dispose();
    this.resolve.material.dispose();
    this.resolve.dispose();
  }
}

export function exposureMeter() {
  const readings=[target(),target()];
  const u={image:{value:null},lastReading:{value:null},dt:{value:0},valid:{value:0},share,compensation,limits,haste};
  const adapt=program(u,meter), reading={value:null};
  return {
    reading,
    reset(){u.valid.value=0;},
    render(renderer,image,dt) {
      u.dt.value=Math.min(.12,dt);
      u.image.value=image;
      u.lastReading.value=readings[0].texture;
      renderer.setRenderTarget(readings[1]);
      adapt.render(renderer);
      reading.value=readings[1].texture;
      readings.reverse();
      u.valid.value=1;
    },
    dispose() {
      for (const rt of readings) rt.dispose();
      adapt.material.dispose();
      adapt.dispose();
    }
  };
}

// Accumulate scene-linear light before the bloom and display curve. Resolve
// reprojection from scene depth; dynamic objects rely on local colour bounds.
export class Atmosphere extends Pass {
  constructor(camera, sun, ao, output) {
    super();
    this.camera=camera;
    this.sun=sun;
    this.ao=ao;
    this.temporal=true;
    this.fog=target();
    const u=this.u={
      image:{value:null},solarDepth:{value:null},eye:{value:camera.position},sunDir:{value:sun.position},
      viewForward:{value:new T.Vector3()},cascadeEnd:{value:0},
      nearAtlas:{value:sun.shadow.getMatrix(0)},farAtlas:{value:sun.shadow.getMatrix(1)},
      atmosphere:{value:this.fog.texture},late:{value:0},dark:{value:0},
    };
    this.accumulation=new TemporalHistory(camera,u);
    this.exposure=exposureMeter();
    this.air=program(u,air);
    this.copy=program(u,'uniform sampler2D image; void main(){gl_FragColor=vec4(texture2D(image,uv0).rgb,1.);}');
    output.uniforms.reading=this.exposure.reading;
    this.meterEnabled=output.uniforms.meterEnabled={value:false};
    output.uniforms.invSize=u.invSize;
    output.uniforms.inside=inside;
    output.material.fragmentShader=output.material.fragmentShader
      .replace('uniform sampler2D tDiffuse;', 'uniform sampler2D tDiffuse, reading; uniform bool meterEnabled; uniform vec2 invSize; uniform float inside;')
      .replace('// tone mapping', `
        vec3 sides = texture2D(tDiffuse,vUv+vec2(invSize.x,0.)).rgb
          +texture2D(tDiffuse,vUv-vec2(invSize.x,0.)).rgb
          +texture2D(tDiffuse,vUv+vec2(0.,invSize.y)).rgb
          +texture2D(tDiffuse,vUv-vec2(0.,invSize.y)).rgb;
        vec3 delta=gl_FragColor.rgb-.25*sides;
        vec3 bound=.085*gl_FragColor.rgb;
        gl_FragColor.rgb += clamp(delta*.30,-bound,bound);
        vec2 lens=vUv-.5;
        vec4 eye=texture2D(reading,vec2(.5));
        if (meterEnabled) gl_FragColor.rgb=openEye(gl_FragColor.rgb,eye);
        // Corners darker than the middle suit the street, not a room.
        gl_FragColor.rgb*=1.-.38*(1.-inside)*dot(lens,lens);
      `);
  }
  reset() {
    this.exposure.reset();
    this.accumulation.resetHistory();
  }
  setSize(w,h) {
    this.accumulation.setSize(w,h);
    this.fog.setSize(Math.ceil(w/2),Math.ceil(h/2));
  }
  start() {
    if (this.temporal) this.accumulation.start();
  }
  render(renderer, write, read, dt) {
    const u=this.u, camera=this.camera;
    // Match SunLightShadow's two-cascade split in view space. Change to
    // the outer atlas tile halfway through the overlap of the two maps.
    const near=camera.near, far=Math.min(camera.far,this.sun.shadow.camera.far);
    const split=(near+far)*.25+Math.sqrt(near*far)*.5;
    u.cascadeEnd.value=this.sun.castShadow ? split-.05*(split-near) : 0;
    camera.getWorldDirection(u.viewForward.value);
    this.accumulation.prepare(read.texture,this.ao.beautyRenderTarget.depthTexture);
    u.solarDepth.value=this.sun.shadow.map?.depthTexture ?? null;
    // The air pass needs the sun's depth atlas to trace visible shafts.
    u.dark.value=this.sun.userData.night ? 1 : 0;
    u.late.value=this.sun.position.y<.4 ? 1:0;
    renderer.setRenderTarget(this.fog);
    this.air.render(renderer);
    u.image.value=this.accumulation.render(renderer,this.temporal);
    if (features.exposure) this.exposure.render(renderer,u.image.value,dt);
    else if (this.meterEnabled.value) this.exposure.reset();
    this.meterEnabled.value=features.exposure;
    renderer.setRenderTarget(write);
    this.copy.render(renderer);
  }
}
