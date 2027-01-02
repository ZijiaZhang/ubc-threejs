// Where the low cover of the beds grows (low-cover.js draws it): squares of a metre, made from the ground itself by fix/fixbeds/make.py.
// low/squares.bin: height and slope of the soil, which of its 8 x 8 parts are soil away from paving, how far the edge is at its corners.
// low/covers.json: what each bed bears, seen in street view or, for the others, believable and different from bed to bed. ?cover=0: as before.
import { mobile } from './device.js'
import { rough } from './tier.js'

export const coverOn=new URLSearchParams(globalThis.location?.search ?? '').get('cover')!=='0' && !rough()
// Phones have too few leaves to close a bed: there the green picture stays under them.
export const hides=coverOn && !mobile
// Metres at which the plants begin to give way to the green picture on the ground, and where the last of them are gone.
export const REACH=mobile ? [16,30] : [44,72]
export let squares=null
const BLOCK=16
export async function loadCover() {
  if (!coverOn || squares) return
  const [a,b]=await Promise.all([fetch('./low/squares.bin'),fetch('./low/covers.json')])
  if (!a.ok || !b.ok) return
  const raw=await new Response(a.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer(), {recipes,beds,usual}=await b.json()
  const [n,X,Z]=new Int32Array(raw,0,3), bytes=new Uint8Array(raw)
  let at=12
  const plane=()=>{const out=new Uint16Array(n);let v=0;for (let i=0;i<n;i++) {v=v+(bytes[at+i]|bytes[at+n+i]<<8)&65535;out[i]=v}at+=2*n;return out}
  const x=plane(), z=plane(), y=plane(), bed=plane(), edge=plane(), sx=new Int8Array(raw,at,n), sz=new Int8Array(raw,at+n,n), mask=bytes.subarray(at+2*n,at+10*n), blocks=new Map()
  for (let i=0;i<n;i++) {const k=(x[i]>>4)*65536+(z[i]>>4), b=blocks.get(k);if (b) b[1]=i+1;else blocks.set(k,[i,i+1,X+(x[i]>>4)*BLOCK+BLOCK/2,Z+(z[i]>>4)*BLOCK+BLOCK/2])}
  const own=Object.fromEntries(Object.entries(beds).map(([k,v])=>[k,recipes[v[0]]]))
  squares={n,X,Z,x,z,y,bed,edge,sx,sz,mask,blocks,recipe:i=>own[bed[i]] ?? recipes[usual]}
}
function find(px,pz) {
  if (!squares) return -1
  const a=Math.floor(px)-squares.X, b=Math.floor(pz)-squares.Z, r=squares.blocks.get((a>>4)*65536+(b>>4))
  if (r) for (let i=r[0];i<r[1];i++) if (squares.x[i]===a && squares.z[i]===b) return i
  return -1
}
// Metres from a place in a bed to its edge, .75 for all that is further; -1 where no cover grows.
export function edgeAt(px,pz) {
  const i=find(px,pz)
  if (i<0) return -1
  const u=px-Math.floor(px), v=pz-Math.floor(pz), e=squares.edge[i], c=k=>(e>>4*k&15)/20
  return (c(0)*(1-v)+c(1)*v)*(1-u)+(c(2)*(1-v)+c(3)*v)*u
}
export const grown=(px,pz)=>{const i=find(px,pz);return i>=0 && squares.recipe(i)[4]>0}
await loadCover().catch(e=>console.warn('low cover',e.message))
