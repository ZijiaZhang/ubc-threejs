// A state of the site for the checks: folders laid over one another, the first
// that holds a file wins. Walking code of a checkout reads public/ through them,
// so the checkout's own public/ is never touched. A file that no layer holds is
// kept in `lost` and stops the run, it is not taken from elsewhere.
import fs from 'node:fs'
import path from 'node:path'
import { gunzipSync } from 'node:zlib'
import { registerHooks, syncBuiltinESMExports } from 'node:module'
import { fileURLToPath, pathToFileURL } from 'node:url'

export const here = path.dirname(fileURLToPath(import.meta.url)).replaceAll('\\', '/') + '/'
const local = process.env.GROUND25_LOCAL ?? here + '../local.json'
export const set = JSON.parse(fs.readFileSync(local, 'utf8'))
export const out = (process.env.GROUND25_TESTS ?? set.tests ?? set.data + '/tests') + '/'

// The page asks for the laid ground of every site; one without new steps and walls has none.
const MAY_LACK = new Set(['ground/cells/laid.bin'])
// layers: folders like public/, best first. asked counts what each one gave.
export function layered(folders) {
  const roots = folders.map(f => f.replaceAll('\\', '/').replace(/\/?$/, '/')), asked = roots.map(() => new Set()), lost = new Set()
  for (const r of roots) if (!fs.existsSync(r)) throw new Error('No such folder: ' + r)
  const find = name => {
    for (let i = 0; i < roots.length; i++) {
      const f = roots[i] + name
      if (fs.existsSync(f) && fs.statSync(f).isFile()) { asked[i].add(name); return f }
    }
    if (!MAY_LACK.has(name)) lost.add(name)
  }
  return { roots, asked, lost, find, check() { if (lost.size) throw new Error('Missing in every layer: ' + [...lost].slice(0, 9).join(', ')) } }
}

const bins = new WeakMap()
globalThis.quickStairs = (rows, x, z, level) => {
  const patch = [], P = 3
  for (const { mesh, world, full } of rows) {
    if (!mesh || !full || x < world.min.x - 3 || x > world.max.x + 3 || z < world.min.z - 3 || z > world.max.z + 3) continue
    const g = mesh.geometry
    let b = bins.get(g)
    if (!b) {
      bins.set(g, b = new Map())
      const { index: { array: I }, attributes: { normal, position: q } } = g, { x: ox, y: oy, z: oz } = mesh.position
      for (let i = 0; i < I.length; i += 3) {
        const a = I[i], c = I[i + 1], d = I[i + 2]
        if (normal.getY(a) < .65) continue
        const ax = q.getX(a) + ox, bx = q.getX(c) + ox, cx = q.getX(d) + ox, az = q.getZ(a) + oz, bz = q.getZ(c) + oz, cz = q.getZ(d) + oz
        const det = (bx - ax) * (cz - az) - (bz - az) * (cx - ax)
        if (Math.abs(det) < .008) continue
        const ay = q.getY(a) + oy, box = [Math.min(ax, bx, cx), Math.max(ax, bx, cx), Math.min(az, bz, cz), Math.max(az, bz, cz)]
        const e = { id: i, box, low: q.getY(a), row: [ax, az, ay, bx - ax, bz - az, q.getY(c) + oy - ay, cx - ax, cz - az, q.getY(d) + oy - ay, det] }
        for (let u = Math.floor(box[0] / P); u <= Math.floor(box[1] / P); u++) for (let v = Math.floor(box[2] / P); v <= Math.floor(box[3] / P); v++) {
          const k = u * 65536 + v
          b.get(k)?.push(e) ?? b.set(k, [e])
        }
      }
    }
    const oy = mesh.position.y, seen = new Set()
    for (let u = Math.floor((x - 3) / P); u <= Math.floor((x + 3) / P); u++) for (let v = Math.floor((z - 3) / P); v <= Math.floor((z + 3) / P); v++)
      for (const e of b.get(u * 65536 + v) ?? []) {
        if (seen.has(e.id) || Math.abs(e.low + oy - level) > 4) continue
        const [x0, x1, z0, z1] = e.box
        if (x0 > x + 3 || x1 < x - 3 || z0 > z + 3 || z1 < z - 3) continue
        seen.add(e.id)
        patch.push(e.row)
      }
  }
  return { x, z, level, patch }
}

// The page's walker on layers of data. code: checkout whose src/ and tools/ run.
export async function world({ code, layers, src }, slow = false) {
  const root = code.replaceAll('\\', '/').replace(/\/?$/, '/'), data = layered(layers), own = root.toLowerCase() + 'public/', ownSrc = root.toLowerCase() + 'src/', top = src?.replaceAll('\\', '/').replace(/\/?$/, '/')
  const real = fs.readFileSync
  fs.readFileSync = (file, ...rest) => {
    const p = (file instanceof URL ? fileURLToPath(file) : typeof file === 'string' ? path.resolve(file) : '').replaceAll('\\', '/')
    if (top && p.toLowerCase().startsWith(ownSrc) && fs.existsSync(top + p.slice(ownSrc.length))) return real(top + p.slice(ownSrc.length), ...rest)
    if (!p.toLowerCase().startsWith(own)) return real(file, ...rest)
    const found = data.find(p.slice(own.length))
    if (!found) throw new Error('Missing in every layer: ' + p.slice(own.length))
    return real(found, ...rest)
  }
  syncBuiltinESMExports()
  // Sources of the run. walk-world.mjs reads the ones it changes with readFileSync
  // above, Node loads the others itself and asks here.
  if (top) registerHooks({ load(url, context, next) {
    if (!url.startsWith('file:') || !url.endsWith('.js')) return next(url, context)
    const p = fileURLToPath(url).replaceAll('\\', '/')
    if (!p.toLowerCase().startsWith(ownSrc) || !fs.existsSync(top + p.slice(ownSrc.length))) return next(url, context)
    return { format: 'module', shortCircuit: true, source: real(top + p.slice(ownSrc.length), 'utf8') }
  } })
  const get = p => import(pathToFileURL(root + p).href)
  const { places, walkWorld } = await get('tools/walk-world.mjs')
  // The walker keeps its level to itself. The checks need it, and single steps.
  // Registered after walk-world.mjs, whose own hook would otherwise answer first.
  // stairPatch of buildings.js goes through every triangle of a building at
  // every move; the page does that once per 3 m, the checks at every point. The
  // same triangles come from bins of 3 m here (slow: true keeps the original).
  registerHooks({ load(url, context, next) {
    const name = url.split('/').pop()
    if (name === 'buildings.js' && url.endsWith('/src/buildings.js') && !slow) {
      const done = next(url, context), text = String(done.source), call = 'stairs=stairPatch(rows,x,z,level);'
      if (!text.includes(call)) throw new Error('buildings.js changed, adapt site.mjs')
      return { ...done, source: text.replace(call, 'stairs=globalThis.quickStairs(rows,x,z,level);') }
    }
    if (!url.endsWith('/src/walk.js')) return next(url, context)
    const source = fs.readFileSync(fileURLToPath(url), 'utf8'), key = 'return Object.assign(view,{enter,'
    if (!source.includes(key)) throw new Error('walk.js changed, adapt site.mjs')
    return { format: 'module', shortCircuit: true, source: source.replace(key, `return Object.assign(view,{level:()=>floorY,floorAt:floor,stepAt:step,${key.slice(27)}`) }
  } })
  const { walker, footprints } = await get('src/walk.js'), { decodeCovered, decodeBarriers } = await get('src/covered.js'), { decks } = await get('src/room-walk.js')
  const table = n => new Uint8Array(gunzipSync(fs.readFileSync(root + 'public/ground/' + n + '.bin'))).buffer
  const covered = decodeCovered(table('covered')), barrier = decodeBarriers(table('barriers')), walls = footprints(places.buildings)
  const names = JSON.parse(fs.readFileSync(root + 'src/rooms.json', 'utf8')), rooms = {}
  for (const code of Object.keys(names)) {
    const c = code.toLowerCase(), index = JSON.parse(fs.readFileSync(root + 'public/rooms/' + c + '/index.json', 'utf8'))
    if (index.walk) rooms[c] = { index, floor: decks(index) }
  }
  // A room answers inside its zones and doors only, so ask it nowhere else
  const list = Object.values(rooms).map(({ index: { origin, walk }, floor }) => {
    let r = 0
    const far = (u, v) => { r = Math.max(r, Math.hypot(u, v)) }
    for (const z of walk.zones) Array.isArray(z[0]) ? z.forEach(q => far(...q)) : [[0, 1], [0, 3], [2, 1], [2, 3]].forEach(([i, j]) => far(z[i], z[j]))
    for (const d of walk.doors) {
      const [x0, y0, x1, y1] = Array.isArray(d) ? d : d.box, [p, q] = Array.isArray(d) ? [0, 0] : d.at ?? [0, 0]
      r = Math.max(r, Math.hypot(p, q) + Math.hypot(Math.max(Math.abs(x0), Math.abs(x1)), Math.max(Math.abs(y0), Math.abs(y1))))
    }
    return { x: origin[0], z: origin[2], r: slow ? Infinity : r + 1, floor }
  })
  const floor = (x, z, ...a) => { for (const r of list) if (Math.hypot(x - r.x, z - r.z) < r.r) { const y = r.floor(x, z, ...a); if (y !== undefined) return y } }
  const w = { ...await walkWorld(), rooms: { floor } }, around = w.around
  w.around = async (x, z) => { await around(x, z); data.check() }
  data.check()
  return { root, get, data, places, world: w, rooms, covered, barrier, walls, make: () => walker(w.camera, w, walls, { covered, barrier }) }
}

// before: the published state. after: the folder of a run laid over it. The
// folder holds only what changed: run/public/... and, for heights typed in the
// sources, run/src/...
export function state(name, run) {
  if (name === 'before') return { code: set.present_code, layers: [set.present] }
  if (!run || !fs.existsSync(run + '/public')) throw new Error('The state after needs the folder of a run with public/ in it, not ' + run)
  return { code: set.present_code, src: fs.existsSync(run + '/src') ? run + '/src' : null, layers: [run + '/public', set.present] }
}
