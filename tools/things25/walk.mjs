// The page's own walker along given lines, both ways, on folders like public/ laid over one another.
//   node walk.mjs <jobs.json> <out.json> <part> <of> <folder> [folder ...]
// jobs: [{name, pts: [[x, z], ...]}, ...]; out: the stops and how many metres were walked.
// stop: [x, z, 0 = nobody can stand there | 1 = held up, metres to the side on which it goes on, or null]
import fs from 'node:fs'
import { set, world } from '../ground25/tests/site.mjs'

const [list, out, part, of, ...layers] = process.argv.slice(2), t0 = performance.now()
const src = layers.map(l => l.replaceAll('\\', '/').replace(/\/public\/?$/, '/src')).find(s => s.endsWith('/src') && fs.existsSync(s + '/receivers.json'))
const J = JSON.parse(fs.readFileSync(list)).map((j, i) => ({ ...j, i })).filter(j => j.i % of === +part)
J.sort((a, b) => Math.floor(a.pts[0][0] / 40) - Math.floor(b.pts[0][0] / 40) || a.pts[0][1] - b.pts[0][1])
const S = await world({ code: set.present_code, layers, src: src ?? null }), v = S.make(), R = [], r2 = q => +q.toFixed(2)
let ax = 1e9, az = 1e9
const around = async (x, z) => { if (Math.hypot(x - ax, z - az) > 4) { await S.world.around(x, z); ax = x; az = z } }
// walks to a point; false if held up
async function go(tx, tz) {
  let best = 1e9, idle = 0
  for (;;) {
    const dx = tx - v.position.x, dz = tz - v.position.z, d = Math.hypot(dx, dz)
    if (d < .35) return true
    if (d < best - .01) { best = d; idle = 0 }
    else if (++idle > 70) return false
    await around(v.position.x, v.position.z)
    v.yaw = Math.atan2(-dx, -dz)
    v.update(1 / 60, 0, 1, true)
  }
}
// how far to the side one gets past what holds up: from 1 m before it to 3.5 m behind it
async function beside(P, k, x, z) {
  let q = P[k + 1], left = 3.5, a = [x, z]
  for (let n = k + 1; n < P.length; n++) {
    const d = Math.hypot(P[n][0] - a[0], P[n][1] - a[1])
    if (d >= left) { q = [a[0] + (P[n][0] - a[0]) * left / d, a[1] + (P[n][1] - a[1]) * left / d]; break }
    left -= d; a = q = P[n]
  }
  const l = Math.hypot(q[0] - x, q[1] - z) || 1, ux = (q[0] - x) / l, uz = (q[1] - z) / l
  for (const s of [.6, -.6, 1.1, -1.1, 1.7, -1.7, 2.4, -2.4, 3.2, -3.2]) {
    const y = v.position.y
    await around(x - ux, z - uz)
    if (!v.enter({ x: x - ux, z: z - uz, yaw: 0, pitch: 0 }) || Math.abs(v.position.y - y) > 1.5) return null
    if (await go(x - ux - uz * s, z - uz + ux * s) && await go(q[0] - uz * s, q[1] + ux * s) && await go(...q)) return s
  }
  return null
}
for (const j of J) for (const way of [0, 1]) {
  const P = way ? j.pts.toReversed() : j.pts, stops = []
  let metres = 0, k = -1
  const enter = async n => {
    for (; n < P.length; n++) {
      await around(...P[n])
      if (v.enter({ x: P[n][0], z: P[n][1], yaw: 0, pitch: 0 }) && Math.hypot(v.position.x - P[n][0], v.position.z - P[n][1]) < .65) return n
      stops.push([r2(P[n][0]), r2(P[n][1]), 0, null])
    }
    return -1
  }
  k = await enter(0)
  while (k >= 0 && k < P.length - 1) {
    const [tx, tz] = P[k + 1]
    let best = 1e9, idle = 0
    for (;;) {
      const dx = tx - v.position.x, dz = tz - v.position.z, d = Math.hypot(dx, dz)
      if (d < .35) { k++; break }
      if (d < best - .01) { best = d; idle = 0 }
      else if (++idle > 70) { const { x, z } = v.position; stops.push([r2(x), r2(z), 1, await beside(P, k, x, z)]); k = await enter(k + 1); break }
      await around(v.position.x, v.position.z)
      v.yaw = Math.atan2(-dx, -dz)
      const x0 = v.position.x, z0 = v.position.z
      v.update(1 / 60, 0, 1, true)
      metres += Math.hypot(v.position.x - x0, v.position.z - z0)
    }
  }
  R.push({ i: j.i, way, metres: r2(metres), stops })
}
fs.writeFileSync(out, JSON.stringify(R))
console.log(J.length, 'lines', (performance.now() - t0) / 1000 | 0, 's')
process.exit(0)
