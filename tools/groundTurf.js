import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { mobile } from '../src/device.js'
import { strong } from '../src/power.js'
import { levels } from '../src/lod.js'
import { rough } from '../src/tier.js'
import { dryGrass } from '../src/shore-reliefs.js'
import { note } from '../src/frame-notes.js'
import { dress, offer } from '../src/kinds.js'
import { dense as sod, sodGeometry } from '../src/sod.js'
import { planter, slots } from '../src/grass-plant.js'
import { inParts } from '../src/gpu-parts.js'
import { keeps, stays, shelve, shelved, unshelve, forget } from '../src/film-shelf.js'

const MARGIN = 11 // Walking distance between ground updates plus a small reserve.

// Add sparse patches with coarse geometry over the entire lawn. Layer the
// full nursery tufts over those near the viewer. Each row of a layer lists
// [number of blades to add, last visible metre in high and low quality].
const patches = [
  { cell: 16, roots: [24, 16], layers: [
    [[7, 108, 64], [4, 78, 46], [4, 56, 34]],
  ] },
  { cell: 8, roots: [16, 12], layers: [
    [[15, 48, 30]],
    [[6, 32, 21], [8, 22, 15]],
  ] },
  { cell: 4, roots: [16, 14], layers: [
    [[15, 20, 16]],
    [[8, 15, 11], [15, 11, 8]],
    [[8, 9, 7], [14, 7, 5.5], [26, 5.6, 4.6]],
  ] },
]

// The mown lawn of sod.js, high and low quality. The spread of a tuft is a good half of the grid.
const sodLayers = {
  4: [{ blades: 440, to: 24, spread: .21, extras: 9 }, { blades: 300, to: 16, spread: .27, extras: 7, fine: 3 }],
  8: [{ blades: 22, from: 58, to: 24, spread: .42, fine: 0 }, { blades: 12, from: 36, to: 16, spread: .42, fine: 0 }],
  16: [{ blades: 14, from: 108, to: 58, spread: .6, fine: 0 }, { blades: 8, from: 64, to: 36, spread: .6, fine: 0 }],
}

// Drawn by lawn() in gpu-plants.js; here only what it starts from.
function grassMaterial() {
  const material = new THREE.MeshLambertMaterial({ side: THREE.DoubleSide, vertexColors: true })
  material.userData.surfaceLight = true
  return material
}

function makePatch(nursery, { cell, roots, layers }, quality) {
  const cuts = []
  let count = 0
  const parts = layers.map((steps, layer) => {
    // The nursery exports independent single-triangle blades in Outer and
    // curved, three-triangle blades with a midrib pair in Middle and Near.
    const name = ['Outer', 'Middle', 'Near'][layer]
    const part = nursery.getObjectByName(name).geometry.clone()
    const stride = layer === 0 ? 3 : 5
    const position = part.attributes.position
    const reach = new Float32Array(position.count)
    const spread = new Float32Array(position.count * 2)
    let cursor = 0
    for (const step of steps) {
      const radius = step[1 + quality]
      const end = cursor + stride * step[0]
      reach.fill(radius, cursor, end)
      for (; cursor < end; cursor += stride) {
        for (let i = cursor; i < cursor + stride - 1; i += 2) {
          const dx = position.getX(i) - position.getX(i + 1)
          const dz = position.getZ(i) - position.getZ(i + 1)
          const scale = (i === cursor ? 1 : 0.6) / Math.max(1e-5, Math.hypot(dx, dz))
          spread[2*i] = dx * scale
          spread[2*i+1] = dz * scale
          spread[2*i+2] = -dx * scale
          spread[2*i+3] = -dz * scale
        }
      }
      count += step[0] * (layer === 0 ? 3 : 9)
      cuts.push({ radius, count })
    }
    part.setAttribute('reach', new THREE.BufferAttribute(reach, 1))
    part.setAttribute('spread', new THREE.BufferAttribute(spread, 2))
    return part
  })
  const geometry = mergeGeometries(parts)
  // The sparser patches only use the first few blades of the final layer.
  if (count < geometry.index.count) {
    geometry.setIndex(new THREE.BufferAttribute(geometry.index.array.slice(0, count), 1))
  }
  // Reduce the number of subpixel tufts, retaining every near blade and
  // the original distance fade of each of the three density layers.
  const side = roots[quality]
  // Reserve space in the nearest layer only. The edge tufts share the
  // same nursery blades, materials, draw calls and angle-dependent LOD.
  const fringe = cell === 4 ? (quality ? 34 : 45) : 0
  const layer = sodLayers[cell][strong ? quality : 1]
  return { geometry, cuts, blades: null, layer, cell, side, fringe, poses: new Float32Array((side * side + fringe * fringe) * 16) }
}

// How thick the lawn is and how far it reaches, both as a share of what the device has of itself: the rows "Grass" of the menu,
// ?grass=1.5,2 for tests. Few triangles lie in the distance (a tuft has 735 at the feet and 12 beyond 16 m), so reach costs far less than density.
const asked = new URLSearchParams(location.search).get('grass')?.split(',').map(Number)
const grade = () => asked?.[0] > 0 ? [asked[0], asked[1] || 1] : [levels?.turfDensity ?? 1, levels?.turfReach ?? 1]
const sown = new Map()
function sow(patch) {
  const [density, reach] = grade(), { blades, from, to, ...rest } = patch.layer, name = JSON.stringify([patch.layer, density, reach])
  if (!sown.has(name)) sown.set(name, sodGeometry({ ...rest, ...(rough() ? { extras: 0 } : {}), blades: Math.max(3, Math.round(blades * density * (rough() ? .5 : 1))), to: to * reach, from: from && from * reach }))
  patch.blades = sown.get(name)
}

// One array of nothing for all tufts that only the card knows: three.js asks it for its length.
let blank = new Float32Array(0)
function unwritten(count) {
  if (blank.length < 16 * count) blank = new Float32Array(16 * Math.max(count, 1024))
  return blank.subarray(0, 16 * count)
}

// oaks: the bare rings round the trunks of Main Mall, see oakBeds() in ground.js.
export async function createTurf(scene, renderer, oaks) {
  const card = sod && planter(renderer)
  let pieces = () => [], foreign = () => null
  const nursery = await new GLTFLoader().loadAsync('./ground/Fescue.glb')
  const patchesByQuality = [0, 1].map(q => patches.map(p => makePatch(nursery.scene, p, q)))
  const sowAll = () => sod && patchesByQuality.flat().forEach(sow)
  sowAll()
  const material = grassMaterial()
  // With ?fast=1, see kinds.js: tufts with a tint of their own and without.
  const sodMaterial = grassMaterial()
  if (sod) offer('sod', () => [dress(new THREE.InstancedMesh(patchesByQuality[0][0].blades.geometry, sodMaterial, 1), { name:'Sod' })])
  offer('lawn', () => [false, true].map(tinted => {
    const mesh = new THREE.InstancedMesh(patchesByQuality[0][0].geometry, material, 1)
    if (tinted) mesh.setColorAt(0, new THREE.Color())
    return dress(mesh, { name:'Lawn' })
  }))
  const cells = new Map()
  const up = new THREE.Vector3(0, 1, 0)
  const normal = new THREE.Vector3()
  const bounds = new THREE.Box3()
  const yaw = new THREE.Quaternion()
  const pose = new THREE.Object3D()
  let pending, last = null, grown = grade().join()

  function plant(cx, cz, { geometry, cuts, blades, cell, side, fringe, poses }, sample, growth) {
    // Use the same seed on each visit, independent of which tiles loaded first.
    let seed = Math.imul(cx, 73856093) ^ Math.imul(cz, 19349663) ^ Math.imul(cell, 83492791)
    const random = () => ((seed = Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296
    bounds.makeEmpty()
    let count = 0, border = false, beach = false, garden = 0
    function place(x,z,hit,ny,span,height,turn) {
      pose.scale.set(span, height, span)
      pose.position.set(x, hit.y, z)
      pose.quaternion.setFromUnitVectors(up, normal.set(hit.nx, ny, hit.nz))
        .multiply(yaw.setFromAxisAngle(up, turn * Math.PI * 2))
      pose.updateMatrix()
      pose.matrix.toArray(poses, count++ * 16)
      bounds.expandByPoint(pose.position)
    }
    for (let i = 0; i < side * side; i++) {
      const x = (cx + (i % side + random()) / side) * cell
      const z = (cz + (Math.floor(i / side) + random()) / side) * cell
      const hit = sample(x, z)
      if (hit?.kind !== 5) continue
      // Only the shore and the outer streets answer with this order; the verges there have grass of their own colour.
      if (hit.order === -1 && !hit.street) beach = true
      if (hit.edgeDistance < .20) border = true
      // The authored verge signal can extend metres into a long survey
      // triangle. Use the measured margin for the near tufts on those faces.
      const edge = fringe && hit.edgeDistance != null ? Math.max(0, 1 - hit.edgeDistance / .20) : hit.verge
      if (edge > .8) continue
      const { nx, nz } = hit
      const ny = Math.sqrt(Math.max(0, 1 - nx * nx - nz * nz))
      if (ny < 0.79) continue
      // A narrow, slightly taller fringe before the cut edge of each path.
      const width = (1 - edge) * (0.9 + 0.32 * random())
      const height = (1 + 1.25 * edge - 2.5 * edge * edge) * (0.77 + 0.49 * random())
      const turn = random()
      // Use the existing random sample so planting a tree leaves every
      // tuft outside its root zone in exactly the same place.
      const density = growth?.(x, z) ?? 1
      if ((turn * 23) % 1 >= density) continue
      const span = width * (.40 + .60 * density)
      place(x,z,hit,ny,span,height * (.56 + .44 * density),turn)
      if (growth?.mown) garden = Math.max(garden, growth.mown(x,z))
    }
    // Keep the mown lawn's seed sequence intact. A second, finer scatter
    // follows the lowered soil, leaving intermittent bare patches by the lip.
    if (border && fringe) {
      seed = Math.imul(cx, 19062227) ^ Math.imul(cz, 38441773) ^ 0x9aba125d
      for (let i = 0; i < fringe * fringe; i++) {
        // A tuft of the mown lawn has many more blades.
        if (blades && !beach && !garden && i % 4) continue
        const x = (cx + (i % fringe + random()) / fringe) * cell
        const z = (cz + (Math.floor(i / fringe) + random()) / fringe) * cell
        const hit = sample(x,z)
        if (hit?.kind !== 5 || !(hit.edgeDistance < .174)) continue
        const d = hit.edgeDistance
        const patch = .53 + .31 * Math.sin(x * 4.87 + z * 3.73)
          + .16 * Math.sin(15.64 * x - 9.85 * z)
        const inner = .055 - .049 * patch
        if (d < inner || random() > (.12 + .98 * patch) * (growth?.(x,z) ?? 1)) continue
        const ny = Math.sqrt(Math.max(0, 1 - hit.nx * hit.nx - hit.nz * hit.nz))
        if (ny < .79) continue
        // Let the tips of a few clumps break the otherwise ruler-straight silhouette.
        const span = Math.min(.84, d * 6 + .34 * patch) * (.71 + .35 * random())
        const height = (.78 + .54 * random()) * (.80 + .60 * patch)
        place(x,z,hit,ny,span,height,random())
      }
    }
    if (!count) return null
    // The lawns by the sea and round the homes keep the old tufts.
    const fresh = blades && !beach && !garden
    if (fresh) ({ geometry, cuts } = blades)
    if (fresh) {
      shuffle(poses, cell, count, random)
      return lay(blades, cell, count, bounds.clone(), card.dress(poses, count))
    }
    const mesh = new THREE.InstancedMesh(geometry, material, count)
    mesh.instanceMatrix.array.set(poses.subarray(0, count * 16))
    shuffle(mesh.instanceMatrix.array, cell, count, random)
    return finish(mesh, cuts, cell, count, bounds.clone(), beach, garden, growth)
  }
  // All patches of one kind of tuft are one mesh in many draws (gpu-parts.js), each with its own buffer: as meshes of their own they were
  // half of all meshes of a picture, 250 to 500, and three.js spends ten microseconds on each.
  const hosts = new Map()
  function hostOf(geometry) {
    let host = hosts.get(geometry)
    if (host) return host
    const mesh = new THREE.InstancedMesh(geometry, sodMaterial, 1), stand = new Set(), seen = []
    host = { mesh, stand }
    mesh.name = 'Sod'
    mesh.matrixAutoUpdate = false
    mesh.receiveShadow = true
    mesh.frustumCulled = false
    mesh.visible = false
    mesh.userData.parts = []
    mesh.onBeforeRender = (_, __, camera) => {
      const { parts } = mesh.userData
      parts.length = seen.length = 0
      for (const patch of stand) if (patch.visible) {
        const indices = patch.userData.turf.select(camera)
        if (!indices) continue
        patch.part[0] = indices
        patch.part[1] = patch.tufts()
        seen.push(patch)
      }
      // What is in front spares the card what stands behind it.
      seen.sort((a, b) => a.away - b.away)
      for (const { part } of seen) parts.push(part)
    }
    scene.add(mesh)
    hosts.set(geometry, host)
    return host
  }
  function patchOf({ geometry, cuts }, cell, count, box, buffer) {
    const { mesh, stand } = hostOf(geometry), patch = { isPatch: true, visible: true, away: 0, userData: {} }, outside = box.clone().expandByScalar(.26)
    patch.box = outside
    patch.tufts = tuftsOf(cell, count)
    patch.part = [0, count, 0, 0, 0, outside, undefined, patch, buffer]
    patch.userData.turf = { select: chosen(cuts, box, patch), count, cuts, cell }
    patch.put = () => { stand.add(patch); mesh.visible = true }
    patch.removeFromParent = () => { stand.delete(patch); mesh.visible = stand.size > 0 }
    patch.dispose = () => buffer.destroy()
    patch.traverse = look => look({ instanceMatrix: { array: { byteLength: 64 * count } } })
    patch.put()
    return patch
  }
  // A patch of the mown lawn whose tufts lie in a buffer of the card.
  function lay({ geometry, cuts }, cell, count, box, buffer) {
    if (inParts()) return patchOf({ geometry, cuts }, cell, count, box, buffer)
    const mesh = new THREE.InstancedMesh(geometry, sodMaterial, 0)
    mesh.instanceMatrix = new THREE.InstancedBufferAttribute(unwritten(count), 16)
    renderer.backend.get(mesh.instanceMatrix).buffer = buffer
    mesh.count = count
    return finish(mesh, cuts, cell, count, box)
  }
  // A prefix of a row-major grid would leave strips of bare ground.
  // Shuffle once, deterministically, without moving a single blade.
  function shuffle(matrices, cell, count, random) {
    if (cell <= 4) return
    for (let i=count-1;i>0;i--) {
      const j=Math.floor(random()*(i+1))
      for (let k=0;k<16;k++) {
        const value=matrices[16*i+k]
        matrices[16*i+k]=matrices[16*j+k]
        matrices[16*j+k]=value
      }
    }
  }
  // How many corners of its tufts a patch has to show from here. Someone who flies stands far from the blades below him as well.
  function chosen(cuts, { min, max }, patch) {
    // The first cut also defines the streaming radius. Keep it fixed, and
    // scale the remaining cuts exactly as the TSL vertex shader does.
    const coverage = cuts[0].radius
    return camera => {
      // The low-resolution window probe sees the continuous grass scan.
      // Avoid rasterizing subpixel blades in all six faces of the cube.
      if (camera.parent?.type === 'CubeCamera') {
        return 0
      }
      const eye = camera.matrixWorld.elements
      const dx = Math.max(0, min.x - eye[12], eye[12] - max.x)
      const dz = Math.max(0, min.z - eye[14], eye[14] - max.z)
      const dy = Math.max(0, eye[13] - max.y - 3)
      const d2 = dx * dx + dz * dz + dy * dy
      if (patch) patch.away = d2
      let indices = 0
      for (const cut of cuts) {
        const radius = cut.radius < coverage ? Math.min(coverage, cut.radius * levels.grassScale) : cut.radius
        if (d2 >= radius * radius) break
        indices = cut.count
      }
      return indices
    }
  }
  function tuftsOf(cell, count) {
    const density = mobile && cell > 4 ? (cell === 16 ? .44 : .64) : 1
    // A nested prefix of the shuffled grid keeps the same tufts when
    // changing density. Near tufts and the verge always use all roots.
    return () => {
      const scale = levels?.grassScale ?? 1
      if (!(density < 1 && scale < 1.6)) return count
      const fraction = scale <= 1 ? density * scale : density + (1 - density) * (scale - 1) / .6
      return Math.ceil(count * fraction)
    }
  }
  function finish(mesh, cuts, cell, count, bounds, beach = false, garden = 0, growth) {
    const { geometry } = mesh
    mesh.name = mesh.material === sodMaterial ? 'Sod' : 'Lawn'
    mesh.matrixAutoUpdate = false
    mesh.receiveShadow = true
    mesh.boundingSphere = bounds.getBoundingSphere(new THREE.Sphere())
    mesh.boundingSphere.radius += 0.26
    const { min, max } = bounds.clone()
    const box=mobile && bounds.clone().expandByScalar(.26)
    if (mobile) mesh.intersectsFrustum=frustum=>frustum.intersectsBox(box)
    const select = chosen(cuts, { min, max }), tufts = tuftsOf(cell, count)
    // On the dry patches of the beach lawn the blades are straw as well, or
    // they stand on it like black pins in the shade.
    if (beach || garden) {
      const matrices=mesh.instanceMatrix.array, tint=new Float32Array(3*count)
      for (let i=0;i<count;i++) {
        const x=matrices[16*i+12], z=matrices[16*i+14], straw=dryGrass(x,-z)
        // The few tufts of a mown lawn have its pale green, dark ones look like pins.
        const lawn=beach || !garden ? 0 : growth.mown(x,z), dry=beach ? .85*straw : lawn*(.25+.5*straw)
        tint.set([1+1.25*lawn+2.3*dry,1+.85*lawn+1.2*dry,1+.70*lawn+2.5*dry],3*i)
      }
      mesh.instanceColor=new THREE.InstancedBufferAttribute(tint,3)
    }
    mesh.userData.turf={select,count,cuts,cell}
    mesh.onBeforeRender = (_, __, camera) => {
      const indices = select(camera)
      mesh.count = indices ? tufts() : 0
      geometry.setDrawRange(0, indices)
    }
    mesh.onAfterRender = () => { mesh.count = count }
    scene.add(mesh)
    return mesh
  }

  // Patches the card is at work on. Whoever clears the lawn meanwhile does not want them any more.
  const growing = new Map()
  // The patches next to this one that are planted in the same go: those of its square, 32 m wide and 128 m for the largest.
  function together(first, queue) {
    const { cell } = first.patch, size = cell === 16 ? 128 : 32, many = size / cell, u = Math.floor(first.i / many), v = Math.floor(first.j / many), group = [first]
    for (let n = queue.length - 1; n >= 0; n--) {
      const o = queue[n]
      if (o.patch !== first.patch || Math.floor(o.i / many) !== u || Math.floor(o.j / many) !== v || apart(o)) continue
      group.push(o)
      queue.splice(n, 1)
    }
    return { square: { x: u * size, z: v * size, size }, group }
  }
  // The lawns by the sea, along the outer streets and round the homes are planted by script: theirs is another ground.
  function apart({ i, j, patch }) {
    const { cell } = patch, n = cell === 16 ? 4 : 2
    for (let a = 0; a <= n; a++) for (let b = 0; b <= n; b++) {
      const x = (i + a / n) * cell, z = (j + b / n) * cell
      if (foreign(x, z) || last[4]?.mown?.(x, z)) return true
    }
    return false
  }
  async function plantAll({ square, group }) {
    const token = {}, { patch } = group[0], { cell, side, fringe, blades } = patch
    for (const { key } of group) growing.set(key, token)
    let all = []
    try { all = await card.plant(square, group.map(({ i, j }) => ({ i, j, cell, side, fringe })), pieces(square.x, square.z, square.x + square.size, square.z + square.size), oaks) }
    catch (error) { console.warn('A lawn is missing', error) }
    group.forEach(({ i, j, key }, n) => {
      const found = all[n]
      if (growing.get(key) !== token) return found?.buffer.destroy()
      growing.delete(key)
      cells.set(key, found ? lay(blades, cell, found.count, new THREE.Box3(new THREE.Vector3(i * cell, found.low, j * cell), new THREE.Vector3((i + 1) * cell, found.high, (j + 1) * cell)), found.buffer) : null)
    })
    resume?.()
  }
  let resume = null

  function clear(keep) {
    clearTimeout(pending)
    resume = null
    if (!keep) growing.clear()
    if (!keep) forget('lawn/')
    for (const [key, mesh] of cells) {
      if (keep?.has(key)) continue
      mesh?.removeFromParent()
      if (keep && keeps()) shelve('lawn/' + key, mesh, () => mesh?.dispose(), mesh)
      else mesh?.dispose()
      cells.delete(key)
    }
  }

  // sliced: a terrain cell arrived during a walk. Then the patches inside their
  // visible radius are planted in short slices too, nearest first, where they
  // otherwise all come in the frame of the cell (?fast=1, see terrain-cells.js).
  const seenBy = patch => Math.max(patch.cuts[0].radius, patch.blades ? patch.blades.cuts[0].radius : 0)
  function update(...where) {
    last = where
    const now = grade().join()
    if (now !== grown) {
      grown = now
      clear()
      sowAll()
    }
    const [x, z, sample, high = true, growth, ready, sliced = false] = where
    const quality = high ? 0 : 1
    const next = new Set()
    const queue = []
    for (const patch of patchesByQuality[quality]) {
      const { cell, cuts } = patch
      const seen = seenBy(patch), radius = seen + MARGIN
      for (let i = Math.floor((x - radius) / cell); i <= Math.floor((x + radius) / cell); i++) {
        for (let j = Math.floor((z - radius) / cell); j <= Math.floor((z + radius) / cell); j++) {
          const dx = Math.max(0, Math.abs((i + 0.5) * cell - x) - cell / 2)
          const dz = Math.max(0, Math.abs((j + 0.5) * cell - z) - cell / 2)
          const d = Math.hypot(dx, dz) - seen
          if (d > MARGIN) continue
          const key = quality + ':' + cell + ':' + i + ':' + j
          next.add(key)
          // Wait for every triangle crossing the patch before committing
          // its seeded pattern. A partial patch must not be cached as empty.
          if (!cells.has(key) && shelved('lawn/' + key)) {
            const mesh = unshelve('lawn/' + key)
            cells.set(key, mesh)
            if (mesh) mesh.isPatch ? mesh.put() : scene.add(mesh)
          }
          if (!cells.has(key) && !growing.has(key) && (!ready || ready(i * cell, j * cell, cell))) {
            queue.push({ i, j, key, d, patch })
          }
        }
      }
    }
    clear(next)
    // Behind the loading screen and for a film ('all') the visible disk is filled before painting. After a jump in sight of the visitor the grass
    // round the feet comes first, the rest follows from near to far, a few milliseconds a picture: all at once took up to 1.2 s (user, 2026-12-31).
    // During a walk only the outer reserve needs replenishing, spread over short idle slices.
    const whole = sliced === 'all' || stays()
    if (whole) queue.sort((a, b) => b.d - a.d)
    else queue.sort((a, b) => (b.d > 0) - (a.d > 0) || (b.d > 0 ? b.d - a.d : b.d + seenBy(b.patch) - a.d - seenBy(a.patch)))
    let first = !sliced
    function grow() {
      resume = null
      const since = performance.now(), deadline = since + (queue.at(-1)?.d <= 0 ? first ? 40 : mobile ? 3 : 5 : 1.5)
      first = false
      let full = false
      while (queue.length) {
        const next = queue.at(-1), { i, j, key, d, patch } = next
        if (card && !apart(next)) {
          if (full = !card.free()) break
          queue.pop()
          plantAll(together(next, queue))
        } else {
          queue.pop()
          cells.set(key, plant(i, j, patch, sample, growth))
        }
        if ((d > 0 || !whole) && performance.now() > deadline) break
      }
      // The card goes on when it has room again, script after the next picture.
      if (queue.length) full ? resume = grow : pending = setTimeout(grow, 0)
      note('lawn', since)
    }
    grow()
  }

  // For a film: patches of which the camera sees no blade cost nothing in its picture.
  function fit(camera) {
    for (const mesh of cells.values()) if (mesh) mesh.visible = !camera || mesh.userData.turf.select(camera) > 0
  }

  // For the speed test: another lawn at once.
  globalThis.regrass = (density, reach) => { asked?.splice(0, 2, density, reach); if (last) update(...last) }
  // When everything that was begun stands: the loading screen waits for it.
  const settled = () => new Promise(done => {
    const look = () => growing.size || resume ? setTimeout(look, 8) : done()
    look()
  })
  return { update, clear, fit, settled, connect(ways) { ({ pieces, foreign } = ways) } }
}
