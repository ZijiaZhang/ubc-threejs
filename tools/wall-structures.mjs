// node tools/wall-structures.mjs
// One little-endian block per full building, in buildings/index.json order.
// Only the project's plain array codec is needed, without a renderer.
import assert from 'node:assert/strict'
import { closeSync, fstatSync, mkdirSync, openSync, readFileSync, writeSync } from 'node:fs'
import { endianness } from 'node:os'
import { gunzipSync } from 'node:zlib'
import { restoreTile } from '../src/tile-codec.js'

const buildings = new URL('../public/buildings/', import.meta.url)
const walls = new URL('../test-results/walls/', import.meta.url)
const rows = JSON.parse(readFileSync(new URL('index.json', buildings)))
const {channel} = JSON.parse(readFileSync(new URL('../src/window-finishes.json', import.meta.url)))
assert.equal(endianness(), 'LE')
assert.equal(rows.length, 434)
assert.equal(new Set(rows.map(row=>row.uid)).size, rows.length)

function block({uid,code,origin,triangles}) {
  const raw = gunzipSync(readFileSync(new URL(uid+'.bin', buildings)))
  const data = restoreTile(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength))
  const [n,count] = new Uint32Array(data,0,2)
  assert(n>0 && count===triangles*3,uid)
  const position = new Float32Array(data,8,n*3)
  const finish = new Uint8Array(data,8+n*12,n*4)
  const ink = new DataView(data,finish.byteOffset,finish.byteLength)
  const Index = n<65536 ? Uint16Array : Uint32Array
  const index = new Index(data,8+19*n+n%4,count)
  const output = Buffer.allocUnsafe(8+12*n+16*triangles)
  output.writeUInt32LE(n,0)
  output.writeUInt32LE(triangles,4)
  const xyz = new Float32Array(output.buffer,output.byteOffset+8,3*n)
  const ids = new Uint32Array(output.buffer,output.byteOffset+8+12*n,count)
  const colours = output.subarray(8+12*n+4*count)
  for (let j=0;j<xyz.length;j++) xyz[j]=origin[j%3]+position[j]
  ids.set(index)

  // The WebGL path sorts clear sheets into separate draw groups and promotes
  // rectangular panes from 1 to room codes >15. Both operations preserve the
  // glass classification, so retain the original triangle order. Apply the
  // three channel-glass exceptions by their exact building and RGBA swatch.
  const swatch = parseInt(channel[code],16)
  let glass=0, channels=0
  for (let i=0,k=0;i<count;i+=3,k+=4) {
    if (ids[i]>=n || ids[i+1]>=n || ids[i+2]>=n) throw Error(uid+' invalid triangle')
    const p=4*ids[i]
    let tag=finish[p+3]
    if (swatch && ink.getUint32(p)===swatch) {
      tag |= 8
      channels++
    }
    colours[k]=finish[p]
    colours[k+1]=finish[p+1]
    colours[k+2]=finish[p+2]
    colours[k+3]=Number(tag===1 || tag===8 || tag===10 || tag>15)
    glass+=colours[k+3]
  }
  return {output,n,glass,channels}
}

mkdirSync(walls,{recursive:true})
const fd=openSync(new URL('structures.bin',walls),'w')
let vertices=0, faces=0, glassFaces=0
const channels={}
try {
  // Stream the large shells independently instead of retaining the full campus.
  for (const row of rows) {
    const {output,n,glass,channels:marked}=block(row)
    let offset=0
    while (offset<output.length) {
      const written=writeSync(fd,output,offset,output.length-offset)
      assert(written>0,'Short structure write')
      offset+=written
    }
    vertices+=n
    faces+=row.triangles
    glassFaces+=glass
    if (marked) channels[row.code]=(channels[row.code]??0)+marked
  }
  assert.deepEqual(Object.keys(channels).sort(),Object.keys(channel).sort())
  const bytes=fstatSync(fd).size
  assert.equal(bytes,8*rows.length+12*vertices+16*faces)
  console.log({buildings:rows.length,vertices,faces,glassFaces,channels,bytes})
} finally {
  closeSync(fd)
}
