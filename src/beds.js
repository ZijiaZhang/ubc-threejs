// What grows in the beds, local trial. The campus data fills every bed with the same mixture of seven shrubs, a third of
// them orange or red; street view shows green masses of one kind each, ivy, low cover, clipped hedges and lawn.
// beds.bin: the number of the bed in cells of 0.75 m; beds.json: what was seen there (or, unseen, the usual green mixture).
import { zone } from './nitobe-area.js'
import { edgeAt, grown } from './low-cover-data.js'

let map=null, list=null
export const bedsOn=zone && new URLSearchParams(location.search).get('beds')!=='0'
export async function loadBeds() {
  if (!bedsOn || map) return
  const [a,b]=await Promise.all([fetch('./zone/beds.bin'),fetch('./zone/beds.json')])
  if (!a.ok || !b.ok) return
  const raw=await new Response(a.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()
  const [w,h]=new Int32Array(raw,0,2), [x0,z0,cell]=new Float32Array(raw,8,3)
  list=await b.json()
  map={w,h,x0,z0,cell,...inBlocks(new Uint16Array(raw,20,w*h),w,h)}
}
// Most of the map is one number over and over: kept as blocks of 8 by 8 cells, each different one once (28 MB -> 5 MB).
function inBlocks(at,w,h) {
  const down=Math.ceil(h/8), which=new Uint32Array(Math.ceil(w/8)*down), known=new Map(), one=new Uint16Array(64)
  let blocks=new Uint16Array(64*4096), n=0
  for (let a=0;a<which.length;a++) {
    const x=8*Math.floor(a/down), z=8*(a%down)
    let key=2166136261
    for (let i=0;i<64;i++) {const u=x+(i>>3), v=z+(i&7), k=u<w&&v<h?at[u*h+v]:0;one[i]=k;key=Math.imul(key^k,16777619)}
    let b=known.get(key)??-1
    if (b>=0) for (let i=0;i<64;i++) if (blocks[64*b+i]!==one[i]) {b=-1;break}
    if (b<0) {
      if (64*n===blocks.length) {const more=new Uint16Array(2*blocks.length);more.set(blocks);blocks=more}
      blocks.set(one,64*n)
      known.set(key,b=n++)
    }
    which[a]=b
  }
  blocks=blocks.slice(0,64*n)
  return {at:(a,b)=>blocks[64*which[(a>>3)*down+(b>>3)]+8*(a&7)+(b&7)]}
}
const frac=v=>v-Math.floor(v), dice=(a,b,n)=>frac(Math.sin(a*127.1+b*311.7+n*74.7)*43758.5453)
// Plants stand in drifts of one kind, four to six metres across.
function drift(x,z) {
  const s=4.6, a=Math.floor(x/s), b=Math.floor(z/s)
  let best=1e9, key=null
  for (let i=-1;i<2;i++) for (let j=-1;j<2;j++) {
    const u=a+i, v=b+j, d=(x-(u+dice(u,v,1))*s)**2+(z-(v+dice(u,v,2))*s)**2
    if (d<best) { best=d;key=[u,v] }
  }
  return key
}
const LOW=[29,31,29], GREEN=[29,31,29,31,30,29,31], TWIGGY=[21,23], RED=[33,32]
// Turns one row of the plant data into what stands there. False: nothing does.
export const raised=new Set()
export function planted(i,kind,types,axes,roots,x,z) {
  if (!map || kind==='stone') return kind!=='stone' || x<33 || x>41 || z<-55 || z>-43   // no rocks behind the pool of the library
  const a=Math.floor((x-map.x0)/map.cell), b=Math.floor((z-map.z0)/map.cell)
  if (a<0 || b<0 || a>=map.w || b>=map.h) return true
  const n=map.at(a,b), {k,h,share=1,red=0}=list[n]??list[0], own=dice(x*7.3,z*3.1,5)
  if (k==='none' || k==='hedge') return false
  // Planted one by one after a picture (fix/fixplants): stands as the list says.
  if (k==='own') return true
  const herb=kind==='herb'
  // Low beds are closed by low-cover.js now: neither thin bushes with leaves of a hand's length nor single stalks of periwinkle stand there.
  if (k==='low' && grown(x,z)) return false
  if (herb && k!=='low' && types[i]>8 && types[i]<15 && grown(x,z)) return false
  const fill=dice(x*3.7,z*9.1,7)
  if (herb) {
    if (k==='low') { types[i]=9+Math.floor(own*6);if (fill>.45) return true }
    else if (fill>.62) return own<.35
    // The rest of the rows of herbs grows into the shrubs of the drift.
  }
  if (own>share) return false
  const [u,v]=drift(x,z), pick=dice(u,v,3), tone=dice(u,v,4), size=.82+.36*dice(u,v,6)
  const kinds=pick<red?RED:k==='low'?LOW:k==='twiggy'?TWIGGY:GREEN
  types[i]=kinds[Math.floor(tone*kinds.length)]
  // The leaves of these models grow with the plant: tall growth is several plants one above the other, not one large one.
  const tall=h*size, up=Math.min(tall,1.15)/.83, wide=k==='low'?1.15:Math.min(1.3,Math.max(.8,up**.6)), q=9*i
  if (tall>1.25) { roots[3*i+1]+=(tall-1.1)*dice(x*5.1,z*8.3,9)**.8;raised.add(i) }
  // No bush hangs over a path by more than a hand's breadth or two.
  const edge=edgeAt(x,z), reach=.75*wide*Math.hypot(axes[q],axes[q+6])/2048
  const in_=edge<0 || edge>.74 ? 1 : Math.min(1,Math.max(.45,(edge+.20)/reach))
  for (let r=0;r<9;r+=3) { axes[q+r]*=wide*in_;axes[q+r+1]*=up;axes[q+r+2]*=wide*in_ }
  return true
}

// The ground in and between the beds: how green a bed is at its foot, how dry a lawn, how bare the soil under big trees.
export let cover=null
async function loadCover() {
  const r=await fetch('./zone/cover.bin')
  if (!r.ok) return
  const raw=await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()
  const [w,h]=new Int32Array(raw,0,2), [x0,z0,cell]=new Float32Array(raw,8,3)
  cover={at:new Uint32Array(raw,20,w*h),x0,z0,cell,w,h}
}
// Where leaves lie on the lawns, in the colour of the trees above (beds/fall.py).
export let fall=null
async function loadFall() {
  const r=await fetch('./zone/fall.bin')
  if (!r.ok) return
  const raw=await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()
  const [w,h]=new Int32Array(raw,0,2), [x0,z0,cell]=new Float32Array(raw,8,3)
  fall={at:new Uint32Array(raw,20,w*h),x0,z0,cell,w,h}
}
if (bedsOn) await Promise.all([loadBeds(),loadCover(),loadFall().catch(()=>{})]).catch(e=>console.warn('beds',e.message))
