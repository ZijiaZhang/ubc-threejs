// Check every file of the shore in a deploy folder: listed, unchanged, inside the
// budget, readable, and made for the ground cells that are there.
//   node tools/shore/load/verify.mjs [root] [folder with ground/cells]
import { readFileSync, readdirSync, statSync, existsSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { gunzipSync, crc32 } from 'node:zlib'
import assert from 'node:assert/strict'
import { decodeMesh, decodeRows, decodeWalk, TILE } from '../../../src/shore-codec.js'

const root=(process.argv[2] ?? 'dist').replace(/[\\/]$/,''), site=process.argv[3] ?? root
const shore=root+'/shore/', index=JSON.parse(readFileSync(shore+'index.json'))
// The ground reaches to the road behind the northern beaches, and the footprints,
// stones and leaves of its surface are pictures of their own: both more than planned.
const MB=1e6, budgets={ground:5.8,'skins.webp':.6,'skins-512.webp':.35,'reliefs.webp':1.1,'reliefs-512.webp':.45,things:1.6,built:2.5,woods:7,'coast.json':.04}
const TOTAL=20

// 1. The list and the folder agree, byte for byte.
const sizes={}
for (const [file,[size,sha]] of Object.entries(index.files)) {
  const data=readFileSync(shore+file)
  assert.equal(data.length,size,file+' has another size, run merge.py')
  assert.equal(createHash('sha1').update(data).digest('hex').slice(0,8),sha,file+' has changed, run merge.py')
  const part=file.split('/')[0]
  sizes[part]=(sizes[part] ?? 0)+size
}
for (const entry of readdirSync(shore,{recursive:true})) {
  const file=entry.replaceAll('\\','/')
  if (statSync(shore+file).isDirectory() || file==='index.json' || file.endsWith('manifest.json')) continue
  assert(index.files[file],file+' is not in the index, run merge.py')
}
const menu=[22,23,24,25].flatMap(i=>['sun','gold','night'].map(key=>`${root}/menu/${key}-${i}.webp`)).filter(existsSync)
sizes.menu=menu.reduce((n,f)=>n+statSync(f).size,0)
const total=Object.values(sizes).reduce((a,b)=>a+b,0)+statSync(shore+'index.json').size
// Too much is told at the end, so that everything else is checked all the same.
const heavy=Object.entries(sizes).filter(([part,size])=>size>(budgets[part] ?? Infinity)*MB)
  .map(([part,size])=>`${part} takes ${(size/MB).toFixed(2)} MB of ${budgets[part]}`)
if (total>TOTAL*MB) heavy.push(`the shore takes ${(total/MB).toFixed(2)} MB of ${TOTAL}`)

// 2. Every mesh of every manifest and the parts that the rows ask for.
const open=file=>{const b=gunzipSync(readFileSync(shore+file));return b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength)}
const buffers=new Map(), read=file=>{if (!buffers.has(file)) buffers.set(file,open(file));return buffers.get(file)}
let records=0, triangles=0
function mesh(file,[offset,bytes],what) {
  const m=decodeMesh(read(file),offset)
  assert.equal(m.bytes,bytes,what+' has another length')
  assert(m.index.every(i=>i<m.n) && m.position.every(Number.isFinite),what+' is broken')
  records++
  triangles+=m.index.length/3
}
// Any {file, record} or {record} below a file of its parent.
function visit(node,file,what) {
  if (!node || typeof node!=='object') return
  const here=typeof node.file==='string' && index.files[node.file] ? node.file : file
  if (Array.isArray(node.record) && here?.endsWith('.bin')) mesh(here,node.record,what)
  for (const [key,value] of Object.entries(node)) if (key!=='record') visit(value,here,what+'.'+key)
}
const parts=new Map()
for (const name of ['things','built','woods']) {
  const manifest=index[name]
  if (!manifest) continue
  visit(manifest,manifest.file,name)
  for (const p of manifest.parts ?? []) {
    assert(name==='things' ? p.id<64 : p.id>=64 && p.id<128,`${name}: part ${p.id} is out of its range`)
    assert(!parts.has(p.id),'Two parts '+p.id)
    parts.set(p.id,p)
  }
}
let rows=0, steps=0
const strip=new Set()
for (let k=0;k<index.strip.length;k+=2) strip.add(index.strip[k]+'_'+index.strip[k+1])
for (const file of Object.keys(index.files)) {
  if (file.endsWith('rows.bin')) {
    const r=decodeRows(read(file))
    for (const id of new Set(r.part)) assert(parts.has(id),`${file} asks for part ${id}, which nobody makes`)
    assert.equal(r.tiles.reduce((n,t)=>n+t.count,0),r.n,file)
    rows+=r.n
  }
  if (file.endsWith('walk.bin')) {
    const w=decodeWalk(read(file))
    for (let i=0;i<w.n;i++) {
      assert(w.type[i]<4 && w.floor[i]<4,file+' row '+i)
      assert(w.type[i]===0 || Math.hypot(w.line[6*i+3]-w.line[6*i],w.line[6*i+4]-w.line[6*i+1])>.005 || w.type[i]===2,`${file} row ${i} has no length`)
    }
    steps+=w.n
  }
}

// 3. The old ground is cut face by face. Another export of a cell has other faces.
let cells=0
const cuts=index.files['ground/faces.json'] && JSON.parse(readFileSync(shore+'ground/faces.json'))
for (const [cell,{crc,ranges}] of Object.entries(cuts ?? {})) {
  const packed=readFileSync(site+'/ground/cells/'+cell+'.bin')
  assert.equal(crc32(gunzipSync(packed)),crc,cell+' was exported again: package a has to make faces.json new')
  for (let i=0;i<ranges.length;i+=2) assert(ranges[i]<ranges[i+1] && (!i || ranges[i-1]<=ranges[i]),cell+' ranges')
  cells++
}
console.log(`Verified the shore: ${Object.keys(index.files).length} files, ${(total/MB).toFixed(2)} MB`,
  Object.fromEntries(Object.entries(sizes).map(([k,v])=>[k,v])),`${records} meshes with ${triangles} triangles, ${rows} instances, ${steps} walking rows, ${cells} cut cells`)
assert.deepEqual(heavy,[],'Over the budget')
