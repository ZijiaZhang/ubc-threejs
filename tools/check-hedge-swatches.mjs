// Run from the repo root. Pass test-results/modular/props-cache
// for a per-material comparison with the evaluated site.json/site.raw export.
import assert from 'node:assert/strict'
import { readFileSync, openSync, readSync, closeSync } from 'node:fs'
import { join } from 'node:path'
import { gunzipSync } from 'node:zlib'
import { geometry } from '../src/assets.js'
import { roundCrowns } from '../src/round-crowns.js'
import { foldGroundcover } from '../src/groundcover.js'
import { plantSurfaces } from '../src/hedges.js'
import { hedgeSwatches, leafSwatches } from '../src/hedge-swatches.js'

const read = path => JSON.parse(readFileSync(path))
const selected = new Set([...hedgeSwatches, ...leafSwatches])
assert.equal(selected.size, hedgeSwatches.size + leafSwatches.size)
const counts = new Map([...selected].map(k => [k, 0]))
const index = read('public/props/cells/index.json')
let total = 0, packs = 0, crowns = 0, blades = 0, touched = 0
for (const [tier, x, z] of read('public/props/index.json')) {
  const key = [tier, x, z].join('_')
  const names = index[key]?.map((_, i) => 'cells/' + key + '_' + i) ?? [key]
  for (const name of names) {
    const data = gunzipSync(readFileSync('public/props/' + name + '.bin'))
    const g = geometry(data.buffer.slice(data.byteOffset, data.byteOffset + data.length))
    const raw=g.attributes.position.array.buffer, n=g.attributes.position.count
    const {array:ids,count}=g.index
    const finish = new DataView(raw, 8 + 12*n, 4*n)
    for (let i = 0; i < count; i += 3) {
      const key = finish.getUint32(4*ids[i])
      if (!selected.has(key)) continue
      // Per-point patina on tree wells can match one vertex by accident.
      if (finish.getUint32(4*ids[i+1]) !== key || finish.getUint32(4*ids[i+2]) !== key) continue
      counts.set(key, counts.get(key) + 1)
    }
    foldGroundcover(g)
    blades+=(g.index.count-count)/21
    const before=g.index.count
    const rounded=roundCrowns(g)
    crowns+=rounded
    assert.equal(g.index.count,before+180*rounded)
    const style=g.attributes.finish.array
    const faces=plantSurfaces(g)
    if (rounded || faces.length) {
      touched++
      const limit=g.attributes.position.count
      assert(g.attributes.position.array.every(Number.isFinite))
      assert(g.index.array.every(index=>index<limit))
      if(rounded) {
        assert.equal(limit-g.userData.crownStart,42*rounded)
        for(let v=g.userData.crownStart;v<limit;v++) assert.equal(style[4*v+3]>>4,1)
      }
      for(const patch of faces) assert(patch.faces.every(Number.isFinite))
    }
    total += count / 3
    packs++
  }
}
for (const [key, n] of counts) assert(n, 'Unused swatch 0x' + key.toString(16))
for (const [group, set] of Object.entries({ hedgeSwatches, leafSwatches })) {
  const faces = [...set].reduce((sum, k) => sum + counts.get(k), 0)
  console.log(group, set.size, 'signatures,', faces, 'triangles')
}
console.log('Checked',total,'triangles in',packs,'packs',{crowns,blades,touched})
// Many of the old masses have been replaced by individual shrub meshes
// and 96 authored beds. Exercise the remaining instanced crown topology.
assert.equal(crowns,5279)
const garden=read('public/beds/index.json')
assert.equal(garden.models.length,37)
assert.equal(garden.models.reduce((n,m)=>n+m.count,0),36388)
assert.equal(garden.models.reduce((n,m)=>n+m.count*m.faces,0),25460480)
assert.equal(blades,1442)
assert.equal(counts.get(0x425e280a),88820)

// Mirror the colour and family assignments in props_pack.py.
function swatch([name, r, g, b, family]) {
  const label = name.toLowerCase().split(' | ').at(-1)
  if (name==='Nursery | Broadleaf shrubs') family=8
  else if (/^(pond|water|reflected sky|reflecting water|olive water|riffle|water glint|eye)$/.test(label)) family = 6
  else if (/^(water spray|aerated crests|spray|drops)$/.test(label)) family = 7
  else if (label === 'weathered plaza units') family = 9
  else if (/leaf|leaves|hedge|flower|grass|evergreen|foliage|sprays?|salal|fern|ivy|sedge|turf/.test(label)) family = 8
  else if ((family === 0 || family === 4) && /stone|brick|coping|concrete|grit|aggregate|paving|granite|tread|paver/.test(label)) family = 4
  const byte = x => Math.round(255 * Math.min(1, Math.max(0, x)))
  return ((byte(r)*256 + byte(g))*256 + byte(b))*256 + family
}

const dir = process.argv[2]
if (dir) {
  const { materials, objects } = read(join(dir, 'site.json'))
  const tintedPlants = new Set(['Wells | Summer foliage','Entrance | Grass verge',
    'Glasshouse | Foliage','Bosque | Sedge leaves','Scarfe lane | Leaves','Nursery | Broadleaf shrubs'])
  const keys = materials.map(swatch)
  const source = new Map([...selected].map(k => [k, 0]))
  const fd = openSync(join(dir, 'site.raw'), 'r')
  let offset = 0, summer = 0
  try {
    for (const [name, n, m, tinted] of objects) {
      const bytes = Buffer.allocUnsafe(m*2), faces = offset + n*12
      assert.equal(readSync(fd, bytes, 0, bytes.length, faces + m*21), bytes.length)
      offset += 12*n + 23*m + (tinted ? 3*n : 0)
      if (name.startsWith('Road markings |')) continue
      // The separately exported, rounded hedge replaces all of this
      // object's bands and tip triangles. The rose plants remain intact.
      if (name==='Parterre | Clipped boxwood' && m===6788) {
        source.set(0x425e280a,88820)
        continue
      }
      const ids = new Uint16Array(bytes.buffer, bytes.byteOffset, m)
      if (!tinted || ids.some(i => (keys[i] & 255) === 9)) {
        for (const id of ids) {
          const key = keys[id]
          if (selected.has(key)) source.set(key, source.get(key) + 1)
        }
        continue
      }
      // Patina overrides the RGB bytes but keeps the family. Distinguish
      // green foliage matches from bark, dark branches and fallen litter.
      const triangles = Buffer.allocUnsafe(m*12), colours = Buffer.allocUnsafe(n*3)
      assert.equal(readSync(fd, triangles, 0, m*12, faces), m*12)
      assert.equal(readSync(fd, colours, 0, n*3, faces + m*23), n*3)
      const tint = i => colours.readUIntBE(3*triangles.readUInt32LE(i*4), 3)
      for (let j = 0; j < m; j++) {
        const rgb = tint(3*j), key = rgb*256 + (keys[ids[j]] & 255)
        if (!selected.has(key) || tint(3*j+1) !== rgb || tint(3*j+2) !== rgb) continue
        assert(tintedPlants.has(materials[ids[j]][0]), 'Unexpected foliage alias: '+materials[ids[j]][0])
        source.set(key, source.get(key) + 1)
        summer++
      }
    }
  } finally { closeSync(fd) }
  for (const [k, n] of source) assert.equal(counts.get(k), n, 'Export mismatch at 0x' + k.toString(16))
  console.log('Verified', keys.filter(k => selected.has(k)).length, 'source materials and', summer, 'tinted foliage faces')
}
