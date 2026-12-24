// Reads the test files of codec.py with the page's own decoder:
//   python tools/shore/load/codec.py <folder> && node tools/shore/load/codec-test.mjs <folder>
import assert from 'node:assert/strict'
import fs from 'node:fs'
import {execFileSync} from 'node:child_process'
import {gunzipSync} from 'node:zlib'
import {decodeMesh,meshGeometry,decodeRows,decodeWalk,rowMatrix,bakedLight} from '../../../src/shore-codec.js'

const folder=process.argv[2]
const read=name=>{const b=gunzipSync(fs.readFileSync(folder+'/'+name));return b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength)}
const python=JSON.parse(execFileSync(process.env.PYTHON ?? 'python',['-c',`
import sys,json; sys.path.insert(0,sys.argv[1]); import codec
raw=codec.load(sys.argv[2]+'/test-mesh.bin'); a=codec.read_mesh(raw); b=codec.read_mesh(raw,(a['bytes']+3)//4*4)
f=lambda m:{k:(None if m[k] is None else m[k].reshape(-1).tolist()) for k in ('position','normal','ink','light','uv','index')}|{'bytes':m['bytes']}
r=codec.read_rows(codec.load(sys.argv[2]+'/test-rows.bin')); w=codec.read_walk(codec.load(sys.argv[2]+'/test-walk.bin'))
print(json.dumps(dict(mesh=[f(a),f(b)],rows={k:(v if k=='tiles' else v.reshape(-1).tolist()) for k,v in r.items()},walk=[dict(t,a=[float(v) for v in t['a']],b=[float(v) for v in t['b']],r=float(t['r']),h=float(t['h'])) for t in w])))
`,import.meta.dirname,folder],{maxBuffer:1<<28,encoding:'utf8'}))
const near=(a,b,eps,what)=>{
  assert.equal(a.length,b.length,what)
  for (let i=0;i<a.length;i++) assert.ok(Math.abs(a[i]-b[i])<=eps,`${what} ${i}: ${a[i]} ${b[i]}`)
}
const meshes=read('test-mesh.bin')
let at=0
for (const expected of python.mesh) {
  const m=decodeMesh(meshes,at)
  assert.equal(m.bytes,expected.bytes)
  near(m.position,expected.position,2e-5,'position')
  near([...m.normal].filter((_,i)=>i%4<3).map(v=>v/127),expected.normal,.012,'normal')
  for (const k of ['ink','index']) near(m[k],expected[k],0,k)
  if (expected.light) { near(m.light,expected.light,0,'light'); near(m.uv,expected.uv,1e-6,'uv') }
  const g=meshGeometry(m)
  assert.ok(g.boundingSphere.radius>0)
  if (m.light) {
    g.userData.setSky('night')
    assert.deepEqual([...g.attributes.bakedLight.array.slice(0,4)],[m.light[7],m.light[8],m.light[9],m.light[0]])
    assert.deepEqual([...bakedLight(m.light,'gold').slice(4,8)],[m.light[14],m.light[15],m.light[16],m.light[10]])
  }
  at+=Math.ceil(m.bytes/4)*4
}
const rows=decodeRows(read('test-rows.bin')), r=python.rows
for (const k of ['x','y','z']) near(rows[k],r[k],1e-4,k)
near(rows.scale,r.scale,1e-6,'scale')
near(rows.part,r.part,0,'part')
near(rows.light,r.light,0,'light')
near(rows.tint,r.tint.map(v=>v*128),0,'tint')
near(rows.quaternion,r.quaternion.map(v=>v*127),1e-6,'quaternion')
const m=rowMatrix(rows,7,new Float32Array(16))
near([0,1,2].map(k=>Math.hypot(m[4*k],m[4*k+1],m[4*k+2])),r.scale.slice(21,24),1e-5,'matrix scale')
const walk=decodeWalk(read('test-walk.bin'))
assert.equal(walk.n,python.walk.length)
python.walk.forEach((t,i)=>{
  near(walk.line.slice(6*i,6*i+6),[t.a[0],t.a[2],t.a[1],t.b[0],t.b[2],t.b[1]],1e-4,'walk line')
  assert.equal(walk.type[i],t.type)
  assert.ok(Math.abs(walk.r[i]-t.r)<1e-6 && Math.abs(walk.h[i]-t.h)<1e-6)
})
assert.throws(()=>decodeMesh(new ArrayBuffer(64)),/shore mesh/)
console.log('codec: page and Python agree on',python.mesh.length,'meshes,',rows.n,'rows,',walk.n,'walking rows')
