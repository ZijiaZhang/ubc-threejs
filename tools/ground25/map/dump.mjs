// The ground of the whole campus as the page shapes it, as loose triangles.
//   node tools/ground25/map/dump.mjs <out> [x0 z0 x1 z1]
// writes <out>.f32 (three corners of every triangle), .k (kind of surface; 255: the
// beaches of public/shore have taken this triangle over), .c (number of the cell, u16)
// and .json (cells: name, box, first triangle, triangles)
import fs from 'node:fs'
import { files } from '../area.mjs'
import { open, ground } from '../codec.mjs'
import { shape } from '../shape.mjs'

const [out, ...at] = process.argv.slice(2)
const box = at.length === 4 ? at.map(Number) : [-1e5, -1e5, 1e5, 1e5]
const f32 = fs.openSync(out + '.f32', 'w'), K = [], C = [], rows = []
const taken = JSON.parse(open('shore/ground/faces.json').raw)
let first = 0
for (const f of files(box).ground) {
  const cell = shape(f, ground.decode(open(f.path).raw)), m = (cell.index.length - cell.paint) / 3
  const v = new Float32Array(9 * m), k = new Uint8Array(m)
  for (let j = 0; j < 3 * m; j++) for (let a = 0; a < 3; a++) v[3 * j + a] = cell.xyz[3 * cell.index[j] + a]
  for (let j = 0; j < m; j++) k[j] = cell.finish[2 * cell.index[3 * j]]
  const cut = taken[f.name]?.ranges ?? []
  for (let j = 0; j < m; j++) {
    const s = cell.sources ? cell.sources[j] : j
    let a = 0, b = cut.length / 2
    while (a < b) { const c = a + b >> 1; if (cut[2 * c + 1] <= s) a = c + 1; else b = c }
    if (a < cut.length / 2 && cut[2 * a] <= s) k[j] = 255
  }
  fs.writeSync(f32, new Uint8Array(v.buffer)); K.push(k); C.push(new Uint16Array(m).fill(rows.length))
  rows.push([f.name, ...f.box, first, m]); first += m
}
fs.closeSync(f32)
fs.writeFileSync(out + '.k', Buffer.concat(K))
fs.writeFileSync(out + '.c', Buffer.concat(C.map(a => Buffer.from(a.buffer))))
fs.writeFileSync(out + '.json', JSON.stringify(rows))
console.log(rows.length, 'cells', first, 'triangles')
