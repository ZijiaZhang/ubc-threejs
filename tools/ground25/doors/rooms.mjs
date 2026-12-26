// The passages of the twelve ground floors a visitor can enter, in web metres, and the floors under a roof:
//   node tools/ground25/doors/rooms.mjs <out.json> <covered.json>
import { readFileSync, readdirSync, writeFileSync } from 'node:fs'
import { gunzipSync } from 'node:zlib'
import { doorways, frame } from '../../room-doors.mjs'

const root = new URL('../../../public/', import.meta.url), out = []
for (const name of readdirSync(new URL('rooms/', root))) {
  let index
  try { index = JSON.parse(readFileSync(new URL(`rooms/${name}/index.json`, root))) } catch { continue }
  const { place } = frame(index)
  doorways(index.walk).forEach((d, i) => {
    const a = place(...d.inner), b = place(...d.outer), q = index.walk.doors[i], box = Array.isArray(q) ? q : q.box
    // Width across the way through
    const w = Array.isArray(q) ? (Math.abs(d.outer[0] - d.inner[0]) > Math.abs(d.outer[1] - d.inner[1]) ? q[3] - q[1] : q[2] - q[0]) : box[3] - box[1]
    out.push({ room: index.code ?? name.toUpperCase(), uid: index.uid, i, inner: [a.x, a.z], outer: [b.x, b.z], width: w, sill: index.origin[1] + d.z })
  })
}
writeFileSync(process.argv[2], JSON.stringify(out))
console.log(out.length, 'passages of', new Set(out.map(d => d.room)).size, 'rooms')

// covered.bin: x, z, height of every cell of 0.2 m
const data = gunzipSync(readFileSync(new URL('ground/covered.bin', root)))
const n = data.readUInt32LE(0), rows = []
for (let b = 0; b < n; b++) {
  const i = data.readFloatLE(4 + 12 * b), j = data.readFloatLE(8 + 12 * b), base = data.readFloatLE(12 + 12 * b)
  for (let c = 0; c < 1024; c++) {
    const v = data[4 + 12 * n + 1024 * b + c]
    if (v) rows.push(32 * i + c % 32, 32 * j + (c >> 5), base + .1 * (v - 1))
  }
}
writeFileSync(process.argv[3], Buffer.from(Float32Array.from(rows).buffer))
console.log(rows.length / 3, 'cells under a roof')
