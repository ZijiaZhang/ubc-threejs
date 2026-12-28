import * as THREE from 'three'
import { inView, unpack } from './assets.js'
import { decodeTerrain } from './terrain-codec.js'
import { boundTerrain } from './terrain-fallback.js'
import { gradeSedgewick, touchesSedgewick } from './sedgewick-grade.js'
import { edgeIndex, shapeLawn } from './lawn-edge.js'
import { laidIndex, openGround } from './open-ground.js'
import { registerAtlas } from './atlas-uv.js'
import { mobile } from './device.js'
import { features } from './features.js'
import { closeFaces } from './shore-ground.js'
import { fast } from './fast.js'
import { note, notes } from './frame-notes.js'
import { pace, gate } from './arrival.js'
import { keeps, shelve, shelved, unshelve, lanes } from './film-shelf.js'

// Film only: aim() and awaited() of the one terrain there is, see terrainCells().
export let aimGround = () => {}, groundAwaited = () => 0

// Surface IDs follow Generate_Roads.MATS, the 15 mm curb, then road paint.
const surfaces = [
  'grass', 'gravel', 'grass', 'grass', 'grass', 'grass', 'gravel', 'grass', 'grass',
  'gravel', 'gravel', 'asphalt', 'stone', 'asphalt', 'asphalt', 'asphalt', 'stone',
  'stone', 'water', 'water', 'stone', 'asphalt', 'asphalt', 'asphalt',
]
const WIDTH = 256
const key = (i, j) => i + 64 * j

// A sector can contain 400k triangles. Bin only sectors underfoot, then
// refine each visited 16 m block to a metre for footsteps and grass roots.
// Pack 257 offsets and the face lists into one allocation. Count first,
// then fill in source order so overlapping faces keep the same priority.
const cursor = new Uint32Array(256)
const empty = new Uint32Array(257)
// Scratch is shared by synchronous builds and capped by the largest cell.
let bounds = new Uint16Array(0)
function bins(x, z, pitch, xyz, index, count, parent, block) {
  const first = parent ? parent[block] : 0
  const last = parent ? parent[block + 1] : count / 3
  if (first === last) return empty
  if (bounds.length < last - first) bounds = new Uint16Array(last - first)
  cursor.fill(0)
  for (let i = first; i < last; i++) {
    const t = (parent ? parent[i] : i) * 3
    const a = 3 * index[t], b = 3 * index[t + 1], c = 3 * index[t + 2]
    const x0 = Math.max(0, Math.floor((Math.min(xyz[a], xyz[b], xyz[c]) - x) / pitch))
    const x1 = Math.min(15, Math.floor((Math.max(xyz[a], xyz[b], xyz[c]) - x) / pitch))
    const z0 = Math.max(0, Math.floor((Math.min(xyz[a+2], xyz[b+2], xyz[c+2]) - z) / pitch))
    const z1 = Math.min(15, Math.floor((Math.max(xyz[a+2], xyz[b+2], xyz[c+2]) - z) / pitch))
    // Overlap grids can exclude entire faces. Encode those with x0 > x1.
    if (x0 > x1 || z0 > z1) {
      bounds[i - first] = 1
      continue
    }
    bounds[i - first] = x0 | x1 << 4 | z0 << 8 | z1 << 12
    for (let j = z0; j <= z1; j++) {
      for (let k = x0; k <= x1; k++) cursor[j * 16 + k]++
    }
  }
  let size = 257
  for (let i = 0; i < 256; i++) {
    const n = cursor[i]
    cursor[i] = size
    size += n
  }
  if (size === 257) return empty
  // Keep face IDs rather than index-buffer offsets. Even the busiest
  // exported cells have fewer than 65536 faces after shaping the lawn.
  const grid = count / 3 <= 65536 && size < 65536 ? new Uint16Array(size) : new Uint32Array(size)
  grid.set(cursor)
  grid[256] = size
  for (let i = first; i < last; i++) {
    const b = bounds[i - first]
    if (b === 1) continue
    const face = parent ? parent[i] : i
    const x0 = b & 15, x1 = b >> 4 & 15, z0 = b >> 8 & 15, z1 = b >> 12
    for (let j = z0; j <= z1; j++) {
      for (let k = x0; k <= x1; k++) grid[cursor[j * 16 + k]++] = face
    }
  }
  return grid
}

// Source ordinals are nondecreasing, including the repeated ordinals of
// lawn splits. Store their low words and one boundary per 65536 source
// faces. Preserve the full order across cells and at survey seams.
function compactSources(data) {
  const { sources } = data
  if (!sources?.length) return
  const boundaries = new Uint32Array(sources[sources.length - 1] >>> 16)
  for (let i = 0, next = 0; i < sources.length && next < boundaries.length; i++) {
    while (next < (sources[i] >>> 16)) boundaries[next++] = i
  }
  data.orderBoundaries = boundaries
  data.sources = new Uint16Array(sources)
}

function sampler(ox, oz, data) {
  const count = data.index.length - data.paint
  let blocks, cells
  function sample(x, z) {
    const {xyz, ns, finish, index, sources, grassMargin} = data
    const u = Math.floor(x - ox), v = Math.floor(z - oz)
    if (u < 0 || u >= WIDTH || v < 0 || v >= WIDTH) return null
    const bx = u >> 4, bz = v >> 4, block = bx + 16 * bz
    blocks ??= bins(ox, oz, 16, xyz, index, count)
    cells ??= []
    const nearby = cells[block] ??= bins(ox + 16 * bx, oz + 16 * bz, 1, xyz, index, count, blocks, block)
    const slot = (u & 15) + 16 * (v & 15)
    for (let i = nearby[slot]; i < nearby[slot + 1]; i++) {
      const face = nearby[i], t = face * 3
      const a = 3 * index[t], b = 3 * index[t+1], c = 3 * index[t+2]
      const dx = x - xyz[a], dz = z - xyz[a+2]
      const abx = xyz[b] - xyz[a], abz = xyz[b+2] - xyz[a+2]
      const acx = xyz[c] - xyz[a], acz = xyz[c+2] - xyz[a+2]
      const det = abx * acz - acx * abz
      if (Math.abs(det) < 1e-9) continue
      const wb = (dx * acz - dz * acx) / det
      if (wb < -1e-6 || wb > 1.000001) continue
      const wc = (dz * abx - dx * abz) / det
      const wa = 1 - wb - wc
      if (wc < -1e-6 || wa < -1e-6) continue
      const kind = finish[2 * index[t]]
      const border = grassMargin[index[t]]*wa + grassMargin[index[t+1]]*wb + grassMargin[index[t+2]]*wc
      let order = sources ? sources[face] : face
      const boundaries = data.orderBoundaries
      if (boundaries) {
        for (let j = 0; j < boundaries.length && face >= boundaries[j]; j++) order += 65536
      }
      return {
        y: xyz[a+1]*wa + xyz[b+1]*wb + xyz[c+1]*wc,
        surface: surfaces[kind], kind, order,
        edgeDistance: border > 0 ? Math.max(0, .20 * (1 - border)) : Infinity,
        verge: (finish[2*index[t]+1]*wa + finish[2*index[t+1]+1]*wb + finish[2*index[t+2]+1]*wc) / 255,
        nx: (ns[a]*wa + ns[b]*wb + ns[c]*wc) / 127,
        nz: (ns[a+2]*wa + ns[b+2]*wb + ns[c+2]*wc) / 127,
      }
    }
    return null
  }
  // The visible mesh can stay in view for hundreds of metres. Retain only
  // the walking index near the viewer, beyond the outermost 144 m of turf.
  if (mobile) sample.trim = (x, z) => {
    if (!cells) return
    let keep = false
    for (let i = 0; i < cells.length; i++) {
      if (!cells[i]) continue
      const dx = Math.max(0, Math.abs(x - ox - (i & 15) * 16 - 8) - 8)
      const dz = Math.max(0, Math.abs(z - oz - (i >> 4) * 16 - 8) - 8)
      if (dx * dx + dz * dz > 165 * 165) cells[i] = null
      else keep = true
    }
    if (!keep) blocks = cells = null
  }
  return sample
}

function meshFor(cell, data, material, options) {
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.BufferAttribute(data.xyz, 3))
  geometry.setAttribute('normal', new THREE.BufferAttribute(data.ns, 3, true))
  geometry.setAttribute('finish', new THREE.BufferAttribute(data.finish, 2))
  geometry.setAttribute('grassMargin', new THREE.BufferAttribute(data.grassMargin, 1))
  geometry.setIndex(new THREE.BufferAttribute(data.index, 1))
  geometry.computeBoundingSphere()
  const mesh = new THREE.Mesh(geometry, material)
  if (mobile) {
    mesh.layers.enable(2)
    boundTerrain(mesh)
  }
  mesh.name = cell.name
  mesh.receiveShadow = true
  mesh.matrixAutoUpdate = false
  if (!options) return mesh
  // Keep collision and grass samples on the same arrays after a UV seam
  // duplicates a corner. Face offsets, heights and walking bins stay fixed.
  if (!mobile) options.changed = () => {
    data.index = geometry.index.array
    data.xyz = geometry.attributes.position.array
    data.ns = geometry.attributes.normal.array
    data.finish = geometry.attributes.finish.array
    data.grassMargin = geometry.attributes.grassMargin.array
  }
  registerAtlas(mesh, 'ground/cells/'+cell.name, options)
  return mesh
}

// Sparse provenance for the extra triangles along a lawn edge, around open
// ground floors and of lawn laid again beside new steps. The source face IDs of
// a split form one run, even in cells with nonlocal numbering.
function shapeForAtlas(data, codes, name, cut, laid) {
  const { index } = data
  const count = data.xyz.length/3
  shapeLawn(data,codes)
  const opened = openGround(data,name,undefined,laid)
  if (cut) closeFaces(data,cut)
  // The iOS atlas masks seams without rewriting vertex or index arrays.
  // Only the original vertex count is needed to validate its UV packet.
  if (mobile) {
    compactSources(data)
    return features.atlas ? {count,opened} : null
  }
  if (!features.atlas) return null
  if (data.index===index) return {count}
  const changes = []
  for (let t=0,i=0; i<index.length; i+=3) {
    const start = t, source = data.sources[t/3]
    do { t+=3 } while (t<data.index.length && data.sources[t/3]===source)
    if (t-start>3 || index[i]!==data.index[start] || index[i+1]!==data.index[start+1] || index[i+2]!==data.index[start+2])
      changes.push(start,t,index[i],index[i+1],index[i+2])
  }
  return {count,splits:Uint32Array.from(changes)}
}

function distance(cell, x, z) {
  const dx = Math.max(0, cell.x0 - x, x - cell.x1)
  const dz = Math.max(0, cell.z0 - z, z - cell.z1)
  return Math.sqrt(dx * dx + dz * dz)
}

// Exact cells are immutable. Only the dense central sectors subdivide.
// Their measured bounds overlap where a triangle crosses a split line.
export function terrainCells(scene, rows, material, fallback, turf, growth, strip) {
  let edges, laid
  const sectors = new Map(), byName = new Map(), cells = [], overlaps = new Map()
  for (const [name, tiles] of rows) {
    const [, col, row] = name.split('_')
    const i = +col - 5, j = 12 - row
    const sector = { x: i * WIDTH, z: j * WIDTH, loaded: 0, total: tiles.length, tiles: [] }
    sectors.set(key(i, j), sector)
    byName.set(name, sector)
    for (const [index, [x0, z0, x1, z1]] of tiles.entries()) {
      const cell = { name: name + '.' + index, sector, x0, z0, x1, z1, retry: 0 }
      sector.tiles.push(cell)
      cells.push(cell)
      // Some finished paths cross a survey sector edge. Index those faces
      // in the adjacent walking grid too, sharing the one loaded mesh.
      for (let u = Math.floor(x0 / WIDTH); u * WIDTH < x1; u++) {
        for (let v = Math.floor(z0 / WIDTH); v * WIDTH < z1; v++) {
          if (u === i && v === j) continue
          const id = key(u, v)
          if (!overlaps.has(id)) overlaps.set(id, [])
          const extra = { x0, z0, x1, z1, x: u * WIDTH, z: v * WIDTH }
          overlaps.get(id).push(extra)
          if (!cell.overlaps) cell.overlaps = []
          cell.overlaps.push(extra)
        }
      }
    }
  }

  function find(tiles, x, z) {
    if (!tiles) return null
    let best = null
    for (const cell of tiles) {
      if (!cell.sample || x < cell.x0 || z < cell.z0 || x > cell.x1 || z > cell.z1) continue
      const hit = cell.sample(x, z)
      if (hit && (!best || hit.order < best.order)) best = hit
    }
    return best
  }

  // The outer map lays its streets above this ground, and knows the state of
  // the lawns round its houses: tell(box, positions) gives four bytes a corner.
  let over = null, tell = null
  const layer = sample => { over = sample }
  function dress(cell, mesh = cell.mesh) {
    const g = mesh.geometry, state = tell?.(cell, g.attributes.position.array)
    if (!state) return
    g.setAttribute('state', new THREE.BufferAttribute(state, 4, true))
    // The node renderer keeps the vertex layout of an object it has drawn.
    mesh.dispose?.()
  }
  function states(fill) {
    tell = fill
    for (const cell of cells) if (cell.mesh) dress(cell)
  }

  function query(x, z) {
    const id = key(Math.floor(x / WIDTH), Math.floor(z / WIDTH))
    return over?.(x, z) ?? strip?.sample(x, z) ?? find(sectors.get(id)?.tiles, x, z) ?? find(overlaps.get(id), x, z)
  }

  function sample(x, z) {
    // Independent Godot surfaces can open sub-centimetre cracks at a seam.
    // Do not bridge intentional stair cutouts or walk on the temporary mesh.
    const hit = query(x, z) ?? query(x + .006, z) ?? query(x - .006, z)
      ?? query(x, z + .006) ?? query(x, z - .006)
    if (!hit) return null
    const { order, ...result } = hit
    return result
  }

  let eye, radius, high, revision = 0, waiting = false
  let dirty = false, changedLawn = false, queued = [], pending = 0, held = false

  function lawn(sliced) {
    if (!eye || held) return
    const missing = cells.filter(t => !t.mesh && distance(t, eye.x, eye.z) <= (high ? 144 : 100))
    function ready(x, z, size) {
      return !missing.some(t => x < t.x1 && z < t.z1 && x + size > t.x0 && z + size > t.z0)
    }
    turf.update(eye.x, eye.z, query, high, growth, ready, sliced === true)
    changedLawn = false
  }

  // With ?fast=1, see loadAround() in main.js: behind the loading screen the
  // lawn waits for the last change of the ground and grows once. Nobody else
  // calls this, so without the switch `held` stays false.
  function hold(on) {
    if (held === on) return
    held = on
    if (!on) lawn()
  }

  function refresh(sliced) {
    fallback.update(eye.x, eye.z, radius, name => {
      const sector = byName.get(name)
      return !sector || sector.loaded === sector.total
    })
    if (changedLawn) lawn(sliced)
    dirty = false
  }

  // Film only (film.js): the ground around these points counts as near although
  // the camera is elsewhere, so it is fetched early and kept. The rail of the
  // slow pass while the camera is still at the fountain; from take-off the
  // place where the flight comes to rest.
  let aims = null
  function aim(points, reach = 44) {
    aims = null
    if (!points?.length) return
    aims = new Map()
    for (const cell of cells) {
      let best = Infinity
      for (const { x, z } of points) best = Math.min(best, distance(cell, x, z))
      if (best <= reach) aims.set(cell, best)
    }
  }
  // Metres from a cell to the nearest of those points, Infinity beyond their reach and without a film.
  const aimed = cell => aims?.get(cell) ?? Infinity
  // How many of those cells are not there yet.
  function awaited() {
    let missing = 0
    if (aims) for (const cell of aims.keys()) if (!cell.mesh) missing++
    return missing
  }
  aimGround = aim
  groundAwaited = awaited

  function load(cell, priority) {
    if (shelved(cell)) {
      const { mesh, sample, extras, told } = unshelve(cell)
      cell.mesh = mesh
      if (tell && tell !== told) dress(cell)
      cell.sample = sample
      if (cell.overlaps) cell.overlaps.forEach((extra, i) => { extra.sample = extras[i] })
      scene.add(mesh)
      cell.sector.loaded++
      changedLawn = dirty = true
      return Promise.resolve()
    }
    const path = './ground/cells/' + cell.name + '.bin?v=level3'
    if (cell.request) {
      // assets.js promotes a queued prefetch when it becomes a footstep.
      if (priority < cell.priority) {
        cell.priority = priority
        // With ?fast=1 the file may be here already while the cell waits for
        // its turn in arrive(): asked for again it would be fetched and
        // unpacked a second time for nothing.
        if (!cell.arrived) unpack(path, priority).catch(() => {})
      }
      return cell.request
    }
    cell.priority = priority
    edges ??= unpack('./ground/cells/lawn-edge.bin', 0).then(edgeIndex).catch(error => {
      edges = null
      throw error
    })
    // A site without new steps and walls has no laid ground and no such file.
    laid ??= unpack('./ground/cells/laid.bin?v=level3', 0).then(laidIndex).catch(error => {
      if (!/HTTP 404/.test(error.message)) console.warn('The ground beside new steps stays low', error)
      return new Map()
    })
    cell.request = Promise.all([unpack(path, priority), edges, strip?.ready(cell.name), laid]).then(fast ? parts => arrive(cell, parts) : ([bytes, margins, cut, pieces]) => {
      const d = distance(cell, eye.x, eye.z)
      if (d > radius + 48) return // Completed after a jump.
      const since = performance.now()
      const data = decodeTerrain(bytes)
      if (mobile) bytes.transfer?.(0)
      if (touchesSedgewick(cell)) gradeSedgewick(data,cell.name)
      const options = shapeForAtlas(data, margins.get(cell.name), cell.name, cut, pieces.get(cell.name))
      cell.mesh = meshFor(cell, data, material, options)
      if (tell) dress(cell)
      if (mobile) cell.lastSeen=performance.now()
      cell.sample = sampler(cell.sector.x, cell.sector.z, data)
      if (cell.overlaps) for (const extra of cell.overlaps) extra.sample = sampler(extra.x, extra.z, data)
      scene.add(cell.mesh)
      cell.sector.loaded++
      if (d <= (high ? 144 : 100)) changedLawn = true
      dirty = true
      note('ground', since)
    }).finally(() => { cell.request = null })
    return cell.request
  }

  // With ?fast=1: the same cell by the same steps as in load(). During a walk
  // they are spread over the gaps between pictures, and the mesh joins the scene
  // once a shader for it exists, see arrival.js. Until then the cell counts as
  // on its way and the coarse ground stays. pieces: the laid ground, as in load().
  async function arrive(cell, [bytes, margins, cut, pieces]) {
    const gone = () => distance(cell, eye.x, eye.z) > radius + 48
    if (gone()) return // Completed after a jump.
    const work = pace('ground')
    try {
      cell.arrived = true
      await work.turn()
      const data = decodeTerrain(bytes)
      if (mobile) bytes.transfer?.(0)
      if (touchesSedgewick(cell)) gradeSedgewick(data,cell.name)
      await work.turn()
      const options = shapeForAtlas(data, margins.get(cell.name), cell.name, cut, pieces.get(cell.name))
      await work.turn()
      const mesh = meshFor(cell, data, material, options), told = tell
      if (tell) dress(cell, mesh)
      const shaders = gate(mesh, { lit: true })
      if (shaders) await work.hold(shaders)
      await work.join()
      if (gone()) return void mesh.geometry.dispose()
      // The lawns of the outer map became known meanwhile.
      if (tell && tell !== told) dress(cell, mesh)
      cell.mesh = mesh
      if (mobile) cell.lastSeen=performance.now()
      cell.sample = sampler(cell.sector.x, cell.sector.z, data)
      if (cell.overlaps) for (const extra of cell.overlaps) extra.sample = sampler(extra.x, extra.z, data)
      scene.add(cell.mesh)
      cell.sector.loaded++
      if (distance(cell, eye.x, eye.z) <= (high ? 144 : 100)) changedLawn = true
      dirty = true
    } finally {
      work.end()
      cell.arrived = false
    }
  }

  function release(cell) {
    const { mesh, sample } = cell
    scene.remove(mesh)
    const drop = () => {
      // The node renderer tracks draw bindings per object, separately from geometry.
      mesh.geometry.dispose()
      mesh.dispose()
    }
    if (keeps()) shelve(cell, { mesh, sample, extras: cell.overlaps?.map(extra => extra.sample), told: tell }, drop, mesh)
    else drop()
    cell.mesh = cell.sample = null
    if (cell.overlaps) for (const extra of cell.overlaps) extra.sample = null
    cell.sector.loaded--
    dirty = true
  }

  async function update({ x, z, yaw, travelYaw = yaw }, distant = true) {
    const current = ++revision
    waiting = true
    queued = []
    eye = { x, z }
    high = distant
    radius = distant ? 790 : 585
    // On a jump, include another 15 metres in the initial view. Keep a
    // complete disk behind us for stairs, collision and the densest turf.
    const facing = Number.isFinite(travelYaw)
    const fx = facing ? x - 15 * Math.sin(travelYaw) : x
    const fz = facing ? z - 15 * Math.cos(travelYaw) : z
    const close = []
    for (const cell of cells) {
      if (cell.mesh && distance(cell, x, z) > radius + 48) release(cell)
      else if (mobile && cell.sample) {
        cell.sample.trim(x, z)
        if (cell.overlaps) for (const extra of cell.overlaps) extra.sample.trim(x, z)
      }
      if (!cell.mesh && distance(cell, fx, fz) <= (facing ? 44 : 37)) close.push(cell)
    }
    close.sort((a, b) => distance(a, x, z) - distance(b, x, z))
    try {
      await Promise.all([strip?.update({ x, z }, distant), ...close.map(t => load(t, 0))])
      if (current !== revision) return
      changedLawn = true
      refresh()
    } finally {
      if (current === revision) waiting = false
    }
  }

  // Keep only a few transfers in the shared scheduler. Each camera refresh
  // replaces the remainder, so a turn outranks stale offscreen prefetch.
  function pump() {
    while (queued.length && pending < (mobile?2:lanes(4)) && !waiting) {
      // Reserve two slots for a sudden turn. Offscreen transfers also
      // share the global prefetch queue with textures and buildings.
      if (pending >= lanes(2) && queued[queued.length - 1].priority === 2) break
      const { cell, priority } = queued.pop()
      if (cell.mesh || cell.request) continue
      pending++
      load(cell, priority).catch(error => {
        cell.retry = performance.now() + 5000
        notes.again++
        console.warn('Terrain cell will retry', cell.name, error)
      }).finally(() => {
        pending--
        pump()
      })
    }
  }

  function stream(camera, distant = high, turning = false) {
    if (!eye || waiting) return false
    const {x, z} = camera.position, now = performance.now()
    queued = []
    for (const cell of cells) {
      if (cell.mesh) {
        // Keep terrain around every possible grass root and footstep.
        // Revert only distant sectors behind the walker to the base grid.
        if (mobile) {
          if (distance(cell,x,z)<=165 || inView(camera,cell.x0,cell.z0,cell.x1,cell.z1,22) || aimed(cell)<Infinity)
            cell.lastSeen=now
          else if (now-cell.lastSeen>1200) release(cell)
        }
        continue
      }
      if (now < cell.retry) continue
      const d = distance(cell, x, z)
      if (d > (distant ? 790 : 585)) continue
      const visible = inView(camera, cell.x0, cell.z0, cell.x1, cell.z1, 10)
      // Infinity without a film, and then all three lines are as they were.
      const near = aimed(cell)
      if ((!visible || turning) && d>145 && near===Infinity) continue
      const priority = visible || d < 68 || near<Infinity ? 1 : 2
      if (cell.request) {
        if (priority < cell.priority) load(cell, priority)
        continue
      }
      queued.push({ cell, priority, cost: Math.min(d + (visible ? 0 : d < 68 ? 62 : 850), near + 48) })
    }
    queued.sort((a, b) => b.cost - a.cost)
    const shore = strip?.stream(camera, distant, turning)
    const changed = dirty
    // Behind a loading screen update() plants all of the lawn at once.
    if (changed) refresh(fast)
    pump()
    return changed || !!shore
  }

  return { update, sample, stream, lawn, hold, layer, states, lawnFor: turf.fit }
}
