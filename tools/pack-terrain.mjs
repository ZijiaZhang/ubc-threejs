// node tools/pack-terrain.mjs [path/to/original/public/ground]
// Repack complete original .ubg meshes, with no clipping or quantisation.
import { readFileSync, mkdirSync, writeFileSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { gzipSync, gunzipSync } from 'node:zlib'
import assert from 'node:assert/strict'
import { encodeTerrain, decodeTerrain } from '../src/terrain-codec.js'

const root = resolve(process.argv[2] || 'public/ground')
const output = resolve('public/ground/cells')
const names = JSON.parse(readFileSync(join(root, 'tiles.json')))
mkdirSync(output, { recursive: true })

function original(name) {
  const bytes = gunzipSync(readFileSync(join(root, name + '.ubg')))
  const start = bytes.byteOffset
  const [n, count, paint] = new Uint32Array(bytes.buffer, start, 3)
  const Index = n < 65536 ? Uint16Array : Uint32Array
  const xyz = new Float32Array(bytes.buffer, start + 12, 3 * n)
  const index = new Index(bytes.buffer, start + 12 + 12*n, count)
  const ns = new Int8Array(bytes.buffer, start + bytes.length - 5*n, 3*n)
  const finish = new Uint8Array(bytes.buffer, start + bytes.length - 2*n, 2*n)
  return { xyz, ns, finish, index, paint }
}

// Keep sparse sectors intact. Subdivide dense sectors by centroid and
// record the actual occupied bounds, which may straddle a split line.
function parts(src, x, z) {
  const { xyz, index } = src
  const result = []
  function split(faces, x, z, size) {
    if (!faces.length) return
    if (size <= 32 || faces.length <= (size === 256 ? 45000 : 22000)) {
      result.push(faces)
      return
    }
    const half = size / 2
    const bins = [[], [], [], []]
    for (const f of faces) {
      const a = 3 * index[3*f], b = 3 * index[3*f+1], c = 3 * index[3*f+2]
      const i = xyz[a] + xyz[b] + xyz[c] >= 3 * (x + half) ? 1 : 0
      const j = xyz[a+2] + xyz[b+2] + xyz[c+2] >= 3 * (z + half) ? 2 : 0
      bins[i+j].push(f)
    }
    for (let i = 0; i < 4; i++) {
      split(bins[i], x + (i & 1) * half, z + (i >> 1) * half, half)
    }
  }
  split(Uint32Array.from({ length: index.length / 3 }, (_, i) => i), x, z, 256)
  return result
}

function subset(src, faces, divided) {
  const vertices = [], elements = []
  const lookup = new Map()
  let paint = 0
  for (const f of faces) {
    if (3 * f >= src.index.length - src.paint) paint += 3
    for (let j = 0; j < 3; j++) {
      const v = src.index[3*f+j]
      let local = lookup.get(v)
      if (local === undefined) {
        local = vertices.length
        lookup.set(v, local)
        vertices.push(v)
      }
      elements.push(local)
    }
  }
  const n = vertices.length
  const xyz = new Float32Array(3*n), ns = new Int8Array(3*n), finish = new Uint8Array(2*n)
  const Index = n < 65536 ? Uint16Array : Uint32Array
  let x0 = Infinity, z0 = Infinity, x1 = -Infinity, z1 = -Infinity
  for (let i = 0; i < n; i++) {
    const v = vertices[i]
    for (let j = 0; j < 3; j++) {
      xyz[3*i+j] = src.xyz[3*v+j]
      ns[3*i+j] = src.ns[3*v+j]
    }
    finish[2*i] = src.finish[2*v]
    finish[2*i+1] = src.finish[2*v+1]
    x0 = Math.min(x0, xyz[3*i])
    x1 = Math.max(x1, xyz[3*i])
    z0 = Math.min(z0, xyz[3*i+2])
    z1 = Math.max(z1, xyz[3*i+2])
  }
  const bounds = [Math.floor(x0), Math.floor(z0), Math.ceil(x1), Math.ceil(z1)]
  const geometry = { xyz, ns, finish, index: new Index(elements), paint, sources: divided ? faces : null }
  return { bounds, geometry }
}

// Compare each decoded triangle to its source, corner by corner. Verify
// signed float bits, winding, both material lanes and the road-paint split.
function verify(src, mesh, seen) {
  const source = new Uint32Array(src.xyz.buffer, src.xyz.byteOffset, src.xyz.length)
  const decoded = new Uint32Array(mesh.xyz.buffer)
  for (let f = 0; f < mesh.index.length / 3; f++) {
    const t = mesh.sources ? mesh.sources[f] : f
    if (seen[t] !== 0) throw new Error('Repeated or out-of-range source face ' + t)
    seen[t]++
    assert.equal(3*f >= mesh.index.length - mesh.paint, 3*t >= src.index.length - src.paint)
    for (let j = 0; j < 3; j++) {
      const v = src.index[3*t+j], w = mesh.index[3*f+j]
      for (let k = 0; k < 3; k++) {
        assert.equal(source[3*v+k], decoded[3*w+k])
        assert.equal(src.ns[3*v+k], mesh.ns[3*w+k])
      }
      assert.equal(src.finish[2*v], mesh.finish[2*w])
      assert.equal(src.finish[2*v+1], mesh.finish[2*w+1])
    }
  }
}

const rows = []
let count = 0, bytes = 0, cells = 0
for (const name of names) {
  const [, col, row] = name.split('_')
  const src = original(name)
  const seen = new Uint8Array(src.index.length / 3)
  const groups = parts(src, (+col - 5) * 256, (12 - row) * 256)
  const tiles = groups.map((faces, i) => {
    const { geometry, bounds } = subset(src, faces, groups.length > 1)
    const packed = gzipSync(encodeTerrain(geometry), { level: 8 })
    verify(src, decodeTerrain(gunzipSync(packed)), seen)
    writeFileSync(join(output, name + '.' + i + '.bin'), packed)
    count += faces.length
    bytes += packed.length
    cells++
    return [...bounds, packed.length]
  })
  assert(seen.every(x => x === 1), name + ': missing faces')
  rows.push([name, tiles])
}
writeFileSync(join(output, 'index.json'), JSON.stringify(rows))
console.log('Verified', names.length, 'sectors,', cells, 'cells,', count, 'triangles,', bytes, 'bytes')
const { packBase } = await import('../src/terrain-fallback.js')
const base = gzipSync(packBase(names, original), { level: 9 })
writeFileSync(join(output, 'base.bin'), base)
console.log('Temporary survey surface:', base.length, 'bytes')
