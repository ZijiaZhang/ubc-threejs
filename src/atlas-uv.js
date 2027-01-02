import { BufferAttribute, BufferGeometry } from 'three'
import { loadAtlasUV } from './atlas-source.js'
import { atlasStep } from './capture-budget.js'
import { paverEdges } from './paver-edges.js'
import { mobile } from './device.js'
import { features } from './features.js'
import { notes } from './frame-notes.js'
import { part } from './arrival.js'

// A registration belongs to one lifetime of a full-detail stream. A late
// response must never patch the next copy of a tile after a teleport.
const live = new Map()
// iOS keeps the original geometry and adds only three unsigned shorts
// per vertex. WebGPU pads the stride to a multiple of four bytes.
const vertexLimit=262144, mobileBytes=20*1024*1024
let used=0
export function atlasIDs() { return live.keys() }

export function registerAtlas(mesh, id, options = {}) {
  if (!features.atlas) return
  const geometry = mesh.geometry
  const count=geometry.attributes.position.count
  if (mobile && Math.max(count,options.count??0)>vertexLimit) return
  const record = {geometry, options, retry:0, cost:0, estimate:count*8}
  record.mesh=mesh
  live.set(id, record)
  geometry.addEventListener('dispose', function removed() {
    if (record.replacing) return
    geometry.removeEventListener('dispose', removed)
    used-=record.cost
    if (live.get(id) === record) live.delete(id)
  })
}

export function uvStatus(id) {
  const r = live.get(id)
  return !r ? 'absent' : r.ready ? 'ready' : r.pending ? 'loading'
    : r.retry > performance.now() || (mobile && used+r.estimate>mobileBytes) ? 'failed' : 'cold'
}

export async function ensureUV(id,mesh) {
  const r = live.get(id)
  if (!r) return false
  if (r.ready) return true
  if (r.pending) return r.pending
  if (r.retry > performance.now() || !mesh || (mobile && used+r.estimate>mobileBytes)) return false
  r.pending = loadAtlasUV(mesh,r.options.light).then(async packet => {
    if (!packet || live.get(id) !== r) return false
    const {base, data} = packet
    const [n,m,k,version] = new Uint32Array(data,0,4)
    const g = r.geometry
    if (version !== 1 || !n || (!!k !== !!m) || n !== (r.options.count ?? g.attributes.position.count) ||
        data.byteLength !== 16 + 4*(n + 2*m + 6*k) || !(base > 0))
      throw Error('Lightmap UVs do not match the mesh version')
    if (mobile) {
      const installed=await atlasStep('Applying lightmap UVs',()=>{
        if (live.get(id)!==r || used+r.estimate>mobileBytes) return false
        installMobile(r,{base,data,n,m,k})
        r.cost=r.estimate
        used+=r.cost
        return true
      })
      if (!installed || live.get(id)!==r) return false
    } else {
      const source=m && !g.index.array ? await r.options.restore() : g
      if (live.get(id)!==r) return false
      if (!await part('light',()=>live.get(id)===r && (install(r,source,{base,data,n,m,k}),true))) return false
    }
    // Only this plain mesh changed vertex layout. Drop its cached render
    // objects, leaving other tiles sharing the same material untouched.
    if (r.mesh) {
      r.mesh.dispose()
      r.mesh=null
    }
    r.ready = true
    r.options = null
    return true
  }).catch(error => {
    if (live.get(id) === r) {
      console.warn('Will retry lightmap UVs', id, error)
      r.retry = performance.now() + 15000
      notes.again++
    }
    return false
  }).finally(() => { r.pending = null })
  return r.pending
}

// The v1 stream already stores quarter-texel UVs. Each mesh owns 416
// consecutive pages, so a one-based slot also fits exactly in a ushort.
// Zero selects the ordinary irradiance for unmapped or generated vertices.
function installMobile({geometry:g,options:{removed,opened}}, {base,data,n,m,k}) {
  const count=g.attributes.position.count, slot=(base-1)/416+1
  if (!Number.isInteger(slot) || slot>65535) throw Error('Invalid lightmap page offset')
  if (removed && (!(removed instanceof Uint8Array) || removed.length!==Math.ceil(n/8) ||
      (n%8 && removed[removed.length-1]>>(n%8)))) throw Error('Invalid lightmap vertex mask')
  const map=removed && k ? new Int32Array(n) : null
  const uv=new Uint16Array(3*count)
  const size=n+m, bytes=new Uint8Array(data,16,4*size)
  let ul=0, uh=0, vl=0, vh=0, kept=0
  for (let i=0;i<n;i++) {
    ul=(ul+bytes[i])&255
    uh=(uh+bytes[i+size])&255
    vl=(vl+bytes[i+2*size])&255
    vh=(vh+bytes[i+3*size])&255
    const dst=removed && (removed[i>>3] & (1<<(i&7))) ? -1 : kept++
    if (map) map[i]=dst
    if (dst<0) continue
    if (dst>=count) throw Error('Lightmap vertex mapping out of range')
    const u=ul+256*uh, v=vl+256*vh
    if (u===65535 && v===65535) continue
    uv[3*dst]=u
    uv[3*dst+1]=v
    uv[3*dst+2]=slot
  }
  if (removed && kept!==g.userData.crownStart) throw Error('Lightmap vertices do not match the vegetation mesh')
  if (k) {
    const copies=new Uint32Array(data,16+4*size,m)
    const patches=new Uint32Array(data,16+4*(size+m),6*k)
    maskSeams(uv,n,map,copies,patches)
  }
  // New corners where the ground ends at an open ground floor
  if (opened) for (let i=0;i<opened.from.length;i+=3) {
    const ids=opened.from.subarray(i,i+3), dst=3*(opened.first+i/3), s=uv[3*ids[0]+2]
    if (!s || ids.some(v=>uv[3*v+2]!==s)) continue
    for (let c=0;c<2;c++) uv[dst+c]=Math.round(ids.reduce((sum,v,j)=>sum+uv[3*v+c]*opened.weights[i+j],0))
    uv[dst+2]=s
  }
  // Normalization keeps WebGPU from widening ushort data to uint32.
  // gpu-atlas recovers the integer values before interpolation.
  g.setAttribute('atlasUV',new BufferAttribute(uv,3,true).onUpload(function(){this.array=null}))
}

// A shared corner cannot sample two charts without duplicating the vertex.
// Cover each affected triangle with a single invalid corner, preferring one
// shared by several patches. No CPU index or previously uploaded attributes
// are needed. Any already masked triangle requires no further change.
function maskSeams(uv,n,map,copies,patches) {
  const hits=new Uint16Array(n)
  for (let i=0;i<copies.length;i++) {
    if (copies[i]>=n) throw Error('Lightmap UV vertex out of range')
  }
  for (let i=0;i<patches.length;i+=6) {
    let changed=false
    for (let j=i;j<i+3;j++) {
      const src=patches[j], dst=patches[j+3]
      if (src>=n || src!==(dst<n ? dst : copies[dst-n])) throw Error('Lightmap UV seam vertex mismatch')
      if (dst>=n) {
        changed=true
        if (hits[src]<65535) hits[src]++
      }
    }
    if (!changed) throw Error('Missing duplicate vertex at lightmap UV seam')
  }
  for (let i=0;i<patches.length;i+=6) {
    let winner=-1, best=0
    for (let j=i;j<i+3;j++) {
      const src=patches[j], dst=map ? map[src] : src
      if (dst<0 || !uv[3*dst+2]) { winner=-1; break }
      if (patches[j+3]>=n && hits[src]>best) {
        best=hits[src]
        winner=dst
      }
    }
    if (winner>=0) uv[3*winner+2]=0
  }
}

function install(r, source, {base,data,n,m,k}) {
  const size = n + m, bytes = new Uint8Array(data,16,4*size)
  const g = r.geometry, count = g.attributes.position.count
  const {removed,splits,changed} = r.options
  const map = removed ? new Int32Array(n) : null
  const uv = new Float32Array(3*(count+m))
  // Packed atlas coordinates are quarter texels, delta coded independently
  // in each byte plane. Generated foliage has no baked light coordinates.
  let ul=0, uh=0, vl=0, vh=0, kept=0
  for (let i=0; i<size; i++) {
    ul = (ul + bytes[i]) & 255
    uh = (uh + bytes[i+size]) & 255
    vl = (vl + bytes[i+2*size]) & 255
    vh = (vh + bytes[i+3*size]) & 255
    if (map && i<n) map[i] = removed[i>>3] & (1<<(i&7)) ? -1 : kept++
    const u = ul + 256*uh, v = vl + 256*vh
    if (u===65535 && v===65535) continue
    const dst = i>=n ? count+i-n : map ? map[i] : i
    if (dst<0) continue
    uv[3*dst] = u*.25
    uv[3*dst+1] = v*.25
    uv[3*dst+2] = base
  }
  const copies = new Uint32Array(data,16+4*size,m)
  const patches = new Uint32Array(data,16+4*(size+m),6*k)
  let result = uv
  if (k || m || splits?.length) {
    const {index,extra,values} = stitch(source, n, map, splits, copies, patches, uv)
    if (extra.length) {
      result = new Float32Array(uv.length+values.length)
      result.set(uv)
      result.set(values,uv.length)
    }
    if (m || extra.length) {
      const attributes = extend(g,source,copies,extra)
      // Three.js cannot resize an existing GPU buffer. Dispose its VAOs
      // while still pointing to the old attributes, then reuse the geometry
      // so shadow callbacks, draw groups and stream handles remain valid.
      r.replacing = true
      try { g.dispose() } finally { r.replacing = false }
      g.attributes = attributes
      g.setIndex(new BufferAttribute(index,1).onUpload(source.index.onUploadCallback))
      changed?.()
    }
  }
  g.setAttribute('atlasUV',new BufferAttribute(result,3).onUpload(function(){this.array=null}))
}

function extend(g,source,copies,extra) {
  // Paver joints are generated attributes, dropped on upload even on
  // desktop. Regenerate only if a chart seam actually crossed this mesh.
  if (source.attributes.paverEdge && !source.attributes.paverEdge.array) {
    const scratch = new BufferGeometry()
    scratch.attributes = {...source.attributes}
    scratch.index = source.index
    scratch.userData.joints = source.userData.joints
    paverEdges(scratch)
    source = scratch
  }
  const attributes = {}
  for (const [name,live] of Object.entries(g.attributes)) {
    const a = live.array ? live : source.attributes[name]
    const {array,itemSize,normalized,count} = a
    const dst = new array.constructor((count+copies.length+extra.length)*itemSize)
    dst.set(array)
    let j = array.length
    for (const ids of [copies,extra]) {
      for (let i=0; i<ids.length; i++) {
        const start = ids[i]*itemSize
        for (let c=0; c<itemSize; c++) dst[j++] = array[start+c]
      }
    }
    attributes[name] = new BufferAttribute(dst,itemSize,normalized).onUpload(a.onUploadCallback)
  }
  return attributes
}

// A panel sort moves triangles but preserves winding and vertex order.
// Bucket only patched triples by their first corner, checking all three
// before changing any indices. Duplicate triples consume one patch each.
function stitch(g,n,map,splits,copies,patches,uv) {
  const count = g.attributes.position.count, size = count+copies.length
  const src = g.index.array, k = patches.length/6
  const heads = new Int32Array(k ? count : 0).fill(-1), next = new Int32Array(k)
  let remaining = 0
  for (let i=k-1; i>=0; i--) {
    const p = i*6
    let skip = false
    // A chart cut may only reference a copy of that exact corner.
    for (let j=p; j<p+3; j++) {
      const dst=patches[j+3]
      if (patches[j] !== (dst<n ? dst : copies[dst-n])) throw Error('Lightmap UV seam vertex mismatch')
    }
    for (let j=p; j<p+6; j++) {
      const a = patches[j]
      if (a>=n+copies.length || (j<p+3 && a>=n)) throw Error('Lightmap UV triangle out of range')
      if (a<n && map && map[a]<0) skip=true
      patches[j] = a>=n ? count+a-n : map ? map[a] : a
    }
    if (skip) continue
    const start = patches[p]
    next[i] = heads[start]
    heads[start] = i
    remaining++
  }
  for (let i=0; i<copies.length; i++) {
    if (copies[i]>=n) throw Error('Lightmap UV vertex out of range')
    if (map) copies[i] = Math.max(0,map[copies[i]])
  }
  const extra=[], values=[]
  let index
  function output() {
    if (!index) index = size<65536 ? new Uint16Array(src) : new Uint32Array(src)
    return index
  }
  let split = 0
  const endSplit=splits?.length ?? 0
  for (let i=0; i<src.length && (remaining || split<endSplit);) {
    const divide = splits?.[split]===i
    const a=divide?splits[split+2]:src[i], b=divide?splits[split+3]:src[i+1], c=divide?splits[split+4]:src[i+2]
    let x=a, y=b, z=c
    if (remaining) {
      let prev=-1
      for (let j=heads[a]; j>=0; prev=j,j=next[j]) {
        const p=j*6
        if (patches[p+1]!==b || patches[p+2]!==c) continue
        if (prev<0) heads[a]=next[j]
        else next[prev]=next[j]
        x=patches[p+3]; y=patches[p+4]; z=patches[p+5]
        remaining--
        if (!divide) {
          const out=output()
          out[i]=x; out[i+1]=y; out[i+2]=z
        }
        break
      }
    }
    if (!divide) { i+=3; continue }
    const end=splits[split+1]
    split+=5
    // Lawn bevels are added after export. Use the parent triangle's own
    // chart for each new point, including both sides of a texture seam.
    const p=g.attributes.position.array
    const dx=p[3*b]-p[3*a], dz=p[3*b+2]-p[3*a+2]
    const ex=p[3*c]-p[3*a], ez=p[3*c+2]-p[3*a+2]
    const det=dx*ez-dz*ex
    const valid=uv[3*x+2] && uv[3*y+2] && uv[3*z+2] && Math.abs(det)>1e-12
    for (; i<end; i++) {
      const v=src[i]
      if (v<n) {
        const dst=v===a?x:v===b?y:z
        if (v!==dst) output()[i]=dst
      } else if (valid) {
        const u=p[3*v]-p[3*a], w=p[3*v+2]-p[3*a+2]
        const s=(u*ez-w*ex)/det, t=(w*dx-u*dz)/det
        const U=uv[3*x]*(1-s-t)+uv[3*y]*s+uv[3*z]*t
        const V=uv[3*x+1]*(1-s-t)+uv[3*y+1]*s+uv[3*z+1]*t
        if (uv[3*v+2] && (Math.abs(uv[3*v]-U)>.5 || Math.abs(uv[3*v+1]-V)>.5)) {
          const dst=size+extra.length
          if (dst>=65535 && output() instanceof Uint16Array) index=new Uint32Array(index)
          output()[i]=dst
          extra.push(v)
          values.push(U,V,uv[3*x+2])
        } else {
          uv[3*v]=U; uv[3*v+1]=V; uv[3*v+2]=uv[3*x+2]
        }
      }
    }
  }
  // Faces that were taken out of a mesh by hand are no longer found; the others keep their light. It used to fail for the whole
  // building, which then stood without baked light and tried again every fifteen seconds.
  // Of a wing that gave way to a newer one nearly all are gone: as many as there are faces without area.
  let gone=0
  if (remaining>k*.5) for (let i=0;i<src.length;i+=3) if (src[i]===src[i+1] || src[i+1]===src[i+2] || src[i]===src[i+2]) gone++
  if (remaining>k*.5 && remaining>gone) throw Error('Lightmap UV seams do not match the source triangles')
  if (remaining) console.info('Lightmap UV: '+remaining+' of '+k+' seam faces are gone from this mesh')
  return {index:index??src,extra,values}
}
