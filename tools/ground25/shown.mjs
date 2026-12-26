// The ground as the page shows it (shape.mjs), as corners and corner numbers, so that
// the tool can say how every shown corner hangs on the corners of the file.
//   node tools/ground25/shown.mjs <out> <list of cells as JSON> <folder> [folder ...]
// The list has rows {path, name, box}; a cell is read from the first folder that has it.
// Writes <out>.v (x y z Float32 of every corner; the first n0 of a cell are those of its
// file), <out>.i (three corners of every triangle, numbered within the cell, without road
// paint), <out>.k (kind), <out>.s (its triangle in the file) and <out>.json (n0, nv, m).
import fs from 'node:fs'
import { open, exists, ground } from './codec.mjs'
import { shape } from './shape.mjs'

const [out, list, ...folders] = process.argv.slice(2), V = [], I = [], K = [], S = [], rows = []
const bases = folders.map(f => f.replaceAll('\\', '/').replace(/\/?$/, '/'))
for (const f of JSON.parse(fs.readFileSync(list, 'utf8'))) {
  const cell = ground.decode(open(f.path, bases.find(b => exists(f.path, b)) ?? bases.at(-1)).raw), n0 = cell.xyz.length / 3
  const local = cell.sources && new Map(Array.from(cell.sources, (s, j) => [s, j]))
  shape(f, cell)
  const m = (cell.index.length - cell.paint) / 3
  V.push(cell.xyz)
  I.push(Uint32Array.from(cell.index.subarray(0, 3 * m)))
  K.push(Uint8Array.from({ length: m }, (_, j) => cell.finish[2 * cell.index[3 * j]]))
  S.push(Uint32Array.from({ length: m }, (_, j) => local ? local.get(cell.sources[j]) : cell.sources ? cell.sources[j] : j))
  rows.push({ name: f.name, n0, nv: cell.xyz.length / 3, m })
}
const write = (name, parts) => fs.writeFileSync(out + name, Buffer.concat(parts.map(a => Buffer.from(a.buffer, a.byteOffset, a.byteLength))))
write('.v', V); write('.i', I); write('.k', K); write('.s', S)
fs.writeFileSync(out + '.json', JSON.stringify(rows))
