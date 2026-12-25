// Computed and scanned reliefs of the shore. The files hold one grey tile per
// channel, because a WebP blurs colour but not grey: channels side by side,
// layers below each other. Until a file is here its texture is flat, so the
// shaders work from the first frame.
import * as T from 'three'
import { fast } from './fast.js'
import { onceUploaded } from './gpu-release.js'
import { mobile } from './device.js'
import { texture } from './assets.js'
import { shoreUrl } from './shore-files.js'

const LAYERS=4

// Smooth noise as one read: a random number per texel, and the eased place
// between four of them. It repeats after 256 cells.
export const NOISE=256
export const noiseMap=new T.DataTexture(new Uint8Array(NOISE*NOISE),NOISE,NOISE,T.RedFormat)
for (let i=0,n=20261222;i<NOISE*NOISE;i++) {
  n=Math.imul(n^n>>>15,n|1); n^=n+Math.imul(n^n>>>7,n|61)
  noiseMap.image.data[i]=(n^n>>>14)>>>24
  n=n+0x6d2b79f5|0
}
noiseMap.wrapS=noiseMap.wrapT=T.RepeatWrapping
noiseMap.minFilter=noiseMap.magFilter=T.LinearFilter
noiseMap.needsUpdate=true
export const noiseShader=/* glsl */ `
uniform highp sampler2D shoreNoiseMap;
float shoreNoise(vec2 p) {
  vec2 f = fract(p);
  return textureLod(shoreNoiseMap,(p-f+f*f*(3.-2.*f)+.5)/${NOISE}.,0.).r;
}
`

// The same noise on the CPU, and with it how dry the beach lawn is at a
// place: `straw` in ground.js and gpu-ground.js, y to the north.
function noise(x,y) {
  const i=Math.floor(x), j=Math.floor(y), ease=t=>t*t*(3-2*t), u=ease(x-i), v=ease(y-j)
  const at=(a,b)=>noiseMap.image.data[(b&NOISE-1)*NOISE+(a&NOISE-1)]/255
  return (at(i,j)*(1-u)+at(i+1,j)*u)*(1-v)+(at(i,j+1)*(1-u)+at(i+1,j+1)*u)*v
}
export const dryGrass=(x,y)=>T.MathUtils.smoothstep(
  .46*noise(x*.19+31,y*.19+31)+.28*noise(x*.61+7,y*.61+7)+.26*noise(x*2.3+13,y*2.3+13),.42,.62)

function array(pixels,size) {
  const map=new T.DataArrayTexture(pixels,size,size,LAYERS)
  map.wrapS=map.wrapT=T.RepeatWrapping
  map.minFilter=T.LinearMipmapLinearFilter
  map.magFilter=T.LinearFilter
  map.generateMipmaps=true
  map.needsUpdate=true
  return map
}

// uniform: {value} shared by every material that reads the file.
export function greySheet(name,flat) {
  const channels=flat.length
  const uniform={value:array(Uint8Array.from({length:4*LAYERS},(_,i)=>flat[i%4] ?? 255),1)}
  let pending
  async function read(renderer,priority) {
    const file=await texture(await shoreUrl(name+(mobile?'-512.webp':'.webp')),priority,true)
    const size=file.image.width/channels, canvas=document.createElement('canvas')
    canvas.width=channels*size
    canvas.height=LAYERS*size
    const context=canvas.getContext('2d',{willReadFrequently:true})
    context.drawImage(file.image,0,0)
    file.dispose()
    const pixels=new Uint8Array(4*size*size*LAYERS).fill(255)
    for (let layer=0;layer<LAYERS;layer++) for (let channel=0;channel<channels;channel++) {
      const tile=context.getImageData(channel*size,layer*size,size,size).data
      for (let i=0,o=4*size*size*layer+channel;i<tile.length;i+=4,o+=4) pixels[o]=tile[i]
    }
    canvas.width=canvas.height=0
    const next=array(pixels,size), max=renderer.capabilities?.getMaxAnisotropy?.() ?? renderer.getMaxAnisotropy?.() ?? 1
    next.anisotropy=Math.min(mobile?2:8,max)
    // Node materials hold the texture object itself: give it the new image.
    if (renderer.isWebGPURenderer) {
      // The size changes, so the renderer has to make its texture anew.
      uniform.value.dispose()
      uniform.value.image=next.image
      uniform.value.anisotropy=next.anisotropy
      // With ?fast=1 the pixels go once they are on the graphics card.
      if (fast) onceUploaded(uniform.value)
      uniform.value.needsUpdate=true
    } else {
      uniform.value.dispose()
      uniform.value=next
      if (mobile) next.onUpdate=()=>{ next.image.data=null }
    }
  }
  return {
    uniform,
    load(renderer,priority=1) {
      return pending??=read(renderer,priority).catch(error=>{pending=null;throw error})
    },
  }
}

// Sand, stones, litter, bank: slope east, slope north, tone, height.
export function shoreReliefs(renderer) {
  const {uniform,load}=greySheet('reliefs',[128,128,110,120])
  return {uniform,load:priority=>load(renderer,priority)}
}
