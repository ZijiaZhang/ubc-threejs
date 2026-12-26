// Where the new steps and the paving laid above the ground stand over a hollow.
//   node tools/ground25/steps/pits.mjs [--write]
// Flights and laid paving are files of their own (props/0_<900..907>_<n>.bin and props/0_<940..947>_<n>.bin), and the
// ground below them was dug out so that it does not show through the treads. For as long as such a file is on its way
// the page has only that ground, up to eight metres too low. This list tells the walker where not to go meanwhile
// (awaited() in src/props.js, src/walk.js). Run it again whenever flights, paving or the ground below them change.
//
// Every .1 m the highest face of the file against the ground a visitor would stand on without it. Where that is more
// than a step lower, the square metre counts. src/step-pits.json: file -> rows of squares, three whole numbers each:
// z of the row, x of its first square and x behind its last one, in metres.
import { readFileSync, writeFileSync } from 'node:fs'
import { decode } from '../../prop-codec.mjs'
import { walkWorld } from '../../walk-world.mjs'

const STEP = .31, FINE = .1
const root = new URL('../../../', import.meta.url), read = name => readFileSync(new URL('public/' + name, root))
const world = await walkWorld(), out = {}
let squares = 0, deepest = 0, all = 0
for (const [tier, i, j] of JSON.parse(read('props/index.json'))) {
  if (tier || !(i >= 900 && i < 908 || i >= 940 && i < 948)) continue
  const key = tier + '_' + i + '_' + j, data = decode(read('props/' + key + '.bin'))
  const [n, m] = new Uint32Array(data, 0, 2), xyz = new Float32Array(data, 8, 3 * n), ink = new Uint8Array(data, 8 + 12 * n, 4 * n)
  const index = new (n < 65536 ? Uint16Array : Uint32Array)(data, 8 + 19 * n + n % 4, m), top = new Map()
  for (let t = 0; t < m; t += 3) {
    const tag = ink[4 * index[t] + 3], kind = tag & 15
    // what carries a visitor in src/props.js: no trim, no water, no leaves
    if (kind >= 7 && kind !== 11 || tag === 6 || tag >> 4 & 3) continue
    const [a, b, c] = [3 * index[t], 3 * index[t + 1], 3 * index[t + 2]]
    const ux = xyz[b] - xyz[a], uz = xyz[b + 2] - xyz[a + 2], vx = xyz[c] - xyz[a], vz = xyz[c + 2] - xyz[a + 2], det = ux * vz - uz * vx
    if (Math.abs(det) < 1e-8) continue
    const low = k => Math.ceil(Math.min(xyz[a + k], xyz[b + k], xyz[c + k]) / FINE - .5), high = k => Math.floor(Math.max(xyz[a + k], xyz[b + k], xyz[c + k]) / FINE - .5)
    for (let p = low(0); p <= high(0); p++) for (let q = low(2); q <= high(2); q++) {
      const dx = (p + .5) * FINE - xyz[a], dz = (q + .5) * FINE - xyz[a + 2], s = (dx * vz - dz * vx) / det, r = (dz * ux - dx * uz) / det
      if (s < 0 || r < 0 || s + r > 1) continue
      const y = xyz[a + 1] + s * (xyz[b + 1] - xyz[a + 1]) + r * (xyz[c + 1] - xyz[a + 1]), at = p + ',' + q
      if (!(top.get(at) >= y)) top.set(at, y)
    }
  }
  // The ground of the page comes in cells around a point, so go through the file in squares of 16 m.
  const patches = new Map(), found = new Set()
  for (const [at, y] of top) {
    const [p, q] = at.split(',').map(Number), patch = Math.floor(p * FINE / 16) + ',' + Math.floor(q * FINE / 16)
    patches.has(patch) ? patches.get(patch).push([p, q, y]) : patches.set(patch, [[p, q, y]])
  }
  for (const [patch, points] of patches) {
    const [u, v] = patch.split(',').map(Number), here = { x: 16 * u + 8, y: 0, z: 16 * v + 8, yaw: 0, travelYaw: 0 }
    await world.ground.update(here, false)
    for (const [p, q, y] of points) {
      const ground = world.ground.sample((p + .5) * FINE, (q + .5) * FINE)?.y
      if (ground === undefined || y - ground <= STEP) continue
      deepest = Math.max(deepest, y - ground)
      found.add(Math.floor((p + .5) * FINE) + ',' + Math.floor((q + .5) * FINE))
    }
  }
  if (!found.size) continue
  const rows = []
  for (const [x, z] of [...found].map(at => at.split(',').map(Number)).sort((a, b) => a[1] - b[1] || a[0] - b[0])) {
    if (rows.length && rows.at(-3) === z && rows.at(-1) === x) rows[rows.length - 1]++
    else rows.push(z, x, x + 1)
  }
  out[key] = rows
  squares += found.size
  all += rows.length / 3
}
console.log(Object.keys(out).length, 'files,', squares, 'm2 in', all, 'rows, deepest', deepest.toFixed(2), 'm')
if (process.argv.includes('--write')) {
  writeFileSync(new URL('src/step-pits.json', root), '{\n' + Object.entries(out).map(([k, v]) => `"${k}":${JSON.stringify(v)}`).join(',\n') + '\n}\n')
}
