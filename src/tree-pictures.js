// The pictures of the trees on a phone, large only for trees at hand. A tree some way off is drawn from the small copies of its picture
// (mipmaps); there the large one lies in memory for nothing, and with thirty kinds of tree that was 250 MB on the card and nearly as much
// again in decoded bitmaps. So every picture starts at a quarter of its size, and the half and the whole come when a tree of that kind is
// near enough to show them. The file as it came (some 200 KB) is kept, not the pixels. ?stream=0: all large, as before.
import * as T from 'three/webgpu'
import { mobile } from './device.js'
import { rough } from './tier.js'
import { squeezes, squeezed, squeezedTexture, freeAfter } from './squeeze.js'

export const streams=mobile&&new URLSearchParams(location.search).get('stream')!=='0'
const as={premultiplyAlpha:'none',colorSpaceConversion:'none'}
const all=new Set()
// Low on a phone: all of them one small copy smaller.
const less=()=>rough()?2:1

// Halved step by step, each point the mean of four, as the card makes its small copies: a change of size then changes nothing on the screen.
async function decode(blob,most,size) {
  let bits=await createImageBitmap(blob,as)
  const shrink=async(w,quality)=>{const small=await createImageBitmap(bits,{...as,resizeWidth:w,resizeHeight:Math.round(bits.height*w/bits.width),resizeQuality:quality});bits.close();bits=small}
  if (bits.width>most) await shrink(most,'high')
  const full=bits.width
  const to=Math.min(full,size||full/4)
  while (bits.width>to) await shrink(bits.width/2,'low')
  return {bits,full}
}
// The pixels go as soon as the card has them, the size alone stays.
export function letPixelsGo(t) {
  const {image}=t
  if (!(image instanceof ImageBitmap)) return
  t.onUpdate=()=>{
    t.onUpdate=null
    queueMicrotask(()=>{t.source.data={width:image.width,height:image.height};image.close()})
  }
}
export async function pictureOfSize(name,blob,most,color) {
  const {bits:quarter,full}=await decode(blob,most,0), small=await squeezes(), first=(small||less()>1)&&color&&/-card/.test(name)?await createImageBitmap(quarter):null
  const bits=less()>1?await createImageBitmap(quarter,{...as,resizeWidth:quarter.width/2,resizeHeight:Math.round(quarter.height/2),resizeQuality:'low'}):quarter, now=bits.width
  if (bits!==quarter) quarter.close()
  const t=small?squeezedTexture(await squeezed(bits,color),color):new T.Texture(bits)
  t.userData.full=full
  t.userData.first=first      // for the pictures laid together of it (nitobe.js), which then closes it
  if (!small) letPixelsGo(t)
  all.add(t.userData.stream={name,t,blob,most,full,color,small,now,users:[],away:Infinity})
  return t
}
// density: texels of the whole picture on a metre of the tree; bias: by how many small copies finer the shader reads than the card would;
// crown: how much nearer than the stem the crown comes. least: for what is drawn at hand only, metres up to which the whole one is wanted.
export function wantedBy(t,plants,density,bias,crown,least=0) { t?.userData?.stream?.users.push({plants,density,bias,crown,least}) }

let busy=false, points=1300      // points on the screen to a metre one metre away
export function followTrees(camera) {
  if (camera) { const c=document.querySelector('canvas');points=(c?.height||1500)/2/Math.tan(camera.fov*Math.PI/360) }
  if (busy) return
  let next=null, urgent=0
  for (const s of all) {
    const top=s.full/less()
    let want=top/4, score=0
    for (const {plants,density,bias,crown,least} of s.users) {
      // The whole picture is read from where a point of the screen is smaller than two of its texels; a tenth to spare.
      const reach=2.2*points*2**bias/density, near=least||reach+crown, middle=least||2*reach+crown
      let away=Infinity
      for (const d of plants.away) if (d<away) away=d
      // What is there stays a little longer than it was needed to come, or it would come and go at the border.
      const size=away<near*(s.now===top?1.25:1)?top:away<middle*(s.now>=top/2?1.2:1)?top/2:top/4
      if (size>want) want=size
      score=Math.max(score,near/Math.max(1,away))
    }
    if (want===s.now) continue
    const rank=want>s.now?1+score:.5
    if (rank>urgent) {urgent=rank;next=[s,want]}
  }
  if (!next) return
  const [s,size]=next
  busy=true
  decode(s.blob,s.most,size).then(async({bits})=>{
    const mips=s.small?await squeezed(bits,s.color):null
    s.t.dispose()
    if (mips) {s.t.mipmaps=mips;s.t.image={width:mips[0].width,height:mips[0].height};freeAfter(s.t)}
    else {s.t.image=bits;letPixelsGo(s.t)}
    s.t.needsUpdate=true
    s.now=size
  }).catch(e=>console.warn('A tree picture did not change its size',e)).finally(()=>{busy=false;requestAnimationFrame(()=>followTrees())})
}
// For the panel and for measurements.
globalThis.treePictures=()=>[...all].map(s=>[s.name,s.now,s.full,Math.round(Math.min(...s.users.flatMap(u=>[...u.plants.away])))])
