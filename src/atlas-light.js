import * as T from 'three'
import { inView } from './assets.js'
import { atlasIndex, loadAtlasPage } from './atlas-source.js'
import { atlasIDs, ensureUV, uvStatus } from './atlas-uv.js'
import { mobile } from './device.js'
import { features } from './features.js'

const slots=mobile?4:32
const edge=642, bytes=edge*edge*4
const table=features.atlas ? new Float32Array(slots*2) : null
export const atlasUniforms={
  atlasMap:{value:null},
  atlasPages:{value:table},
  atlasActive:{value:0},
  atlasBounce:{value:new T.Color()}
}

// Each pair is [global page, physical layer + fade/2]. Zero IDs sort
// before the first valid page. Binary search takes 1 or 4 comparisons
// and leaves the sixteenth fragment sampler free for this one array.
// Beaty also embeds this function in its own exhibit shader. Keep the
// gallery's local lighting path without consuming an array sampler.
export const atlasFragment=!features.atlas ? /* glsl */ `
  uniform vec3 atlasBounce;
  float sampleAtlas(float range, out vec4 incident) {
    incident=vec4(0.);
    return 0.;
  }
` : /* glsl */ `
  varying highp vec3 vAtlasUV;
  flat varying highp float vAtlasBase;
  uniform highp sampler2DArray atlasMap;
  uniform highp vec4 atlasPages[${slots/2}];
  uniform float atlasActive;
  uniform vec3 atlasBounce;
  float sampleAtlas(float range, out vec4 incident) {
    incident=vec4(0.);
    if (atlasActive<.5 || vAtlasBase<.5 || vAtlasUV.z<.99999 || range>=95.) return 0.;
    highp vec2 tile=floor(vAtlasUV.xy/640.);
    highp float page=vAtlasBase+dot(tile,vec2(1.,16.));
    int pos=0;
    for (int jump=${slots/4};jump>0;jump/=2) {
      if (atlasPages[pos+jump].x<=page) pos+=jump;
    }
    highp vec4 pair=atlasPages[pos];
    float entry=pair.x==page ? pair.y : pair.z==page ? pair.w : -1.;
    if (entry<0.) return 0.;
    vec2 st=(mod(vAtlasUV.xy,640.)+1.)/642.;
    incident=texture(atlasMap,vec3(st,floor(entry)));
    return 2.*fract(entry)*(1.-smoothstep(65.,95.,range));
  }
`

export function atlasLight() {
  const {atlasMap,atlasActive}=atlasUniforms
  const limit=mobile?1:3
  const physical=Array(slots).fill(null)
  const wanted=new Map(), resident=new Map(), ready=new Map(), pending=new Map()
  const retry=new Map(), uvJobs=new Set()
  let key, index, indexing, retryIndex=0, enabled=true, anchor
  let nextPlan=0, nextUpload=0, lastFrame=0, idleSince=0, changed=false
  let movingUntil=0, lastYaw, decoding=0

  function cancel() {
    // The request objects are also generation tokens. A late response
    // cannot write into a slot reassigned to another place or time.
    pending.clear()
    ready.clear()
    wanted.clear()
    nextPlan=0
  }

  function clear(dispose) {
    atlasActive.value=0
    resident.clear()
    physical.fill(null)
    table.fill(0)
    atlasMap.value?.clearLayerUpdates()
    if (dispose) {
      atlasMap.value?.dispose()
      atlasMap.value=null
    }
    changed=true
  }

  function plan(point,camera,now) {
    if (!key || !enabled || !point) return
    if (!index) {
      if (!indexing && now>=retryIndex) {
        indexing=atlasIndex().then(result=>{
          index=result
          nextPlan=0
        }).catch(error=>{
          retryIndex=performance.now()+45000
          console.warn('保留现有间接光照',error)
        }).finally(()=>{indexing=null})
      }
      return
    }
    const {x,y,z}=point
    // A teleport must not wait for the old neighbourhood's slow requests.
    // The shared downloader still enforces its connection budget.
    if (anchor && Math.hypot(x-anchor.x,z-anchor.z)>60) cancel()
    anchor={x,z}
    nextPlan=now+220
    const candidates=[]
    for (const id of atlasIDs()) {
      const mesh=index.get(id)
      if (!mesh || uvStatus(id)==='failed') continue
      for (const [local,x0,y0,z0,x1,y1,z1] of mesh.regions) {
        const page=mesh.base+local
        if (retry.get(page)>now) continue
        const dx=Math.max(x0-x,0,x-x1), dz=Math.max(z0-z,0,z-z1)
        const dy=Number.isFinite(y)?Math.max(y0-y,0,y-y1):0
        const d=Math.sqrt(dx*dx+dy*dy+dz*dz)
        if (d>(mobile?32:115)) continue
        // Retain a disk in every direction. Beyond it, prefetch in front
        // first and bias slightly towards pages in flight or already lit.
        const behind=camera && d>6 && !inView(camera,x0,z0,x1,z1,3)
        const keep=resident.has(page)?4:pending.has(page)||ready.has(page)?2:0
        candidates.push({id,page,score:d+(behind?32:0)-Math.min(d*.35,keep)})
      }
    }
    candidates.sort((a,b)=>a.score-b.score || a.page-b.page)
    wanted.clear()
    for (let i=0;i<Math.min(slots,candidates.length);i++) {
      const row=candidates[i]
      wanted.set(row.page,row)
    }
    for (const page of ready.keys()) if (!wanted.has(page)) ready.delete(page)
    for (const [page,deadline] of retry) if (deadline<=now) retry.delete(page)
  }

  function request(page,id) {
    const task=loadAtlasPage(page,key,id)
    decoding++
    pending.set(page,task)
    task.then(data=>{
      if (pending.get(page)!==task || !wanted.has(page)) return
      if (!(data instanceof Uint8Array) || data.length!==bytes) throw Error('表面光照包尺寸错误')
      ready.set(page,data)
    }).catch(error=>{
      if (pending.get(page)!==task) return
      retry.set(page,performance.now()+15000)
      nextPlan=0
      console.warn('暂用后备光照',page,error)
    }).finally(()=>{
      decoding--
      if (pending.get(page)===task) pending.delete(page)
    })
  }

  function work() {
    // Include stale jobs until they actually finish. A cancelled fetch
    // can still be decoding a pair of 642² images during a teleport.
    if (mobile && (decoding || uvJobs.size)) return
    for (const [page,{id}] of wanted) {
      // An identical mesh ID can be re-created independently of the
      // texture's residency. Its new BufferGeometry needs fresh UVs.
      const state=uvStatus(id)
      if (state==='absent' || state==='failed') continue
      if (state==='cold') {
        if (uvJobs.has(id) || uvJobs.size>=limit) continue
        uvJobs.add(id)
        ensureUV(id).then(ok=>{if (ok) changed=true})
          .catch(error=>console.warn('暂用无图集光照',id,error))
          .finally(()=>uvJobs.delete(id))
        if (mobile) return
      }
      if (pending.size+ready.size<limit && !pending.has(page) && !ready.has(page)
          && !resident.has(page) && !retry.has(page)) request(page,id)
    }
  }

  function upload(now) {
    if (now<nextUpload || !ready.size) return
    const slot=physical.indexOf(null)
    if (slot<0) return
    for (const [page,{id}] of wanted) {
      const pixels=ready.get(page)
      if (!pixels || uvStatus(id)!=='ready') continue
      if (!atlasMap.value) {
        const tex=new T.DataArrayTexture(new Uint8Array(bytes*slots),edge,edge,slots)
        tex.minFilter=tex.magFilter=T.LinearFilter
        atlasMap.value=tex
      }
      const tex=atlasMap.value
      tex.image.data.set(pixels,bytes*slot)
      tex.addLayerUpdate(slot)
      tex.needsUpdate=true
      ready.delete(page)
      physical[slot]=page
      resident.set(page,{page,slot,fade:0})
      nextUpload=now+(mobile?100:45)
      changed=true
      return
    }
  }

  function updateTable(now) {
    const step=Math.min(1,(now-lastFrame)/260)
    lastFrame=now
    for (const [id,p] of resident) {
      const fade=wanted.has(id)?Math.min(1,p.fade+step):Math.max(0,p.fade-step)
      if (fade!==p.fade) changed=true
      p.fade=fade
      if (!fade && !wanted.has(id)) {
        physical[p.slot]=null
        resident.delete(id)
        changed=true
      }
    }
    upload(now)
    if (!changed) return
    const pages=Array.from(resident.values()).sort((a,b)=>a.page-b.page)
    table.fill(0)
    let i=(slots-pages.length)*2
    for (const {page,slot,fade} of pages) {
      table[i++]=page
      table[i++]=slot+.5*fade
    }
    atlasActive.value=pages.length?1:0
  }

  return {
    enabled(value) {
      if (enabled===value) return
      enabled=value
      cancel()
      atlasActive.value=0
      changed=true
    },
    select(next,point) {
      if (key!==next) {
        cancel()
        clear(false)
        retry.clear()
        key=next
      }
      if (mobile) return
      plan(point,null,performance.now())
      work()
    },
    near(point) {
      if (mobile) return
      plan(point,null,performance.now())
      work()
    },
    stream(camera) {
      const now=performance.now()
      if (enabled) {
        // The initial frame, sky generation and collision downloads take
        // priority. During a swipe keep the current lighting resident.
        if (mobile) {
          const yaw=camera.rotation.y
          if (lastYaw==null || Math.abs(yaw-lastYaw)>.10) {
            lastYaw=yaw
            movingUntil=now+240
          }
        }
        if (now>=movingUntil) {
          if (now>=nextPlan) plan(camera.position,camera,now)
          work()
        }
        updateTable(now)
      }
      // Avoid allocating a second large array on a sky change. Give a
      // quick A/B toggle time to reuse the original, then release it.
      if (wanted.size || !atlasMap.value) idleSince=0
      else if (!idleSince) idleSince=now
      else if (now-idleSince>5000) clear(true)
      const refresh=changed
      changed=false
      return refresh
    }
  }
}
