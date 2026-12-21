// node tools/pack-plants.mjs [original public/trees directory]
// Consume the existing canopy export. No Blender, Python or external codecs.
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { resolve, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { gzipSync, gunzipSync } from 'node:zlib'
import assert from 'node:assert/strict'
import { fields, restoreMeshes, restoreRows } from '../src/plant-codec.js'

const source = resolve(process.argv[2] || 'public/trees')
const dest = resolve('public/trees/cells')
mkdirSync(dest, {recursive:true})
const manifest = JSON.parse(readFileSync(join(source, 'canopy.json')))
const input = readFileSync(join(source, 'canopy.bin'))
const src = gunzipSync(input)
const {models, species, roots, axes, count, trees} = manifest
assert.equal(src.length, axes + count * 18)
const check = new ArrayBuffer(src.length)
let bytes = 0
function store(name, buffer) {
  const compressed = gzipSync(buffer, {level:9})
  bytes += compressed.length
  writeFileSync(join(dest, name + '.bin'), compressed)
  return gunzipSync(compressed)
}

function meshData(group) {
  const parts = []
  for (const [offset, n, components, Type, delta] of fields(group)) {
    const values = new Type(src.buffer, src.byteOffset + offset, n * components)
    const width = Type.BYTES_PER_ELEMENT
    const shift = 32 - 8 * width
    const encoded = Buffer.alloc(values.byteLength)
    for (let c = 0; c < components; c++) {
      let prev = 0
      for (let i = 0; i < n; i++) {
        const v = values[i * components + c]
        const diff = ((v - prev) << shift) >> shift
        const z = delta ? (diff << 1) ^ (diff >> 31) : v
        prev = v
        for (let b = 0; b < width; b++) encoded[(c*width+b)*n+i] = z >>> (8*b)
      }
    }
    parts.push(encoded)
  }
  return Buffer.concat(parts)
}

// Keep variants sharing a texture in the same request. Do not force the
// garden's stones or understory into views in outlying forest or farmland.
const groups = new Map()
for (const model of models) {
  const key = model.meshes[0].map.split('_').slice(0,2).join('_') || model.kind
  model.pack = 'model-' + key
  if (!groups.has(model.pack)) groups.set(model.pack, [])
  groups.get(model.pack).push(model)
}
for (const [name, group] of groups) restoreMeshes(check, group, store(name, meshData(group)))
console.log('Model packs', groups.size, bytes, 'bytes')

// The published sapling and mature fir share bark. Verify the images match
// byte for byte before using one URL for both.
const first = 'fir_sapling_medium_branches_diff.png', second = 'fir_tree_01_bark_diff.png'
const image = file => {
  const name = file.replace(/\.png$/, '.webp')
  const path = [join(source, name), join('public/trees', name),
    fileURLToPath(new URL('../public/trees/' + name, import.meta.url))].find(existsSync)
  return path && readFileSync(path)
}
const sapling = image(first), mature = image(second)
if (sapling && mature && sapling.equals(mature)) manifest.aliases = { [first]:second }

const cells = new Map()
const xyz = new Float32Array(src.buffer, src.byteOffset + roots, 3 * count)
// Multiples of the 24 m rendering bins ensure that a bin always loads in
// original index order, independent of the network completion order.
const span = manifest.cellSize ?? 168
assert(Number.isInteger(span) && span > 0 && span % 24 === 0, 'Invalid planting cell size')
for (let i = 0; i < count; i++) {
  const type = src[species + i] & 127
  const x = xyz[3*i], z = xyz[3*i+2]
  const kind = i < trees ? 'tree' : models[type].kind
  const name = kind === 'tree' ? 'trunks' : kind === 'stone' ? 'stones' :
    kind + '-' + Math.floor(x/span) + '_' + Math.floor(z/span)
  if (!cells.has(name)) cells.set(name, {
    name, kind, x0:x, z0:z, x1:x, z1:z, types:new Set(), rows:[],
  })
  const cell = cells.get(name)
  cell.x0 = Math.min(cell.x0, x)
  cell.z0 = Math.min(cell.z0, z)
  cell.x1 = Math.max(cell.x1, x)
  cell.z1 = Math.max(cell.z1, z)
  cell.types.add(type)
  cell.rows.push(i)
}
manifest.cells = []
for (const {rows, types, ...cell} of cells.values()) {
  const n = rows.length
  const out = Buffer.alloc(35 * n)
  let prev = 0
  for (let i = 0; i < n; i++) {
    const id = rows[i]
    for (let b = 0; b < 4; b++) out[b*n+i] = (id - prev) >>> (8*b)
    prev = id
    out[4*n+i] = src[species+id]
    for (let b = 0; b < 12; b++) out[(5+b)*n+i] = src[roots + 12*id+b]
    for (let b = 0; b < 18; b++) out[(17+b)*n+i] = src[axes + 18*id+b]
  }
  const decoded = restoreRows(check, manifest, store(cell.name, out))
  assert.deepEqual(decoded, Uint32Array.from(rows))
  if (cell.kind !== 'tree') manifest.cells.push({...cell, types:[...types]})
}
assert(Buffer.from(check).equals(src), 'Planting export did not round-trip')
writeFileSync(join(dest, 'index.json'), JSON.stringify(manifest))
console.log('Verified all', count, 'transforms and', models.length,
  'models byte-for-byte.', input.length, '→', bytes, 'bytes in', cells.size + groups.size, 'packs')
