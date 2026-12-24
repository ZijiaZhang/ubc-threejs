// node tools/lean-oak.mjs <folder of the full model> [out folder]
// Fewer triangles for the red oaks at the distances where nobody sees them.
// The full model is public/trees/red-oak at commit 7834b87e. The wood keeps its
// vertices and gets new faces that stay within so many millimetres of the old
// ones. Leaves and the distances of the levels stay as they are.
import assert from 'node:assert/strict'
import {mkdirSync, readFileSync, writeFileSync} from 'node:fs'
import {gunzipSync, gzipSync} from 'node:zlib'
import {MeshoptSimplifier as Simplifier} from 'three/addons/libs/meshopt_simplifier.module.js'

globalThis.matchMedia??=()=>({matches:false})
globalThis.location??={search:'',href:'http://localhost/'}
const {oakParts, restoreOak}=await import('../src/oak-codec.js')
const {packOak}=await import('./pack-oak.mjs')
await Simplifier.ready

const [from,out='public/trees/red-oak']=process.argv.slice(2)
const buffer=file=>{ const b=gunzipSync(readFileSync(file)); return b.buffer.slice(b.byteOffset,b.byteOffset+b.length) }
const data=restoreOak(oakParts.map(name=>buffer(`${from}/model/${name}.bin`)))
const info=JSON.parse(readFileSync(from+'/oak.json'))

function read(s) {
  const Index=s.n<65536 ? Uint16Array : Uint32Array
  return {p:new Int16Array(data,s.p,3*s.n),norm:new Int8Array(data,s.norm,3*s.n),uv:new Uint16Array(data,s.uv,2*s.n),
    rgb:new Uint8Array(data,s.rgb,3*s.n),idx:Uint32Array.from(new Index(data,s.idx,s.count))}
}
// How thick the branch is at each vertex, in metres: the way to the nearest
// vertex that lies behind it and faces the other way. Infinity above 6 cm.
function thickness(p,normal) {
  const n=p.length/3, cell=.02, rings=3, grid=new Map(), result=new Float32Array(n).fill(Infinity)
  const at=(i,k)=>Math.floor(p[3*i+k]/cell), key=(x,y,z)=>((x+512)*1024+y+512)*1024+z+512
  for (let i=0;i<n;i++) { const k=key(at(i,0),at(i,1),at(i,2)); if (!grid.has(k)) grid.set(k,[]); grid.get(k).push(i) }
  for (let i=0;i<n;i++) for (let r=0;r<=rings && result[i]>(r-1)*cell;r++) {
    for (let x=-r;x<=r;x++) for (let y=-r;y<=r;y++) for (let z=-r;z<=r;z++) {
      if (Math.max(Math.abs(x),Math.abs(y),Math.abs(z))!==r) continue
      for (const j of grid.get(key(at(i,0)+x,at(i,1)+y,at(i,2)+z)) ?? []) {
        let facing=0,behind=0,far=0
        for (let k=0;k<3;k++) {
          const d=p[3*j+k]-p[3*i+k]
          facing+=normal[3*i+k]*normal[3*j+k]; behind-=d*normal[3*i+k]; far+=d*d
        }
        far=Math.sqrt(far)
        if (facing<-.3 && behind>.3*far && far<result[i]) result[i]=far
      }
    }
  }
  return result
}
// Each step is how many millimetres the new faces may lie off the old ones and
// how thick a branch must be for it, both on the model, which is 9.8 m high.
// Thin twigs would be flattened by a tolerance that suits the boughs.
function wood(level,...steps) {
  const m=read(info.branches[level]), p=Float32Array.from(m.p,v=>v/1024), normal=Float32Array.from(m.norm,v=>v/127)
  const thick=steps.length>1 && thickness(p,normal)
  let idx=m.idx
  for (const [mm,from] of steps) {
    const fixed=from ? Uint8Array.from(thick,t=>t*1000<from) : null
    ;[idx]=Simplifier.simplifyWithAttributes(idx,p,3,normal,3,[.02,.02,.02],fixed,0,mm/1000/Simplifier.getScale(p,3),['Prune'])
  }
  return {...m,idx}
}
// Keep only used vertices, in their old order.
function pick(m,used) {
  const map=new Int32Array(m.p.length/3).fill(-1)
  const rows=[...new Set(used)].sort((a,b)=>a-b)
  rows.forEach((v,i)=>map[v]=i)
  const take=(a,k)=>{ const r=new a.constructor(rows.length*k); rows.forEach((v,i)=>{for(let j=0;j<k;j++) r[i*k+j]=a[v*k+j]}); return r }
  return {p:take(m.p,3),norm:take(m.norm,3),uv:take(m.uv,2),rgb:take(m.rgb,3),idx:m.idx.map(v=>map[v])}
}
const levels=[wood(0,[2,0],[4,8],[6,16]),wood(1,[3,0],[5,8],[10,16]),wood(2,[25,0]),wood(3,[40,0])]
// Every level must stay a subset of the first. Find the vertices of the coarse
// levels among those of the full mesh, as pack-oak.mjs does.
const full=read(info.branches[0]), key=(m,i)=>[m.p[3*i],m.p[3*i+1],m.p[3*i+2],m.norm[3*i],m.norm[3*i+1],m.norm[3*i+2],m.uv[2*i],m.uv[2*i+1],m.rgb[3*i],m.rgb[3*i+1],m.rgb[3*i+2]].join()
const where=new Map(); for (let i=0;i<full.p.length/3;i++) { const k=key(full,i); if (!where.has(k)) where.set(k,i) }
const global=levels.map(m=>m.idx.map(v=>{ const i=where.get(key(m,v)); assert(i!==undefined); return i }))
const all=pick({...full,idx:Uint32Array.from(global.flatMap(a=>[...a]))},global.flatMap(a=>[...a]))
let at=0
const branches=global.map((a,k)=>{ const idx=all.idx.slice(at,at+=a.length); return k ? pick({...all,idx},idx) : {...all,idx} })

const foliage=info.foliage.map((s,i)=>({...read(s),scale:[0,1.76,3.16][i]}))

// One buffer in the layout of oak.json.
const parts=[]; let size=0
const put=a=>{ const b=Buffer.from(a.buffer,a.byteOffset,a.byteLength), offset=size; parts.push(b); size+=b.length; if (size%4) { parts.push(Buffer.alloc(4-size%4)); size+=4-size%4 } return offset }
const describe=(m,old)=>{ const count=m.p.length/3, Index=count<65536 ? Uint16Array : Uint32Array
  return {n:count,count:m.idx.length,map:old.map,cut:old.cut,p:put(m.p),norm:put(m.norm),uv:put(m.uv),rgb:put(m.rgb),idx:put(Index.from(m.idx)),...(m.scale&&{scale:m.scale})} }
const result={...info,branches:branches.map(m=>describe(m,info.branches[0])),foliage:foliage.map(m=>describe(m,info.foliage[0]))}
const {packed}=packOak(Buffer.concat(parts),result)
mkdirSync(out+'/model',{recursive:true})
for (const [i,chunk] of packed.entries()) writeFileSync(`${out}/model/${oakParts[i]}.bin`,chunk)
const plain=list=>list.map(({scale,...s})=>s)
writeFileSync(out+'/oak.json',JSON.stringify({...result,branches:plain(result.branches),foliage:plain(result.foliage)}))
const sum=(l,k)=>l.map(m=>m[k].length/3)
console.log('wood',sum(branches,'idx').join(' '),'· leaves',sum(foliage,'idx').join(' '),'·',packed.reduce((a,b)=>a+b.length,0),'bytes')
