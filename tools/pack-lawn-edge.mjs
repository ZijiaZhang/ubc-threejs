// Run after pack-terrain.mjs. Recover the shared edge through the material
// and streaming splits, without moving a vertex in the source survey.
//   node --max-old-space-size=8000 tools/pack-lawn-edge.mjs [cells] [output] [borders]
// The present lawn-edge.bin is read as well: a kerb once found raw stays raw
// after new heights moved it by some millimetres. borders: which other edges
// get a distance too, any of bed,path,road (all by default, none for the kerbs alone).
import { existsSync, readFileSync, writeFileSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { gzipSync, gunzipSync } from 'node:zlib'
import { decodeTerrain } from '../src/terrain-codec.js'
import { EDGE, DISTANCE, bed, edgeIndex, lawn, walk, shapeLawn, incenter } from '../src/lawn-edge.js'

const root = resolve(process.argv[2] || 'public/ground/cells')
const present = join(root,'lawn-edge.bin'), output = resolve(process.argv[3] || present)
const wanted = new Set((process.argv[4] ?? 'bed,path,road').split(','))
let before = new Map()
if (existsSync(present)) {
  const bytes = gunzipSync(readFileSync(present))
  before = edgeIndex(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength))
}
const cells = []
for (const [name, tiles] of JSON.parse(readFileSync(join(root, 'index.json')))) {
  for (const i of tiles.keys()) {
    const bytes = readFileSync(join(root, name + '.' + i + '.bin'))
    cells.push({ name, i, ...decodeTerrain(gunzipSync(bytes)) })
  }
}

// A side triangle can live in a different cell from either of its two
// neighbours. Compare original Float32 values globally and exactly.
const columns = new Map()
function point(xyz, i) {
  return columns.get(xyz[3*i])?.get(xyz[3*i+2])
}
for (const { xyz, finish } of cells) {
  for (let i = 0; i < finish.length / 2; i++) {
    const k = finish[2*i]
    if (k !== 20 && !(lawn(k) && finish[2*i+1] === 255)) continue
    const x = xyz[3*i], y = xyz[3*i+1], z = xyz[3*i+2]
    if (!columns.has(x)) columns.set(x, new Map())
    const col = columns.get(x)
    if (!col.has(z)) col.set(z, { x, z, top: -Infinity, base: Infinity })
    const p = col.get(z)
    if (k === 20) {
      p.top = Math.max(p.top, y)
      p.base = Math.min(p.base, y)
    } else p.grass = y
  }
}

// A border requires a common *edge*, not just two vertices shared at a
// corner. A grass triangle spanning a path junction must stay at grade.
for (const { xyz, finish, index, paint } of cells) {
  for (let i = 0; i < finish.length / 2; i++) {
    const k = finish[2*i]
    if (lawn(k) || k >= 20) continue
    const p = point(xyz, i)
    if (p && p.grass === xyz[3*i+1]) p.fixed = true
  }
  for (let t = 0; t < index.length - paint; t += 3) {
    if (!walk(finish[2*index[t]])) continue
    for (let j = 0; j < 3; j++) {
      const p = point(xyz, index[t+j]), q = point(xyz, index[t+(j+1)%3])
      if (p?.grass == null || q?.grass == null) continue
      p.neighbours ??= new Set()
      q.neighbours ??= new Set()
      p.neighbours.add(q)
      q.neighbours.add(p)
    }
  }
}

const grid = new Map()
const key = (x, z) => x + 8192*z
const bin = x => Math.floor(x / 4)
let edges = 0, metres = 0
for (const { xyz, finish, index, paint } of cells) {
  for (let t = 0; t < index.length - paint; t += 3) {
    if (!lawn(finish[2*index[t]])) continue
    for (let j = 0; j < 3; j++) {
      const a = index[t+j], b = index[t+(j+1)%3]
      if (finish[2*a+1] !== 255 || finish[2*b+1] !== 255) continue
      const p = point(xyz, a), q = point(xyz, b)
      if (!p?.neighbours?.has(q)) continue
      const dx = q.x - p.x, dz = q.z - p.z, len = dx*dx + dz*dz
      if (!len) continue
      p.edge = q.edge = true
      const segment = { x:p.x, z:p.z, dx, dz, inv:1/len }
      for (let x = bin(Math.min(p.x, q.x)); x <= bin(Math.max(p.x, q.x)); x++) {
        for (let z = bin(Math.min(p.z, q.z)); z <= bin(Math.max(p.z, q.z)); z++) {
          const id = key(x,z)
          if (!grid.has(id)) grid.set(id, [])
          grid.get(id).push(segment)
        }
      }
      edges++
      metres += Math.sqrt(len)
    }
  }
}

// Some hand-edited paving returns end at an unrelated wall. Keep these
// terminal junctions at their original elevation to avoid a slit.
for (const { xyz, finish, index, paint } of cells) {
  for (let t = 0; t < index.length - paint; t += 3) {
    if (finish[2*index[t]] !== 20) continue
    const a = point(xyz,index[t]), b = point(xyz,index[t+1]), c = point(xyz,index[t+2])
    if (!(a.edge && b.edge && c.edge)) a.fixed = b.fixed = c.fixed = true
  }
}

// Store true point-to-segment distance. Quadratic quantisation reserves
// sub-centimetre precision for the near band even on 4–8 m triangles.
function encode(x, z, ...more) {
  let best = 64
  const u = bin(x), v = bin(z)
  for (let i = u-2; i <= u+2; i++) {
    for (let j = v-2; j <= v+2; j++) {
      for (const lines of [grid,...more]) for (const s of lines.get(key(i,j)) ?? []) {
        const a = x - s.x, b = z - s.z
        const t = Math.max(0, Math.min(1, (a*s.dx + b*s.dz)*s.inv))
        const c = a - t*s.dx, d = b - t*s.dz
        best = Math.min(best, c*c + d*d)
      }
    }
  }
  return Math.max(1, Math.round(Math.sqrt(Math.sqrt(best) / 8) * EDGE.far))
}

// Lawn ends at planting too, at gravel and at asphalt, and planting at all of
// them. There is no kerb: the distance is all that these faces need, nothing
// is lowered. Join the points of all cells, then keep the edges two kinds share.
const LAWN = 1, BED = 2, WALK = 4, PATH = 8, ROAD = 16
const group = k => lawn(k) ? LAWN : bed(k) ? BED : walk(k) ? WALK : k === 9 || k === 10 ? PATH
  : k === 11 || k >= 13 && k <= 15 || k >= 21 ? ROAD : 0
const soft = new Map()
let borders = 0, open = 0
if (wanted.has('bed') || wanted.has('path') || wanted.has('road')) {
  const places = new Map(), kinds = []
  const place = (x, z) => {
    if (!places.has(x)) places.set(x, new Map())
    const col = places.get(x)
    if (!col.has(z)) col.set(z, kinds.push(0) - 1)
    return col.get(z)
  }
  for (const { xyz, finish } of cells) for (let i = 0; i < finish.length/2; i++) {
    const g = group(finish[2*i])
    if (g) kinds[place(xyz[3*i], xyz[3*i+2])] |= g
  }
  const mixed = g => (g & (LAWN|BED)) && g !== LAWN && g !== BED
  const shared = new Map()
  for (const pass of [LAWN|BED, WALK|PATH|ROAD]) for (const { xyz, finish, index, paint } of cells) {
    for (let t = 0; t < index.length - paint; t += 3) {
      const g = group(finish[2*index[t]])
      if (!(g & pass)) continue
      const ids = [0,1,2].map(j => place(xyz[3*index[t+j]], xyz[3*index[t+j]+2]))
      for (let j = 0; j < 3; j++) {
        const a = ids[j], b = ids[(j+1)%3], u = index[t+j], v = index[t+(j+1)%3]
        if (a === b || !mixed(kinds[a]) || !mixed(kinds[b])) continue
        const id = Math.min(a,b)*2**26 + Math.max(a,b), edge = shared.get(id)
        if (edge) edge[0] |= g
        else if (g & (LAWN|BED)) shared.set(id, [g, xyz[3*u], xyz[3*u+2], xyz[3*v], xyz[3*v+2]])
      }
    }
  }
  for (const [g, x0, z0, x1, z1] of shared.values()) {
    const at = g & BED && g & (LAWN|WALK) && wanted.has('bed') || g & PATH && wanted.has('path') || g & ROAD && wanted.has('road')
    const dx = x1 - x0, dz = z1 - z0, len = dx*dx + dz*dz
    if (!mixed(g) || !at || !len) continue
    const segment = { x:x0, z:z0, dx, dz, inv:1/len }
    for (let x = bin(Math.min(x0,x1)); x <= bin(Math.max(x0,x1)); x++) {
      for (let z = bin(Math.min(z0,z1)); z <= bin(Math.max(z0,z1)); z++) {
        const id = key(x,z)
        if (!soft.has(id)) soft.set(id, [])
        soft.get(id).push(segment)
      }
    }
    borders++
    open += Math.sqrt(len)
  }
}

const parts = []
let toes = 0, baked = 0, corners = 0, kept = 0, near = 0
for (const { name, i, xyz, finish, index, paint } of cells) {
  const n = xyz.length / 3
  const data = Buffer.alloc(n + 8)
  const [, col, row] = name.split('_')
  data[0] = Number(col)
  data[1] = Number(row)
  data.writeUInt16LE(i,2)
  data.writeUInt32LE(n,4)
  const codes = data.subarray(8)
  // Only triangles touching the 20 cm band need the unclamped distances.
  for (let t = 0; t < index.length - paint; t += 3) {
    const a = index[t], b = index[t+1], c = index[t+2], k = finish[2*a]
    if (!lawn(k) && !walk(k)) continue
    if (finish[2*a+1] || finish[2*b+1] || finish[2*c+1]) {
      codes[a] = codes[b] = codes[c] = EDGE.far
    }
  }
  for (let j = 0; j < n; j++) {
    const k = finish[2*j]
    if (!codes[j] && k !== 20) continue
    const p = point(xyz,j)
    if (!p?.edge) {
      if (k !== 20) codes[j] = encode(xyz[3*j], xyz[3*j+2])
      continue
    }
    // Blender may have already sculpted the same verge. Only raw, original
    // 15 mm sections get a runtime cut. Protected returns have zero rise.
    const raw = !p.fixed && p.grass === p.base && Math.abs(p.top - p.base - .015) < .0002
    if (k === 20) {
      if (xyz[3*j+1] === p.base) codes[j] = raw ? EDGE.toe : EDGE.base
      else codes[j] = EDGE.top
    } else if (lawn(k) && raw) {
      codes[j] = EDGE.cut
      toes++
    } else {
      if (lawn(k) && p.top - p.base > .020 && p.grass === p.base) baked++
      codes[j] = EDGE.rim
    }
  }
  const old = before.get(name + '.' + i)
  // A cell cut anew has other corners: its old codes say nothing.
  if (old && old.length >= n && codes.every((code,j) => code > EDGE.far === old[j] > EDGE.far)) for (let j = 0; j < n; j++) {
    if (codes[j] <= EDGE.far || codes[j] === old[j]) continue
    if (codes[j] === EDGE.cut || old[j] === EDGE.cut) toes += old[j] === EDGE.cut ? 1 : -1
    codes[j] = old[j]
    kept++
  }
  // The borders without a kerb. Distances only shrink here. Beyond half a metre
  // a distance only gives the slope of the face, so coarse steps will do.
  const found = soft.size && new Uint8Array(n), kerb = Uint8Array.from(codes)
  for (let t = 0; found && t < index.length - paint; t += 3) {
    if (!(group(finish[2*index[t]]) & (LAWN|WALK))) continue
    let least = 8
    for (let j = 0; j < 3; j++) {
      const v = index[t+j]
      if (!found[v]) {
        const d = encode(xyz[3*v], xyz[3*v+2], soft)
        found[v] = DISTANCE[d] > .5 ? Math.min(EDGE.far, 4*Math.round(d/4)) : d
      }
      least = Math.min(least, DISTANCE[found[v]])
    }
    if (least > .55) continue
    for (let j = 0; j < 3; j++) {
      const v = index[t+j]
      if (codes[v] > EDGE.far || codes[v] && codes[v] <= found[v]) continue
      codes[v] = found[v]
      near++
    }
  }
  // Near a path corner the closest side can change partway across a
  // triangle. Test the midpoint of each near diagonal against the real
  // segments, and add a sparse refinement only where the linear distance
  // would extend the near band well into the interior of the lawn/walk.
  // Every new corner costs bytes, faces and, on a phone, the baked light of its
  // face. Without a kerb only lawns get them, where 10 cm would be wrong: there
  // the soil shows. Walks keep those of their kerbs, planting has none.
  const records = []
  const joins = new Map()
  const side = (a,b) => Math.hypot(xyz[3*a]-xyz[3*b], xyz[3*a+2]-xyz[3*b+2])
  const inner = (a,b,c) => {
    const area = (xyz[3*b]-xyz[3*a])*(xyz[3*c+2]-xyz[3*a+2]) - (xyz[3*c]-xyz[3*a])*(xyz[3*b+2]-xyz[3*a+2])
    return Math.abs(area)/(side(a,b)+side(b,c)+side(c,a))
  }
  // Would the kerbs alone have split this face?
  const kerbed = (...q) => [0,1,2].some(j => {
    const a = q[j], b = q[(j+1)%3], s = DISTANCE[kerb[a]], t = DISTANCE[kerb[b]]
    return (s <= .20 || t <= .20) && DISTANCE[encode((xyz[3*a]+xyz[3*b])/2, (xyz[3*a+2]+xyz[3*b+2])/2)] > (s+t)*.62 + .025
  })
  function midpoint(a,b) {
    const paved = walk(finish[2*a]), near = paved ? kerb : codes
    const s = DISTANCE[near[a]], t = DISTANCE[near[b]]
    if (s > .20 && t > .20) return 0
    const key = Math.min(a,b)*n + Math.max(a,b)
    if (joins.has(key)) return joins.get(key)
    const x = (xyz[3*a]+xyz[3*b])/2, z = (xyz[3*a+2]+xyz[3*b+2])/2, m = paved ? encode(x,z) : encode(x,z,soft)
    const value = DISTANCE[m] > (s+t)*.62 + .025 ? paved ? encode(x,z,soft) : m : 0
    joins.set(key,value)
    return value
  }
  for (let t = 0; t < index.length - paint; t += 3) {
    const a = index[t], b = index[t+1], c = index[t+2], k = finish[2*a]
    if (!lawn(k) && !walk(k)) continue
    const least = q => Math.min(DISTANCE[q[a]], DISTANCE[q[b]], DISTANCE[q[c]])
    if (least(walk(k) ? kerb : codes) > .20) continue
    if ((least(kerb) > .20 || !kerbed(a,b,c)) && inner(a,b,c) < .10) continue
    const u = midpoint(a,b), v = midpoint(b,c), w = midpoint(c,a)
    if (!(u || v || w)) continue
    const dx = xyz[3*b]-xyz[3*a], dz = xyz[3*b+2]-xyz[3*a+2]
    const ex = xyz[3*c]-xyz[3*a], ez = xyz[3*c+2]-xyz[3*a+2]
    if (dz*ex-dx*ez < .002*Math.max(Math.abs(dx),Math.abs(dz),Math.abs(ex),Math.abs(ez))) continue
    const [,wb,wc] = incenter(xyz,a,b,c)
    const centre = encode(xyz[3*a]+dx*wb+ex*wc, xyz[3*a+2]+dz*wb+ez*wc, soft)
    const f = t/3
    records.push(f & 255, f>>8 & 255, f>>16 & 255, f>>>24, u, v, w, centre)
  }
  corners += records.length/8
  data.writeUInt32LE(n+records.length,4)
  parts.push(Buffer.concat([data,Buffer.from(records)]))
}
if (!edges) throw new Error('No shared grass/paver edges in this terrain export')

// Only split a diagonal when both incident faces can take the same
// midpoint. At a material or cell boundary its other half may belong to
// an unmodified face, or to a survey sliver too thin for a centroid.
const unmatched = new Map()
for (const [i, { xyz, index }] of cells.entries()) {
  const bytes = parts[i]
  const key = v => xyz[3*v] + ',' + xyz[3*v+1] + ',' + xyz[3*v+2]
  for (let p = 8 + xyz.length/3; p < bytes.length; p += 8) {
    const t = 3*bytes.readUInt32LE(p)
    for (let j = 0; j < 3; j++) {
      const offset = p + 4 + j
      if (!bytes[offset]) continue
      const a = key(index[t+j]), b = key(index[t+(j+1)%3])
      const id = a < b ? a+'|'+b : b+'|'+a
      if (!unmatched.delete(id)) unmatched.set(id,{bytes,offset})
    }
  }
}
for (const { bytes, offset } of unmatched.values()) bytes[offset] = 0

// Float32 rounding on a few very thin survey slivers can put the new
// recovery point outside its source face. Verify the actual runtime split,
// pin both copies of the implicated edge and repeat until every added
// triangle has positive plan area. This also checks across cell boundaries.
let pinned = 0
for (;;) {
  const reject = new Set()
  for (const [i,cell] of cells.entries()) {
    const codes = parts[i].subarray(8)
    const original = cell.xyz.length / 3
    if (codes.length === original && !codes.includes(EDGE.cut)) continue
    const data = { ...cell, xyz:cell.xyz.slice(), sources:null }
    shapeLawn(data, codes)
    const { xyz, index, sources } = data
    for (let t = 0; t < index.length - data.paint; t += 3) {
      const a = index[t], b = index[t+1], c = index[t+2]
      if (a < original && b < original && c < original) continue
      const x = xyz[3*a], z = xyz[3*a+2]
      if ((xyz[3*b+2]-z)*(xyz[3*c]-x) > (xyz[3*b]-x)*(xyz[3*c+2]-z)) continue
      const source = 3*sources[t/3]
      for (let j = 0; j < 3; j++) {
        const vertex = cell.index[source+j]
        if (codes[vertex] === EDGE.cut) reject.add(point(cell.xyz, vertex))
      }
    }
  }
  if (!reject.size) break
  pinned += reject.size
  for (const [i,cell] of cells.entries()) {
    const codes = parts[i].subarray(8)
    for (let j = 0; j < cell.xyz.length/3; j++) {
      if (codes[j] !== EDGE.cut && codes[j] !== EDGE.toe) continue
      if (!reject.has(point(cell.xyz,j))) continue
      if (codes[j] === EDGE.cut) {
        codes[j] = EDGE.rim
        toes--
      } else codes[j] = EDGE.base
    }
  }
}
const result = gzipSync(Buffer.concat(parts), { level:9 })
writeFileSync(output, result)
console.log({ cells:cells.length, edges, metres:Math.round(metres), toes, kept, baked, corners, borders, open:Math.round(open), near, pinned, bytes:result.length })
