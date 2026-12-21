import {mobile} from './device.js'

// The manifest can grow as new meshes are published. Within one version the
// numbered parts are immutable. Do no work until the walk asks for the atlas.
const root=(import.meta.env?.VITE_ATLAS_ROOT ||
  'https://raw.githubusercontent.com/ZijiaZhang/ubc-lightmaps/main/v1/').replace(/\/?$/, '/')
const side=642, maxPart=384*1024
const channels=['sky','sun','gold','night']
const pending=new Map(), waiting=[]
let active=0

async function download(path,manifest=false) {
  if (active>=(mobile?2:4)) await new Promise(resolve=>waiting.push(resolve))
  else active++
  try {
    for (let attempt=0;attempt<3;attempt++) {
      if (attempt) await new Promise(resolve=>setTimeout(resolve,350*attempt))
      const controller=new AbortController()
      const timer=setTimeout(()=>controller.abort(),12000)
      let permanent=false
      try {
        const response=await fetch(root+path,{
          signal:controller.signal,priority:'low',credentials:'omit',
          cache:manifest || attempt ? 'no-cache' : 'default',
        })
        if (!response.ok) {
          permanent=response.status<500 && ![408,429].includes(response.status)
          throw Error('HTTP '+response.status)
        }
        const bytes=await response.arrayBuffer()
        if (!bytes.byteLength || (!manifest && bytes.byteLength>maxPart)) throw Error('分片大小异常')
        return bytes
      } catch(error) {
        if (permanent || attempt===2) throw Error(path+' · '+error.message)
      } finally {clearTimeout(timer)}
    }
  } finally {
    // Pass the slot directly to the next waiter.
    if (waiting.length) waiting.shift()()
    else active--
  }
}

// Cache compressed parts only, up to 72 MiB on iOS or 192 MiB elsewhere.
// Evict in batches to avoid enumerating hundreds of requests per download.
// If private browsing disables storage, the HTTP path still works.
const limit=mobile?192:512
let storage, free=0, writes=Promise.resolve()
async function openCache() {
  try {return await globalThis.caches?.open('ubc-lightmaps-v1')} catch {return null}
}
function remember(cache,url,bytes) {
  writes=writes.then(async()=>{
    if (!free) {
      const keys=await cache.keys()
      const count=Math.max(0,keys.length-limit+32)
      for (const key of keys.slice(0,count)) await cache.delete(key)
      free=limit-keys.length+count
    }
    free--
    await cache.put(url,new Response(bytes))
  }).catch(()=>{free=0})
}

async function readPacket(prefix,count,decode) {
  const cache=await (storage??=openCache())
  const paths=Array.from({length:count},(_,i)=>prefix+i+'.bin')
  const cached=new Set()
  let parts=await Promise.all(paths.map(async path=>{
    if (cache) {
      try {
        const match=await cache.match(root+path)
        if (match) {
          const data=await match.arrayBuffer()
          cached.add(path)
          return data
        }
      } catch { /* Continue with an ordinary fetch. */ }
    }
    return download(path)
  }))
  let result
  try {result=await decode(parts)}
  catch (error) {
    if (!cached.size) throw error
    // A bad stored block must not keep this page broken across visits.
    parts=await Promise.all(paths.map((path,i)=>cached.has(path)?download(path):parts[i]))
    result=await decode(parts)
    cached.clear()
  }
  if (cache) paths.forEach((path,i)=>{
    if (!cached.has(path)) remember(cache,root+path,parts[i])
  })
  return result
}

function packet(prefix,count,decode) {
  if (!pending.has(prefix)) {
    const task=readPacket(prefix,count,decode).finally(()=>pending.delete(prefix))
    pending.set(prefix,task)
  }
  return pending.get(prefix)
}

function gunzip(parts) {
  // The gzip member spans the parts. Decode only after restoring their order.
  return new Response(new Blob(parts).stream().pipeThrough(new DecompressionStream('gzip')))
}

let manifest, meshes
const positive=n=>Number.isSafeInteger(n) && n>0
async function readIndex() {
  const {version,meshes:source}=await gunzip([await download('index.bin',true)]).json()
  if (version!==1 || !Array.isArray(source)) throw Error('光照索引版本不兼容')
  // Keep the original numeric rows, shared by the planner and downloader.
  // Splitting every page into two arrays and two objects at startup used to
  // duplicate the entire campus index while the JSON was still in memory.
  const byMesh=new Map(), seen=new Set()
  for (const [id,base,uv,regions] of source) {
    if (typeof id!=='string' || !id || byMesh.has(id) || !positive(base) || !positive(uv) || !Array.isArray(regions))
      throw Error('光照网格索引无效')
    byMesh.set(id,{base,uv,regions})
    for (const row of regions) {
      const local=row[0], page=base+local
      if (!Number.isSafeInteger(local) || local<0 || !positive(page) || seen.has(page) ||
          !Array.isArray(row) || row.length!==11)
        throw Error('光照分页索引无效 · '+id)
      for (let i=1;i<11;i++) {
        // Six coordinates, then the packet count for each of four channels.
        if (i<7 ? !Number.isFinite(row[i]) : !positive(row[i])) throw Error('光照分页索引无效 · '+id)
      }
      seen.add(page)
    }
  }
  meshes=byMesh
  return byMesh
}

export function atlasIndex() {
  return manifest??=readIndex().catch(error=>{
    manifest=null
    throw error
  })
}

export function hasUV(id) {
  return meshes?.has(id)??false
}

export async function loadAtlasUV(id) {
  await atlasIndex()
  const mesh=meshes.get(id)
  if (!mesh) throw Error('缺少光照坐标 · '+id)
  const {base,uv}=mesh
  const data=await packet(base+'/uv-',uv,parts=>gunzip(parts).arrayBuffer())
  return {base,data}
}

let context
async function pixels(parts) {
  // Both images are opaque data textures. Keep encoded channel values and
  // top-down row order. Do not pass them through Three's colour management.
  const image=await createImageBitmap(new Blob(parts,{type:'image/webp'}),{
    colorSpaceConversion:'none',premultiplyAlpha:'none',imageOrientation:'none',
  })
  try {
    if (image.width!==side || image.height!==side) throw Error('光照分页尺寸错误')
    if (!context) {
      const canvas=document.createElement('canvas')
      canvas.width=canvas.height=side
      context=canvas.getContext('2d',{willReadFrequently:true,alpha:false})
    }
    context.drawImage(image,0,0)
    const {data}=context.getImageData(0,0,side,side)
    return new Uint8Array(data.buffer,data.byteOffset,data.byteLength)
  } finally {image.close()}
}

export async function loadAtlasPage(page,key,id) {
  await atlasIndex()
  const mesh=meshes.get(id), channel=channels.indexOf(key)
  // v1 has at most 416 local pages per mesh. Only look up the few pages
  // being downloaded, so the duplicate-page set can go after validation.
  const tile=mesh?.regions.find(row=>mesh.base+row[0]===page)
  if (!tile || channel<1) throw Error('光照分页不存在 · '+page+' '+key)
  const get=i=>packet(mesh.base+'/'+tile[0]+'-'+channels[i]+'-',tile[7+i],pixels)
  // One decoder surface at a time on iOS. Release the first bitmap
  // before opening the second and keep just its channel bytes.
  const [color,sky]=mobile ? [await get(channel),await get(0)] :
    await Promise.all([get(channel),get(0)])
  for (let i=0;i<color.length;i+=4) color[i+3]=sky[i]
  return color
}
