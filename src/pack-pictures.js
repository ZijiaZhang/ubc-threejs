// On phones every still picture with small copies is packed on the card after it has come there: read back, written as ASTC in a worker
// (astc.js) and put in its own place at a quarter of the memory. One at a time, in the loading screen as well as on the walk. Left alone are
// pictures whose points are still kept here (somebody will change them), cubes, and light: pages without small copies.
// ?astc=0 or ?astc=trees: none of this.
import * as T from 'three/webgpu'
import { has, r187, usual } from './gpu-internals.js'
import { rough } from './tier.js'
import { squeezesNow, squeezeLevels, freeAfter } from './squeeze.js'

const packed=new WeakMap(), waiting=new Map()
export function packPictures(renderer) {
  if (!squeezesNow() || new URLSearchParams(location.search).get('astc')==='trees') return
  const {backend}=renderer, textures=renderer._textures
  if (!r187 || !has(backend,'generateMipmaps') || !has(textures,'updateTexture')) return usual('the packing of pictures')
  const {device}=backend
  const less=rough()      // Low on a phone: the first copy of a picture is left out, except of those that say `whole`
  let busy=false, saved=0, count=0
  const made=backend.generateMipmaps
  backend.generateMipmaps=function(texture,encoder) {
    made.call(this,texture,encoder)
    if (fits(texture)) {waiting.set(texture,texture.version);if (!busy) next()}
  }
  function fits(t) {
    if (t.isCompressedTexture || t.isCompressedArrayTexture || t.isRenderTargetTexture || t.isStorageTexture || t.isCubeTexture || t.isVideoTexture || t.isData3DTexture || t.isFramebufferTexture || t.isCanvasTexture || !t.generateMipmaps) return false
    if (t.format!==T.RGBAFormat || t.type!==T.UnsignedByteType || t.userData.stream) return false
    const g=backend.get(t).texture
    return !!g && /^rgba8unorm/.test(g.format) && g.width>=128 && g.height>=64 && g.width%4===0 && g.height%4===0 && g.mipLevelCount>1
  }
  async function next() {
    busy=true
    while (waiting.size) {
      const [t,version]=waiting.entries().next().value
      waiting.delete(t)
      // Upload callbacks run after the small copies are made; they let the points go.
      await new Promise(done=>setTimeout(done,0))
      if ((t.isDataTexture||t.isDataArrayTexture) && t.image?.data || t.version!==version) continue
      try {await pack(t,version)} catch (e) {console.warn('A picture stays as it is',e)}
    }
    busy=false
  }
  async function pack(t,version) {
    const g=backend.get(t).texture
    if (!g) return
    const layers=g.depthOrArrayLayers, levels=[]
    let size=0
    const skip=less && !t.userData.whole && Math.min(g.width,g.height)>=512 && g.width%8===0 && g.height%8===0 ? 1 : 0
    for (let i=skip;i<g.mipLevelCount;i++) {
      const w=Math.max(1,g.width>>i), h=Math.max(1,g.height>>i), row=Math.ceil(4*w/256)*256
      levels.push({level:i,w,h,row,at:size,layers})
      size+=row*h*layers
    }
    const b=device.createBuffer({size,usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.MAP_READ})
    let bytes
    try {
      const e=device.createCommandEncoder()
      for (const {level,w,h,row,at} of levels) e.copyTextureToBuffer({texture:g,mipLevel:level},{buffer:b,offset:at,bytesPerRow:row,rowsPerImage:h},[w,h,layers])
      device.queue.submit([e.finish()])
      await b.mapAsync(GPUMapMode.READ)
      bytes=b.getMappedRange().slice(0)
    } finally {b.destroy()}
    const mips=await squeezeLevels(bytes,levels)
    // Changed or given up in the meantime.
    if (t.version!==version || backend.get(t).texture!==g) return
    const {w:width,h:height}=levels[0], flat=!t.isDataArrayTexture&&layers===1
    const was={version:0,isDataTexture:t.isDataTexture,isDataArrayTexture:t.isDataArrayTexture,isArrayTexture:t.isArrayTexture,format:t.format,generateMipmaps:t.generateMipmaps}
    t.dispose()
    Object.assign(t,{format:T.RGBA_ASTC_4x4_Format,generateMipmaps:false,mipmaps:mips})
    if (was.isDataTexture) t.isDataTexture=false
    if (was.isDataArrayTexture) t.isDataArrayTexture=false
    t[flat?'isCompressedTexture':'isCompressedArrayTexture']=true
    t.source=new T.Source({width,height,depth:layers})
    t.needsUpdate=true
    was.version=t.version
    was.image=t.image
    packed.set(t,was)
    freeAfter(t)
    saved+=size-mips.reduce((n,m)=>n+m.data.byteLength,0)
    count++
  }
  // Somebody gives a packed picture new points: it is an ordinary one again until they are packed too.
  const update=textures.updateTexture
  textures.updateTexture=function(texture,options) {
    const was=packed.get(texture)
    if (was && (was.version!==texture.version || was.image!==texture.image)) {
      packed.delete(texture)
      texture.dispose()
      const {version,image,...own}=was
      Object.assign(texture,own,{mipmaps:[],isCompressedTexture:false,isCompressedArrayTexture:false})
    }
    return update.call(this,texture,options)
  }
  globalThis.packedPictures=()=>({count,saved:Math.round(saved/1048576),waiting:waiting.size})
}
