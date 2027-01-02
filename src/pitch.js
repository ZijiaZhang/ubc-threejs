// The artificial pitches, for the blades on them: where turf lies, how high, and in which colour every 3 cm, so that a painted line or the red
// of the diamond colours the blades that stand in it. zone/pitch.bin, made by tools/pitches.mjs, which says how it is laid out. On the card
// it is one buffer, read by the planting (grass-plant.js) and by every blade (sod-gpu.js). Without the file pitches have no blades.
import { StorageBufferAttribute } from 'three/webgpu'
import { Fn, If, float, int, ivec2, storage, uint, unpackUnorm4x8, vec2, vec4 } from 'three/tsl'
import { dense } from './sod.js'
import { bare } from './tier.js'

let words=new Uint32Array(64)
// ?pitch=0: only the painted ground, as before.
export const blades=()=>dense && !bare() && new URLSearchParams(globalThis.location?.search).get('pitch')!=='0'
if (blades()) try {
  const r=await fetch('./zone/pitch.bin')
  if (r.ok) words=new Uint32Array(await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer())
} catch (e) { console.warn('pitch',e.message) }
const boxes=Array.from({length:words[0]},(_,k)=>new Int32Array(words.buffer.slice(4*(32+8*k),4*(36+8*k))))
export const near=(x,z,size)=>boxes.some(([a,b,w,h])=>x<a+w && x+size>a && z<b+h && z+size>b)

const made=new StorageBufferAttribute(words,1)
export function pitchBuffer(backend) {
  if (!backend.get(made).buffer) backend.createStorageAttribute(made)
  return backend.get(made).buffer
}

// For the planting. kind: 0 no pitch here.
export const TURF=/* wgsl */`
struct Turf {kind:u32,place:u32,y:f32,slope:vec2f}
fn turfHeight(o:u32,i:u32)->f32 {return bitcast<f32>(pitch[o+i]);}
fn turfAt(x:f32,z:f32)->Turf {
  for (var k=0u;k<pitch[0];k++) {
    let o=32u+8u*k; let size=vec2i(i32(pitch[o+2u]),i32(pitch[o+3u]));
    let p=vec2f(x,z)-vec2f(f32(bitcast<i32>(pitch[o])),f32(bitcast<i32>(pitch[o+1u]))); let c=vec2i(floor(p));
    if (any(c<vec2i(0)) || any(c>=size)) {continue;}
    var kind=pitch[pitch[o+4u]+u32(c.y*size.x+c.x)];
    let f=p-vec2f(c);
    if (kind>15u) {
      let q=vec2u(f*32.); let n=q.y*32u+q.x;
      kind=(pitch[kind]>>(8u*((pitch[kind+1u+(n>>4u)]>>(2u*(n&15u)))&3u)))&255u;
    }
    if (kind==0u) {continue;}
    let h=pitch[o+5u]; let i=u32(c.y*(size.x+1)+c.x); let w=u32(size.x+1);
    let a=turfHeight(h,i); let b=turfHeight(h,i+1u); let d=turfHeight(h,i+w); let e=turfHeight(h,i+w+1u);
    return Turf(kind,k,mix(mix(a,b,f.x),mix(d,e,f.x),f.y),vec2f(mix(b-a,e-d,f.y),mix(d-a,e-b,f.x)));
  }
  return Turf(0u,0u,0.,vec2f(0));
}`

// For a blade: its colour and whether that is a painted line; -1: it would stand beside the pitch.
let table=null
export const turfColour=(xz,place)=>{
  const at=i=>(table??=storage(made,'uint',words.length).toReadOnly()).element(i)
  const o=uint(place).mul(8).add(32).toVar(), w=int(at(o.add(2))).toVar(), h=int(at(o.add(3))).toVar()
  const p=xz.sub(vec2(int(at(o)).toFloat(),int(at(o.add(1))).toFloat())).toVar(), c=ivec2(p.floor()).toVar(), out=vec4(0,0,0,-1).toVar()
  If(c.x.greaterThanEqual(0).and(c.y.greaterThanEqual(0)).and(c.x.lessThan(w)).and(c.y.lessThan(h)),()=>{
    const kind=at(at(o.add(4)).add(uint(c.y.mul(w).add(c.x)))).toVar()
    If(kind.greaterThan(uint(15)),()=>{
      const q=ivec2(p.sub(p.floor()).mul(32)), n=uint(q.y.mul(32).add(q.x)).toVar(), four=at(kind).toVar()
      const which=at(kind.add(1).add(n.shiftRight(uint(4)))).shiftRight(n.bitAnd(uint(15)).mul(2)).bitAnd(uint(3))
      kind.assign(four.shiftRight(which.mul(8)).bitAnd(uint(255)))
    })
    If(kind.greaterThan(uint(0)),()=>{
      const ink=unpackUnorm4x8(at(kind.add(16))).toVar()
      out.assign(vec4(ink.rgb.mul(ink.rgb),ink.a))
    })
  })
  return out
}
