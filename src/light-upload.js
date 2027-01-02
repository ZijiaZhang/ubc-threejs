import * as T from 'three'
import { mobile } from './device.js'
import { fast } from './fast.js'

// The same for a texture whose bytes are packed already (squeeze.js): they go straight into their layer.
export function packedUpload(renderer) {
  return (tex,layer,bytes)=>{
    if (!tex.version) {
      tex.source.dataReady=false
      tex.needsUpdate=true
      renderer.initTexture(tex)
    }
    const {width,height}=tex.image, {device}=renderer.backend
    device.queue.writeTexture({texture:renderer.backend.get(tex).texture,origin:[0,0,layer]},bytes,{bytesPerRow:width*4,rowsPerImage:height/4},[width,height,1])
  }
}

// Fill one layer of an array texture without keeping a CPU copy of the array.
// WebGPURenderer uploads the CPU-only DataTexture as a staging texture first. Never bind it as a sampler.
export function lightUpload(renderer,width,height) {
  // With ?fast=1 computers upload this way too, see
  // fast.js.
  if (!(mobile || fast) || !renderer?.copyTextureToTexture) return null
  const source=new T.DataTexture(null,width,height)
  const target=new T.Vector3()
  return (tex,layer,pixels)=>{
    if (!tex.version) {
      tex.source.dataReady=false
      tex.needsUpdate=true
    }
    source.image.data=pixels
    source.needsUpdate=true
    try {
      renderer.copyTextureToTexture(source,tex,null,target.set(0,0,layer))
    } finally {
      source.image.data=null
    }
  }
}
