// node tools/lean-plants.mjs <folder of the full models>
// Fewer triangles for the bark of the trees other than the red oaks. The full
// models are public/trees/cells at commit 7834b87e. Leaves stay as they are.
import assert from 'node:assert/strict'
import {readFileSync, writeFileSync} from 'node:fs'
import {gunzipSync, gzipSync} from 'node:zlib'
import {MeshoptSimplifier as Simplifier} from 'three/addons/libs/meshopt_simplifier.module.js'
import {restoreMeshes} from '../src/plant-codec.js'
import {packMeshes} from './plant-meshes.mjs'
await Simplifier.ready

// Millimetres on the model that the new faces may lie off the old ones. The dead
// twigs on the firs are 6 mm thick: more than 3 flattens them.
const MM=3
const from=process.argv[2], out='public/trees/cells/'
const manifest=JSON.parse(readFileSync(from+'/index.json')), data=new ArrayBuffer(manifest.axes)
const unzip=name=>{ const b=gunzipSync(readFileSync(`${from}/${name}.bin`)); return b.buffer.slice(b.byteOffset,b.byteOffset+b.length) }

for (const pack of new Set(manifest.models.filter(m=>m.kind==='tree').map(m=>m.pack))) {
  const models=manifest.models.filter(m=>m.pack===pack)
  restoreMeshes(data,models,unzip(pack))
  for (const s of models.flatMap(m=>m.meshes)) {
    if (s.cut) continue
    const p=new Int16Array(data,s.p,3*s.n), norm=new Int8Array(data,s.norm,3*s.n)
    const uv=new Uint16Array(data,s.uv,2*s.n), rgb=new Uint8Array(data,s.rgb,3*s.n)
    const place=Float32Array.from(p,v=>v/1024), normal=Float32Array.from(norm,v=>v/127)
    const Index=s.n<65536 ? Uint16Array : Uint32Array
    const [idx]=Simplifier.simplifyWithAttributes(Uint32Array.from(new Index(data,s.idx,s.count)),place,3,
      normal,3,[.02,.02,.02],null,0,MM/1000/Simplifier.getScale(place,3),['Prune'])
    // Used vertices in their old order, in the space of the full mesh.
    const rows=[...new Set(idx)].sort((a,b)=>a-b), map=new Map(rows.map((v,i)=>[v,i])), n=rows.length
    const take=(a,k)=>{ const r=new a.constructor(n*k); rows.forEach((v,i)=>r.set(a.subarray(v*k,v*k+k),i*k)); return r }
    const parts={p:take(p,3),norm:take(norm,3),uv:take(uv,2),rgb:take(rgb,3),
      idx:(n<65536 ? Uint16Array : Uint32Array).from(idx,v=>map.get(v))}
    console.log(s.map,s.count/3,'→',idx.length/3)
    const end=s.idx+s.count*Index.BYTES_PER_ELEMENT
    // The levels of detail go on being chosen by the size of the full model.
    s.full=s.count
    let at=s.p
    for (const [key,a] of Object.entries(parts)) {
      at=Math.ceil(at/4)*4
      s[key]=at
      new Uint8Array(data).set(new Uint8Array(a.buffer),at)
      at+=a.byteLength
    }
    assert(at<=end)
    s.n=n
    s.count=idx.length
  }
  const raw=packMeshes(data,models), check=new ArrayBuffer(data.byteLength)
  restoreMeshes(check,models,raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.length))
  assert(Buffer.from(packMeshes(check,models)).equals(raw))
  const file=gzipSync(raw,{level:9})
  writeFileSync(out+pack+'.bin',file)
  console.log(pack,readFileSync(`${from}/${pack}.bin`).length,'→',file.length,'bytes')
}
writeFileSync(out+'index.json',JSON.stringify(manifest))
