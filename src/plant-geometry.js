import * as THREE from 'three'
import { mobile } from './device.js'
import { fast } from './fast.js'

// The common renderer reuploads DynamicDrawUsage buffers even when the
// instance list is unchanged. Both backends honour explicit version bumps.
export const plantUsage = THREE.StaticDrawUsage

// Instance poses and colours are fixed by the survey. Reuse the last
// upload when culling picks the same rows in the same order. Key by the
// attribute so growing a batch always fills its new storage. Local row
// offsets can be reassigned when the walker crosses a streaming boundary.
const batches = new WeakMap()
// Writes the matrix m as instance i. three's setMatrixAt() goes through Matrix4.toArray(), which the whole page calls with all kinds
// of arrays; the browser then no longer compiles it for one kind, and the lists of the shrubs took 4 ms of every picture in the film.
export function putMatrix(mesh, i, m) {
  const to = mesh.instanceMatrix.array, e = m.elements, k = 16 * i
  to[k] = e[0]; to[k + 1] = e[1]; to[k + 2] = e[2]; to[k + 3] = e[3]
  to[k + 4] = e[4]; to[k + 5] = e[5]; to[k + 6] = e[6]; to[k + 7] = e[7]
  to[k + 8] = e[8]; to[k + 9] = e[9]; to[k + 10] = e[10]; to[k + 11] = e[11]
  to[k + 12] = e[12]; to[k + 13] = e[13]; to[k + 14] = e[14]; to[k + 15] = e[15]
}

// The same, but each plant keeps its place in the batch for as long as it is in it: who walks on gets a few
// new ones at the rim, and only their places are written. Returns how many places there are to write, with
// the place and the row of each in `slots` and `from`; -1 for a batch that is as it was.
export const slots = [], from = []
let wanted = new Int32Array(1 << 14), rowOf = new Int32Array(1 << 14), turn = 0
export function arrangeInstances(mesh, rows, sourceID) {
  const attr = mesh.instanceMatrix, n = mesh.count
  let batch = batches.get(attr)
  if (!batch) batches.set(attr, batch = { ids: new Uint32Array(attr.count), count: 0 })
  const { ids } = batch, before = Math.max(0, batch.count)
  turn++
  for (let i = 0; i < n; i++) {
    const id = sourceID(rows[i])
    if (id >= wanted.length) {
      const size = 1 << 32 - Math.clz32(id)
      const a = new Int32Array(size), b = new Int32Array(size)
      a.set(wanted); b.set(rowOf)
      wanted = a; rowOf = b
    }
    wanted[id] = turn
    rowOf[id] = i
  }
  let free = 0
  for (let s = 0; s < n; s++) {
    if (s < before && wanted[ids[s]] === turn) wanted[ids[s]] = -turn
    else slots[free++] = s
  }
  if (!free && before === n) return -1
  let k = 0
  for (let i = 0; i < n && k < free; i++) {
    const id = sourceID(rows[i])
    // A row that is in the list twice stands twice, as ever.
    if (wanted[id] !== turn && rowOf[id] === i) continue
    wanted[id] = -turn
    from[k] = rows[i]
    ids[slots[k++]] = id
  }
  batch.count = n
  return k
}

export function sameInstances(mesh, rows, sourceID) {
  const attr = mesh.instanceMatrix
  let batch = batches.get(attr)
  if (!batch) {
    batch = { ids: new Uint32Array(attr.count), count: -1 }
    batches.set(attr, batch)
  }
  let same = batch.count === mesh.count
  for (let i = 0; i < mesh.count; i++) {
    const id = sourceID(rows[i])
    if (batch.ids[i] !== id) {
      batch.ids[i] = id
      same = false
    }
  }
  batch.count = mesh.count
  return same
}

// All instanced batches share these immutable attributes. Cache bounds for
// every LOD before the first upload, including levels not visible at spawn.
function release() { this.array = null }
export function staticPlant(g) {
  if (!mobile) return
  g.computeBoundingBox()
  g.computeBoundingSphere()
  // With ?fast=1 the renderer calls these too, see gpu-release.js.
  if (fast) for (const attr of [g.index, ...Object.values(g.attributes)]) attr.onUpload(release)
}

// Packed Y-up meshes shared by the campus planting and Main Mall oaks.
export function geometry(data, s) {
  const g = new THREE.BufferGeometry()
  const packed = new Int16Array(data, s.p, 3 * s.n)
  const position = new Float32Array(packed.length)
  for (let i = 0; i < packed.length; i++) position[i] = packed[i] / 1024
  g.setAttribute('position', new THREE.BufferAttribute(position, 3))
  g.setAttribute('normal', new THREE.BufferAttribute(new Int8Array(data, s.norm, 3 * s.n), 3, true))
  g.setAttribute('color', new THREE.BufferAttribute(new Uint8Array(data, s.rgb, 3 * s.n), 3, true))
  // r187 WebGPU widens raw Uint16 arrays before selecting the half-float
  // vertex format. Decode once and keep the same UVs.
  const uv = new Uint16Array(data, s.uv, 2 * s.n)
  g.setAttribute('uv', new THREE.BufferAttribute(Float32Array.from(uv, THREE.DataUtils.fromHalfFloat), 2))
  const Index = s.n < 65536 ? Uint16Array : Uint32Array
  g.setIndex(new THREE.BufferAttribute(new Index(data, s.idx, s.count), 1))
  return g
}
