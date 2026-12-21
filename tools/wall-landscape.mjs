// Offline Embree input for wall reflections. Run node tools/wall-landscape.mjs
// after packing terrain, street furniture and planting. No browser or Blender
// installation is needed. Buildings are supplied separately by the wall bake.
import assert from 'node:assert/strict'
import { closeSync, mkdirSync, openSync, readFileSync, writeFileSync } from 'node:fs'
import { endianness } from 'node:os'
import { gunzipSync } from 'node:zlib'
import { MeshoptSimplifier } from 'three/addons/libs/meshopt_simplifier.module.js'
import { decodeTerrain } from '../src/terrain-codec.js'
import { gradeSedgewick } from '../src/sedgewick-grade.js'
import { geometry } from '../src/assets.js'
import { plantSurfaces } from '../src/hedges.js'
import { restoreMeshes, restoreRows } from '../src/plant-codec.js'
import { oakParts, restoreOak } from '../src/oak-codec.js'

const root = new URL('../public/', import.meta.url)
const output = new URL('../test-results/walls/landscape.bin', import.meta.url)
const json = file => JSON.parse(readFileSync(new URL(file + '.json', root)))
function unpack(file) {
  const data = gunzipSync(readFileSync(new URL(file + '.bin', root)))
  return data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength)
}

// Each block is <II, float32[n,3], uint32[f,3], uint8[f,4]. A bounded
// staging area avoids holding the campus and all transformed trees in RAM.
assert.equal(endianness(), 'LE')
const capacity = 131072
const vertices = new Float32Array(3 * capacity)
const faces = new Uint32Array(3 * capacity)
const swatches = new Uint8Array(4 * capacity)
let n = 0, f = 0, blocks = 0, total = 0
function flush() {
  if (!f) return
  writeFileSync(fd, new Uint32Array([n, f]))
  writeFileSync(fd, vertices.subarray(0, 3*n))
  writeFileSync(fd, faces.subarray(0, 3*f))
  writeFileSync(fd, swatches.subarray(0, 4*f))
  total += f
  blocks++
  n = f = 0
}
function emit(xyz, index, colors) {
  const v = xyz.length / 3, t = index.length / 3
  if (!t) return
  assert(Number.isInteger(v) && v <= capacity && Number.isInteger(t) && t <= capacity)
  assert.equal(colors.length, t * 4)
  if (n + v > capacity || f + t > capacity) flush()
  vertices.set(xyz, 3*n)
  swatches.set(colors, 4*f)
  for (let i=0; i<index.length; i++) {
    if (index[i] >= v) throw Error('Landscape triangle outside its vertex block')
    faces[3*f+i] = n + index[i]
  }
  n += v
  f += t
}

// Drop unused vertices after removing paint overlays or reducing branches.
function compact(xyz, index) {
  const map = new Int32Array(xyz.length / 3).fill(-1)
  const out = new Float32Array(xyz.length)
  let count = 0
  const ids = index.map(i => {
    if (map[i] < 0) {
      for (let c=0; c<3; c++) out[3*count+c] = xyz[3*i+c]
      map[i] = count++
    }
    return map[i]
  })
  return { xyz:out.slice(0, 3*count), index:ids }
}

function terrain() {
  const colors = Array(24).fill([149,137,126,0])
  for (const i of [0,2,3,4,5,7,8]) colors[i] = [102,125,64,0]
  for (const i of [11,13,14,15,21,22,23]) colors[i] = [84,82,81,0]
  colors[18] = colors[19] = [48,68,72,0]
  colors[16] = [154,119,97,0]
  for (const [sector, cells] of json('ground/cells/index')) for (const i of cells.keys()) {
    const name = sector + '.' + i
    const tile = decodeTerrain(unpack('ground/cells/' + name))
    gradeSedgewick(tile, name)
    // Keep the measured surface. Thin paint overlays and generated lawn
    // bevels contribute very little to the reflection at this resolution.
    const src = tile.index.subarray(0, tile.index.length - tile.paint)
    const ink = new Uint8Array(4 * src.length / 3)
    for (let j=0; j<src.length; j+=3) ink.set(colors[tile.finish[2*src[j]]], 4*j/3)
    const { xyz, index } = compact(tile.xyz, src)
    emit(xyz, index, ink)
  }
}

function props() {
  const splits = json('props/cells/index')
  for (const [tier,i,j] of json('props/index')) {
    if (tier !== 0) continue
    const key = [tier,i,j].join('_')
    const names = splits[key]?.map((_, k) => 'cells/' + key + '_' + k) ?? [key]
    for (const name of names) {
      const g = geometry(unpack('props/' + name))
      plantSurfaces(g)
      const idx = g.index.array, finish = g.attributes.finish.array
      const ink = new Uint8Array(4 * idx.length / 3)
      for (let a=0, b=0; a<idx.length; a+=3, b+=4) {
        const p = 4 * idx[a], kind = finish[p+3] & 15, plant = (finish[p+3] >> 4) & 3
        const gain = kind === 2 ? .69 : 1
        for (let c=0; c<3; c++) ink[b+c] = Math.round(finish[p+c] * gain)
        ink[b+3] = kind === 1 ? 1 : plant === 1 || plant === 2 ? 2 : 0
      }
      emit(g.attributes.position.array, idx, ink)
    }
  }
}

function positions(buffer, s) {
  return Float32Array.from(new Int16Array(buffer, s.p, 3*s.n), v => v/1024)
}
function indices(buffer, s) {
  const Index = s.n < 65536 ? Uint16Array : Uint32Array
  return new Index(buffer, s.idx, s.count)
}

// Partition the actual leaf cards along their longest local axis. Fit
// separate lobes to preserve the habit of the firs, swept trees and tall
// broadleaf crowns. Gaps between lobes let reflected sky show through.
function canopy(points, groups) {
  const xyz = [], index = []
  function split(ids, count) {
    const lo = [Infinity,Infinity,Infinity], hi = [-Infinity,-Infinity,-Infinity], centre = [0,0,0]
    for (const i of ids) for (let c=0; c<3; c++) {
      const v = points[3*i+c]
      lo[c] = Math.min(lo[c],v)
      hi[c] = Math.max(hi[c],v)
      centre[c] += v / ids.length
    }
    if (count > 1) {
      const span = hi.map((v,c) => v-lo[c])
      const axis = span.indexOf(Math.max(...span)), left = Math.floor(count/2)
      ids.sort((i,j) => points[3*i+axis] - points[3*j+axis])
      const mid = Math.round(ids.length * left/count)
      split(ids.slice(0,mid),left)
      split(ids.slice(mid),count-left)
      return
    }
    const start = xyz.length / 3
    for (const [axis,end] of [[1,hi],[1,lo],[0,hi],[2,hi],[0,lo],[2,lo]]) {
      for (let c=0; c<3; c++) {
        const shift = .087 * Math.sin(xyz.length * 17.2)
        xyz.push(c === axis ? end[c] : centre[c] + shift*(hi[c]-lo[c]))
      }
    }
    for (let j=0; j<4; j++) {
      const a = start+2+j, b = start+2+(j+1)%4
      index.push(start,b,a,start+1,a,b)
    }
  }
  split(Array.from({length:points.length/3},(_,i)=>i),groups)
  return { xyz:Float32Array.from(xyz), index:Uint32Array.from(index) }
}

function treeModel(buffer, model) {
  const fir = model.name.includes('fir_'), broad = model.name.includes('jacaranda')
  return model.meshes.map(s => {
    const p = positions(buffer, s)
    if (s.cut) return {
      ...canopy(p, broad ? 25 : 16),
      color:fir ? [67,92,47,2] : broad ? [88,117,59,2] : [93,116,53,2],
    }
    const [idx] = MeshoptSimplifier.simplify(indices(buffer,s),p,3,180,1,['Prune','Permissive'])
    return { ...compact(p,idx), color:fir ? [76,68,57,0] : [88,70,52,0] }
  })
}

function oakModel(info) {
  const data = restoreOak(oakParts.map(part => unpack('trees/red-oak/model/' + part)))
  return [info.branches.at(-1),info.foliage.at(-1)].map(s => {
    const xyz = positions(data,s)
    // Match the projected area of the browser's alpha-tested leaf cards
    // (38.5% coverage, with the runtime 1.095 blade expansion).
    if (s.cut) for (let i=0; i<xyz.length; i+=12) for (let c=i; c<i+3; c++) {
      const mid = (xyz[c]+xyz[c+3]+xyz[c+6]+xyz[c+9]) * .25
      for (let j=c; j<c+12; j+=3) xyz[j] = mid + (xyz[j]-mid) * .68
    }
    return { xyz, index:indices(data,s), color:s.cut ? [82,108,37,2] : [91,74,57,0] }
  })
}

function trees() {
  const { trees:count, models, species } = json('trees/cells/index')
  const oak = json('trees/red-oak/oak'), model = oakModel(oak)
  const sites = new Map(json('trees/mall').map(row => [row[0],row]))
  const library = new ArrayBuffer(species)
  for (const pack of new Set(models.filter(m=>m.kind==='tree').map(m=>m.pack))) {
    restoreMeshes(library, models.filter(m=>m.pack===pack), unpack('trees/cells/'+pack))
  }
  const prototypes = models.map(m => m.kind==='tree' && treeModel(library,m))
  const length = Math.ceil(count/4)*4, data = new ArrayBuffer(length*31)
  const ids = restoreRows(data, {species:0,roots:length,axes:13*length,count}, unpack('trees/cells/trunks'))
  const types = new Uint8Array(data,0,length), roots = new Float32Array(data,length,3*length)
  const axes = new Int16Array(data,13*length,9*length)
  assert.equal(ids.length,count)
  for (let i=0; i<count; i++) {
    const site = sites.get(i)
    assert(ids[i]===i && (types[i]===127)===!!site)
    const x = roots[3*i], y = roots[3*i+1], z = roots[3*i+2]
    // The avenue overrides the ordinary instance axes and species.
    let a = axes[9*i]/2048, b = axes[9*i+2]/2048, up = axes[9*i+4]/2048
    if (site) {
      const [,height,width,yaw] = site
      a = Math.cos(yaw)*width/oak.width
      b = Math.sin(yaw)*width/oak.width
      up = height/oak.height
    } else {
      assert(axes[9*i+6]===-axes[9*i+2] && axes[9*i+8]===axes[9*i])
    }
    const parts = site ? model : prototypes[types[i]&127]
    for (const {xyz,index,color} of parts) {
      const p = new Float32Array(xyz.length), ink = new Uint8Array(4*index.length/3)
      for (let j=0; j<p.length; j+=3) {
        p[j] = x + a*xyz[j] + b*xyz[j+2]
        p[j+1] = y + up*xyz[j+1]
        p[j+2] = z - b*xyz[j] + a*xyz[j+2]
      }
      const red = (types[i]&128) && color[3]===2
      const tint = red ? [163,52,32,2] : color
      for (let j=0; j<ink.length; j+=4) {
        const gain = 1 + .09*Math.sin(x*5.81+z*3.47) + .15*Math.sin(i*1.04+j*2.71)
        for (let c=0; c<3; c++) ink[j+c] = Math.round(tint[c]*gain)
        ink[j+3] = tint[3]
      }
      emit(p,index,ink)
    }
  }
  console.log('Surveyed trees',count,'including',sites.size,'avenue oaks')
}

await MeshoptSimplifier.ready
mkdirSync(new URL('.',output), {recursive:true})
const fd = openSync(output,'w')
try {
  for (const section of [terrain,props,trees]) {
    const before = total
    section()
    flush()
    console.log(section.name,total-before,'triangles')
  }
  console.log(blocks,'blocks,',total,'triangles')
} finally {
  closeSync(fd)
}
