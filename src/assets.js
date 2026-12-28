import * as T from 'three';
import { mobile } from './device.js'
import { lanes } from './film-shelf.js';
import { smallTextures } from './detail-size.js';
import { features } from './features.js';
import { taken } from './ahead.js';
import { mended } from './film-mode.js';
import { patient } from './patient.js';
import { restoreTile, restoreOwnedTile, tileExtra } from './tile-codec.js';
import { scanParts } from './scan-parts.js';
import { mobileMaps, mobileParts } from './mobile-maps.js';
import { loadPacked } from './astc-textures.js';
import { engine } from './gpu-mode.js';
import { fast } from './fast.js';
import { notes, stay } from './frame-notes.js';
import { stroll } from './arrival.js';

// Keep bandwidth available for the next footstep even while distant layers
// are streaming. The queue covers transfers, decompression and image decoding.
const queues = [[], [], []]
const active = [0, 0, 0]
const tasks = new Map()
// On iOS decompression, the resulting JS arrays and the WebGL upload
// share memory. Surface lighting has its own one-packet queue, so leave
// just one other background slot when it runs alongside reflections.
const parallel = mobile ? 4 : 12
const background = !mobile ? 8 : features.atlas && (features.glass || features.water) ? 1 : 2
// A cached street can decode faster than WebKit retires the previous view's
// GL uploads. Space background packets by their decoded cost during a walk.
// The collision ring has its own priority and never waits for this timer.
let walking=false, nextPacket=0, wake, lastBackground=-Infinity, turning=false
export function turningStream(active) {
  turning=active
}
export function walkingStream(active) {
  // For the debug overlay, and with ?fast=1 for the pace of what arrives.
  stay.walking=active
  stroll(active)
  if (!mobile) return
  walking=active
  if (!active) {
    nextPacket=0
    lastBackground=-Infinity
    turning=false
    clearTimeout(wake)
    wake=null
    pump()
  }
}
function pump() {
  while (queues[0][0]?.urgent || active[0]+active[1]+active[2]<(walking ? 2 : lanes(parallel))) {
    const rank = queues[0].length ? 0 :
      queues[1].length && active[1]+active[2]<lanes(background) ? 1 :
      queues[2].length && active[2]<(mobile ? 1 : lanes(3)) && active[1]+active[2]<lanes(background) ? 2 : -1
    if (rank<0) return
    if (walking && rank>0) {
      // Keep making progress through long turns. A cached burst must not
      // monopolise the thread that consumes pointer events.
      const now=performance.now()
      const wait=Math.max(nextPacket,turning ? lastBackground+120 : 0)-now
      if (wait>0) {
        wake??=setTimeout(()=>{ wake=null; pump() },Math.ceil(wait))
        return
      }
      lastBackground=now
    }
    const job = queues[rank].shift()
    active[rank]++
    job.started = true
    job.run().then(job.resolve,job.reject).finally(()=>{
      active[rank]--
      tasks.delete(job.id)
      pump()
    })
  }
}
function request(id,priority,run) {
  let job=tasks.get(id)
  if (!job) {
    job={id,priority,run}
    job.promise=new Promise((resolve,reject)=>Object.assign(job,{resolve,reject}))
    tasks.set(id,job)
    queues[priority].push(job)
  } else if (!job.started && priority<job.priority) {
    const q=queues[job.priority]
    q.splice(q.indexOf(job),1)
    job.priority=priority
    queues[priority].push(job)
  }
  pump()
  return job.promise
}
let decoded=0
export const traffic=()=>({active:[...active],waiting:queues.map(q=>q.length),decoded})

async function retry(url,read) {
  for (let attempt=0;;attempt++) {
    try { return await read(attempt) }
    catch (error) {
      if (attempt>=2 || error.permanent) throw new Error(url+' · '+(error.message||'Network error'))
      await new Promise(resolve=>setTimeout(resolve,500*2**attempt+Math.random()*250))
    }
  }
}
async function load(url,priority,attempt) {
  // What the demo film fetched ahead of its camera (ahead.js). Nothing on a walk.
  const kept=!attempt && taken(url)
  if (kept) {
    const ready=await kept
    if (ready) return ready
  }
  const options={priority:priority?'low':'high',cache:attempt?'reload':'default'}
  // With a film or ?fast=1 a transfer that hangs is given up and asked again, see patient.js.
  const response = await (mended() ? patient(url,options) : fetch(url,options))
  if (!response.ok) {
    const e=new Error('HTTP '+response.status)
    e.permanent=response.status<500 && ![408,429].includes(response.status)
    throw e
  }
  return response
}
export function json(url,priority=0) {
  return request(url,priority,()=>retry(url,async attempt=>(await load(url,priority,attempt)).json()))
}
function gzip(id,url,priority) {
  return request(id,priority,()=>retry(url,async attempt=>{
    const {body}=await load(url,priority,attempt)
    const buffer=await new Response(body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()
    decoded+=buffer.byteLength
    notes.bytes+=buffer.byteLength
    if (walking) {
      const now=performance.now()
      // Aim for 16 MiB/s with a bounded delay after large or urgent loads.
      nextPacket=Math.min(now+240,Math.max(now,nextPacket)+1000*buffer.byteLength/(16*1024*1024))
    }
    return buffer
  }))
}
export function unpack(url,priority=0) {
  return gzip(url,url,priority)
}
export function binary(url,priority=0) {
  return request(url,priority,()=>retry(url,async attempt=>(await load(url,priority,attempt)).arrayBuffer()))
}
// The files of a room belong together. Raise the version with every export, or
// the browser cache may pair a new index with old meshes.
// One of them alone has a newer version: its banner no longer hangs over the roof.
export const roomFile=path=>'./rooms/'+path+(path.startsWith('aerl/') ? '?v=14' : '?v=13')
// An owner may overwrite or detach the packet after use. A simultaneous
// UV restore needs its own bytes even if the same URL is in flight.
export function unpackMesh(url,priority=0) {
  const id='mesh:'+url
  return gzip(tasks.has(id) ? Symbol() : id,url,priority)
}
export function promote(id,priority) {
  if (tasks.has(id)) request(id,priority)
}
export const promoteMesh=(url,priority)=>promote('mesh:'+url,priority)
// For small files that a visitor stands still for or is about to walk on. Both
// places of a walk can be taken by buildings of 5 to 20 MiB, so these start at once.
export function urgentMesh(url) {
  const job=tasks.get('mesh:'+url)
  if (!job || job.started) return
  const q=queues[job.priority]
  q.splice(q.indexOf(job),1)
  job.priority=0
  job.urgent=true
  queues[0].unshift(job)
  pump()
}
export const gpuTexture=(key,priority=0)=>loadPacked(key,priority,unpackMesh)
// With ?fast=1, WebGPU and a computer. The upload of a picture element decodes it
// on the spot, in the middle of the compilation. A bitmap is decoded beside the
// page. Phones keep the elements: the browser can drop their pixels, those of a
// bitmap stay.
const bitmaps=fast && engine==='webgpu' && !mobile
async function bitmap(blob) {
  const map=new T.Texture(await createImageBitmap(blob,{premultiplyAlpha:'none',colorSpaceConversion:'none'}))
  map.needsUpdate=true
  return map
}
// For pictures that are sent to the card once and never read again. The bitmap
// would keep its pixels in memory for the whole walk, the size alone stays.
// Whoever draws such a picture into a canvas later finds it closed.
export function letGo(map) {
  const {image}=map
  if (!bitmaps || !(image instanceof ImageBitmap)) return
  map.onUpdate=()=>{
    map.onUpdate=null
    // three still asks for the size right after the upload.
    queueMicrotask(()=>{
      map.source.data={width:image.width,height:image.height}
      image.close()
    })
  }
}
export async function texture(url,priority=0,raw=false) {
  // Select the encoded asset before fetching or decoding any full parts.
  if (smallTextures) url=mobileMaps[url] ?? url
  if (smallTextures && !raw) {
    const compressed=await gpuTexture(url,priority)
    if (compressed) return compressed
  }
  const pieces=mobileParts[url] ?? scanParts[url]
  const loader=new T.TextureLoader()
  const asBitmap=bitmaps && !url.includes('/walls/')     // wall-stream.js takes its pictures apart
  if (!pieces) return request(url,priority,()=>retry(url,asBitmap ? async attempt=>bitmap(await (await load(url,priority,attempt)).blob()) : ()=>loader.loadAsync(url)))
  // Don't hold a network slot while waiting on the child requests.
  const parts=await Promise.all(pieces.map(path=>request(path,priority,
    ()=>retry(path,async attempt=>(await load(path,priority,attempt)).arrayBuffer()))))
  const joined=new Blob(parts,{type:url.endsWith('.jpg')?'image/jpeg':'image/webp'})
  if (asBitmap) return bitmap(joined)
  const blob=URL.createObjectURL(joined)
  try { return await loader.loadAsync(blob) }
  finally { URL.revokeObjectURL(blob) }
}

// Start with the real, already-filtered levels used by distant surfaces.
// Put the original bytes back on the same uniforms, including materials
// cloned per facade and the materials used for shadows and reflections.
export function refine(task) {
  if (!features.textures) return async()=>{}
  let pending
  return (priority=2)=>pending??=task(priority).catch(e=>{pending=null;throw e})
}
export async function scan(url) {
  const mip='./mips/'+url.split('/').pop()+'.png'
  const map=await texture(mip)
  map.loadOriginal=refine(async priority=>{
    if (smallTextures && mobileMaps[url]===mip) return
    const full=await texture(url,priority)
    map.dispose()
    map.image=full.image
    // Keep the sampler shared by cloned materials when promoting the preview.
    if (full.isCompressedTexture) {
      map.isCompressedTexture=true
      map.mipmaps=full.mipmaps
      map.format=full.format
      map.generateMipmaps=false
      map.flipY=false
      map.onUpdate=full.onUpdate
    }
    map.needsUpdate=true
    letGo(map)
  })
  return map
}

// Track the surfaces actually using each scan. A single museum wall should
// not fetch its close-up material for the entire campus. Store conservative
// bounds per material once, on the geometry so eviction releases them too.
const boxes=new WeakMap()
function materialsIn(g) {
  if (boxes.has(g)) return boxes.get(g)
  const result=Array.from({length:4},()=>new T.Box2())
  const {position,finish,siteRange}=g.attributes
  for (let i=0;i<position.count;i++) {
    const k=finish.array[i*4+3]&15
    if (k===1||k===2||siteRange&&(k===6||k===7)) continue
    const layer=k===5?2:siteRange?0:k===4?1:k===6?3:0
    const x=position.array[3*i],z=position.array[3*i+2],{min,max}=result[layer]
    min.x=Math.min(min.x,x)
    min.y=Math.min(min.y,z)
    max.x=Math.max(max.x,x)
    max.y=Math.max(max.y,z)
  }
  boxes.set(g,result)
  return result
}

// For immutable, display-only meshes keep the precomputed bounds and
// attribute counts. The index and vertex arrays share one large buffer.
// Collision meshes and geometry with pending edits must retain their arrays.
export function staticUpload(g) {
  if (!mobile) return
  if (features.textures) materialsIn(g)
  // These four views own the decoded packet. Return its backing storage
  // after the final bufferData, even if WebKit defers collecting the views.
  let remaining=4
  function release() {
    if (--remaining===0) this.array.buffer.transfer?.(0)
    this.array=null
  }
  for (const a of [g.index,g.attributes.position,g.attributes.normal,g.attributes.finish]) a.onUpload(release)
}

export async function streamScans(scene,renderer,camera,point) {
  if (!features.textures) return
  // Upper bound on pixels per metre at the edge of the frame. Each pitch
  // uses its actual repeat period and available filtered texture level.
  const f=camera.projectionMatrix.elements
  const scale=renderer.domElement.height*f[5]*.5*(1+1/(f[0]*f[0]))
  const reach=[4/512,3.55/256,1.8/512,2.65/256].map(pitch=>scale*pitch+14)
  const near=new Set()
  const eye=new T.Vector2()
  for (const mesh of scene.children) {
    const g=mesh.geometry
    if (g?.attributes.finish?.itemSize!==4 || !g.boundingSphere) continue
    const sphere=g.boundingSphere
    eye.set(point.x-mesh.position.x,point.z-mesh.position.z)
    if (Math.hypot(eye.x-sphere.center.x,eye.y-sphere.center.z)>sphere.radius+reach[1]) continue
    materialsIn(g).forEach((bounds,i)=>{
      if (!bounds.isEmpty() && bounds.distanceToPoint(eye)<=reach[i]) near.add(i)
    })
  }
  if (near.size) near.add(0) // Detail grain is shared by several surface types.
  await Promise.all([...near].flatMap(i=>['base','normal'].map(async key=>
    (await finishMap(renderer,key+i)).loadOriginal())))
}

// Conservative horizontal frustum. Include the full box, even when its
// centre sits outside the lens, and don't evict the horizon when looking up.
export function inView(camera,minX,minZ,maxX,maxZ,padding=0) {
  const x=(maxX+minX)*.5-camera.position.x, z=(maxZ+minZ)*.5-camera.position.z
  const yaw=camera.rotation.y
  const a=-Math.sin(yaw), b=-Math.cos(yaw)
  const dx=(maxX-minX)*.5, dz=(maxZ-minZ)*.5
  const t=1/camera.projectionMatrix.elements[0]
  const pad=padding*Math.sqrt(1+t*t)
  const outside=(u,v)=>x*u+z*v+dx*Math.abs(u)+dz*Math.abs(v)<-pad
  return !(outside(a,b)||outside(a*t-b,b*t+a)||outside(a*t+b,b*t-a))
}

// Buildings and furniture use the very same metre-scale source scans.
const shared = new WeakMap();
export function finishMap(renderer,name) {
  if (!shared.has(renderer)) shared.set(renderer,new Map());
  const bank=shared.get(renderer);
  if (!bank.has(name)) {
    bank.set(name,scan('./finishes/'+name+'.webp').then(map=>{
      map.wrapS = map.wrapT = T.RepeatWrapping;
      if (name.startsWith('base')) map.colorSpace = T.SRGBColorSpace;
      map.anisotropy = renderer.capabilities.getMaxAnisotropy();
      return map;
    }));
  }
  return bank.get(name);
}



// Shared layout from buildings.py and props_pack.py. Normal data is padded
// to a four-byte boundary so the index can be viewed without copying.
// Takes ownership of an unpackMesh result or a private horizon packet slice.
export function geometry(encoded) {
  const buffer = mobile ? restoreOwnedTile(encoded) : restoreTile(encoded);
  const [n, count] = new Uint32Array(buffer, 0, 2);
  const mesh = new T.BufferGeometry();
  mesh.setAttribute('position', new T.BufferAttribute(new Float32Array(buffer,8,n*3),3));
  mesh.setAttribute('finish', new T.BufferAttribute(new Uint8Array(buffer,8+12*n,n*4),4,true));
  mesh.setAttribute('normal', new T.BufferAttribute(new Int8Array(buffer,8+16*n,n*3),3,true));
  const Index = n < 65536 ? Uint16Array : Uint32Array;
  mesh.setIndex(new T.BufferAttribute(new Index(buffer,8+16*n+Math.ceil(3*n/4)*4,count),1));
  const extra = tileExtra(buffer);
  if (extra) mesh.userData.joints = extra;
  return mesh;
}
