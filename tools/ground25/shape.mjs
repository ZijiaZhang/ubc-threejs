// The ground as the page shows it. After unpacking, a cell goes through four
// more steps that move or cut it (src/terrain-cells.js), so its file does not
// hold the heights a visitor stands on, least of all around the Sedgewick wells:
//   grade     src/sedgewick-grade.js pulls corners to typed heights
//   lawn      src/lawn-edge.js lowers lawn at a walk by about 14 mm, adds corners
//   opening   src/open-ground.js cuts away what lies in an open ground floor
//   laid      and lays lawn and earth beside new steps and walls again, from
//             ground/cells/laid.bin of the folder, if it has one
//
//   node tools/ground25/shape.mjs <out> [folder with cells] [area as JSON] [margin]
// writes <out>.f32 (three corners of every triangle), <out>.k (kind), <out>.c
// (number of the cell, u16), <out>.s (which triangle of the file it is part of) and
// <out>.json (cells) for the area and a margin.
import fs from 'node:fs'
import { fileURLToPath } from 'node:url'
import { root, open, exists, ground, lawnEdge, laid } from './codec.mjs'
import { files, AREA } from './area.mjs'
const { gradeSedgewick, touchesSedgewick } = await import('../../src/sedgewick-grade.js')
const { shapeLawn } = await import('../../src/lawn-edge.js')
const { openGround } = await import('../../src/open-ground.js')

let codes
// The laid ground of the first of these folders that has any
export const laidIn = (...folders) => {
  const base = folders.find(b => exists('ground/cells/laid.bin', b))
  return base ? laid.decode(open('ground/cells/laid.bin', base).raw) : new Map()
}
// f is an entry of files().ground, cell what ground.decode() gave. Changes the cell.
// sods: what laidIn() gave.
export function shape(f, cell, { grade = true, lawn = true, opening = true, sods } = {}) {
  const [x0, z0, x1, z1] = f.box
  if (grade && touchesSedgewick({ x0, z0, x1, z1 })) gradeSedgewick(cell, f.name)
  if (lawn) shapeLawn(cell, (codes ??= lawnEdge.decode(open('ground/cells/lawn-edge.bin').raw)).get(f.name))
  if (opening) openGround(cell, f.name, undefined, sods?.get(f.name))
  return cell
}

if (process.argv[1] && fileURLToPath(import.meta.url) === fs.realpathSync(process.argv[1])) {
  const [out, folder = root + 'public', box = JSON.stringify(AREA), margin = 70] = process.argv.slice(2), at = JSON.parse(box)
  const list = files([at[0] - margin, at[1] - margin, at[2] + +margin, at[3] + +margin]).ground, V = [], K = [], C = [], S = []
  const sods = laidIn(folder.replace(/\/?$/, '/'))
  list.forEach((f, id) => {
    const cell = ground.decode(open(f.path, folder.replace(/\/?$/, '/')).raw), local = cell.sources && new Map(Array.from(cell.sources, (s, j) => [s, j]))
    shape(f, cell, { sods })
    const m = (cell.index.length - cell.paint) / 3
    const v = new Float32Array(9 * m), k = new Uint8Array(m)
    for (let j = 0; j < 3 * m; j++) for (let a = 0; a < 3; a++) v[3 * j + a] = cell.xyz[3 * cell.index[j] + a]
    for (let j = 0; j < m; j++) k[j] = cell.finish[2 * cell.index[3 * j]]
    V.push(v); K.push(k); C.push(new Uint16Array(m).fill(id)); S.push(Uint32Array.from({ length: m }, (_, j) => local ? local.get(cell.sources[j]) : cell.sources ? cell.sources[j] : j))
  })
  const write = (name, parts) => fs.writeFileSync(out + name, Buffer.concat(parts.map(a => Buffer.from(a.buffer))))
  write('.f32', V); write('.k', K); write('.c', C); write('.s', S)
  fs.writeFileSync(out + '.json', JSON.stringify(list))
  console.log(list.length, 'cells', K.reduce((n, k) => n + k.length, 0), 'triangles')
}
