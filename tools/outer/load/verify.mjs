// Check every file of the outer map in a deploy folder: listed, unchanged,
// inside the budget of section 6 of the plan, readable, sane.
//   node tools/outer/load/verify.mjs [root]
import { readFileSync, readdirSync, statSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { gunzipSync } from 'node:zlib'
import assert from 'node:assert/strict'
import { decodeTile, outlineRings } from '../../../src/outer-codec.js'
import { decodeWalk } from '../../../src/shore-codec.js'

const root=(process.argv[2] ?? 'dist').replace(/[\\/]$/,''), outer=root+'/outer/'
const index=JSON.parse(readFileSync(outer+'index.json')), MB=1e6
// 14.5 MB until the rows of parked cars came; the whole map may add 22 MB to the finished site, code included.
const budgets={tiles:12.2}, TOTAL=16.5
const sizes={}, open=file=>{const b=gunzipSync(readFileSync(outer+file));return b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength)}

// 1. The list and the folder agree, byte for byte.
for (const [file,[size,sha]] of Object.entries(index.files)) {
  const data=readFileSync(outer+file)
  assert.equal(data.length,size,file+' has another size, run pack.py --index')
  assert.equal(createHash('sha1').update(data).digest('hex').slice(0,8),sha,file+' has changed, run pack.py --index')
  const part=file.split('/')[0]
  sizes[part]=(sizes[part] ?? 0)+size
}
for (const entry of readdirSync(outer,{recursive:true})) {
  const file=entry.replaceAll('\\','/')
  if (statSync(outer+file).isDirectory() || file==='index.json' || file.endsWith('manifest.json')) continue
  assert(index.files[file],file+' is not in the index, run pack.py --index')
}
const total=Object.values(sizes).reduce((a,b)=>a+b,0)+statSync(outer+'index.json').size
for (const [part,limit] of Object.entries(budgets)) assert((sizes[part] ?? 0)<=limit*MB,`${part} takes ${(sizes[part]/MB).toFixed(2)} MB of ${limit}`)
assert(total<=TOTAL*MB,`The outer map takes ${(total/MB).toFixed(2)} MB of ${TOTAL}`)

// 2. Every tile: numbers, kinds, light rows, ranges, and the boxes of the index.
const known=new Set([0,1,2,3,4,5,6,7,9,12,13,14,15]), tiles={near:0,far:0}, triangles={near:0,far:0}
let heaviest=0
for (const kind of ['near','far']) for (let k=0;k<index[kind].length;k+=9) {
  const [i,j,count,low,high,x0,z0,x1,z1]=index[kind].slice(k,k+9), file=`tiles/${kind}/${i}_${j}.bin`
  assert(index.files[file],file+' is missing')
  const m=decodeTile(open(file)), [ox,oy,oz]=m.origin
  assert.equal(m.m/3,count,file+' has other triangles than the index says')
  for (const v of m.index) assert(v<m.n,file+' has a broken index')
  for (const v of m.key) assert(10*v<m.light.length,file+' has a broken light row')
  let at=0
  for (const r of m.ranges) {assert.equal(r.start,at,file+' ranges');at+=r.count}
  assert.equal(at,m.m,file+' ranges')
  if (kind==='far') for (const r of m.ranges) assert(Math.floor(r.i/4)===i && Math.floor(r.j/4)===j,`${file} holds tile ${r.i} ${r.j}`)
  for (let v=0;v<m.n;v++) {
    const x=m.position[3*v]+ox, y=m.position[3*v+1]+oy, z=m.position[3*v+2]+oz, q=m.finish[4*v+3]
    assert(x>x0-1 && x<x1+1 && z>z0-1 && z<z1+1 && y>low-.1 && y<high+.1,`${file} vertex ${v} lies outside its box: ${x} ${y} ${z}`)
    assert(known.has(q) || q>16 && q<243 && [1,2].includes(q&15),`${file} vertex ${v} has the unknown kind ${q}`)
  }
  tiles[kind]++
  triangles[kind]+=count
  if (kind==='near') heaviest=Math.max(heaviest,count)
}
// 3. Outlines and rows.
const rings=outlineRings(index)
for (const [k,ring] of rings.entries()) {
  let area=0
  for (const [i,[x,z]] of ring.entries()) {
    const [u,v]=ring[(i+1)%ring.length]
    assert(Number.isFinite(x+z),'outline '+k)
    area+=x*v-u*z
  }
  assert(Math.abs(area)/2>1,`outline ${k} at ${ring[0]} has no area`)
}
let steps=0
if (index.files['walk.bin']) {
  const w=decodeWalk(open('walk.bin'))
  for (let i=0;i<w.n;i++) assert(w.type[i]<4 && w.r[i]>0,'walk.bin row '+i)
  steps=w.n
}
console.log(`Verified the outer map: ${Object.keys(index.files).length} files, ${(total/MB).toFixed(2)} of ${TOTAL} MB`,sizes,
  `${tiles.near} near tiles with ${triangles.near} triangles (heaviest ${heaviest}), ${tiles.far} far blocks with ${triangles.far}, ${rings.length} outlines, ${steps} walking rows`)
