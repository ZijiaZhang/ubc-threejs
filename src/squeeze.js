// Pictures packed for the card while the page loads (astc.js), on phones: files stay WebP and AVIF, on the card they take a quarter.
// ?astc=0: as they come.
import * as T from 'three/webgpu'
import { mobile } from './device.js'
import { squeezeAll } from './astc.js'

let device=null, known
const there=new Promise(yes=>known=yes)
export function cardIs(d) {device=d;known(d)}
const wished=mobile&&new URLSearchParams(location.search).get('astc')!=='0'
export const squeezes=async()=>wished&&!!(await there)?.features.has('texture-compression-astc')
// The same without waiting, for pictures drawn here: a few thousand points.
export const squeezesNow=()=>wished&&!!device?.features.has('texture-compression-astc')
// The pages of baked light (atlas-light.js) too; ?pages=0: as they come.
export const packedPages=()=>squeezesNow()&&new URLSearchParams(location.search).get('pages')!=='0'
export {squeezeAll}
let worker=null, id=0
const jobs=new Map()
function ask(message,transfer) {
  if (!worker) {
    worker=new Worker(new URL('./squeeze-worker.js',import.meta.url),{type:'module'})
    worker.onmessage=({data})=>{jobs.get(data.id)?.[0](data.mips);jobs.delete(data.id)}
    worker.onerror=e=>{e.preventDefault?.();for (const [,no] of jobs.values()) no(Error(e.message||'The packer stopped'));jobs.clear();worker=null}
  }
  return new Promise((yes,no)=>{jobs.set(message.id,[yes,no]);worker.postMessage(message,transfer)})
}
// The points of a picture as they are, colours under a clear alpha too: a canvas would lose those, the card does not.
async function pointsOf(bits) {
  const {width:w,height:h}=bits, row=Math.ceil(4*w/256)*256
  const t=device.createTexture({size:[w,h],format:'rgba8unorm',usage:GPUTextureUsage.COPY_DST|GPUTextureUsage.COPY_SRC|GPUTextureUsage.RENDER_ATTACHMENT})
  const b=device.createBuffer({size:row*h,usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.MAP_READ})
  try {
    device.queue.copyExternalImageToTexture({source:bits},{texture:t,premultipliedAlpha:false},[w,h])
    const e=device.createCommandEncoder()
    e.copyTextureToBuffer({texture:t},{buffer:b,bytesPerRow:row},[w,h])
    device.queue.submit([e.finish()])
    await b.mapAsync(GPUMapMode.READ)
    return {buffer:b.getMappedRange().slice(0),w,h,row}
  } finally {t.destroy();b.destroy()}
}
// A decoded picture to the small copies the card takes, the whole one first. The picture is closed.
export async function squeezed(bits,color) {
  const points=await pointsOf(bits)
  bits.close()
  return ask({id:id++,...points,color},[points.buffer])
}
// All small copies of a picture as they lie on the card, layer after layer.
export const squeezeLevels=(bytes,levels)=>ask({id:id++,bytes,levels},[bytes])
export function squeezedTexture(mips,color) {
  const t=new T.CompressedTexture(mips,mips[0].width,mips[0].height,T.RGBA_ASTC_4x4_Format)
  t.colorSpace=color?T.SRGBColorSpace:T.NoColorSpace
  freeAfter(t)
  return t
}
// The bytes go as soon as the card has them.
export function freeAfter(t) {
  t.onUpdate=()=>{t.onUpdate=null;queueMicrotask(()=>{t.mipmaps=t.mipmaps.map(({width,height})=>({data:null,width,height}))})}
}
