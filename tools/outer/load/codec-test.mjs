// Reads the test tile of outer_codec.py with the page's own decoder, and then
// any packed folder: the page and Python must agree on every vertex.
//   python tools/outer/load/outer_codec.py <folder> && node tools/outer/load/codec-test.mjs <folder> [public/outer]
import assert from 'node:assert/strict'
import fs from 'node:fs'
import { execFileSync } from 'node:child_process'
import { gunzipSync } from 'node:zlib'
import { decodeTile, tileLight, outlineRings } from '../../../src/outer-codec.js'

const [folder,packed]=process.argv.slice(2)
const files=[folder+'/test-tile.bin']
if (packed) for (const kind of ['near','far']) {
  const list=fs.readdirSync(`${packed}/tiles/${kind}`).sort()
  for (let k=0;k<4;k++) files.push(`${packed}/tiles/${kind}/${list[Math.floor(k*list.length/4)]}`)
}
const python=file=>JSON.parse(execFileSync(process.env.PYTHON ?? 'python',['-c',`
import sys,json; sys.path.insert(0,sys.argv[1]); import outer_codec as oc
r=oc.read_mesh(oc.load(sys.argv[2]))
print(json.dumps({k:(r[k].reshape(-1).tolist() if hasattr(r[k],'reshape') else r[k]) for k in ('xyz','n','finish','key','light','tri','ranges')}))
`,import.meta.dirname,file],{maxBuffer:1<<29,encoding:'utf8'}))
let vertices=0, worst=0
for (const file of new Set(files)) {
  const raw=gunzipSync(fs.readFileSync(file)), a=decodeTile(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength)), b=python(file)
  assert.equal(3*a.n,b.xyz.length)
  for (let i=0;i<3*a.n;i++) worst=Math.max(worst,Math.abs(a.position[i]+a.origin[i%3]-b.xyz[i]))
  for (let i=0;i<a.n;i++) for (let k=0;k<3;k++) assert(Math.abs(a.normal[4*i+k]/127-b.n[3*i+k])<.012,file+' normal '+i)
  assert.deepEqual([...a.finish],b.finish)
  assert.deepEqual([...a.key],b.key)
  assert.deepEqual([...a.light],b.light)
  assert.deepEqual([...a.index],b.tri)
  assert.deepEqual(a.ranges.map(r=>[r.i,r.j,r.start,r.count]),b.ranges)
  for (const [sky,at] of [['sun',1],['gold',4],['night',7]]) {
    // leaves are brighter than their traced light, walls have it as it is
    const light=tileLight(a,sky)
    let i=a.n-1
    while (i>0 && a.finish[4*i+3]===9) i--
    const row=10*a.key[i], as=[a.light[row+at],a.light[row+at+1],a.light[row+at+2],a.light[row]]
    if (a.finish[4*i+3]===9) assert(light[4*i+3]>=as[3])
    else assert.deepEqual([...light.slice(4*i,4*i+4)],as)
  }
  vertices+=a.n
}
assert(worst<.003,`corners are up to ${(worst*1000).toFixed(1)} mm apart`)
assert.deepEqual(outlineRings({outlines:[[100,200,50,0,0,-150]]}),[[[1,2],[1.5,2],[1.5,.5]]])
assert.throws(()=>decodeTile(new ArrayBuffer(64)),/outer map/)
console.log(`codec: page and Python agree on ${new Set(files).size} tiles, ${vertices} vertices, ${(worst*1000).toFixed(2)} mm at most`)
