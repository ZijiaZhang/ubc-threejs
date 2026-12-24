import * as T from 'three'
import { FullScreenQuad } from 'three/addons/postprocessing/Pass.js'
import { glow } from './eyes.js'

const glsl = /* glsl */ `
  uniform sampler2D bloomTexture;
  uniform float bloomStrength;
  vec3 bloomLight(vec2 uv) {
    return bloomStrength * texture2D(bloomTexture,uv).rgb;
  }
`

function filter(uniforms, fragment) {
  return new T.ShaderMaterial({
    uniforms, depthTest:false, depthWrite:false, toneMapped:false, blending:T.NoBlending,
    vertexShader: /* glsl */ `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = vec4(position.xy,0.,1.);
      }`,
    fragmentShader: /* glsl */ `
      varying vec2 vUv;
      uniform sampler2D source;
      uniform vec2 radius;
      vec3 blur4(sampler2D image, vec2 d) {
        return .25 * (texture2D(image,vUv+d).rgb + texture2D(image,vUv-d).rgb
                    + texture2D(image,vUv+vec2(d.x,-d.y)).rgb
                    + texture2D(image,vUv+vec2(-d.x,d.y)).rgb);
      }
    ` + fragment,
  })
}

// At the iOS pixel limit the two RGBA16F pyramids total about 0.83 MiB.
// Accumulate the five radii here so the full-size composite needs one tap.
export function mobileBloom() {
  const target = () => new T.WebGLRenderTarget(1,1,{
    type:T.HalfFloatType, depthBuffer:false, generateMipmaps:false,
  })
  const down = Array.from({length:5},target)
  const up = Array.from({length:4},target)
  const uniforms = {bloomTexture:{value:up[0].texture},bloomStrength:{value:glow()}}
  const source = {value:null}, radius = {value:new T.Vector2()}
  const threshold = {value:1.44}
  const bright = filter({source,radius,threshold}, /* glsl */ `
    uniform float threshold;
    vec3 highlights(vec2 uv) {
      vec3 rgb = max(texture2D(source,uv).rgb,vec3(0.));
      float y = dot(rgb,vec3(.2126,.7152,.0722));
      // Ease across the threshold as branches cross the sun. Roll off only
      // the brightest glints and preserve their hue in the scattered light.
      float gate = smoothstep(.55,1.45,y/threshold);
      float peak = max(rgb.r,max(rgb.g,rgb.b));
      return rgb * (gate / (1. + .09*max(0.,peak-6.)));
    }
    void main() {
      // Four bilinear footprints cover a 4x4 block. Extract before averaging
      // so a narrow strip of lit window can survive the first reduction.
      vec2 a = radius, b = vec2(a.x,-a.y);
      vec3 light = highlights(vUv+a) + highlights(vUv-a)
                 + highlights(vUv+b) + highlights(vUv-b);
      gl_FragColor = vec4(light*.25,1.);
    }`)
  const reduce = filter({source,radius}, /* glsl */ `
    void main() { gl_FragColor = vec4(blur4(source,radius),1.); }`)
  const coarse = {value:null}, spread = {value:new T.Vector2()}, weights = {value:new T.Vector2()}
  const combine = filter({source,radius,coarse,spread,weights}, /* glsl */ `
    uniform sampler2D coarse;
    uniform vec2 spread, weights;
    void main() {
      vec3 light = weights.x*blur4(source,radius) + weights.y*blur4(coarse,spread);
      gl_FragColor = vec4(light,1.);
    }`)
  const quad = new FullScreenQuad(null)
  function draw(renderer,material,to,from) {
    source.value = from.texture
    radius.value.set(.75/from.width,.75/from.height)
    quad.material = material
    renderer.setRenderTarget(to)
    quad.render(renderer)
  }
  function render(renderer,hdrTexture,width,height,dark) {
    const scale = Math.min(.25,Math.sqrt(40960/(width*height)))
    for (let i=0;i<down.length;i++) {
      const w = Math.max(1,Math.round(width*scale/(1<<i)))
      const h = Math.max(1,Math.round(height*scale/(1<<i)))
      down[i].setSize(w,h)
      up[i]?.setSize(w,h)
    }
    // The night preset exposes dimmer interiors. Pick up their ceiling lights
    // without changing scene exposure or including the dark sky.
    threshold.value = dark ? .24 : 1.44
    uniforms.bloomStrength.value = glow()
    source.value = hdrTexture
    radius.value.set(.25/down[0].width,.25/down[0].height)
    quad.material = bright
    renderer.setRenderTarget(down[0])
    quad.render(renderer)
    for (let i=1;i<down.length;i++) draw(renderer,reduce,down[i],down[i-1])
    // Desktop radius .60 gives weights .52, .56, .60, .64, .68.
    let previous = down[4]
    for (let i=3;i>=0;i--) {
      coarse.value = previous.texture
      spread.value.set(.75/previous.width,.75/previous.height)
      weights.value.set(.52+.04*i,i===3 ? .68 : 1)
      draw(renderer,combine,up[i],down[i])
      previous = up[i]
    }
  }
  function dispose() {
    for (const item of [...down,...up,bright,reduce,combine,quad]) item.dispose()
    source.value = coarse.value = null
  }
  return {render,dispose,uniforms,glsl}
}
