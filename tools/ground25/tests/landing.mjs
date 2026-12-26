// Where does a visitor stand who arrives at a spot picked on the map, which has no height?
//   node tools/ground25/tests/landing.mjs <overlay public | -> [out.json] [--per 40] [--cells 60] [--before <revision>]
// Both walkers arrive once at every point: the one of src/walk.js as it stood at the revision
// (default: before the commit that last changed the file, or HEAD while the file has changes), and
// the one of the file as it is. They read public/ of this checkout with the overlay laid over it in
// memory; nothing is written there. No browser.
//   laid   points on the new objects of the overlay (props/<0|1>_9xx_<n>.bin) whose top lies more
//          than .36 m above the terrain and is the highest surface there: --per of them for each area
//   plain  points of --cells squares of 40 m all over the campus, by what lies there: grass, asphalt,
//          stone, gravel, water; a site object above the floor of an arrival (a roof, a bridge, a
//          deck, steps), "new" if the point lies in the box of a new file, else "old"; and arcades,
//          the open ground inside the outlines of buildings
// A point counts as unchanged when both walkers end at the same place and height. For every other one
// the line says where each of them ended, and for an object above, why its top is not the floor.
// Exit code 1 if a point with nothing above it changed.
import fs from 'node:fs'
import { execFileSync } from 'node:child_process'
import { registerHooks } from 'node:module'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { world as site } from './site.mjs'
import { decode } from '../../prop-codec.mjs'

const args = process.argv.slice(2), opt = n => { const i = args.indexOf('--' + n); return i < 0 ? undefined : args.splice(i, 2)[1] }
const per = +(opt('per') ?? 40), squares = +(opt('cells') ?? 60), asked = opt('before'), [overlay, out] = args
if (!overlay) throw new Error('node landing.mjs <overlay public | -> [out.json] [--per 40] [--cells 60] [--before <revision>]')
const root = fileURLToPath(new URL('../../../', import.meta.url)).replaceAll('\\', '/')
const git = (...a) => execFileSync('git', ['-C', root, ...a], { encoding: 'utf8' }).trim()
const before = asked ?? (git('status', '--porcelain', '--', 'src/walk.js') ? 'HEAD' : git('log', '-1', '--format=%H', '--', 'src/walk.js') + '~1')
const was = git('show', before + ':src/walk.js') + '\n'
const layers = [...overlay === '-' ? [] : [overlay], root + 'public']
// slow: the page's own patch of stair triangles, and every room asked everywhere
const S = await site({ code: root, layers }, true), { world, walls, covered, barrier } = S
// The walkers keep their level and their rules to themselves
const key = 'return Object.assign(view,{enter,'
const open = s => {
  if (!s.includes(key)) throw new Error('walk.js changed, adapt landing.mjs')
  return s.replace(key, `return Object.assign(view,{floorAt:floor,stepAt:step,shutAt(x,z,y){const p=position.clone(),f=floorY;position.set(x,y,z);floorY=y;const s=shutIn();position.copy(p);floorY=f;return s},
    waysDown:typeof walkedTo==='function'?(x,z,y)=>{searching=1e9;return walkedTo(x,z,y)}:null,enter,`)
}
registerHooks({ load(url, context, next) {
  if (url.endsWith('/src/walk.js?before')) return { format: 'module', shortCircuit: true, source: open(was) }
  if (url.endsWith('/src/walk.js?now')) return { format: 'module', shortCircuit: true, source: open(fs.readFileSync(root + 'src/walk.js', 'utf8')) }
  return next(url, context)
} })
const make = async tag => (await import(pathToFileURL(root + 'src/walk.js').href + '?' + tag)).walker(world.camera, world, walls, { covered, barrier })
const old = await make('before'), now = await make('now')
if (!now.waysDown) throw new Error('src/walk.js has no walkedTo: nothing to compare')

let seed = 20261225
const random = () => (seed = (seed * 1103515245 + 12345) & 0x7fffffff) / 0x80000000
const pick = (list, n) => { const l = [...list], o = []; while (l.length && o.length < n) o.push(l.splice(Math.floor(random() * l.length), 1)[0]); return o }
const r2 = q => q == null ? q : +q.toFixed(2), r3 = q => q == null ? q : +q.toFixed(3)

// ---- points on the new objects, from their files alone
const rows = JSON.parse(fs.readFileSync(S.data.find('props/index.json'), 'utf8'))
const laid = {}, fresh = overlay === '-' ? [] : rows.filter(r => r[0] < 2 && r[1] >= 900)
for (const [tier, u, v, x0, z0, x1, z1] of fresh) {
  const data = decode(fs.readFileSync(S.data.find(`props/${tier}_${u}_${v}.bin`))), [n, m] = new Uint32Array(data, 0, 2)
  const p = new Float32Array(data, 8, 3 * n), ink = new Uint8Array(data, 8 + 12 * n, 4 * n), index = new (n < 65536 ? Uint16Array : Uint32Array)(data, 8 + 19 * n + n % 4, m)
  const top = new Map(), step = .5
  for (let i = 0; i < m; i += 3) {
    const a = 3 * index[i], b = 3 * index[i + 1], c = 3 * index[i + 2], tag = ink[4 * index[i] + 3], kind = tag & 15
    // what carries a walker in src/props.js: no trim, no water, no leaves
    if (kind >= 7 && kind !== 11 || tag === 6 || tag >> 4 & 3) continue
    const ux = p[b] - p[a], uy = p[b + 1] - p[a + 1], uz = p[b + 2] - p[a + 2], vx = p[c] - p[a], vy = p[c + 1] - p[a + 1], vz = p[c + 2] - p[a + 2]
    const ny = uz * vx - ux * vz, size = Math.hypot(uy * vz - uz * vy, ny, ux * vy - uy * vx), det = ux * vz - uz * vx
    if (size < 1e-9 || Math.abs(ny) < .7 * size) continue
    for (let i = Math.ceil(Math.min(p[a], p[b], p[c]) / step); i * step <= Math.max(p[a], p[b], p[c]); i++)
      for (let j = Math.ceil(Math.min(p[a + 2], p[b + 2], p[c + 2]) / step); j * step <= Math.max(p[a + 2], p[b + 2], p[c + 2]); j++) {
        const x = i * step + .13, z = j * step + .17, s = ((x - p[a]) * vz - (z - p[a + 2]) * vx) / det, t = ((z - p[a + 2]) * ux - (x - p[a]) * uz) / det
        if (s < 0 || t < 0 || s + t > 1) continue
        const y = p[a + 1] + s * uy + t * vy, k = i + ',' + j
        if (!(top.get(k)?.y >= y)) top.set(k, { x, z, y })
      }
  }
  if (!top.size) continue
  await world.around((x0 + x1) / 2, (z0 + z1) / 2)
  const area = 'ABCDEFGH'[u % 10], q = laid[area] ??= { points: [], m2: 0 }
  for (const t of top.values()) {
    if (Math.hypot(t.x - (x0 + x1) / 2, t.z - (z0 + z1) / 2) > 30) continue      // not all of a long file is near
    const ground = world.ground.sample(t.x, t.z)?.y
    if (ground === undefined || !(t.y - ground > .36)) continue
    q.m2 += step * step
    // the same height as the highest thing the page finds there: nothing else lies on it
    if (Math.abs(Math.max(...world.props.column(t.x, t.z)) - t.y) < .02) q.points.push({ area, what: u >= 940 ? 'paving laid again' : u >= 920 ? 'beside a wall' : 'beside steps', file: `${tier}_${u}_${v}`, x: r2(t.x), z: r2(t.z), top: r3(t.y), ground: r3(ground) })
  }
}

// ---- points all over the campus
// A site object above the floor that an arrival finds by itself
function over(x, z, ground) {
  const base = world.props.floor(x, z, ground), top = world.props.floor(x, z, ground, Infinity)
  if (top > base + .005) return { top: r3(top), what: fresh.some(r => x > r[3] - .5 && x < r[5] + .5 && z > r[4] - .5 && z < r[6] + .5) ? 'new object above' : 'old object above' }
}
const size = 40, cells = new Set()
for (const [tier, , , x0, z0, x1, z1] of rows) if (tier < 2) for (let i = Math.floor(x0 / size); i <= Math.floor(x1 / size); i++) for (let j = Math.floor(z0 / size); j <= Math.floor(z1 / size); j++) cells.add(i + ',' + j)
const plain = {}
for (const c of pick([...cells].sort(), squares)) {
  const [i, j] = c.split(',').map(Number)
  await world.around((i + .5) * size, (j + .5) * size)
  const found = {}
  for (let a = 5; a < size - 5; a++) for (let b = 5; b < size - 5; b++) {
    const x = i * size + a + .37, z = j * size + b + .41, hit = world.ground.sample(x, z)
    if (!hit) continue
    const above = over(x, z, hit.y), what = above?.what ?? (walls(x, z) ? null : hit.surface)
    if (what) (found[what] ??= []).push({ what, x: r2(x), z: r2(z), top: above?.top, ground: r3(hit.y) })
  }
  for (const [what, l] of Object.entries(found)) (plain[what] ??= []).push(...pick(l, what.endsWith('above') ? 12 : 3))
}
// Open ground behind outlines, from the table of the page; where the terrain is cut out a floor of the building carries
const arcades = []
for (const { polygons } of pick(S.places.buildings, 400)) {
  const q = polygons.flat(), X = q.map(c => c[0]), Z = q.map(c => c[1]), x0 = Math.min(...X), z0 = Math.min(...Z), x1 = Math.max(...X), z1 = Math.max(...Z), l = []
  await world.around((x0 + x1) / 2, (z0 + z1) / 2)
  for (let n = 0; n < 60; n++) {
    const x = r2(x0 + random() * (x1 - x0)), z = r2(z0 + random() * (z1 - z0)), ground = world.ground.sample(x, z)?.y
    if (walls(x, z, 0) && covered(x, z) && !(ground !== undefined && over(x, z, ground))) l.push({ what: 'arcade', x, z })
  }
  arcades.push(...pick(l, 1))
}
plain.arcade = pick(arcades, 40)

// ---- both walkers at every point
const stood = v => [r2(v.position.x), r2(v.position.z), r3(v.position.y)]
const same = (a, b) => !a && !b || a && b && Math.hypot(a[0] - b[0], a[1] - b[1]) < .011 && Math.abs(a[2] - b[2]) < .002
// Why the page does not let a visitor stand on the highest surface of a point
function refused(x, z, y) {
  const f = now.floorAt(x, z, y)
  if (!f) return walls(x, z) && !covered(x, z, y) ? 'inside the outline of a building' : world.props.blocked(x, z, y) ? 'a thing in the way of the body' : barrier(x, z, y) ? 'barrier table' : 'no floor'
  if (Math.abs(f.y - y) > .36) return 'another floor'
  return !now.waysDown(x, z, f.y) ? 'no straight way down to open ground' : now.shutAt(x, z, f.y) ? 'no room for four steps' : null
}
// Does something lie above the feet that would carry the visitor and has a way down?
function below(q) {
  const ground = world.ground.sample(q[0], q[1])?.y
  if (ground === undefined) return false
  for (let reach = Infinity; ;) {
    const top = world.props.floor(q[0], q[1], ground, reach)
    if (!(top > q[2] + .31)) return false
    const f = now.stepAt(q[0], q[1], top)
    if (f && now.waysDown(q[0], q[1], f.y)) return true
    reach = top - .63
  }
}
const times = { before: [], now: [] }
async function both(p) {
  await world.around(p.x, p.z)
  const place = { x: p.x, z: p.z, yaw: 0, pitch: 0 }
  p.ground ??= r3(world.ground.sample(p.x, p.z)?.y) ?? 'none'
  // once unmeasured: the first to ask pays for the bins of the ground and the objects
  old.enter(place)
  let t = performance.now()
  p.before = old.enter(place) ? stood(old) : null
  times.before.push(performance.now() - t); t = performance.now()
  p.now = now.enter(place) ? stood(now) : null
  times.now.push(performance.now() - t)
  p.same = same(p.before, p.now)
  const at = q => q && Math.hypot(q[0] - p.x, q[1] - p.z) < .011
  if (p.top !== undefined) {
    p.on = at(p.now) && Math.abs(p.now[2] - p.top) < .02
    p.was = at(p.before) ? Math.abs(p.before[2] - p.top) < .02 ? 'on it' : 'below it at the spot' : p.before ? `moved ${r2(Math.hypot(p.before[0] - p.x, p.before[1] - p.z))} m` : 'nowhere'
    if (!p.on) p.why = refused(p.x, p.z, p.top) ?? 'unknown'
  }
  if (p.now) p.below = below(p.now)
  return p
}
const beside = p => S.places.buildings.reduce((a, b) => Math.hypot(b.x - p.x, b.z - p.z) < Math.hypot(a.x - p.x, a.z - p.z) ? b : a).name
const line = p => `  ${p.what.padEnd(19)} x ${String(p.x).padStart(8)} z ${String(p.z).padStart(8)}  terrain ${p.ground}${p.top === undefined ? '' : ' top ' + p.top}  before ${JSON.stringify(p.before)}  now ${JSON.stringify(p.now)}${p.why ? '  (' + p.why + ')' : ''}${p.below ? '  STILL BELOW A FLOOR' : ''}${p.top === undefined || p.area ? '' : '  by ' + beside(p)}`
const count = (list, f) => { const m = {}; for (const p of list) m[f(p)] = (m[f(p)] || 0) + 1; return Object.entries(m).map(([k, n]) => `${n} ${k}`).join(', ') }
const all = []
let bad = 0
console.log(`src/walk.js before: ${before}; overlay: ${overlay}`)
if (Object.keys(laid).length) console.log('\nLAID: the top of new objects more than .36 m above the terrain')
for (const area of Object.keys(laid).sort()) {
  const l = []
  for (const p of pick(laid[area].points, per)) l.push(await both(p))
  all.push(...l)
  const on = l.filter(p => p.on)
  console.log(`${area}: about ${Math.round(laid[area].m2)} m2 of it, ${laid[area].points.length} points with nothing above; of ${l.length} tried the visitor now stands on it at the spot at ${on.length} (before: ${count(on, p => p.was)})`)
  const rest = l.filter(p => !p.on)
  if (rest.length) console.log(`   not at ${rest.length}: ${count(rest, p => p.why)}; of these ${rest.filter(p => p.same).length} end as before, ${rest.filter(p => p.below).length} end below a floor with a way down`)
  for (const p of [...on.slice(0, 3), ...rest.slice(0, 2)]) console.log(line(p))
}
console.log('\nPLAIN: squares of 40 m all over the campus')
for (const what of Object.keys(plain).sort()) {
  const l = []
  for (const p of plain[what]) l.push(await both(p))
  all.push(...l)
  const changed = l.filter(p => !p.same)
  console.log(`${what}: ${l.length} points, ${l.length - changed.length} unchanged, ${changed.length} changed`)
  if (what.endsWith('above')) {
    const kept = l.filter(p => p.same), on = changed.filter(p => p.on)
    if (kept.length) console.log(`   unchanged: ${count(kept, p => p.on ? 'on its top as before' : p.why)}`)
    if (changed.length) console.log(`   changed: ${on.length} now on its top at the spot (before: ${count(on, p => p.was)}), ${changed.length - on.length} otherwise`)
  }
  for (const p of [...l.filter(p => p.same).slice(0, 5), ...changed.slice(0, 12)]) console.log(line(p) + (p.same ? '' : '  CHANGED'))
  if (!what.endsWith('above')) bad += changed.length
}
for (const [name, t] of Object.entries(times)) { t.sort((a, b) => a - b); console.log(`${name === 'now' ? '\n' : ''}arrival ${name}: median ${t[t.length >> 1].toFixed(2)} ms, 99 of 100 below ${t[Math.floor(.99 * t.length)].toFixed(1)} ms, slowest ${t.at(-1).toFixed(1)} ms`) }
const still = all.filter(p => p.below)
console.log(`${all.length} points; ${still.length} arrivals end below a floor that would carry the visitor and has a way down`)
if (out) fs.writeFileSync(out, JSON.stringify({ before, overlay, laid: Object.fromEntries(Object.entries(laid).map(([a, q]) => [a, { m2: q.m2, points: q.points.length }])), points: all }))
process.exit(bad ? 1 : 0)
