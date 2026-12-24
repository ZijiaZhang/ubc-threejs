// node tools/pack-oak.mjs [path/to/original/red-oak/oak.bin]
import assert from 'node:assert/strict'
import {mkdirSync, readFileSync, writeFileSync} from 'node:fs'
import {pathToFileURL} from 'node:url'
import {gzipSync, gunzipSync} from 'node:zlib'

globalThis.matchMedia??=()=>({matches:false})
globalThis.location??={search:'',href:'http://localhost/'}
const {leafCorner, oakParts, restoreOak} = await import('../src/oak-codec.js')

function planes(values, stride, delta) {
  const n = values.length/stride
  const width = values.BYTES_PER_ELEMENT
  const out = Buffer.alloc(values.byteLength)
  for (let axis=0; axis<stride; axis++) {
    let prev=0
    for (let i=0; i<n; i++) {
      const value = values[i*stride+axis]
      const diff = width===2 ? (value-prev)<<16>>16 : value-prev
      const code = delta ? (diff<<1)^(diff>>31) : value
      for (let j=0; j<width; j++) out[(axis*width+j)*n+i] = code>>>(8*j)
      prev=value
    }
  }
  return out
}

function views(data, s) {
  const Index = s.n<65536 ? Uint16Array : Uint32Array
  return {
    p:new Int16Array(data,s.p,s.n*3),
    norm:new Uint8Array(data,s.norm,s.n*3),
    uv:new Uint16Array(data,s.uv,s.n*2),
    rgb:new Uint8Array(data,s.rgb,s.n*3),
    idx:new Index(data,s.idx,s.count),
  }
}

// All coarser tiers are ordered subsets of the same surveyed mesh. Share
// one membership mask per branch vertex or per four-corner leaf.
function encode(data, levels, step) {
  const base = views(data,levels[0])
  const mask = Buffer.alloc(levels[0].n/step)
  const parts = [
    planes(base.p,3,true), base.norm, planes(base.uv,2,false), base.rgb,
    mask, planes(base.idx,1,true),
  ]
  for (let level=1; level<levels.length; level++) {
    const s = levels[level]
    const mesh = views(data,s)
    const errors = s.scale && Buffer.alloc(mesh.p.length)
    let at=0
    for (let i=0; i<mask.length && at<s.n; i++) {
      const a=i*step*3, b=at*3
      let match=true
      for (let j=0; j<step*3 && match; j++) {
        match = base.norm[a+j]===mesh.norm[b+j] && base.rgb[a+j]===mesh.rgb[b+j]
        if (errors) {
          const err = mesh.p[b+j]-leafCorner(base.p,a+j,s.scale)
          if (err < -128 || err > 127) match=false
          errors[b+j]=err
        } else if (base.p[a+j]!==mesh.p[b+j]) match=false
      }
      for (let j=0; j<step*2 && match; j++) match = base.uv[i*step*2+j]===mesh.uv[at*2+j]
      if (!match) continue
      mask[i] |= 1<<level
      at+=step
    }
    assert.equal(at,s.n,'Oak LOD is not a subset of its full mesh')
    if (errors) parts.push(errors)
    parts.push(planes(mesh.idx,1,true))
  }
  return parts
}

// The full buffer and its description, with .scale on the smaller leaf meshes.
export function packOak(raw, {branches, foliage}) {
  const data = raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength)
  const meta = {bytes:raw.length, branches, foliage}
  const [position,normal,uv,...rest] = encode(data,branches,1)
  const header = Buffer.from(JSON.stringify(meta)+'\n')
  const chunks = [[header,position],[normal,uv],rest,encode(data,foliage,4)]
  const packed = chunks.map(group=>gzipSync(Buffer.concat(group),{level:9}))
  assert.equal(packed.length,oakParts.length)
  // Decode the actual gzip streams with the browser implementation before
  // publishing any bytes. This also checks padding and all triangle order.
  const decoded = restoreOak(packed.map(chunk=>gunzipSync(chunk)))
  assert(Buffer.from(decoded).equals(raw),'Oak bytes changed in transit')
  return {packed}
}

if (import.meta.url===pathToFileURL(process.argv[1]).href) {
  const root = new URL('../public/trees/red-oak/', import.meta.url)
  const source = readFileSync(process.argv[2] || new URL('oak.bin',root))
  const raw = gunzipSync(source), info = JSON.parse(readFileSync(new URL('oak.json',root)))
  // Match the original exporter. The residuals make these predictors
  // lossless even where rounding the two meshes gave different coordinates.
  info.foliage[1].scale = 1.76
  info.foliage[2].scale = 3.16
  const {packed} = packOak(raw,info)
  const dir = new URL('model/',root)
  mkdirSync(dir,{recursive:true})
  for (const [i,chunk] of packed.entries()) {
    writeFileSync(new URL(oakParts[i]+'.bin',dir),chunk)
    console.log(oakParts[i],chunk.length)
  }
  console.log({original:source.length,packed:packed.reduce((a,p)=>a+p.length,0),verified:raw.length})
}
