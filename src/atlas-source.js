import {mobile} from './device.js'
import {fast} from './fast.js'
import {atlasStep} from './capture-budget.js'
import {note} from './frame-notes.js'
import {atlasCells} from './ios-atlas-cells.js'
import {lightVersion,otherLight} from './light-version.js'
import landingRows from './sedgewick-atlas.json' with {type:'json'}
import { packedPages } from './squeeze.js'
import { squeeze } from './astc.js'
import { backup } from './light-files.js'

// The manifest can grow as new meshes are published. Within one version the
// numbered parts are immutable. Do no work until the walk asks for the atlas.
const root=(import.meta.env?.VITE_ATLAS_ROOT ||
  (lightVersion>=5 && import.meta.env?.VITE_LIGHT || 'https://raw.githubusercontent.com/ZijiaZhang/ubc-lightmaps/main/')+'v'+lightVersion+'/').replace(/\/?$/, '/')
const side=642, maxPart=384*1024
const maxBundle=1024*1024
const channels=['sky','sun','gold','night']
// The morning was baked by itself: the same pages, packed in a folder beside the others
// under the channel of the evening. Its list is asked for with the first page.
const dawnRoot='../v'+lightVersion+'-dawn/'
let dawnPacks
async function dawnList() {
  const {version,meshes}=await gunzip([await download(dawnRoot+'index.bin',true)]).json()
  if (version!==lightVersion) throw Error('Another morning')
  return new Map(meshes)
}
const pending=new Map(), waiting=[]
const landings=new Map(landingRows.map(row=>[row[0],row]))
let active=0

export function atlasTraffic() {
  return {active,waiting:waiting.length}
}

async function download(path,manifest=false,local=false,size=0,range=null) {
  if (active>=(mobile?1:4)) await new Promise(resolve=>waiting.push(resolve))
  else active++
  try {
    for (let attempt=0;attempt<3;attempt++) {
      if (attempt) {
        // Older Safari sends a preflight for Range, which GitHub's raw host
        // refuses. Ask for the complete pack instead.
        range=null
        await new Promise(resolve=>setTimeout(resolve,350*attempt))
      }
      const controller=new AbortController()
      const timer=setTimeout(()=>controller.abort(),12000)
      let permanent=false
      try {
        const response=await fetch(local?path:root+path,{
          signal:controller.signal,priority:'low',credentials:'omit',
          headers:range ? {Range:'bytes='+range.start+'-'+(range.end-1)} : undefined,
          cache:(manifest && !local) || attempt ? 'no-cache' : 'default',
        })
        if (!response.ok) {
          permanent=response.status<500 && ![408,429].includes(response.status)
          throw Error('HTTP '+response.status)
        }
        const bytes=await response.arrayBuffer()
        if (size) {
          // Raw file hosts can serve the complete pack even for a byte range.
          const partial=response.status===206
          if (partial && !range || bytes.byteLength!==(partial ? range.end-range.start : size))
            throw Error('Invalid lightmap bundle length')
          const contentRange=response.headers.get('Content-Range')
          if (partial && contentRange && contentRange!=='bytes '+range.start+'-'+(range.end-1)+'/'+size)
            throw Error('Invalid lightmap byte range')
        } else if (!bytes.byteLength || (!manifest && bytes.byteLength>maxPart)) throw Error('Invalid lightmap chunk size')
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

// Cache compressed parts only, up to 192 MiB outside iOS. The packs of v3 are
// small, so more of them fit.
// Evict in batches to avoid enumerating hundreds of requests per download.
// If private browsing disables storage, the HTTP path still works.
const limit=lightVersion===2 ? 192 : 512
let storage, free=0, writes=Promise.resolve()
async function openCache() {
  try {return await globalThis.caches?.open('ubc-lightmaps-v'+lightVersion)} catch {return null}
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
  // Avoid a second copy of each response in CacheStorage on iOS. Immutable
  // packets can still use the browser's own HTTP cache.
  const cache=mobile ? null : await (storage??=openCache())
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

// A packet always contains whole pages. Adjacent visible pages reuse one
// download. Keep a small bounded cache of compressed bytes, never bitmaps.
const bundles=new Map()
async function bundleBytes(mesh,record,channel) {
  const [,pack,start]=record
  const size=mesh.packs[0][pack], path=(mesh.folder??'')+mesh.base+'/pack-'+pack+'.bin'
  const end=start+record.slice(3,4+channel).reduce((a,b)=>a+b,0)
  // On iOS fetch just sky through the selected channel for sparse requests.
  // If the host ignores Range, remember the complete pack instead.
  const range=mobile && 2*(end-start)<size ? {start,end} : null
  if (bundles.has(path)) {
    const bytes=bundles.get(path)
    bundles.delete(path)
    bundles.set(path,bytes)
    return bytes.subarray(start,end)
  }
  const key=range ? path+'@'+start+'-'+end : path
  if (!pending.has(key)) {
    const task=download(path,false,false,size,range).then(buffer=>{
      const bytes=new Uint8Array(buffer)
      if (bytes.length===size) {
        bundles.set(path,bytes)
        if (bundles.size>(mobile?2:8)) bundles.delete(bundles.keys().next().value)
      }
      return bytes
    }).finally(()=>pending.delete(key))
    pending.set(key,task)
  }
  const bytes=await pending.get(key)
  return bytes.length===size ? bytes.subarray(start,end) : bytes
}

function gunzip(parts) {
  // The gzip member spans the parts. Decode only after restoring their order.
  return new Response(new Blob(parts).stream().pipeThrough(new DecompressionStream('gzip')))
}

// The 48 m overlap preserves all 32 m candidates for another 16 m across
// the boundary. Keep a little hysteresis to avoid oscillating at a seam.
export function atlasArea(point,previous) {
  if (!mobile || otherLight || import.meta.env?.VITE_ATLAS_ROOT) return 'global'
  const {x,z}=point
  if (previous) {
    const [i,j]=previous.split('_').map(Number)
    if (Math.abs(x-i*256-128)<140 && Math.abs(z-j*256-128)<140) return previous
  }
  return Math.floor(x/256)+'_'+Math.floor(z/256)
}
const positive=n=>Number.isSafeInteger(n) && n>0
export async function atlasIndex(area) {
  let data
  if (area==='global') data=await download('index.bin',true)
  else {
    const url=atlasCells[area]
    if (!url) return new Map()
    data=await download(backup(url.replace('./finishes/','')),true,true)
  }
  const {version,meshes:source}=await gunzip([data]).json()
  if (![1,2,3,4,5].includes(version) || !Array.isArray(source) || (!import.meta.env?.VITE_ATLAS_ROOT && version!==lightVersion))
    throw Error('Unsupported lightmap index version')
  // Keep the original numeric rows, shared by the planner and downloader.
  // Splitting every page into two arrays and two objects at startup used to
  // duplicate the entire campus index while the JSON was still in memory.
  const byMesh=new Map(), seen=new Set()
  for (const original of source) {
    const overlay=version===1 && !import.meta.env?.VITE_ATLAS_ROOT
    const landing=overlay && landings.get(original[0])
    const [id,base,uv,regions,packs]=landing || original
    if (typeof id!=='string' || !id || byMesh.has(id) || !positive(base) || !positive(uv) || !Array.isArray(regions))
      throw Error('Invalid lightmap mesh index')
    // The joint museum rebake keeps v1's charts and UV addresses. Use new
    // URLs only for those colour and sky packets, including on iOS.
    const mesh={base,uv,regions}
    if (version>=2) {
      const [sizes,records]=packs??[]
      if (!Array.isArray(sizes) || !sizes.every(n=>positive(n) && n<=maxBundle) ||
          !Array.isArray(records) || records.length!==regions.length)
        throw Error('Invalid lightmap bundle index · '+id)
      for (let i=0;i<records.length;i++) {
        const [local,pack,start,...lengths]=records[i]
        if (local!==regions[i][0] || !Number.isSafeInteger(pack) || !sizes[pack] ||
            !Number.isSafeInteger(start) || start<0 || lengths.length!==4 || !lengths.every(positive) ||
            lengths.reduce((a,b)=>a+b,start)>sizes[pack]) throw Error('Invalid lightmap bundle offset · '+id)
      }
      mesh.packs=packs
    }
    if (id.startsWith('beaty/') && overlay)
      mesh.pagePath='../beaty12/'+base
    if (landing) {
      mesh.pagePath='../sedgewick12/'+base
      // Raising Stair C changed the two southern chart layouts. Bind the
      // new coordinates and colours together, even with v1 in the cache.
      if (base===261249 || base===261665) mesh.uvPath=mesh.pagePath
    }
    byMesh.set(id,mesh)
    for (const row of regions) {
      const local=row[0], page=base+local
      if (!Number.isSafeInteger(local) || local<0 || !positive(page) || seen.has(page) ||
          !Array.isArray(row) || row.length!==11)
        throw Error('Invalid lightmap page index · '+id)
      for (let i=1;i<11;i++) {
        // Six coordinates, then the packet count for each of four channels.
        if (i<7 ? !Number.isFinite(row[i]) : !positive(row[i])) throw Error('Invalid lightmap page index · '+id)
      }
      seen.add(page)
    }
  }
  return byMesh
}

// Which pages can be seen from each 4 m square, traced offline by
// tools/campus/atlas_views.py. Lists run from near to far. `end` is the
// distance at which a list stops being complete. Eyes below `cellar` are in the
// museum galleries, which have a table of their own under the open campus.
const square=4, cellar=93.46
export async function atlasViews(area) {
  if (area==='global' || !atlasCells[area]) return null
  try {
    const bytes=await download(backup('atlas-views/v'+lightVersion+'/'+area+'.bin'),true,true)
    return decodeViews(await gunzip([bytes]).arrayBuffer())
  } catch (error) {
    console.warn('Choosing lightmap pages by their bounds',error)
    return null
  }
}

export function decodeViews(data,first=0) {
  const [version,x0,z0,w,h,pages]=new Int32Array(data,first,6)
  if (version!==1) throw Error('Unsupported lightmap view version')
  const ids=new Uint32Array(data,first+24,pages)
  const starts=new Uint32Array(w*h+1), bytes=new Uint8Array(data)
  let at=first+24+4*pages
  const counts=bytes.subarray(at,at+=w*h), ends=bytes.subarray(at,at+=w*h)
  for (let i=0;i<w*h;i++) starts[i+1]=starts[i]+counts[i]
  const n=starts[w*h]
  const low=bytes.subarray(at,at+=n), high=bytes.subarray(at,at+=n), far=bytes.subarray(at,at+n)
  const end=at+n, below=end<bytes.length ? decodeViews(data,Math.ceil(end/4)*4) : null
  if (end>bytes.length) throw Error('Invalid lightmap view table')
  let last=-1, result=null
  return (x,z,y)=>{
    const lower=below && y<cellar && below(x,z)
    if (lower) return lower
    const i=Math.floor(x/square)-x0, j=Math.floor(z/square)-z0
    if (i<0 || j<0 || i>=w || j>=h) return null
    const k=j*w+i
    if (k===last) return result
    last=k
    const list=[]
    for (let m=starts[k];m<starts[k+1];m++) list.push({page:ids[low[m]+256*high[m]],distance:far[m]/4})
    return result=list.length ? {pages:list,end:ends[k]/4} : null
  }
}

// A street tile whose corners changed after the bake (tools/campus/fewer) names
// its own coordinates. Tile and coordinates then fit whatever the browser kept.
export async function loadAtlasUV({base,uv,uvPath=base},own) {
  const data=await packet(own ? base+'/uv-'+own.name+'-' : uvPath+'/uv-',own ? own.files : uv,parts=>atlasStep('Unpacking lightmap UVs',()=>gunzip(parts).arrayBuffer()))
  return {base,data}
}

let context
async function pixels(parts) {
  // Both images are opaque data textures. Keep encoded channel values and
  // top-down row order. Do not pass them through Three's colour management.
  const blob=new Blob(parts,{type:'image/webp'})
  const url=mobile ? URL.createObjectURL(blob) : null
  const image=mobile ? new Image() : await createImageBitmap(blob,{
    colorSpaceConversion:'none',premultiplyAlpha:'none',imageOrientation:'none',
  })
  try {
    if (mobile) {
      image.src=url
      await image.decode()
    }
    if (image.width!==side || image.height!==side) throw Error('Invalid lightmap page dimensions')
    if (!context) {
      const canvas=document.createElement('canvas')
      canvas.width=canvas.height=side
      context=canvas.getContext('2d',{willReadFrequently:true,alpha:false})
    }
    const since=performance.now()
    context.drawImage(image,0,0)
    const {data}=context.getImageData(0,0,side,side)
    note('light',since)
    return new Uint8Array(data.buffer,data.byteOffset,data.byteLength)
  } finally {
    if (url) {
      image.removeAttribute('src')
      URL.revokeObjectURL(url)
    } else image.close()
  }
}

// With ?fast=1: read the pictures in a worker where the browser
// can. The bytes are the same. The worker starts with the first page it is asked for.
let reader, asked=0
const answers=new Map()
let working=true
function readPage(color,sky) {
  if (!reader) {
    try {reader=new Worker(new URL('./atlas-pixels.js',import.meta.url),{type:'module'})} catch (error) {
      working=false
      return Promise.reject(error)
    }
    reader.onmessage=({data:{id,color,error}})=>{
      const {resolve,reject}=answers.get(id)
      answers.delete(id)
      if (error) reject(Error(error))
      else resolve(color)
    }
    reader.onerror=()=>{
      working=false
      for (const {reject} of answers.values()) reject(Error('No worker'))
      answers.clear()
    }
  }
  return new Promise((resolve,reject)=>{
    answers.set(++asked,{resolve,reject})
    // The bundle stays in the cache here, so send copies.
    const a=color.slice(), b=sky.slice()
    reader.postMessage({id:asked,color:a,sky:b,packed:packedPages()},[a.buffer,b.buffer])
  })
}

export async function loadAtlasPage(page,key,mesh) {
  if (key==='dawn') {
    const packs=(await (dawnPacks??=dawnList().catch(error=>{dawnPacks=null; throw error}))).get(mesh.base)
    if (!packs) throw Error('No morning light · '+page)
    mesh={...mesh,packs,folder:dawnRoot}
    key='gold'
  }
  const channel=channels.indexOf(key)
  // v1 has at most 416 local pages per mesh. Only look up the few pages
  // being downloaded, so the duplicate-page set can go after validation.
  const index=mesh?.regions.findIndex(row=>mesh.base+row[0]===page)
  const tile=mesh?.regions[index]
  if (!tile || channel<1) throw Error('Missing lightmap page · '+page+' '+key)
  const record=mesh.packs?.[1][index]
  const data=record && await bundleBytes(mesh,record,channel)
  if (fast && data && working && globalThis.OffscreenCanvas) {
    const pair=[data.subarray(data.length-record[3+channel]),data.subarray(0,record[3])]
    const read=await readPage(...pair).catch(()=>null)
    // Otherwise the way below, which also reports what is wrong.
    if (read) return read
  }
  const decode=(i,parts)=>atlasStep(i?'Decoding lightmap':'Decoding skylight',()=>pixels(parts))
  const get=i=>data ? decode(i,[i ? data.subarray(data.length-record[3+i]) : data.subarray(0,record[3])]) :
    packet((mesh.pagePath??mesh.base)+'/'+tile[0]+'-'+channels[i]+'-',tile[7+i],parts=>decode(i,parts))
  // One decoder surface at a time on iOS. Release the first bitmap
  // before opening the second and keep just its channel bytes.
  const [color,sky]=mobile ? [await get(channel),await get(0)] :
    await Promise.all([get(channel),get(0)])
  for (let i=0;i<color.length;i+=4) color[i+3]=sky[i]
  return packedPages() ? squeeze(color,side,side) : color
}
