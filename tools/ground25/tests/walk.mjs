// Steers the page's walker along given lines, both ways, and notes every stop,
// every step over 18 cm and the level at every point.
//   node walk.mjs <before|run folder> <jobs.json> <out.json> <part> <of>
// jobs: [{name, type, pts: [[x, z], ...], landing?}, ...]
import fs from 'node:fs'
import { state, world } from './site.mjs'

const [name, list, out, part, of] = process.argv.slice(2), t0 = performance.now()
// In strips of 40 m, so that every file is read once; equal shares of points
let J = JSON.parse(fs.readFileSync(list)).map((j, i) => ({ ...j, i }))
J.sort((a, b) => Math.floor(a.pts[0][0] / 40) - Math.floor(b.pts[0][0] / 40) || a.pts[0][1] - b.pts[0][1])
const total = J.reduce((s, j) => s + j.pts.length, 0)
let run = 0      // four strips for each process, dense and open ground mixed
J = J.filter(j => { const p = Math.floor(run / total * of * 4) % of; run += j.pts.length; return p === +part })
const S = await world(state(name === 'before' ? name : 'after', name)), v = S.make(), R = []
let ax = 1e9, az = 1e9
const around = async (x, z) => { if (Math.hypot(x - ax, z - az) > 4) { await S.world.around(x, z); ax = x; az = z } }
const r2 = q => +q.toFixed(2), r3 = q => +q.toFixed(3)
for (const j of J) for (const way of [0, 1]) {
  const P = way ? j.pts.toReversed() : j.pts, stops = [], steps = [], level = Array(P.length).fill(null)
  let metres = 0
  // The first point from k on where a visitor can stand
  const enter = async k => {
    for (; k < P.length; k++) {
      await around(...P[k])
      if (v.enter({ x: P[k][0], z: P[k][1], yaw: 0, pitch: 0, landing: j.landing ?? undefined }) && Math.hypot(v.position.x - P[k][0], v.position.z - P[k][1]) < .65) { level[k] = r3(v.level()); return k }
      stops.push({ kind: 'cannot stand', x: P[k][0], z: P[k][1] })
    }
    return -1
  }
  let k = await enter(0)
  while (k >= 0 && k < P.length - 1) {
    const [tx, tz] = P[k + 1]
    let best = 1e9, idle = 0, y = v.level()
    for (;;) {
      const dx = tx - v.position.x, dz = tz - v.position.z, d = Math.hypot(dx, dz)
      if (d < .35) { k++; level[k] = r3(v.level()); break }
      if (d < best - .01) { best = d; idle = 0 }
      else if (++idle > 70) { stops.push({ kind: 'stop', x: r2(v.position.x), z: r2(v.position.z), y: r3(v.level()) }); k = await enter(k + 1); break }
      await around(v.position.x, v.position.z)
      v.yaw = Math.atan2(-dx, -dz)
      const x0 = v.position.x, z0 = v.position.z
      v.update(1 / 60, 0, 1, true)
      metres += Math.hypot(v.position.x - x0, v.position.z - z0)
      const n = v.level()
      if (Math.abs(n - y) > .18) steps.push({ x: r2(v.position.x), z: r2(v.position.z), d: r3(n - y) })
      y = n
    }
  }
  R.push({ i: j.i, name: j.name, type: j.type, way, metres: r2(metres), stops, steps, level })
}
fs.writeFileSync(out, JSON.stringify(R))
console.log(name === 'before' ? name : 'after', J.length, 'lines', r2(R.reduce((s, r) => s + r.metres, 0) / 1000), 'km', R.reduce((s, r) => s + r.stops.length, 0), 'stops', ((performance.now() - t0) / 1000).toFixed(0) + ' s')
process.exit(0)
