import * as THREE from 'three'
import { unpack } from './assets.js'
import { mobile } from './device.js'
import { openBase } from './open-ground.js'
import { shoreOn, shoreLoad } from './shore-files.js'
import { offer, standIn } from './kinds.js'

const WIDTH = 256, STEP = 8, N = WIDTH / STEP
// Shared corners, 4 m centres, then one material per triangle clockwise.
const U = [0, .5, .5, 5 / 6, .5, 1 / 6]
const V = [0, .5, 1 / 6, .5, 5 / 6, .5]

function cornerMean(q, k, w) {
  return Math.round((q[k] + q[k + 1] + q[k + w] + q[k + w + 1]) / 4)
}

// Offline sampler. Rasterize the source triangles onto a single shared
// lattice, with a separate surface sample at each coarse triangle's centre.
// This also keeps both sides of a boundary on exactly the same elevation.
export function packBase(names, original) {
  const sectors = names.map(name => name.split('_').slice(1).map(Number))
  const cols = sectors.map(([i]) => i), rows = sectors.map(([, j]) => j)
  const left = Math.min(...cols), top = Math.max(...rows)
  const nx = Math.max(...cols) - left + 1, nz = top - Math.min(...rows) + 1
  const ox = (left - 5) * WIDTH, oz = (12 - top) * WIDTH
  const w = nx * N + 1, h = nz * N + 1, size = w * h
  const grid = new Float32Array(2 * size).fill(NaN)
  const data = new Uint8Array(4 + size * 8)
  data.set([left, top, nx, nz])
  const kinds = data.subarray(4 + size * 4)
  kinds.fill(255)

  for (const name of names) {
    const { xyz, index, finish, paint } = original(name)
    for (let t = 0; t < index.length - paint; t += 3) {
      const kind = finish[2 * index[t]]
      if (kind === 20) continue // vertical paving returns
      const a = 3 * index[t], b = 3 * index[t + 1], c = 3 * index[t + 2]
      const x = (xyz[a] - ox) / STEP, z = (xyz[a + 2] - oz) / STEP
      const ux = (xyz[b] - xyz[a]) / STEP, uz = (xyz[b + 2] - xyz[a + 2]) / STEP
      const vx = (xyz[c] - xyz[a]) / STEP, vz = (xyz[c + 2] - xyz[a + 2]) / STEP
      const det = ux * vz - uz * vx
      if (Math.abs(det) < 1e-12) continue
      const x0 = x + Math.min(0, ux, vx), x1 = x + Math.max(0, ux, vx)
      const z0 = z + Math.min(0, uz, vz), z1 = z + Math.max(0, uz, vz)
      for (let layer = 0; layer < U.length; layer++) {
        const fx = U[layer], fz = V[layer]
        const firstX = Math.max(0, Math.ceil(x0 - fx - 1e-6))
        const lastX = Math.min(w - 1, Math.floor(x1 - fx + 1e-6))
        if (firstX > lastX) continue
        const firstZ = Math.max(0, Math.ceil(z0 - fz - 1e-6))
        const lastZ = Math.min(h - 1, Math.floor(z1 - fz + 1e-6))
        for (let j = firstZ; j <= lastZ; j++) {
          for (let i = firstX; i <= lastX; i++) {
            const dx = i + fx - x, dz = j + fz - z
            const u = (dx * vz - dz * vx) / det
            const v = (dz * ux - dx * uz) / det
            if (u < -1e-5 || v < -1e-5 || u + v > 1.00001) continue
            const k = j * w + i
            if (layer >= 2) kinds[(layer - 2) * size + k] = kind
            else grid[layer * size + k] = xyz[a + 1] * (1 - u - v) + xyz[b + 1] * u + xyz[c + 1] * v
          }
        }
      }
    }
  }

  // Bridge small gaps between independently compressed survey patches.
  const q = new Int16Array(size)
  for (let k = 0; k < size; k++) {
    if (!Number.isFinite(grid[k])) {
      let sum = 0, count = 0
      for (const p of [k - w, k + w, k - 1, k + 1]) {
        if (p >= 0 && p < size && Math.abs(p % w - k % w) <= 1 && Number.isFinite(grid[p])) {
          sum += grid[p]
          count++
        }
      }
      grid[k] = count ? sum / count : 0
    }
    let fallback = 0
    for (let i = k; i < kinds.length; i += size) if (kinds[i] !== 255) fallback = kinds[i]
    for (let i = k; i < kinds.length; i += size) if (kinds[i] === 255) kinds[i] = fallback

    // 5 mm height units. A planar slope has a zero second difference.
    q[k] = Math.round(grid[k] * 200)
    const residual = q[k] - (q[k - 1] || 0) - (q[k - w] || 0) + (q[k - w - 1] || 0)
    const d = (residual << 16) >> 16
    const code = (d << 1) ^ (d >> 31)
    data[4 + k] = code
    data[4 + size + k] = code >>> 8
  }
  // On flat ground the centre is well predicted by the four corners.
  for (let k = 0; k < size; k++) {
    if (!Number.isFinite(grid[size + k]) || k + w >= size || k % w === w - 1) continue
    const d = Math.round(grid[size + k] * 200) - cornerMean(q, k, w)
    const code = (d << 1) ^ (d >> 31)
    data[4 + 2 * size + k] = code
    data[4 + 3 * size + k] = code >>> 8
  }
  return data
}

function releaseArray() { this.array = null }

// Both terrain meshes are static, with vertices already in world space.
// The usual sphere extends far above and below a flat sector. Also check
// its actual extents against each camera, including the reflected view.
function intersectsTerrain(frustum) {
  const { boundingSphere, boundingBox } = this.geometry
  return frustum.intersectsSphere(boundingSphere) && frustum.intersectsBox(boundingBox)
}

export function boundTerrain(mesh) {
  mesh.geometry.computeBoundingBox()
  mesh.geometry.boundingBox.expandByScalar(.05)
  mesh.intersectsFrustum = intersectsTerrain
}

// The 8 m grid of the campus with the new shore in it.
function base() {
  const old = () => unpack('./ground/cells/base.bin')
  return shoreOn ? shoreLoad('ground/base.bin', 0).catch(old) : old()
}

export async function createFallback(scene, material) {
  const data = new Uint8Array(await base())
  const [left, top, nx, nz] = data
  const ox = (left - 5) * WIDTH, oz = (12 - top) * WIDTH
  const w = nx * N + 1, h = nz * N + 1, size = w * h
  if (data.length !== 4 + size * 8) throw new Error('Invalid terrain base grid')
  const q = new Int16Array(2 * size)
  for (let k = 0; k < size; k++) {
    const code = data[4 + k] | data[4 + size + k] << 8
    q[k] = ((code >>> 1) ^ -(code & 1)) + (q[k - 1] || 0) + (q[k - w] || 0) - (q[k - w - 1] || 0)
  }
  for (let k = 0; k < size; k++) {
    const code = data[4 + 2 * size + k] | data[4 + 3 * size + k] << 8
    q[size + k] = ((code >>> 1) ^ -(code & 1)) + cornerMean(q, k, w)
  }
  // The residual height planes have already been decoded into q. A view
  // into the packet would retain them for the lifetime of the scene.
  const kinds = mobile ? data.slice(4 + size * 4) : data.subarray(4 + size * 4)
  material = await material
  const surface = material.clone()
  surface.groundInputs = material.groundInputs
  surface.onBeforeCompile = material.onBeforeCompile
  surface.onBeforeRender = material.onBeforeRender
  surface.polygonOffset = true
  surface.polygonOffsetFactor = 1
  surface.polygonOffsetUnits = 80
  offer('base', () => [standIn('Base', surface, {position:'f32x3',normal:'i8x3n',finish:'u8x2'})])

  // Reuse a sector's worth of scratch space. Split shared vertices only
  // where neighbouring triangles need different ground materials.
  const side = N + 3, max = (N + 2) ** 2 * 12
  const slot = new Uint16Array(2 * side * side * 20)
  const xyz = new Float32Array(max * 3), ns = new Int8Array(max * 3)
  const finish = new Uint8Array(max * 2)
  function build(tile) {
    // Extend one cell under neighbouring detailed meshes to close the seam
    // during streaming. Depth bias keeps the full survey visible above it.
    const x0 = Math.max(0, tile.i * N - 1), x1 = Math.min(w - 1, (tile.i + 1) * N + 1)
    const z0 = Math.max(0, tile.j * N - 1), z1 = Math.min(h - 1, (tile.j + 1) * N + 1)
    const indices = new Uint16Array((x1 - x0) * (z1 - z0) * 12)
    slot.fill(0)
    let n = 0, corner = 0
    function vertex(i, j, kind, centre = false) {
      const address = (i - x0 + (j - z0) * side + (centre ? side * side : 0)) * 20 + kind
      if (slot[address]) {
        indices[corner++] = slot[address] - 1
        return
      }
      indices[corner++] = n
      slot[address] = n + 1
      const k = i + j * w
      xyz[n * 3] = ox + (centre ? i + .5 : i) * STEP
      xyz[n * 3 + 1] = q[centre ? k + size : k] / 200 - .4
      xyz[n * 3 + 2] = oz + (centre ? j + .5 : j) * STEP
      const dx = centre ? q[k] + q[k + w] - q[k + 1] - q[k + w + 1]
        : q[i ? k - 1 : k] - q[i < w - 1 ? k + 1 : k]
      const dz = centre ? q[k] + q[k + 1] - q[k + w] - q[k + w + 1]
        : q[j ? k - w : k] - q[j < h - 1 ? k + w : k]
      const dy = 400 * STEP, scale = 127 / Math.sqrt(dx * dx + dy * dy + dz * dz)
      ns[n * 3] = Math.round(dx * scale)
      ns[n * 3 + 1] = Math.round(dy * scale)
      ns[n * 3 + 2] = Math.round(dz * scale)
      finish[n++ * 2] = kind
    }
    for (let j = z0; j < z1; j++) {
      for (let i = x0; i < x1; i++) {
        const k = i + j * w
        const a = kinds[k], b = kinds[k + size], c = kinds[k + 2 * size], d = kinds[k + 3 * size]
        vertex(i, j, a); vertex(i, j, a, true); vertex(i + 1, j, a)
        vertex(i + 1, j, b); vertex(i, j, b, true); vertex(i + 1, j + 1, b)
        vertex(i + 1, j + 1, c); vertex(i, j, c, true); vertex(i, j + 1, c)
        vertex(i, j + 1, d); vertex(i, j, d, true); vertex(i, j, d)
      }
    }
    const open = openBase(xyz.slice(0, n * 3), ns.slice(0, n * 3), finish.slice(0, n * 2), indices)
    const geometry = new THREE.BufferGeometry()
    geometry.setAttribute('position', new THREE.BufferAttribute(open.xyz, 3))
    geometry.setAttribute('normal', new THREE.BufferAttribute(open.ns, 3, true))
    geometry.setAttribute('finish', new THREE.BufferAttribute(open.finish, 2))
    geometry.setIndex(new THREE.BufferAttribute(open.index, 1))
    // This temporary surface is display-only. Walking and grass sample
    // the full survey mesh, and a return visit rebuilds from q and kinds.
    if (mobile) {
      geometry.computeBoundingSphere()
      for (const attr of [geometry.index, ...Object.values(geometry.attributes)]) attr.onUpload(releaseArray)
    }
    const mesh = new THREE.Mesh(geometry, surface)
    if (mobile) boundTerrain(mesh)
    mesh.name = 'Base ' + tile.name
    mesh.receiveShadow = true
    mesh.matrixAutoUpdate = false
    scene.add(mesh)
    return mesh
  }

  const tiles = []
  const pad = v => String(v).padStart(3, '0')
  for (let j = 0; j < nz; j++) {
    for (let i = 0; i < nx; i++) {
      tiles.push({ i, j, name: 'SEC_' + pad(left + i) + '_' + pad(top - j) })
    }
  }
  function update(x, z, radius, complete) {
    for (const tile of tiles) {
      const dx = Math.max(0, Math.abs(ox + (tile.i + .5) * WIDTH - x) - WIDTH / 2)
      const dz = Math.max(0, Math.abs(oz + (tile.j + .5) * WIDTH - z) - WIDTH / 2)
      if (dx * dx + dz * dz <= radius * radius && !complete(tile.name)) {
        tile.mesh ??= build(tile)
      } else if (tile.mesh) {
        scene.remove(tile.mesh)
        tile.mesh.geometry.dispose()
        tile.mesh.dispose()
        tile.mesh = null
      }
    }
  }
  return { update }
}
