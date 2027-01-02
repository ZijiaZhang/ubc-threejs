import { spanOf } from './far-view.js'
import * as THREE from 'three'
import { pace } from './arrival.js'
import { bedsOn, loadBeds, planted, raised } from './beds.js'
import { MeshoptSimplifier } from 'three/addons/libs/meshopt_simplifier.module.js'
import { json, unpack, texture, letGo } from './assets.js'
import { mobile } from './device.js'
import { features } from './features.js'
import { levels } from './lod.js'
import { fields, restoreMeshes, restoreRows } from './plant-codec.js'
import { arrangeInstances, from, geometry, plantUsage, putMatrix, slots, staticPlant } from './plant-geometry.js'
import { createMallOaks } from './oaks.js'
import { cleared, inGarden, zone } from './nitobe-area.js'
import { toSun } from './leaf-light.js'
import { oldPlants } from './shore-old-plants.js'
import { behindCrest, lookAround } from './shore-crest.js'
import { corners, offer } from './kinds.js'
import { contactSpots, SPOTS } from './contact-spots.js'
import { sameLens, stays } from './film-shelf.js'
import { shrubLeaves } from './leaf-forms.js'

const CELL = 24
const cellKey = (x, z) => x * 65536 + z




export function closeMaterial(s, model, textures, clock) {
  const leaf = s.cut || s.map.includes('leaves') || model.kind === 'shrub'
  const Material = leaf ? THREE.MeshLambertMaterial : THREE.MeshStandardMaterial
  const m = new Material({
    map: textures.get(s.map) ?? null,
    side: THREE.DoubleSide, vertexColors: true, alphaTest: s.cut ? (model.kind === 'tree' ? 0.45 : 0.27) : 0,
  })
  if (leaf) {
    m.userData.foliage = {kind:model.kind, width:model.width, height:model.height}
    if (m.map?.premultiplyAlpha) m.defines = { LEAF_COVERAGE: 1 }
    if (model.kind === 'tree') {
      if (model.name.includes('jacaranda')) m.color.setRGB(0.56, 0.76, 0.81)
      else if (model.name.includes('fir_')) m.color.setRGB(0.63, 0.94, 0.81)
      else m.color.setRGB(0.78, 0.88, 0.78)
    }
  } else {
    m.roughness = 0.9
  }
  return m
}

// The stems of the shrubs without a picture were painted terracotta. Those of real
// ones are grey brown, and dull where the soil splashes on them.
function dullStems(g) {
  const {color,position}=g.attributes, near=(v,to)=>Math.abs(v-to)<.006
  for (let i=0;i<color.count;i++) if (near(color.getX(i),.200) && near(color.getY(i),.094) && near(color.getZ(i),.043)) {
    const k=.55+.45*THREE.MathUtils.smoothstep(position.getY(i),0,.45)
    color.setXYZ(i,.092*k,.078*k,.060*k)
  }
}

// The campus-wide capacity of a species is rarely needed in one view. Keep
// the same limits, but on iOS allocate only when a batch first becomes visible.
export function plantBatch(geometry, material, limit, colored = false) {
  const size = mobile ? 0 : limit
  const mesh = new THREE.InstancedMesh(geometry, material, size)
  mesh.userData.instanceLimit = limit
  mesh.visible = false
  mesh.instanceMatrix.setUsage(plantUsage)
  if (colored) mesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(3 * size), 3)
    .setUsage(plantUsage)
  return mesh
}

export function sizePlantBatch(mesh, count) {
  const limit = mesh.userData.instanceLimit
  mesh.count = Math.min(count, limit)
  mesh.visible = mesh.count > 0
  const size = mesh.instanceMatrix.count
  if (mesh.count <= size) return
  // Keep headroom for turns, double on growth and never shrink while walking.
  // The caller rewrites all active rows. Dispose with the old attributes still
  // attached so Three releases both buffers and their vertex bindings.
  const next = Math.min(limit, Math.max(size * 2, 128, 16 * Math.ceil(mesh.count * 1.5 / 16)))
  if (size) mesh.dispose()
  const dynamic = n => new THREE.InstancedBufferAttribute(new Float32Array(n * next), n)
    .setUsage(plantUsage)
  mesh.instanceMatrix = dynamic(16)
  if (mesh.instanceColor) mesh.instanceColor = dynamic(3)
}

export function batch(group, model, geometry, material, count, card) {
  if (!card) staticPlant(geometry)
  const mesh = plantBatch(geometry, material, count, true)
  if (mobile && card && model.kind==='tree') mesh.layers.enable(2)
  mesh.name = model.name + (card ? ' • distance' : '')
  mesh.castShadow = card ? model.kind === 'tree' : model.kind !== 'herb'
  if (mobile && !card && model.sheet) mesh.castShadow = false
  mesh.receiveShadow = true
  if (!card && mesh.castShadow && material.alphaTest > 0) {
  }
  group.add(mesh)
  return mesh
}

export function billboard(group, model, textures, jacaranda) {
  const { size, sheet } = model
  if (!sheet) return null
  const [span, center] = size
  const g = new THREE.PlaneGeometry(span, span).translate(0, center, 0)
  const m = new THREE.MeshLambertMaterial({
    map: textures.get(sheet), alphaTest: model.kind === 'shrub' ? 0.25 : 0.44, shadowSide: THREE.DoubleSide,
  })
  // The sky that reaches the leaves, as for the near model of the same plant.
  const open = (model.kind === 'tree' ? 1.7 : 1.34) * .64
  m.userData.crown = { open, bark: model.kind === 'tree' }
  if (model.kind === 'tree') m.defines = { BARK: 1 }
  if (sheet === jacaranda.sheet) m.defines.BROAD_CROWN = 1
  // The pictures hold the shade between the leaves as well. Lift them to the
  // green of the near model, or a tree changes its colour on the way to it.
  if (span < 1.8) m.color.setRGB(0.74, 0.94, 0.83)
  else if (span < 3) m.color.setRGB(0.56, 0.73, 0.54)
  else if (model.name.includes('sapling')) m.color.setRGB(1.3, 1.6, 1.9)
  else if (span < 7) m.color.setRGB(0.75, 0.83, 0.74)
  else m.color.setRGB(1.58, 2.1, 1.75)
  const mesh = batch(group, model, g, m, model.kind === 'shrub' ? 6000 : 4500, true)
  // A nearby 3D plant leaves the distant batch. Put its same surveyed
  // transform on the sun-only layer so neither cascade draws its full mesh.
  if (mobile && features.shadows && features.plants) {
    const shadow = plantBatch(g, m, capacity[model.kind])
    shadow.name = model.name + ' • sun'
    shadow.layers.set(1)
    shadow.castShadow = true
    model.shadow = shadow
    group.add(shadow)
  }
  return mesh
}

// At the outer edge of the planting beds, thin out the last few pixels of
// each plant over several metres before releasing the instance.
function fadeAtDistance(material, range, span = 0) {
  material.userData.fade = {range,span}
}

// All tiers share their vertex buffers. Trees keep their entire crown and
// simplify only the wood. The broadleaf shrubs have disconnected, untextured
// leaves so a spatial simplification retains more of their silhouette.
function simplerGeometry(source, kind, textured, full = source.index.count) {
  const index = source.index.array
  const positions = source.attributes.position.array
  const ratio = kind === 'tree' ? 0.17 : kind === 'stone' ? 0.045 : 0.09
  const target = 3 * Math.floor(full / 3 * ratio)
  const [simplified] = kind === 'shrub' && !textured
    ? MeshoptSimplifier.simplifySloppy(index, positions, 3, null, target, 0.08)
    : MeshoptSimplifier.simplify(index, positions, 3, target, kind === 'tree' ? 0.005 : 0.05,
      kind === 'herb' ? ['Prune', 'Permissive'] : [])
  const g = new THREE.BufferGeometry()
  for (const [name, attr] of Object.entries(source.attributes)) g.setAttribute(name, attr)
  g.setIndex(new THREE.BufferAttribute(simplified, 1))
  return g
}

const capacity = { tree: 256, herb: 640, shrub: 768, stone: 48 }
// Main Mall has its own instanced meshes and budget across all distances.
const SHAPED = new URLSearchParams(location.search).get('lowplants') !== '0'
const detailed = { tree: 3250000, herb: 820000, shrub: SHAPED ? 1700000 : 1460000, stone: 300000 }
// Reserve room for the projected cards outside these mesh budgets.
const mobileDetailed = { tree: 284000, herb: 94000, shrub: 116000, stone: 35000 }
const mobileReduced = { tree: 187000, herb: 67000, shrub: 82000, stone: 25000 }
const reduced = { tree: 1080000, herb: 280000, shrub: 520000, stone: 135000 }
const fullRange = { tree: 52, herb: 13, shrub: 20, stone: 38 }
const lowRange = { tree: 32, herb: 8, shrub: 12, stone: 23 }
const meshRange = { tree: 156, shrub: 56, herb: 44, stone: 150 }
const shortMeshRange = { tree: 88, shrub: 34, herb: 27, stone: 95 }
const plantPath = './trees/cells/'

export async function createTrees(scene, renderer, camera) {
  const textures = new Map()
  const [manifest, trunksData, mall, reseat] = await Promise.all([
    json(plantPath+'index.json?v=lean'), unpack(plantPath+'trunks.bin?v=eleven'),
    // The avenue is planted anew too: nothing of the old red oak is fetched.
    zone ? { place(){}, update:()=>false, floor(){}, prepareBark(){}, radii:new Map(), group:new THREE.Group(), trunks:[] } : createMallOaks(scene, renderer, camera), oldPlants(), MeshoptSimplifier.ready, loadBeds(),
  ])
  const { models, trees, count } = manifest
  // The model library precedes the 1.3M planting rows in the desktop export.
  // Keep only reachable transform slots when the ground-cover cells are
  // disabled. Reserving the full desktop layout would include all 1.3M rows.
  const compact = mobile || !features.plants
  const data = compact ? null : new ArrayBuffer(manifest.axes + count * 18)
  const pendingSurfaces = new Map()
  async function loadPack(pack) {
    const input = await unpack(plantPath + pack + '.bin?v=lean')
    const members = models.filter(m => m.pack === pack)
    if (!compact) return restoreMeshes(data, members, input)
    // A pack can contain species not yet visible. Give each surface its own
    // storage so an unused index cannot pin the entire campus model library.
    let start = 0
    for (const m of members) for (const s of m.meshes) {
      const local = { ...s, p:0, norm:s.norm-s.p, uv:s.uv-s.p, rgb:s.rgb-s.p, idx:s.idx-s.p }
      const spec = [{ meshes:[local] }]
      let size = 0, end = start
      for (const [offset, n, components, Type] of fields(spec)) {
        const bytes = n * components * Type.BYTES_PER_ELEMENT
        size = Math.max(size, offset + bytes)
        end += bytes
      }
      const buffer = new ArrayBuffer(size)
      restoreMeshes(buffer, spec, input, start, end-start)
      pendingSurfaces.set(s, { buffer, local })
      start = end
    }
    if (start !== input.byteLength) throw Error('Incomplete vegetation mesh data')
    if (mobile) input.transfer?.(0)
  }
  const requests = new Map()
  function once(key, task) {
    if (!requests.has(key)) requests.set(key, task().catch(error => {
      requests.delete(key)
      throw error
    }))
    return requests.get(key)
  }
  const leaves = new Set(models.filter(m => m.kind === 'tree')
    .flatMap(m => m.meshes.filter(s => s.cut).map(s => s.map)))
  function sampled(map, file) {
    // Several leaf textures have white padding. Store premultiplied sRGB
    // so the transparent pixels can't bleach the generated mip levels.
    map.premultiplyAlpha = leaves.has(file)
    map.colorSpace = map.premultiplyAlpha ? THREE.NoColorSpace : THREE.SRGBColorSpace
    map.flipY = false // the original UVs are in Godot's top-left space
    map.wrapS = map.wrapT = THREE.RepeatWrapping
    map.anisotropy = Math.min(4, renderer.capabilities.getMaxAnisotropy())
    return map
  }
  async function loadTexture(file, priority) {
    const image = manifest.aliases?.[file] ?? file
    const map = await once(image, () => texture('./trees/' + image.replace(/\.png$/, '.webp'), priority))
    letGo(sampled(map, file))
    textures.set(file, map)
  }

  const clock = { value: 0 }
  const herbFade = { value: 0 }, shrubFade = { value: 0 }
  const group = new THREE.Group()
  group.name = 'Campus planting'
  const stain = contactSpots(group), spots = []
  const jacaranda = models.find(m => m.name.includes('jacaranda'))
  for (const model of models) {
    model.near = []
    model.mid = []
    model.leaves = []
    model.full = []
    model.trimmed = []
    model.cards = []
  }
  async function prepareMesh(model) {
    const split = MeshoptSimplifier.supported
    const limit = capacity[model.kind]
    await Promise.all([
      once(model.pack, () => loadPack(model.pack)),
      ...model.meshes.filter(s => s.map).map(s => loadTexture(s.map, 0)),
    ])
    model.cost = model.midCost = 0
    for (const s of model.meshes) {
      const { buffer, local } = compact ? pendingSurfaces.get(s) : { buffer:data, local:s }
      let g = geometry(buffer, local), middle = null
      if (model.kind === 'shrub' && !s.map) {
        dullStems(g)
        // The leaves with their outline, and for the middle distance a part of them, larger, in place of shards.
        if (SHAPED) { middle = shrubLeaves(g, simplerGeometry(g, 'shrub', false, s.full ?? s.count).index.count); if (!mobile) g = shrubLeaves(g) ?? g }
      }
      pendingSurfaces.delete(s)
      const material = closeMaterial(s, model, textures, clock)
      if (model.kind === 'herb') fadeAtDistance(material, herbFade)
      const mesh = batch(group, model, g, material, limit, false)
      // Trees with leaner bark switch where the full models did.
      const full = middle && !mobile ? g.index.count : s.full ?? s.count
      model.cost += full / 3
      if (split && model.kind === 'tree' && s.cut) {
        model.leaves.push(mesh)
        model.midCost += full / 3
      } else {
        model.near.push(mesh)
        if (split) {
          const simple = middle ?? simplerGeometry(g, model.kind, !!s.map, full)
          const mid = batch(group, model, simple, material, limit, false)
          mid.name += ' • mid'
          model.mid.push(mid)
          model.midCost += simple.index.count / 3
        }
      }
    }
  }
  async function prepareCard(model) {
    await loadTexture(model.sheet, 1)
    model.far = billboard(group, model, textures, jacaranda)
    if (model.kind === 'shrub' && model.far) fadeAtDistance(model.far.material, shrubFade, model.size[0])
  }
  // With ?fast=1, see kinds.js: the surfaces of a model and its card before they
  // are loaded, with empty pictures of the same sort. One that is loaded stands
  // in the scene, seen or not. The list names one model for all that look alike
  // to a shader: plantLook() in tools/shader-kinds.mjs knows what decides that
  // in closeMaterial() and billboard().
  const nowhere = { add() {} }, empty = { get: file => textures.get(file) ?? (file ? sampled(new THREE.Texture(), file) : undefined) }
  const surface = { position:'f32x3', normal:'i8x3n', color:'u8x3n', uv:'f32x2' }
  offer('plant', name => {
    const model = models.find(m => m.name === name), list = []
    if (!model || model.kind === 'tree' && !kept.has(model)) return list
    if ((features.plants || model.kind === 'stone') && !model.near.length && !model.leaves.length) for (const s of model.meshes) {
      const material = closeMaterial(s, model, empty, clock)
      if (model.kind === 'herb') fadeAtDistance(material, herbFade)
      list.push(batch(nowhere, model, corners(surface), material, 1, false))
    }
    if (model.sheet && !model.far) {
      const own = {...model}, far = billboard(nowhere, own, empty, jacaranda)
      if (model.kind === 'shrub') fadeAtDistance(far.material, shrubFade, model.size[0])
      list.push(far)
      if (own.shadow) list.push(own.shadow)
    }
    return list
  }, {once:true})
  scene.add(group)

  let layout, rows, types, roots, axes, ranks, lodScale, ids
  function allocate(n) {
    layout = compact ? {species:0, roots:n, axes:13*n, count} : manifest
    rows = compact ? new ArrayBuffer(31*n) : data
    types = new Uint8Array(rows, layout.species, n)
    roots = new Float32Array(rows, layout.roots, 3*n)
    axes = new Int16Array(rows, layout.axes, 9*n)
    ranks = new Float32Array(n)
    const scales = new Float32Array(n)
    if (lodScale) scales.set(lodScale.subarray(0, trees))
    lodScale = scales
    const trunks = restoreRows(rows, layout, trunksData)
    reseat(trunks, roots)
    if (compact) {
      ids = new Uint32Array(n)
      ids.set(trunks)
    }
  }
  allocate(compact ? Math.ceil(trees / 16384)*16384 : count)
  const sourceID = i => compact ? ids[i] : i
  mall.place(roots)
  const radius2 = new Float32Array(trees)
  const crownRadius = new Float32Array(trees)
  const crownHeight = new Float32Array(trees)
  let collisionReach = 1
  const modelAt = i => models[types[i] & 127]
  const beds = new Map()
  const herbs = new Map()
  const trunks = new Map()
  // Old trees that gave way to new ones ask for no mesh, no picture and no shader.
  const remains = new Uint8Array(trees), kept = new Map()
  // stands: what settle() found out about this plant before.
  function register(i, stands) {
    const x = roots[3 * i], z = roots[3 * i + 2]
    if (i < trees ? cleared(x, z) && (types[i] !== 127 || zone) : !(stands ?? (!inGarden(x, z) && planted(i, modelAt(i).kind, types, axes, roots, x, z)))) return
    const key = cellKey(Math.floor(x / CELL), Math.floor(z / CELL))
    const grid = i < trees ? trunks : modelAt(i).kind === 'herb' ? herbs : beds
    if (!grid.has(key)) grid.set(key, [])
    // Rocks and shrubs share render bins but arrive in separate downloads.
    // Preserve the original tie-break order for the triangle budget.
    const bin = grid.get(key)
    if (!bin.length || sourceID(bin[bin.length-1]) < sourceID(i)) bin.push(i)
    else bin.splice(bin.findIndex(id => sourceID(id) > sourceID(i)), 0, i)
    if (i < trees) {
      if (!remains[i]) kept.set(modelAt(i), (kept.get(modelAt(i)) ?? 0) + 1)
      remains[i] = 1
      const oakRadius = mall.radii.get(i)
      // tools/trees.py reserves code 127 for the separate avenue renderer.
      // Reject a stale manifest before any street tree can be drawn twice.
      if ((types[i] === 127) !== (oakRadius !== undefined)) throw Error('Main Mall tree locations do not match the vegetation data')
      if (oakRadius !== undefined) {
        radius2[i] = (0.23 + oakRadius) ** 2
        collisionReach = Math.max(collisionReach, 0.23 + oakRadius)
        return
      }
      const model = modelAt(i), name = model.name
      const radius = name.includes('jacaranda') ? 0.64 : name.includes('Oak') ? 0.52 :
        name.includes('fir_tree') ? 0.245 : name.includes('sapling') ? 0.12 : 0.067
      const scale = Math.hypot(axes[i * 9], axes[i * 9 + 6]) / 2048
      radius2[i] = (0.23 + THREE.MathUtils.clamp(radius * scale, 0.048, 0.74)) ** 2
      // Weight distance by projected crown size. A large street tree can
      // dominate the view well beyond a group of nearby saplings.
      const heightScale = Math.abs(axes[i * 9 + 4]) / 2048
      crownRadius[i] = scale * (model.width ?? 15) * 0.54
      crownHeight[i] = heightScale * (model.height ?? 19)
      const area = 2 * crownRadius[i] * crownHeight[i]
      lodScale[i] = THREE.MathUtils.clamp((100 / area) ** 0.25, 0.65, 1.5)
    } else if (modelAt(i).kind === 'shrub') {
      // Match the shader fade, letting shorter shrubs retire sooner.
      const k = i * 9
      const scale = Math.max(Math.hypot(axes[k], axes[k+3], axes[k+6]),
        Math.hypot(axes[k+1], axes[k+4], axes[k+7])) / 2048
      lodScale[i] = THREE.MathUtils.clamp(modelAt(i).size[0] * scale * 0.62, 0.56, 1)
    }
  }
  for (let i = 0; i < trees; i++) register(i)

  // Rebuild only when crossing a cell boundary. Keep the previous neighbourhood
  // usable during downloads, then replace all three transform arrays together.
  let resident = []
  // The rows of one cell with everything the beds make of its plants. That takes longer than all else here, and a cell stays for many
  // crossings: it is worked out once, a cell at a time between two pictures.
  const settled = new Map()
  function settle(buffer) {
    const n = buffer.byteLength/35, room = Math.ceil(n/4)*4, own = {species:0, roots:room, axes:13*room, count}, rows = new ArrayBuffer(31*room)
    const cell = {n, ids:restoreRows(rows, own, buffer, 0), types:new Uint8Array(rows, 0, n), roots:new Float32Array(rows, room, 3*n), axes:new Int16Array(rows, 13*room, 9*n), stands:new Uint8Array(n), up:[]}
    reseat(cell.ids, cell.roots, 0)
    for (let i = 0; i < n; i++) {
      const x = cell.roots[3*i], z = cell.roots[3*i+2]
      raised.delete(i)
      cell.stands[i] = !inGarden(x, z) && planted(i, models[cell.types[i] & 127].kind, cell.types, cell.axes, cell.roots, x, z) ? 1 : 0
      if (raised.has(i)) cell.up.push(i)
    }
    return cell
  }
  async function replaceCells(next) {
    if (next.length === resident.length && next.every((c,i) => c === resident[i])) return
    const buffers = await Promise.all(next.map(cell => requests.get(cell.name)))
    const work = pace('tile')
    for (const [k, buffer] of buffers.entries()) if (!settled.has(next[k])) {
      const turn = work.turn()
      if (turn) await turn
      settled.set(next[k], settle(buffer))
    }
    for (const cell of resident) if (!next.includes(cell)) {requests.delete(cell.name);settled.delete(cell)}
    resident = next
    const n = trees + buffers.reduce((sum,b) => sum + b.byteLength/35, 0)
    if (n > types.length) allocate(Math.ceil(n/16384)*16384)
    lodScale.fill(0, trees, n)
    beds.clear()
    herbs.clear()
    let first = trees
    raised.clear()
    for (const place of next) {
      const cell = settled.get(place)
      types.set(cell.types, first)
      roots.set(cell.roots, 3*first)
      axes.set(cell.axes, 9*first)
      ids.set(cell.ids, first)
      for (const i of cell.up) raised.add(first + i)
      for (let i = 0; i < cell.n; i++) register(first++, cell.stands[i])
    }
  }

  // The next request starts after 8 m of walking. Keep enough extra room
  // for adjacent model tiers, the spawn search and a delayed response.
  const margin = 32
  async function prepare(point, high, early = false) {
    if (early && compact) return
    const {x, z} = point
    const reach = high ? meshRange : shortMeshRange
    const treeRadius = spanOf(high,780,580) + margin
    const shrubRadius = (high ? 185 : 122) + margin
    const close = new Set(), cards = new Set(), cells = []
    for (let i = 0; i < trees; i++) {
      if (types[i] === 127 || !remains[i]) continue
      const d2 = (x - roots[3*i]) ** 2 + (z - roots[3*i+2]) ** 2
      if (d2 > treeRadius * treeRadius) continue
      cards.add(modelAt(i))
      if (features.plants && d2 <= (reach.tree + 7 + margin) ** 2) close.add(modelAt(i))
    }
    for (const cell of manifest.cells) {
      // The tree and shrub cards use the same surveyed roots as the meshes.
      // Herbs have no card, and stones must keep their original geometry.
      if (!features.plants && cell.kind === 'herb') continue
      const d = Math.hypot(Math.max(cell.x0-x, x-cell.x1, 0), Math.max(cell.z0-z, z-cell.z1, 0))
      const radius = reach[cell.kind] + 3 + margin
      if (d > (cell.kind === 'shrub' || bedsOn && cell.kind === 'herb' ? shrubRadius : radius)) continue
      for (const type of bedsOn && cell.kind === 'herb' ? [...cell.types,29,30,31] : cell.types) {
        if (d <= radius && (features.plants || cell.kind === 'stone')) close.add(models[type])
        if (models[type].sheet) cards.add(models[type])
      }
      if (compact) {
        cells.push(cell)
        once(cell.name, () => unpack(plantPath + cell.name + '.bin?v=level5', d > radius ? 1 : 0))
      } else if (!cell.loaded) cells.push(once(cell.name, async () => {
        const input = await unpack(plantPath + cell.name + '.bin?v=level5', d > radius ? 1 : 0)
        const original = restoreRows(data, manifest, input)
        reseat(original, roots)
        for (const id of original) register(id)
        cell.loaded = true
      }))
    }
    await Promise.all([
      ...(compact ? [replaceCells(cells)] : cells),
      ...Array.from(close, m => once(m, () => prepareMesh(m))),
      ...Array.from(cards, m => once(m.sheet + ':card', () => prepareCard(m))),
    ])
    // What has just arrived is shown at once, also to a visitor who stands still: after a fast flight all shrubs were missing until the next step.
    last.x = Infinity
  }

  const api = {}
  function blocked(x, z) {
    if (api.also?.(x, z)) return true
    for (let a = Math.floor((x - collisionReach) / CELL); a <= Math.floor((x + collisionReach) / CELL); a++) {
      for (let b = Math.floor((z - collisionReach) / CELL); b <= Math.floor((z + collisionReach) / CELL); b++) {
        const list = trunks.get(cellKey(a, b))
        if (list) for (const i of list) {
          if ((x - roots[3 * i]) ** 2 + (z - roots[3 * i + 2]) ** 2 < radius2[i]) return true
        }
      }
    }
    return false
  }

  const pose = new THREE.Matrix4(), tint = new THREE.Color()
  function upload(mesh, indices) {
    sizePlantBatch(mesh, indices.length)
    if (!mesh.visible) return
    const fresh = arrangeInstances(mesh, indices, sourceID)
    if (fresh < 0) return
    let low = Infinity, high = -1
    for (let at = 0; at < fresh; at++) {
      const j = slots[at], i = from[at]
      if (j < low) low = j
      if (j > high) high = j
      const k = i * 9, x = roots[3 * i], z = roots[3 * i + 2]
      pose.set(
        axes[k] / 2048, axes[k + 1] / 2048, axes[k + 2] / 2048, x,
        axes[k + 3] / 2048, axes[k + 4] / 2048, axes[k + 5] / 2048, roots[3 * i + 1],
        axes[k + 6] / 2048, axes[k + 7] / 2048, axes[k + 8] / 2048, z,
        0, 0, 0, 1)
      putMatrix(mesh, j, pose)
      if (!mesh.instanceColor) continue
      // No two plants are alike, and one in eight is olive. A near model and its
      // far picture take the same colour.
      const own = Math.abs(Math.sin(x * 12.99 + z * 78.23) * 43758.55) % 1
      const shade = 0.74 + 0.36 * own, olive = own * 7.3 % 1 > 0.875
      const warmth = 0.11 * Math.cos(x * 7.1 + z * 5.7)
      if (types[i] & 128) tint.setRGB(1, 0.145, 0.09)
      else tint.setRGB((shade + warmth) * (olive ? 1.08 : 1), shade, (shade - warmth) * (olive ? 0.8 : 1))
      mesh.setColorAt(j, tint)
    }
    for (const attr of [mesh.instanceMatrix, mesh.instanceColor]) {
      if (!attr) continue
      if (high < 0) continue
      // A batch nobody has drawn since it last changed keeps what it still has to send.
      if (attr.updateRanges.length > 7) {
        attr.clearUpdateRanges()
        attr.addUpdateRange(0, mesh.count * attr.itemSize)
      } else attr.addUpdateRange(low * attr.itemSize, (high - low + 1) * attr.itemSize)
      attr.needsUpdate = true
    }
    mesh.computeBoundingSphere()
  }

  const last = new THREE.Vector3(Infinity, 0, 0)
  const look = new THREE.Vector3(), lastLook = new THREE.Vector3()
  const sunlight = scene.children.find(o => o.isSunLight)?.position
  const shadow = new THREE.Vector2(), lastShadow = new THREE.Vector2()
  const street = models.filter(m => m.kind === 'tree')
  const understorey = models.filter(m => m.kind === 'shrub' || m.kind === 'stone')
  const groundCover = models.filter(m => m.kind === 'herb')
  const previous = new Map([[trunks, new Map()], [beds, new Map()], [herbs, new Map()]])
  let previousQuality, previousLens, previousDetail, previousCrest, since = 0

  function update(position, high) {
    if (sunlight) toSun.copy(sunlight).normalize()
    if (sunlight) shadow.set(-sunlight.x, -sunlight.z).divideScalar(Math.max(0.1, sunlight.y))
    const crest = lookAround(position, shadow)
    const mallDirty = mall.update(position, high)
    clock.value = performance.now() * 0.001
    // Only horizontal coverage matters while walking. Looking up or down
    // must not turn the trees at the edge of the road into flat cards.
    camera.getWorldDirection(look)
    look.y = 0
    look.normalize()
    const lens = camera.projectionMatrix.elements[0]
    const moved = previousQuality !== high || previousDetail!==levels || previousCrest !== crest ||
      last.distanceToSquared(position) >= (stays() ? 7 : last.distanceToSquared(position) / (performance.now() - since) ** 2 > 2e-4 ? 9 : 1.44)
    // A film goes faster than a walk, and what is near changes 3 m late at most.
    if (!moved && lastLook.dot(look) > (stays() ? 0.991 : 0.996) && sameLens(previousLens, lens) && lastShadow.equals(shadow)) return mallDirty
    previousQuality = high
    previousDetail = levels
    previousCrest = crest
    previousLens = lens
    if (moved) { last.copy(position); since = performance.now() }
    lastLook.copy(look)
    lastShadow.copy(shadow)
    // Compare preset distances with one baseline. Switching to the shorter
    // view must not increase the near-model allowance for the same preset.
    const full = high || !!levels
    const budget = { ...(mobile ? full ? mobileDetailed : mobileReduced : full ? detailed : reduced) }
    // Trees and shrubs have distant silhouettes. Herbs and stones have
    // no card representation, so keep their original minimum coverage.
    const close = full ? fullRange : lowRange
    if (levels) for (const kind of Object.keys(budget)) {
      const cards=kind==='tree'||kind==='shrub'
      const ratio=levels[kind]/close[kind]
      const scale=ratio>1 ? 1+Math.min(mobile?7:1.5,(ratio-1)*(mobile?5.5:1.36))
        : cards ? Math.max(.32,ratio*ratio) : 1
      budget[kind]=Math.round(budget[kind]*scale)
    }
    const ranges = high ? meshRange : shortMeshRange
    herbFade.value = ranges.herb
    shrubFade.value = high ? 185 : 122
    const sin = 1 / Math.hypot(1, lens), cos = lens * sin
    let dirty = false

    // Signed distance to the nearer side of the horizontal view cone.
    function edge(dx, dz) {
      return Math.abs(dx * look.z - dz * look.x) * cos - (dx * look.x + dz * look.z) * sin
    }

    function refresh(grid, range, prototypes) {
      const treesOnly = grid === trunks
      const candidates = []
      if (grid === beds) spots.length = 0
      const active = new Map(), old = previous.get(grid)
      const coverage = { shrub: 0, stone: 0, herb: 0 }
      const hold = treesOnly ? 7 : 3
      let changed = moved || grid === beds
      for (const m of prototypes) m.full.length = m.trimmed.length = m.cards.length = 0
      for (let a = Math.floor((position.x - range) / CELL); a <= (position.x + range) / CELL; a++) {
        for (let b = Math.floor((position.z - range) / CELL); b <= (position.z + range) / CELL; b++) {
          const list = grid.get(cellKey(a, b))
          if (!list) continue
          for (const i of list) {
            if (treesOnly && mall.radii.has(i)) continue
            const dx = roots[3 * i] - position.x, dz = roots[3 * i + 2] - position.z
            const dist2 = dx * dx + dz * dz
            if (dist2 > range * range) continue
            const m = modelAt(i), d = Math.sqrt(dist2)
            const retained = old.has(sourceID(i))
            if (!m.near.length || d > ranges[m.kind] + (retained ? hold : 0)) {
              // Keep the near surroundings for reflections. Distant shrubs
              // need only a generous guard band around the visible path.
              if (m.far && (treesOnly || d <= range * lodScale[i] &&
                (mobile ? edge(dx, dz) < 3 + .16 * d : d < 70 || edge(dx, dz) < 0.30 * d))) m.cards.push(i)
              continue
            }
            let priority = d
            if (treesOnly) {
              // Behind the crest of the cliff a tree only has to cast its shadow. The
              // wood in front hides the rest of a crown that stands half over it.
              const seen = d > 60 ? .6 : 1
              if (behindCrest(roots[3 * i], roots[3 * i + 2], roots[3 * i + 1] + seen * crownHeight[i], crownRadius[i])) {
                m.cards.push(i)
                continue
              }
              priority *= lodScale[i]
              const outside = edge(dx, dz) - crownRadius[i]
              // The sun-facing card keeps casting from behind the walker.
              // Protect the crown itself and one turn's worth of motion.
              if (mobile) {
                if (outside > 1.3 + d * (retained ? .17 : .12)) {
                  m.cards.push(i)
                  continue
                }
                priority += Math.max(0, outside) * 3
              } else if (d > (high ? 29 : 21) && outside > d * (retained ? 0.25 : 0.16)) {
                const h = crownHeight[i] * 0.72
                const sx = dx + h * shadow.x, sz = dz + h * shadow.y
                if (sx*sx + sz*sz > 72*72 || edge(sx, sz) > crownRadius[i]) {
                  m.cards.push(i)
                  continue
                }
                priority += 24
              } else priority += Math.max(0, outside) * 2.4
            } else {
              // Reserve the mesh budget for plants ahead, with extra space
              // beside the walker for nearby shadows and camera turns.
              const outside = edge(dx, dz) - 1
              const cull = mobile ? outside > 1.6 + d * (retained ? .17 : .12) :
                d > 9 && outside > 3 + d * (retained ? 0.26 : 0.16)
              if (cull) {
                if (m.far) m.cards.push(i)
                continue
              }
              // A stable variation keeps a whole bed from switching at once.
              priority = d * (0.92 + 0.16 * ((sourceID(i) * 37) % 101) / 100) + Math.max(0, outside)
              coverage[m.kind] += m.midCost
            }
            if (m.kind === 'shrub' && d < SPOTS && !raised.has(i)) {
              const k = 9 * i
              spots.push({ key: sourceID(i), x: roots[3*i], y: roots[3*i+1], z: roots[3*i+2],
                size: Math.hypot(axes[k], axes[k+3], axes[k+6]) / 2048 * m.size[0] * .72, turn: axes[k] })
            }
            ranks[i] = priority - (retained ? hold : 0)
            candidates.push(i)
          }
        }
      }
      candidates.sort((a, b) => ranks[a] - ranks[b])
      // In dense gardens, protect the middle tier from a handful of very
      // detailed plants using the entire budget before the rest of the bed.
      for (const kind of Object.keys(coverage)) {
        const reserve = mobile && kind !== 'shrub' ? .8 : .65
        coverage[kind] = budget[kind] - Math.min(budget[kind] * reserve, coverage[kind])
      }
      for (const i of candidates) {
        const m = modelAt(i), lastTier = old.get(sourceID(i))
        const limit = (levels?.[m.kind]??close[m.kind]) + (lastTier === 2 ? (treesOnly ? 5 : 2) : 0)
        const mid = m.mid.length && (m.cost > budget[m.kind] ||
          (!treesOnly && m.cost - m.midCost > coverage[m.kind]) ||
          (roots[i*3] - position.x) ** 2 + (roots[i*3+2] - position.z) ** 2 > limit * limit)
        const cost = mid ? m.midCost : m.cost
        if (cost <= budget[m.kind] && m.full.length + m.trimmed.length < capacity[m.kind]) {
          budget[m.kind] -= cost
          if (!treesOnly && !mid) coverage[m.kind] -= m.cost - m.midCost
          const tier = mid ? 1 : 2
          if (mid) m.trimmed.push(i)
          else m.full.push(i)
          active.set(sourceID(i), tier)
          if (tier !== lastTier) {
            changed = true
            if (m.near[0].castShadow || (m.shadow && !lastTier)) dirty = true
          }
        } else if (m.far) m.cards.push(i)
      }
      for (const i of old.keys()) {
        if (!active.has(i)) {
          changed = true
          // Old IDs can already be outside the compact row buffer.
          if (grid !== herbs) dirty = true
        }
      }
      previous.set(grid, active)
      if (!changed) return
      for (const m of prototypes) {
        for (const mesh of m.near) upload(mesh, m.full)
        for (const mesh of m.mid) upload(mesh, m.trimmed)
        if (m.leaves.length || m.shadow) {
          const all = m.full.concat(m.trimmed)
          for (const mesh of m.leaves) upload(mesh, all)
          if (m.shadow) upload(m.shadow, all)
        }
        if (m.far) upload(m.far, m.cards)
      }
    }
    refresh(trunks, spanOf(high,780,580), street)
    refresh(beds, shrubFade.value, understorey)
    stain(spots, position)
    if (features.plants) refresh(herbs, ranges.herb, groundCover)
    return dirty || mallDirty
  }
  return Object.assign(api, { prepare, update, blocked, mall })
}
