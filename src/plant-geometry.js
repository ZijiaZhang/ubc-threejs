import * as THREE from 'three'
import { mobile } from './device.js'
import { gpuMode } from './gpu-mode.js'
import { fast } from './fast.js'

// The common renderer reuploads DynamicDrawUsage buffers even when the
// instance list is unchanged. Both backends honour explicit version bumps.
export const plantUsage = gpuMode ? THREE.StaticDrawUsage : THREE.DynamicDrawUsage

// Instance poses and colours are fixed by the survey. Reuse the last
// upload when culling picks the same rows in the same order. Key by the
// attribute so growing a batch always fills its new storage. Local row
// offsets can be reassigned when the walker crosses a streaming boundary.
const batches = new WeakMap()
export function sameInstances(mesh, rows, sourceID) {
  if (!mobile && !gpuMode) return false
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
  // With ?fast=1 the node renderers call these too, see gpu-release.js.
  if (!gpuMode || fast) for (const attr of [g.index, ...Object.values(g.attributes)]) attr.onUpload(release)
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
  // vertex format. Decode once and give both comparison backends the same UVs.
  const uv = new Uint16Array(data, s.uv, 2 * s.n)
  g.setAttribute('uv', gpuMode
    ? new THREE.BufferAttribute(Float32Array.from(uv, THREE.DataUtils.fromHalfFloat), 2)
    : new THREE.Float16BufferAttribute(uv, 2))
  const Index = s.n < 65536 ? Uint16Array : Uint32Array
  g.setIndex(new THREE.BufferAttribute(new Index(data, s.idx, s.count), 1))
  return g
}
