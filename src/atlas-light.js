import * as T from 'three'
import { inView } from './assets.js'
import { looks } from './next-view.js'
import { atlasArea, atlasIndex, atlasViews, loadAtlasPage } from './atlas-source.js'
import { advanceAtlas, reserveAtlas, setAtlasState } from './capture-budget.js'
import { atlasIDs, ensureUV, uvStatus } from './atlas-uv.js'
import { mobile } from './device.js'
import { features } from './features.js'
import { lightUpload, packedUpload } from './light-upload.js'
import { packedPages } from './squeeze.js'
import { notes } from './frame-notes.js'
import { pageSlots } from './light-version.js'
import { sparing, startLook } from './tier.js'

// A page takes 1.6 MiB, packed .4.
// A power of two, for the search in gpu-atlas.js.
const slots=mobile?sparing(startLook())?16:32:pageSlots
const edge=642, bytes=edge*edge*4
// Blocks of four points: two more columns and rows, which no surface reads.
const PACKED=644
// A phone shows no page light that ends closer than this to the visitor.
const near=4
const table=features.atlas ? new Float32Array(slots*2) : null
export const atlasUniforms={
  atlasMap:{value:null},
  atlasPages:{value:table},
  atlasActive:{value:0},
  // Distances where page light starts to fade and ends.
  atlasRange:{value:new T.Vector2(65,95)},
  atlasBounce:{value:new T.Color()}
}




export function atlasLight(renderer) {
  const packed=packedPages(), copy=packed?packedUpload(renderer):lightUpload(renderer,edge,edge)
  const weight=packed?(PACKED*PACKED):bytes
  const {atlasMap,atlasActive,atlasRange}=atlasUniforms
  // A phone decodes one page at a time. Keep enough of them on the way.
  const limit=mobile?6:3
  const physical=Array(slots).fill(null)
  const wanted=new Map(), resident=new Map(), ready=new Map(), pending=new Map()
  const retry=new Map(), failed=new Set(), uvJobs=new Set()
  let key, index, area, indexing, retryIndex=0, enabled=true, anchor
  let views, seen=null, owners, reach=0, before=0, height
  const missing=new Map()
  let nextPlan=0, nextUpload=0, lastFrame=0, idleSince=0, changed=false
  let decoding=0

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

  // Light a new place, or another time of day, once it is complete.
  function restart() {
    reach=0
    seen=null
  }

  function plan(point,camera,now) {
    if (!key || !enabled || !point) return
    const {x,y,z}=point
    const dx=anchor ? x-anchor.x : 0, dz=anchor ? z-anchor.z : 0, moved=Math.hypot(dx,dz)
    if (moved>60) cancel()
    if (moved>12) restart()
    const pace=moved>12 ? 0 : 1000/Math.max(now-before,200)
    anchor={x,z}
    before=now
    const sector=atlasArea(point,area)
    if (sector!==area) {
      area=sector
      index=views=null
      retryIndex=0
    }
    if (!index) {
      if (!indexing && now>=retryIndex) {
        indexing=Promise.all([atlasIndex(sector),atlasViews(sector)]).then(([result,visible])=>{
          if (sector!==area) return
          index=result
          views=visible
          owners=new Map()
          if (views) for (const [id,mesh] of index) for (const row of mesh.regions) owners.set(mesh.base+row[0],{id,mesh,row})
          nextPlan=0
        }).catch(error=>{
          if (sector!==area) return
          retryIndex=performance.now()+45000
          console.warn('Keeping current indirect lighting',error)
        }).finally(()=>{indexing=null})
      }
      return
    }
    nextPlan=now+220
    height=y
    seen=listed(x,z)
    // A phone shows no page light where nothing was traced, so it loads none.
    const candidates=seen ? visible(x,z,dx*pace,dz*pace,camera,now) : views ? [] : around(point,camera,now)
    // In the last seconds before a cut of the film the walls of the next place take the slots of those
    // that are too far away here to be lit by their pages.
    const next=!mobile && !views && looks[0]?.seconds<8 && looks[0]
    if (next) {
      const here=new Set(candidates.map(row=>row.page))
      for (const row of around(next.position,next,now))
        if (row.score<50 && !here.has(row.page)) candidates.push({...row,behind:true,score:62+row.score*.5})
    }
    candidates.sort((a,b)=>a.score-b.score || a.page-b.page)
    wanted.clear()
    // Fetch what is in front of the walker first.
    const chosen=candidates.slice(0,slots)
    for (const back of [false,true])
      for (const row of chosen) if (!!row.behind===back) wanted.set(row.page,row)
    for (const page of ready.keys()) if (!wanted.has(page)) ready.delete(page)
    for (const [page,deadline] of retry) if (deadline<=now) retry.delete(page)
  }

  // Nobody was expected on some squares, such as the edge of a planting bed.
  function listed(x,z) {
    if (!views) return null
    let list=views(x,z,height)
    for (let i=0;!list && i<8;i++) list=views(x+4*Math.cos(i*Math.PI/4),z+4*Math.sin(i*Math.PI/4),height)
    return list
  }

  // The pages that can be seen from this square, nearest first. Those that
  // come into sight around the next corner have to be there in time, so add
  // the squares beside this one and those ahead at the current pace.
  function visible(x,z,vx,vz,camera,now) {
    const found=new Map()
    const add=(list,gap)=>{
      for (const {page,distance} of list?.pages ?? []) {
        const far=distance+gap
        if (!(found.get(page)<=far)) found.set(page,far)
      }
    }
    add(seen,0)
    // Without the pages around the feet there is no page light at all, so no
    // page kept from a neighbouring square may take their place.
    const close=new Set(seen.pages.filter(p=>p.distance<near).map(p=>p.page))
    const i=Math.floor(x/4), j=Math.floor(z/4), there=new Set([i+','+j])
    const look=(a,b)=>{
      if (there.has(a+','+b)) return
      there.add(a+','+b)
      const gap=Math.hypot(Math.max(4*a-x,0,x-4*a-4),Math.max(4*b-z,0,z-4*b-4))
      add(views(4*a+2,4*b+2,height),2+1.5*gap)
    }
    for (let a=-1;a<=1;a++) for (let b=-1;b<=1;b++) look(i+a,j+b)
    for (const time of [1,2]) look(Math.floor((x+vx*time)/4),Math.floor((z+vz*time)/4))
    const candidates=[]
    for (const [page,distance] of found) {
      const owner=owners.get(page)
      if (!owner || retry.get(page)>now || !loadable(owner.id)) continue
      const {id,mesh,row}=owner
      // Avoid swapping pages back and forth between neighbouring squares.
      const keep=resident.has(page) || pending.has(page) || ready.has(page) ? 1.5 : 0
      const behind=camera && !inView(camera,row[1],row[3],row[4],row[6],3)
      candidates.push({id,page,mesh,behind,score:(behind?1.6:1)*distance-keep-(close.has(page)?100:0)})
    }
    return candidates
  }
  function loadable(id) {
    const state=uvStatus(id)
    return state!=='absent' && state!=='failed'
  }

  // Without that list, order the pages by their bounding boxes. A page holds
  // charts from all over its mesh, so many boxes contain the walker.
  function around({x,y,z},camera,now) {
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
        candidates.push({id,page,mesh,score:d+(behind?32:0)-Math.min(d*.35,keep)})
      }
    }
    return candidates
  }

  // A phone never holds every page in sight. Where a wall or a lawn ran from a
  // loaded page into a missing one, the light changed along a hard line. Fade
  // all page light out before the nearest missing page instead. A patch of only
  // a few metres would follow the walker like a stain, so drop that as well.
  // Do without a page that could not be fetched, also during further attempts.
  // Inside the lit range, a page that is on its way may fade in late: that
  // disturbs less than dimming everything around it for a second. The others
  // get the time of a new plan.
  function complete(camera,now) {
    if (!seen) return views || !index ? 0 : 95
    let range=seen.end
    for (const {page,distance} of seen.pages) {
      if (distance>=range) break
      const owner=owners.get(page)
      if (!owner || failed.has(page) || failed.has(owner.id) || !loadable(owner.id)) continue
      if (resident.get(page)?.fade===1 && uvStatus(owner.id)==='ready') continue
      const row=owner.row
      if (!inView(camera,row[1],row[3],row[4],row[6],3)) continue
      const last=missing.get(page), wait=last && now-last.now<500 ? last : {since:now}
      wait.now=now
      missing.set(page,wait)
      if (distance<.9*reach && now-wait.since<(wanted.has(page)?4000:400)) continue
      range=distance<near ? 0 : distance
    }
    if (missing.size>400) missing.clear()
    return range
  }

  function request(page,mesh) {
    const task=loadAtlasPage(page,key,mesh)
    decoding++
    pending.set(page,task)
    task.then(data=>{
      if (pending.get(page)!==task || !wanted.has(page)) return
      if (!(data instanceof Uint8Array) || data.length!==weight) throw Error('Invalid lightmap packet size')
      ready.set(page,data)
      failed.delete(page)
    }).catch(error=>{
      if (pending.get(page)!==task) return
      retry.set(page,performance.now()+15000)
      notes.again++
      failed.add(page)
      nextPlan=0
      console.warn('Using fallback lighting',page,error)
    }).finally(()=>{
      decoding--
      if (pending.get(page)===task) pending.delete(page)
    })
  }

  function work() {
    // Include stale jobs until they actually finish. A cancelled fetch
    // can still be decoding a pair of 642² images during a teleport.
    if (mobile && !index) return
    for (const [page,{id,mesh}] of wanted) {
      // An identical mesh ID can be re-created independently of the
      // texture's residency. Its new BufferGeometry needs fresh UVs.
      const state=uvStatus(id)
      if (state==='absent' || state==='failed') continue
      if (state==='cold') {
        if (uvJobs.has(id) || uvJobs.size>=limit) continue
        uvJobs.add(id)
        ensureUV(id,mesh).then(ok=>{
          if (ok) changed=true
          if (ok) failed.delete(id)
          else if (uvStatus(id)==='failed') failed.add(id)
        })
          .catch(error=>console.warn('Skipping lightmap',id,error))
          .finally(()=>uvJobs.delete(id))
      }
      if (pending.size+ready.size<limit && !pending.has(page) && !ready.has(page)
          && !resident.has(page) && !retry.has(page)) {
        request(page,mesh)
      }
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
        const tex=packed?new T.CompressedArrayTexture([{data:null,width:PACKED,height:PACKED}],PACKED,PACKED,slots,T.RGBA_ASTC_4x4_Format):
          new T.DataArrayTexture(copy?null:new Uint8Array(bytes*slots),edge,edge,slots)
        tex.minFilter=tex.magFilter=T.LinearFilter
        atlasMap.value=tex
      }
      const tex=atlasMap.value
      reserveAtlas('Uploading lightmap')
      if (copy) copy(tex,slot,pixels)
      else {
        tex.image.data.set(pixels,bytes*slot)
        tex.addLayerUpdate(slot)
        tex.needsUpdate=true
      }
      ready.delete(page)
      physical[slot]=page
      resident.set(page,{page,slot,fade:0})
      nextUpload=now+45
      changed=true
      return
    }
  }

  function updateTable(now,camera) {
    const elapsed=now-lastFrame, step=Math.min(1,elapsed/260)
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
    // Follow a missing page quickly and a loaded one gently.
    const range=mobile ? complete(camera,now) : 95
    const next=range===95 ? 95 : reach+(range-reach)*(1-Math.exp(-elapsed/(range<reach?250:450)))
    if (Math.abs(next-atlasRange.value.y)>.01) {
      reach=next
      atlasRange.value.set(range===95 ? 65 : reach*.45,Math.max(reach,.01))
    }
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
        failed.clear()
        restart()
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
    // For a film that gets its way ready behind the title card: the light pages of
    // this point come in the film, their places on the meshes now. They change the
    // corners of a mesh, which then goes to the graphics card once more. Returns
    // how many are on their way.
    attach(point) {
      const now=performance.now()
      if (!enabled || !key) return 0
      if (now>=nextPlan) plan(point,null,now)
      for (const {id,mesh} of wanted.values()) {
        if (uvJobs.size>=16) break
        if (uvStatus(id)!=='cold' || uvJobs.has(id)) continue
        uvJobs.add(id)
        ensureUV(id,mesh).then(ok=>{if (ok) changed=true}).catch(()=>{}).finally(()=>uvJobs.delete(id))
      }
      return uvJobs.size+(indexing ? 1 : 0)
    },
    stream(camera) {
      const now=performance.now()
      advanceAtlas()
      if (enabled) {
        if (now>=nextPlan) plan(camera.position,camera,now)
        work()
        updateTable(now,camera)
      }
      // Avoid allocating a second large array on a sky change. Give a
      // quick A/B toggle time to reuse the original, then release it.
      if (wanted.size || !atlasMap.value) idleSince=0
      else if (!idleSince) idleSince=now
      else if (now-idleSince>5000) clear(true)
      setAtlasState(!enabled?'Off':indexing?'Indexing':uvJobs.size?'UVs':decoding?'Textures':
        ready.size?'Queued':retryIndex>now?'Fallback':!index?'Waiting':'Ready',resident.size)
      const refresh=changed
      changed=false
      return refresh
    }
  }
}
