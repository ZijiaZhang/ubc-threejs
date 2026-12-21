import { BufferAttribute, BufferGeometry } from 'three'
import { loadAtlasUV } from './atlas-source.js'
import { atlasStep } from './capture-budget.js'
import { paverEdges } from './paver-edges.js'
import { mobile } from './device.js'
import { features } from './features.js'

// A registration belongs to one lifetime of a full-detail stream. A late
// response must never patch the next copy of a tile after a teleport.
const live = new Map()
// The texture pool alone does not bound memory. One page of a large
// building can require a new index and a copy of every vertex attribute.
// Bound both the largest mobile rebuild and cumulative extra geometry.
const vertexLimit=110000, mobileBytes=12*1024*1024
let used=0
export function atlasIDs() { return live.keys() }

export function registerAtlas(mesh, id, options = {}) {
  if (!features.atlas) return
  const geometry = mesh.geometry
  const count=geometry.attributes.position.count
  if (mobile && Math.max(count,options.count??0)>vertexLimit) return
  const record = {geometry, options, retry:0, cost:0, estimate:count*12}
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
  if (r.retry > performance.now() || !mesh) return false
  r.pending = loadAtlasUV(mesh).then(async packet => {
    if (!packet || live.get(id) !== r) return false
    const {base, data} = packet
    const [n,m,k,version] = new Uint32Array(data,0,4)
    const g = r.geometry
    if (version !== 1 || !n || (!!k !== !!m) || n !== (r.options.count ?? g.attributes.position.count) ||
        data.byteLength !== 16 + 4*(n + 2*m + 6*k) || !(base > 0))
      throw Error('光照 UV 数据与网格版本不符')
    if (mobile) {
      // Charge for the UV, extra corners on both CPU and GPU, and any
      // promotion from a 16-bit to a 32-bit index. One UV job runs at once.
      const count=g.attributes.position.count
      const wide=count<65536 && count+m>=65536
      r.estimate=(count+m)*12+m*80+(wide?g.index.count*4:0)
      if (count+m>vertexLimit*1.5) r.estimate=Infinity
      if (used+r.estimate>mobileBytes) return false
    }
    // Display-only mobile tiles release the CPU arrays on upload. Only
    // reload them for a chart seam that actually requires vertex copies.
    // Never hold a capture slot across a network wait. Check the arrays
    // inside the slot, since a draw can drop them while we are queued.
    const apply=source=>atlasStep('更新接缝',()=>{
      if (live.get(id)!==r) return false
      if (m && !source.index.array) return null
      install(r, source, {base,data,n,m,k})
      return true
    })
    let installed=await apply(g)
    if (installed===null && live.get(id)===r) installed=await apply(await r.options.restore())
    if (!installed || live.get(id)!==r) return false
    if (mobile) {
      r.cost=r.estimate
      used+=r.cost
    }
    r.ready = true
    r.options = null
    return true
  }).catch(error => {
    if (live.get(id) === r) {
      console.warn('光照 UV 稍后重试', id, error)
      r.retry = performance.now() + 15000
    }
    return false
  }).finally(() => { r.pending = null })
  return r.pending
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
      if (patches[j] !== (dst<n ? dst : copies[dst-n])) throw Error('光照 UV 接缝顶点不匹配')
    }
    for (let j=p; j<p+6; j++) {
      const a = patches[j]
      if (a>=n+copies.length || (j<p+3 && a>=n)) throw Error('光照 UV 三角形越界')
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
    if (copies[i]>=n) throw Error('光照 UV 顶点越界')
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
  if (remaining) throw Error('光照 UV 接缝与原始三角形不一致')
  return {index:index??src,extra,values}
}
