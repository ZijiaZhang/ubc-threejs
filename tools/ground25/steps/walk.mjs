// Walks new flights with the page's own walking code, up and down, in the middle and .45 m to
// both sides, and pushes against new walls from below and above.
//   node walk.mjs <repository> <overlay public> <work folder of build.py>
// Files in the overlay replace those of the repository's public folder in memory only.
import fs from 'node:fs'
import { syncBuiltinESMExports, registerHooks } from 'node:module'
import { fileURLToPath, pathToFileURL } from 'node:url'
const [repo, over, work] = process.argv.slice(2).map(p => p.replaceAll('\\', '/').replace(/\/?$/, '/'))
const read = fs.readFileSync
let used = 0
fs.readFileSync = (p, ...a) => {
  const q = (p instanceof URL ? fileURLToPath(p) : String(p)).replaceAll('\\', '/')
  if (q.startsWith(repo + 'public/')) {
    const o = over + q.slice(repo.length + 7)
    if (fs.existsSync(o)) { used++; return read(o, ...a) }
  }
  return read(p, ...a)
}
syncBuiltinESMExports()
registerHooks({ load(url, ctx, next) {
  if (!url.endsWith('/src/walk.js')) return next(url, ctx)
  const s = read(fileURLToPath(url), 'utf8'), k = 'return Object.assign(view,{enter,'
  if (!s.includes(k)) throw Error('walk.js changed')
  return { format: 'module', shortCircuit: true, source: s.replace(k, 'return Object.assign(view,{level:()=>floorY,enter,') }
} })
const u = p => pathToFileURL(repo + p).href
const { places, walkWorld } = await import(u('tools/walk-world.mjs'))
const { walker, footprints } = await import(u('src/walk.js')), { decodeCovered, decodeBarriers } = await import(u('src/covered.js'))
const { gunzipSync } = await import('node:zlib')
const table = n => new Uint8Array(gunzipSync(read(repo + `public/ground/${n}.bin`))).buffer
const world = await walkWorld()
const outline = footprints(places.buildings), covered_ = decodeCovered(table('covered')), barrier_ = decodeBarriers(table('barriers'))
// Both tables are baked for the ground of the live site. Right at a new flight the building parts themselves decide,
// with the body of tools/bake-covered.mjs, as they will once the tables are baked again. TABLES=1: the tables alone.
const NEAR = 2.2, SPHERES = [.56, .9, 1.23, 1.55], SHOULDER = .24
let way = null, faces = new Map()
const { Triangle, Vector3 } = await import(pathToFileURL(repo + 'node_modules/three/build/three.module.js').href).catch(() => import('three'))
const face = new Triangle(), centre = new Vector3(), closest = new Vector3()
const beside = (x, z) => {
  if (!way) return false
  for (let i = 1; i < way.length; i++) {
    const [a, b] = way[i - 1], [c, d] = way[i], u = c - a, w = d - b, t = Math.max(0, Math.min(1, ((x - a) * u + (z - b) * w) / (u * u + w * w || 1)))
    if (Math.hypot(x - a - t * u, z - b - t * w) < NEAR) return true
  }
  return false
}
function touches(x, z, y) {
  for (const v of faces.get(8192 * Math.floor(x) + Math.floor(z)) ?? []) {
    const b = v.box
    if (b[4] < y + .32 || b[5] > y + 1.79 || x < b[0] || x > b[1] || z < b[2] || z > b[3]) continue
    face.a.fromArray(v, 0); face.b.fromArray(v, 3); face.c.fromArray(v, 6)
    for (const h of SPHERES) if (face.closestPointToPoint(centre.set(x, y + h, z), closest).distanceToSquared(centre) < SHOULDER ** 2) return true
  }
  return false
}
function at_(pts) {                                        // building faces along a flight, by metre
  way = process.env.TABLES ? null : pts; faces = new Map()
  if (!way) return
  const X = pts.map(p => p[0]), Z = pts.map(p => p[1]), x0 = Math.min(...X) - 3, x1 = Math.max(...X) + 3, z0 = Math.min(...Z) - 3, z1 = Math.max(...Z) + 3
  for (const row of world.buildings.rows) {
    const { min, max } = row.world
    if (max.x < x0 || min.x > x1 || max.z < z0 || min.z > z1) continue
    if (!row.mesh || !row.full) { way = null; return }
    const { index, attributes: { position: { array: p } } } = row.mesh.geometry, o = row.mesh.position
    for (let i = 0; i < index.count; i += 3) {
      const v = []
      for (let k = 0; k < 3; k++) { const a = 3 * index.array[i + k]; v.push(p[a] + o.x, p[a + 1] + o.y, p[a + 2] + o.z) }
      const b = v.box = [Math.min(v[0], v[3], v[6]) - .25, Math.max(v[0], v[3], v[6]) + .25, Math.min(v[2], v[5], v[8]) - .25, Math.max(v[2], v[5], v[8]) + .25, Math.max(v[1], v[4], v[7]), Math.min(v[1], v[4], v[7])]
      for (let a = Math.floor(Math.max(x0, b[0])); a <= Math.min(x1, b[1]); a++) for (let c = Math.floor(Math.max(z0, b[2])); c <= Math.min(z1, b[3]); c++) { const k = 8192 * a + c; faces.has(k) ? faces.get(k).push(v) : faces.set(k, [v]) }
    }
  }
}
const covered = (x, z, y) => covered_(x, z, y) || beside(x, z) && (y === undefined || !touches(x, z, y))
const barrier = (x, z, y) => beside(x, z) ? touches(x, z, y) : barrier_(x, z, y)
const v = walker(world.camera, world, outline, { covered, barrier })
const r2 = q => +q.toFixed(2)
// What stands in the way right in front of somebody who gets no further
function blocker(tx, tz) {
  const { x, z } = v.position, d = Math.hypot(tx - x, tz - z), y0 = v.level(), found = new Set()
  for (const s of [.06, .12, .2]) {
    const px = x + (tx - x) / d * s, pz = z + (tz - z) / d * s, g = world.ground.sample(px, pz)?.y
    const y = world.props.floor(px, pz, g ?? null, y0) ?? g
    if (outline(px, pz) && !covered(px, pz)) found.add('outline of a building')
    if (!Number.isFinite(y)) { found.add('no ground'); continue }
    if (y - y0 > .36) found.add(`step up ${r2(y - y0)}`)
    if (y0 - y > .54) found.add(`step down ${r2(y0 - y)}`)
    if (world.props.blocked(px, pz, y)) found.add('mesh')
    if (barrier(px, pz, y)) found.add(beside(px, pz) ? 'building part' : 'barrier table')
  }
  return [...found]
}
async function go(name, pts, y0, y1) {
  await world.around(...pts[0])
  at_(pts)
  if (!v.enter({ x: pts[0][0], z: pts[0][1], yaw: 0, pitch: 0, landing: y0 })) return { name, ok: false, why: 'cannot stand at the start' }
  const start = v.level(), steps = []
  // ground right before the first and behind the last step against y0 and y1, where these are the steps of the flight
  let high = 0, metres = 0, foot, top
  const at = p => Math.hypot(v.position.x - p[0], v.position.z - p[1]) < .7
  for (const [tx, tz] of pts.slice(1)) {
    let best = 1e9, idle = 0
    for (;;) {
      const dx = tx - v.position.x, dz = tz - v.position.z, d = Math.hypot(dx, dz)
      if (d < .3) break
      if (d < best - .01) { best = d; idle = 0 } else if (++idle > 80) return { name, ok: false, why: 'stops', x: r2(v.position.x), z: r2(v.position.z), y: r2(v.level()), left: r2(d), by: blocker(tx, tz) }
      v.yaw = Math.atan2(-dx, -dz)
      const y = v.level(), x0 = v.position.x, z0 = v.position.z
      v.update(1 / 60, 0, 1, false)
      metres += Math.hypot(v.position.x - x0, v.position.z - z0)
      const n = v.level() - y
      if (Math.abs(n) > .06) { steps.push(r2(n)); if (at(pts[1])) foot ??= +(y - y0).toFixed(3); if (at(pts.at(-2))) top = +(y + n - y1).toFixed(3) }
      high = Math.max(high, Math.abs(n))
    }
    await world.around(tx, tz)
  }
  return { name, ok: true, from: r2(start), to: r2(v.level()), metres: r2(metres), steps: steps.length, highest: r2(high), foot, top }
}
const jobs = JSON.parse(read(work + 'walk.json')), out = []
for (const j of jobs.lines) out.push(await go(j.name + ' up', j.pts, j.y0, j.y1), await go(j.name + ' down', j.pts.toReversed(), j.y1, j.y0))
for (const j of jobs.walls ?? []) {                      // straight at the wall for four seconds
  await world.around(...j.from)
  way = null
  if (!v.enter({ x: j.from[0], z: j.from[1], yaw: Math.atan2(-(j.to[0] - j.from[0]), -(j.to[1] - j.from[1])), pitch: 0, landing: j.y })) { out.push({ name: j.name, ok: false, why: 'cannot stand' }); continue }
  // on another level than meant (a yard behind the wall, below the cover): says nothing about the wall
  if (Math.abs(v.level() - j.y) > 1) { out.push({ name: j.name, ok: false, why: 'cannot stand', level: [r2(j.y), r2(v.level())] }); continue }
  const y = v.level(), dx = j.to[0] - j.from[0], dz = j.to[1] - j.from[1], d = Math.hypot(dx, dz)
  // through: past the lower face (line metres from the start), neither round the end of the wall nor standing on its top
  // (top: lowest and highest level of it). drop: the ground right beside the wall is much lower or
  // higher than where one began, which is a pit or a heap but no way through
  let through = false, round = false
  for (let i = 0; i < 240 && !through && !round; i++) {
    v.update(1 / 60, 0, 1, false)
    const px = v.position.x - j.from[0], pz = v.position.z - j.from[1]
    if ((px * dx + pz * dz) / d < (j.line ?? d) + .1) continue
    if (Math.abs(px * dz - pz * dx) / d > (j.half ?? 1e9) - .35 || j.top && v.level() > j.top[0] - .06 && v.level() < j.top[1] + .06) round = true
    else through = true
  }
  const past = Math.hypot(v.position.x - j.from[0], v.position.z - j.from[1])
  out.push({ name: j.name, ok: !through, ...round && { round }, went: r2(past), level: [r2(y), r2(v.level())], drop: r2(v.level() - y) })
}
for (const r of out) console.log(JSON.stringify(r))
console.log(out.filter(r => r.ok).length + ' of ' + out.length + ' good; files read from the overlay ' + used)
fs.writeFileSync(work + 'walked.json', JSON.stringify(out))
