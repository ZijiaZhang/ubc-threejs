// The 8 m stand-in ground after flights and walls are built: where it would come through the ground, it goes down.
//   node tools/ground25/steps/standin.mjs <public> <live public> [--write]
// <public>: the result for the whole campus (whole.sh, then the small things), as an overlay or as a complete
// folder; a file that is not in it is read from <live public>, the public folder of the state it was made from.
//
// The page draws the stand-in (ground/cells/base.bin, with the beaches shore/ground/base.bin) 0.4 m below its
// heights for as long as a sector of 256 m is not complete, which is the usual state for someone who arrives at a
// place directly. run.py lets its nodes go down with the ground (rest.py). Flights and walls lower the ground again
// after that, at the foot of a flight by up to a metre, and the grid then stands in the steps as a mound of the old
// ground. Same rule as in rest.py, on the ground as the page draws it (the cells with their openings and with the
// pieces of laid.bin): nowhere may the grid lie higher above the ground than on the live site, or than 0.35 m. A
// square goes down as a whole by its worst place, measured every 0.5 m. Paving laid as an object is not counted:
// under it the grid goes down with the ground of the cell.
// Without --write only the numbers. With it both files and their entry in shore/index.json are written into <public>.
import fs from 'node:fs'
import { createHash } from 'node:crypto'
import { open, save, ground, laid, standIn } from '../codec.mjs'
const { openGround } = await import('../../../src/open-ground.js')

const args = process.argv.slice(2), write = args.includes('--write')
const [pub, live] = args.filter(a => a !== '--write').map(p => p.replaceAll('\\', '/').replace(/\/?$/, '/'))
if (!pub || !live) { console.log('node tools/ground25/steps/standin.mjs <public> <live public> [--write]'); process.exit(1) }
const GRIDS = ['ground/cells/base.bin', 'shore/ground/base.bin'], STEP = .5, PER = 8 / STEP, ALLOWED = .35
const read = name => open(name, fs.existsSync(pub + name) ? pub : live)

const first = standIn.decode(read(GRIDS[0]).raw), { x0, z0 } = first
const W = (first.w - 1) * PER, H = (first.h - 1) * PER
// Highest face of the cells over every point of a 0.5 m lattice, the points in the middle of their squares
function drape(height, { xyz, index }) {
  for (let t = 0; t < index.length; t += 3) {
    const a = 3 * index[t], b = 3 * index[t + 1], c = 3 * index[t + 2]
    const ax = (xyz[a] - x0) / STEP - .5, az = (xyz[a + 2] - z0) / STEP - .5
    const ux = (xyz[b] - x0) / STEP - .5 - ax, uz = (xyz[b + 2] - z0) / STEP - .5 - az
    const vx = (xyz[c] - x0) / STEP - .5 - ax, vz = (xyz[c + 2] - z0) / STEP - .5 - az
    const det = ux * vz - uz * vx
    if (Math.abs(det) < 1e-9) continue
    const i0 = Math.max(0, Math.ceil(ax + Math.min(0, ux, vx) - 1e-6)), i1 = Math.min(W - 1, Math.floor(ax + Math.max(0, ux, vx) + 1e-6))
    const j0 = Math.max(0, Math.ceil(az + Math.min(0, uz, vz) - 1e-6)), j1 = Math.min(H - 1, Math.floor(az + Math.max(0, uz, vz) + 1e-6))
    for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
      const dx = i - ax, dz = j - az, u = (dx * vz - dz * vx) / det, v = (dz * ux - dx * uz) / det
      if (u < -1e-5 || v < -1e-5 || u + v > 1.00001) continue
      const y = xyz[a + 1] * (1 - u - v) + xyz[b + 1] * u + xyz[c + 1] * v
      if (y > height[j * W + i]) height[j * W + i] = y
    }
  }
}
const now = new Float32Array(W * H).fill(-Infinity), was = new Float32Array(W * H).fill(-Infinity)
const pieces = fs.existsSync(pub + 'ground/cells/laid.bin') ? laid.decode(open('ground/cells/laid.bin', pub).raw) : new Map()
let cells = 0
for (const [sector, tiles] of JSON.parse(read('ground/cells/index.json').raw)) for (const k of tiles.keys()) {
  const name = sector + '.' + k, path = 'ground/cells/' + name + '.bin'
  let data = ground.decode(read(path).raw)
  openGround(data, name, undefined, pieces.get(name))
  drape(now, data)
  data = ground.decode(open(path, live).raw)
  openGround(data, name)
  drape(was, data)
  cells++
}

// The grid as src/terrain-fallback.js draws it: four triangles to a square, around its centre
function at(s, k, u, v) {
  const near = Math.min(u, 1 - u, v, 1 - v), { corners, centres, w } = s
  const [p, q, t] = near === v ? [corners[k], corners[k + 1], u] : near === 1 - v ? [corners[k + w], corners[k + w + 1], u]
    : near === u ? [corners[k], corners[k + w], v] : [corners[k + 1], corners[k + w + 1], v]
  return (p * (1 - t - near) + q * (t - near) + centres[k] * 2 * near) * s.unit
}
function worst(old, grid) {
  const { w, h } = grid, need = new Int32Array(w * h)
  let most = 0, squares = 0
  for (let j = 0; j < h - 1; j++) for (let i = 0; i < w - 1; i++) {
    const k = j * w + i
    let over = 0
    for (let b = 0; b < PER; b++) for (let a = 0; a < PER; a++) {
      const p = (j * PER + b) * W + i * PER + a
      if (now[p] === -Infinity || was[p] === -Infinity) continue
      const u = (a + .5) / PER, v = (b + .5) / PER
      over = Math.max(over, at(grid, k, u, v) - now[p] - Math.max(at(old, k, u, v) - was[p], ALLOWED))
    }
    if (over > 0) { need[k] = Math.ceil(over / grid.unit - 1e-6); squares++; most = Math.max(most, over) }
  }
  return { need, most, squares }
}

console.log(cells, 'ground cells,', pieces.size, 'of them with laid pieces')
const list = read('shore/index.json')
let text = list.raw.toString('utf8')
for (const name of GRIDS) {
  const file = read(name), old = standIn.decode(open(name, live).raw), grid = standIn.decode(file.raw), { w, h } = grid
  if (w !== first.w || h !== first.h || grid.x0 !== x0 || grid.z0 !== z0) throw new Error(name + ' has another size than ' + GRIDS[0])
  const before = Int16Array.from(grid.corners), said = []
  for (let round = 0; round < 4; round++) {
    const { need, most, squares } = worst(old, grid)
    said.push(`${squares} squares, most ${most.toFixed(3)} m`)
    if (!squares) break
    if (round === 3) throw new Error(name + ' still comes through the ground: ' + said.join('; '))
    // The four corners of a square go down as far as the worst of the squares that share them
    for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
      const k = j * w + i
      grid.corners[k] -= Math.max(need[k], i ? need[k - 1] : 0, j ? need[k - w] : 0, i && j ? need[k - w - 1] : 0)
      grid.centres[k] -= need[k]
    }
  }
  let nodes = 0, deepest = 0
  for (let k = 0; k < w * h; k++) if (grid.corners[k] !== before[k]) { nodes++; deepest = Math.max(deepest, (before[k] - grid.corners[k]) * grid.unit) }
  console.log(`${name}: above the ground more than on the live site, per round: ${said.join('; ')}. ${nodes} of ${w * h} nodes go down, by ${deepest.toFixed(2)} m at most`)
  if (!write || !nodes) continue
  const target = pub + name
  fs.mkdirSync(target.slice(0, target.lastIndexOf('/')), { recursive: true })
  save(file, standIn.encode(grid), target)
  if (name.startsWith('shore/')) {
    const bytes = fs.readFileSync(target), short = name.slice(6)
    const entry = new RegExp('"' + short.replace('.', '\\.') + '":\\[\\d+,"[0-9a-f]{8}"\\]', 'g')
    if ((text.match(entry) ?? []).length !== 1) throw new Error('shore/index.json does not list ' + short + ' once')
    text = text.replace(entry, `"${short}":[${bytes.length},"${createHash('sha1').update(bytes).digest('hex').slice(0, 8)}"]`)
  }
}
if (write && text !== list.raw.toString('utf8')) fs.writeFileSync(pub + 'shore/index.json', text)
