import * as T from 'three'
import { mobile } from './device.js'
import { fast } from './fast.js'

// Fill one layer of an array texture without keeping a CPU copy of the array.
// WebGLRenderer reads the CPU-only DataTexture directly. WebGPURenderer uploads
// it as a staging texture first. Never bind it as a sampler.
export function lightUpload(renderer,width,height) {
  // With ?fast=1 the node renderers of a computer upload this way too, see
  // fast.js. The original renderer on a computer keeps its copy, for lost
  // contexts and old drivers.
  if (!(mobile || fast && renderer?.isWebGPURenderer) || !renderer?.copyTextureToTexture) return null
  const source=new T.DataTexture(null,width,height)
  const target=new T.Vector3()
  return (tex,layer,pixels)=>{
    if (!tex.version) {
      tex.source.dataReady=false
      tex.needsUpdate=true
    }
    source.image.data=pixels
    if (renderer.isWebGPURenderer) source.needsUpdate=true
    try {
      renderer.copyTextureToTexture(source,tex,null,target.set(0,0,layer))
    } finally {
      source.image.data=null
    }
  }
}
