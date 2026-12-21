import * as T from 'three'
import { FullScreenQuad } from 'three/addons/postprocessing/Pass.js'

// The shared camera depth is the original [0,1] WebGL depth. One byte of
// log depth covers 6.25 cm to 64 m with roughly 1.4% rounding error.
const depthFunctions = /* glsl */ `
  uniform highp vec2 mobileAOClip;
  float mobileAOMetres(float d) {
    return 1. / mix(mobileAOClip.x, mobileAOClip.y, d);
  }
  float mobileAOKey(float z) {
    return clamp(.1 * (log2(z) + 4.), 0., 1.);
  }
`

const evaluate = depthFunctions + /* glsl */ `
  uniform highp sampler2D mobileAODepth;
  uniform highp vec4 mobileAOLens;

  float axial(ivec2 at) {
    return mobileAOMetres(texelFetch(mobileAODepth, at, 0).r);
  }
  // View-space offset from the surface to one neighbouring depth sample.
  vec3 offsetAt(ivec2 pixel, ivec2 delta, vec3 ray, float z) {
    float q = axial(pixel + delta);
    return ray * (q - z) + vec3(vec2(delta) * mobileAOLens.xy * q, 0.);
  }
  float obscurance(ivec2 pixel, ivec2 delta, ivec2 size, vec3 ray, float z, vec3 n) {
    ivec2 tap = pixel + delta;
    if (any(lessThan(tap, ivec2(0))) || any(greaterThanEqual(tap, size))) return 0.;
    vec3 v = offsetAt(pixel, delta, ray, z);
    float d2 = max(dot(v,v), 1.e-8);
    float above = (dot(n,v) - .004 - .0003*z) * inversesqrt(d2);
    float falloff = max(0., 1. - d2 / (2.2 * 2.2));
    return max(0., above - .055) * falloff * falloff;
  }
  void main() {
    ivec2 size = textureSize(mobileAODepth, 0);
    ivec2 cell = ivec2(gl_FragCoord.xy);
    ivec2 pixel = min(cell * 2 + 1, size - 1);
    float z = axial(pixel);
    gl_FragColor = vec4(0., mobileAOKey(z), 0., 1.);
    if (z >= 64. || any(lessThan(size, ivec2(3)))) return;

    vec3 ray = vec3((vec2(pixel) + .5) * mobileAOLens.xy + mobileAOLens.zw, -1.);
    // Use the side closer in depth along each axis. A background sample
    // beside a foreground railing must not tilt the reconstructed normal.
    vec3 dx = -offsetAt(pixel, ivec2(-1,0), ray, z);
    vec3 dy = -offsetAt(pixel, ivec2(0,-1), ray, z);
    if (pixel.x + 1 < size.x) {
      vec3 right = offsetAt(pixel, ivec2(1,0), ray, z);
      if (abs(right.z) < abs(dx.z)) dx = right;
    }
    if (pixel.y + 1 < size.y) {
      vec3 up = offsetAt(pixel, ivec2(0,1), ray, z);
      if (abs(up.z) < abs(dy.z)) dy = up;
    }
    if (max(abs(dx.z), abs(dy.z)) > .025 + .09*z) return;
    vec3 n = cross(dx,dy);
    n *= inversesqrt(max(dot(n,n), 1.e-22));

    // Six opposing pairs. The fixed 2x2 rotation averages out in the
    // resolve, without temporal jitter or history buffers when walking.
    float radius = clamp(2.2 / (z * mobileAOLens.y), 2., 144.);
    vec2 dir = (cell.x & 1) == 0 ? vec2(1.,0.) : vec2(.70710678);
    if ((cell.y & 1) != 0) dir = vec2(-dir.y,dir.x);
    float sum = 0.;
    for (int i=0; i<6; i++) {
      float t = (float(i) + .5) / 6.;
      ivec2 delta = ivec2(round(dir * mix(1.5, radius, t*t)));
      sum += obscurance(pixel, delta, size, ray, z, n);
      sum += obscurance(pixel, -delta, size, ray, z, n);
      dir = mat2(.36237489,.93203242,-.93203242,.36237489) * dir;
    }
    gl_FragColor.r = min(.52, sum * (1.4 / 12.)) * (1. - smoothstep(36.,64.,z));
  }
`

const glsl = depthFunctions + /* glsl */ `
  uniform sampler2D mobileAOMap;
  float ambientVisibility(vec2 uv, float depth) {
    float z = mobileAOMetres(depth);
    if (z >= 64.) return 1.;
    float key = mobileAOKey(z);
    ivec2 size = textureSize(mobileAOMap,0);
    vec2 p = uv * vec2(size) - .5;
    ivec2 base = ivec2(floor(p));
    vec2 f = fract(p);
    float sum = 0., weight = 0.;
    for (int y=0; y<2; y++) for (int x=0; x<2; x++) {
      ivec2 at = clamp(base + ivec2(x,y), ivec2(0), size - 1);
      vec2 tap = texelFetch(mobileAOMap, at, 0).rg;
      vec2 b = mix(1.-f, f, vec2(float(x),float(y)));
      float w = b.x*b.y * (1. - smoothstep(.0021,.008,abs(tap.g-key)));
      sum += tap.r*w;
      weight += w;
    }
    // Thin edges with no matching depth get neutral visibility.
    return 1. - sum / max(.075, weight);
  }
`

export function mobileAO(camera) {
  const target = new T.WebGLRenderTarget(1,1,{
    format:T.RGFormat, type:T.UnsignedByteType, depthBuffer:false,
    minFilter:T.NearestFilter, magFilter:T.NearestFilter, generateMipmaps:false,
  })
  target.texture.name='Mobile ambient occlusion'
  const clip={value:new T.Vector2()}, lens={value:new T.Vector4()}, source={value:null}
  const quad=new FullScreenQuad(new T.ShaderMaterial({
    uniforms:{mobileAOClip:clip, mobileAOLens:lens, mobileAODepth:source},
    vertexShader:'void main(){gl_Position=vec4(position.xy,0.,1.);}',
    fragmentShader:evaluate,
    depthTest:false, depthWrite:false, toneMapped:false, blending:T.NoBlending,
  }))
  return {
    uniforms:{mobileAOClip:clip, mobileAOMap:{value:target.texture}},
    glsl,
    render(renderer,sceneDepth,width,height) {
      target.setSize(Math.max(1,Math.ceil(width/2)),Math.max(1,Math.ceil(height/2)))
      const m=camera.projectionMatrix.elements
      lens.value.set(2/(width*m[0]),2/(height*m[5]),(m[8]-1)/m[0],(m[9]-1)/m[5])
      clip.value.set(1/camera.near,1/camera.far)
      source.value=sceneDepth
      renderer.setRenderTarget(target)
      quad.render(renderer)
    },
    dispose() {
      source.value=null
      target.dispose()
      quad.material.dispose()
      quad.dispose()
    },
  }
}
