import * as T from 'three'
import { mobile } from './device.js'

// A CPU-only DataTexture is a texSubImage3D source in Three. Never bind it
// as a sampler. The array keeps its full GPU storage, but no CPU mirror.
export function lightUpload(renderer,width,height) {
  if (!mobile || !renderer?.copyTextureToTexture) return null
  const source=new T.DataTexture(null,width,height)
  const target=new T.Vector3()
  return (tex,layer,pixels)=>{
    if (!tex.version) {
      tex.source.dataReady=false
      tex.needsUpdate=true
    }
    source.image.data=pixels
    try {
      renderer.copyTextureToTexture(source,tex,null,target.set(0,0,layer))
    } finally {
      source.image.data=null
    }
  }
}
