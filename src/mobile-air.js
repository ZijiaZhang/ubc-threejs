import * as T from 'three'
import { FullScreenQuad } from 'three/addons/postprocessing/Pass.js'

// Reconstruct in view space. The ray ends at the first visible surface,
// or at the end of the scattering volume for the sky and distant objects.
const viewRay=/* glsl */ `
  uniform mat4 airInverse;
  uniform vec3 airSun;
  uniform float airLate;
  vec4 airRay(vec2 uv,float depth) {
    vec4 p=airInverse*vec4(uv*2.-1.,depth*2.-1.,1.);
    float d=length(p.xyz);
    return vec4(p.xyz/d,min(65.,d/max(p.w,.00001)));
  }
`

// The walking camera already populated the two horizontal PCF cascades.
// A hardware depth comparison gives filtered visibility in one lookup.
// Keep the interleaved offsets fixed across frames without temporal history.
const scatter=viewRay+/* glsl */ `
  varying vec2 airUV;
  uniform highp sampler2D airSceneZ;
  uniform highp sampler2DShadow airShadow;
  uniform mat4 airNear,airFar;
  uniform float airSplit;
  void main() {
    vec4 ray=airRay(airUV,texture2D(airSceneZ,airUV).x);
    float stride=ray.w/16.;
    float seed=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));
    float transition=airSplit/max(.01,-ray.z);
    vec3 dirA=mat3(airNear)*ray.xyz, dirB=mat3(airFar)*ray.xyz;
    float decay=exp(-.019*stride), weight=1., integral=0.;
    for(int i=0;i<16;i++) {
      float t=(float(i)+seed)*stride;
      bool first=t<transition;
      vec3 q=first ? airNear[3].xyz+dirA*t : airFar[3].xyz+dirB*t;
      // The cached shadow can trail a small head turn. Stay in the
      // cleared border of this cascade instead of sampling its neighbour.
      q.x=first ? min(q.x,.4995) : max(q.x,.5005);
      q.z-=.000012;
      integral+=weight*texture(airShadow,q);
      weight*=decay;
    }
    float mu=clamp(dot(ray.xyz,airSun),0.,1.);
    float forward=.12+.26*mu*mu+1.5*pow(mu,9.)+2.8*pow(mu,55.);
    float light=integral*stride*sqrt(decay)*forward*mix(.00162,.0036,airLate);
    gl_FragColor=vec4(light,ray.w,0.,1.);
  }
`

// Add to scene-linear HDR before tone mapping. Only the full-resolution
// sky samples see the solar disc. The four fog taps are depth weighted to
// avoid painting bright distant shafts over nearby foliage or masonry.
const glsl=viewRay+/* glsl */ `
  uniform highp sampler2D airFog;
  uniform float airEnabled;
  vec3 airLight(vec2 uv,float depth) {
    if(airEnabled<.5) return vec3(0.);
    vec4 ray=airRay(uv,depth);
    vec2 size=vec2(textureSize(airFog,0));
    vec2 p=uv*size-.5, f=fract(p);
    vec2 first=floor(p)+.5;
    vec2 sum=vec2(0.);
    for(int j=0;j<2;j++) for(int i=0;i<2;i++) {
      vec2 offset=vec2(float(i),float(j));
      vec2 tap=texture2D(airFog,(first+offset)/size).rg;
      vec2 b=mix(1.-f,f,offset);
      float dz=(tap.y-ray.w)/(.32+.065*ray.w);
      sum+=vec2(tap.x,1.)*(b.x*b.y/(1.+dz*dz));
    }
    vec3 light=mix(vec3(1.,.84,.62),vec3(1.,.415,.129),airLate)*sum.x/max(.013,sum.y);
    if(depth>=.9999999) {
      float mu=clamp(dot(ray.xyz,airSun),0.,1.);
      float disc=9.*smoothstep(.999974,.999993,mu)+1.25*pow(mu,420.);
      light+=disc*mix(vec3(1.,.84,.56),vec3(1.,.41,.128),airLate);
    }
    return light;
  }
`

export function mobileAir(camera,sun) {
  // A single third-resolution RG16F target carries scalar inscattering
  // and distance in metres. No private depth attachment or history.
  const fog=new T.WebGLRenderTarget(1,1,{
    format:T.RGFormat,type:T.HalfFloatType,depthBuffer:false,
    minFilter:T.NearestFilter,magFilter:T.NearestFilter,generateMipmaps:false,
  })
  fog.texture.name='Air scattering and ray distance'
  const shared={
    airInverse:{value:camera.projectionMatrixInverse},
    airSun:{value:new T.Vector3()},
    airLate:{value:0},
  }
  const uniforms={...shared,airFog:{value:fog.texture},airEnabled:{value:0}}
  const u={
    ...shared,airSceneZ:{value:null},airShadow:{value:null},airSplit:{value:0},
    airNear:{value:new T.Matrix4()},airFar:{value:new T.Matrix4()},
  }
  const quad=new FullScreenQuad(new T.ShaderMaterial({
    uniforms:u,depthTest:false,depthWrite:false,toneMapped:false,
    vertexShader:`varying vec2 airUV;
      void main(){ airUV=uv; gl_Position=vec4(position.xy,0.,1.); }`,
    fragmentShader:scatter,
  }))
  function render(renderer,sceneDepth,width,height) {
    const shadow=sun.shadow, atlas=shadow.map?.depthTexture
    uniforms.airEnabled.value=0
    if (!sceneDepth || !sun.castShadow || sun.userData.night || atlas?.compareFunction==null) return
    fog.setSize(Math.ceil(width/3),Math.ceil(height/3))
    u.airSceneZ.value=sceneDepth
    u.airShadow.value=atlas
    u.airSun.value.copy(sun.position).transformDirection(camera.matrixWorldInverse)
    u.airLate.value=sun.position.y<.4 ? 1 : 0
    u.airNear.value.multiplyMatrices(shadow.getMatrix(0),camera.matrixWorld)
    u.airFar.value.multiplyMatrices(shadow.getMatrix(1),camera.matrixWorld)
    // Match SunLightShadow's practical split halfway through its 10% fade.
    const near=camera.near, far=Math.min(camera.far,shadow.camera.far)
    const split=(near+far)*.25+Math.sqrt(near*far)*.5
    u.airSplit.value=split-.05*(split-near)
    renderer.setRenderTarget(fog)
    quad.render(renderer)
    uniforms.airEnabled.value=1
  }
  function dispose() {
    uniforms.airEnabled.value=0
    uniforms.airFog.value=u.airSceneZ.value=u.airShadow.value=null
    fog.dispose()
    quad.material.dispose()
    quad.dispose()
  }
  return {render,dispose,uniforms,glsl}
}
