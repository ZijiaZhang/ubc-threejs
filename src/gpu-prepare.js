// Only with ?fast=1 and WebGPU, behind the loading screen: every shader that the
// campus can ask for on this visit is written and compiled before the walk, and
// kept (gpu-keep.js). On an iPhone a new kind of content held up the picture for
// one to several seconds each time it came into view, because Safari makes a
// pipeline in the way of the page also when it is asked to make it beside it.
//
// The kinds come from two places: every mesh that is in the scene now, and the
// list shader-kinds.json of all that can come, whose stand-ins the modules make
// (kinds.js). Of each a sample of three corners in one point is drawn, a few at
// a time, in every pass that will draw the real mesh: the walker's view, the
// shadow of the sun, and with live reflections a face of the cube, the mirror of
// the pool and that of the floor. So three.js itself decides which pipelines
// there are. What only the effects need is made by the picture that nobody sees,
// see compile() in gpu-renderer.js.
//
// The order is that in which the visitor can meet them from where the walk
// begins, in case the rest has to be left out (see the limits).
import { Group, Vector3, Vector4 } from 'three/webgpu'
import list from './shader-kinds.json' with {type:'json'}
import { standIns } from './kinds.js'
import { litLater, sampleKey, sampler } from './gpu-warmup.js'
import { MIRROR } from './room-mirror.js'
import { preparing } from './loading.js'
import { notes } from './frame-notes.js'

// From how far each family is loaded, in metres. The rest comes with its place.
const REACH={site:180,'site-pane':180,facade:780,pane:180,terrain:900,base:900,'shore-ground':900,'outer-street':900,plant:130,bed:152,'bed-card':152,
  room:46,museum:80,'oak-litter':60,'oak-roots':54,shoots:60,lawn:60,fountain:180,flag:400,things:300,'outer-house':430,forest:760,'hedge-leaves':40,lantern:300}
// What the mirror of a polished floor shows: the room, its building and what is
// behind both. The houses of the outer map (bakedLight) have no rooms.
// What only throws a shadow is on a layer of its own, and the mirror leaves it out.
const indoors=({geometry,layers},{name})=>/^Floor mirror/.test(name) ||
  layers.isEnabled(0) && (/^GPU Room/.test(name) || name==='GPU facade' && !geometry.attributes.bakedLight)

// A guard against a hang, not a budget. An iPhone takes about a second for a
// pipeline and the longest seen took three; a phone needs fewer than 200 of them.
// So half a minute in which none becomes ready, or eight minutes in all, twice
// what an iPhone should need, mean that something is stuck. Then the walk
// begins, and what is missing is made in it, as it was before.
const QUIET=30000, MOST=480000
// How long a kind may load what it needs for its stand-ins. One that is later is
// left to the walk, and asked again at the next loading screen.
const PATIENT=10000
// Milliseconds after which the screen should show progress again, and the most
// samples in one step.
const STEP=700, MANY=16

// patience: gpu-patience.js. prepare: gives a mesh its node materials. sampled:
// the samples by their keys, which the gate goes on with. view: draws the
// walker's view alone, compile: the same without a picture, once. mirrors: draws
// what the live reflections show, or nothing. floor: a pass of gpu-room-mirror.js
// of its own, or nothing.
export function preparation({renderer,scene,camera,sun,patience,prepare,sampled,view,compile,mirrors,floor}) {
  const stage=new Group(), spares=new Group(), sample=sampler(spares,sampled)
  stage.name='Prepared samples'
  // Which displays have everything, and since which change of the sky. open: the
  // rows of the list that could not tell yet. missed: the limit left some out.
  const ready=new Map(), open=new Set()
  let missed=false, sky, skies=0

  // The samples of a mesh, for each of its materials, the other one of a street
  // tile's pair, and the layout with the light map that comes later.
  // listed: a stand-in, which says itself whether that will come.
  function take(mesh,todo,listed) {
    if (!mesh.isMesh || !mesh.geometry?.attributes.position) return
    prepare(mesh)
    for (const first of new Set([mesh.material].flat())) for (const material of [first,prepare.twin(first)]) {
      if (!material) continue
      for (const atlas of (!listed || mesh.userData.lit) && litLater(mesh.geometry,material) ? [false,true] : [false]) {
        const key=sampleKey(mesh,material,atlas)
        if (key===undefined || todo.has(key)) continue
        const known=sampled.get(key), proxy=known ?? sample(mesh,material,atlas)
        if (proxy && !proxy.userData.spare) todo.set(key,{key,proxy,known:!!known,indoors:indoors(mesh,material),once:mesh.userData.once})
      }
    }
  }
  // One that cannot be sampled must not cost the others their shaders.
  function attempt(mesh,todo,listed) {
    try {
      take(mesh,todo,listed)
    } catch (error) {
      console.warn('?fast=1: no sample of '+(mesh.name || 'a mesh'),error)
    }
  }
  // From the nearest starting place, what can be met first comes first.
  function rows(keys) {
    const {x,z}=camera.position, far=list.places.map(([a,b])=>Math.hypot(a-x,b-z)), place=far.indexOf(Math.min(...far))
    const rank=([key,,near])=>Math.max(0,near[place]*10-(REACH[key.split('/')[0]] ?? 0))
    return list.kinds.filter(([key])=>!keys || keys.has(key)).map((row,i)=>({row,i,rank:rank(row)}))
      .sort((a,b)=>a.rank-b.rank || b.row[1]-a.row[1] || a.i-b.i).map(({row:[key]})=>key)
  }
  // all: also of the kinds whose real meshes bring materials of their own.
  async function collect(keys,all) {
    const todo=new Map()
    let since=performance.now()
    scene.traverse(mesh=>attempt(mesh,todo))
    for (const key of keys) {
      let made
      try {
        made=await soon(standIns(key),key)
      } catch (error) {
        console.warn('?fast=1: no sample of '+key,error)
      }
      const first=all || open.has(key)
      if (made) open.delete(key)
      else open.add(key)
      for (const mesh of made ?? []) if (first || !mesh.userData.once) attempt(mesh,todo,true)
      if (performance.now()-since<40) continue
      await breath()
      since=performance.now()
    }
    return todo
  }

  // The scene with nothing in it but its lights, the sky and the samples given.
  // Returns the function that brings the rest back.
  function hide(samples) {
    const hidden=scene.children.filter(o=>o.visible && !o.isLight), masks=[]
    for (const o of hidden) o.visible=false
    for (const o of [...scene.children.filter(o=>floor && o.isLight),...samples.filter(s=>floor && s.indoors).map(s=>s.proxy)]) {
      masks.push([o,o.layers.mask])
      o.layers.enable(MIRROR)
    }
    for (const {proxy} of samples) stage.add(proxy)
    scene.add(stage)
    return ()=>{
      scene.remove(stage)
      stage.clear()
      for (const o of hidden) o.visible=true
      for (const [o,mask] of masks) o.layers.mask=mask
    }
  }
  const eye=camera.clone(false), shape={lens:new Vector4(1,1,0,0),cut:new Vector4(0,0,-1,1),up:new Vector3(0,1,0),lift:1,spread:.1}
  function passes(samples) {
    const {shadow}=sun
    // three.js draws the shadow map once in a frame at most, by its own count of
    // the browser's frames. Between two steps there may have been none: the page
    // is in the background, or the phone was busy with the pipelines.
    renderer._nodes?.nodeFrame?.update()
    shadow.needsUpdate=renderer.shadowMap.needsUpdate=sun.castShadow
    view()
    shadow.needsUpdate=renderer.shadowMap.needsUpdate=false
    mirrors?.()
    if (!floor || !samples.some(s=>s.indoors)) return
    eye.copy(camera,false)
    eye.layers.set(MIRROR)
    floor.draw(scene,eye,shape)
  }

  // kind: which display this is, see gpu-renderer.js. time: of the day. Returns
  // when all is made, true if nothing is missing.
  async function run(kind,time) {
    if (time!==sky) skies++
    sky=time
    const all=missed || !ready.has(kind), began=performance.now()
    // With another sky three.js writes every shader again, and finds the pipelines
    // by their text. In the walk that would be twenty at once when the visitor
    // turns around.
    const again=all || ready.get(kind)!==skies
    // Of a display that has everything only what is new.
    const todo=[...(await collect(again ? rows() : rows(open),all)).values()].filter(s=>again || !s.known)
    if (!todo.length) return true
    const total=todo.length, guard=limits(), pending=new Set()
    let done=0, size=1, cost=0, pipelines=0, waited=0, text=0, slowest={ms:0,name:''}, last=0
    const tell=()=>preparing(done,total,performance.now()-began)
    // last: when the one before was there, or when all of a step were asked for.
    function ask({object,material,pipeline},asking) {
      pending.add(pipeline)
      return ()=>{
        const now=performance.now(), ms=asking+now-last
        last=now
        pending.delete(pipeline)
        pipelines++
        guard.feed()
        if (ms>slowest.ms) slowest={ms,name:(material?.name || material?.type || '')+' '+String(object?.name ?? '').replace(/^Warm /,'')}
      }
    }
    tell()
    // The first one draws in the open: what three.js makes once from the sky, to
    // light the scene, must have no gaps. Only a standard material reads that
    // light, the leaves do not. It is lit, so the shadow map is drawn in every
    // step, for the sake of the samples that only throw a shadow.
    const lit=todo.filter(({proxy})=>proxy.receiveShadow && proxy.layers.isEnabled(0) && proxy.material.lights!==false)
    const anchor=lit.find(({proxy})=>proxy.material.isMeshStandardNodeMaterial) ?? lit[0] ?? todo[0]
    const others=hide([anchor])
    try {
      await guard.race(compile())
    } catch (error) {
      console.warn('?fast=1: the light of the sky before the shaders',error)
    } finally {others()}
    floor?.resize(8,8)
    while (todo.length && !guard.over()) {
      const part=todo.splice(0,size), since=performance.now()
      try {
        const calls=notes.call, others=hide(part.includes(anchor) ? part : [...part,anchor])
        let job
        try {job=patience.rehearse(()=>passes(part),ask)} finally {others()}
        const drawn=last=performance.now(), inside=Math.max(0,notes.call-calls)
        text+=drawn-since-inside
        if (job) await guard.race(job)
        waited+=performance.now()-drawn+inside
      } catch (error) {
        if (part.length>1) {
          // One of them cannot be drawn. The others can.
          todo.unshift(...part)
          size=1
          cost=2*STEP
          continue
        }
        console.warn('?fast=1: no shader for '+part[0].proxy.name,error)
      }
      if (guard.over()) {
        todo.unshift(...part)
        break
      }
      guard.feed()
      done+=part.length
      for (const s of part) finish(s,anchor)
      const took=performance.now()-since
      // As many at once as the screen can wait for. One that took long is not
      // forgotten at once.
      cost=Math.max(took/part.length,cost*.8)
      size=Math.max(1,Math.min(MANY,2*part.length,Math.floor(STEP/cost)))
      tell()
      await breath()
    }
    floor?.dispose()
    if (anchor.once) drop(anchor)
    // Out of time: what has no pipeline yet is asked for again in the walk.
    for (const {key,proxy} of todo) if (sampled.get(key)===proxy) sampled.delete(key)
    for (const {cacheKey} of pending) renderer._pipelines?.caches?.delete(cacheKey)
    missed=todo.length>0
    if (missed) console.warn('?fast=1: '+todo.length+' of '+total+' kinds of shaders are left for the walk after '+Math.round((performance.now()-began)/1000)+' s')
    else ready.set(kind,skies)
    guard.stop()
    // For the debug overlay. A later loading screen that had nothing to make
    // leaves the line of the one that had.
    if (pipelines || missed || !notes.ready) notes.ready={kinds:done,total,pipelines,ms:performance.now()-began,waited,text,slowest}
    return !missed
  }
  // The real mesh brings a material of its own, and its shader has the same text.
  function drop({key,proxy}) {
    sampled.delete(key)
    proxy.material.dispose()
    proxy.geometry.dispose()
  }
  function finish(s,anchor) {
    if (s.once && s!==anchor) drop(s)
  }
  return {run}
}

function soon(job,key) {
  let timer
  const late=new Promise(resolve=>{
    timer=setTimeout(()=>{
      console.warn('?fast=1: no sample of '+key+' in '+PATIENT/1000+' s')
      resolve()
    },PATIENT)
  })
  return Promise.race([job,late]).finally(()=>clearTimeout(timer))
}

// The screen shows what was written, and the browser does what else is waiting.
const breath=()=>new Promise(resolve=>{
  const timer=setTimeout(resolve,120)
  requestAnimationFrame(()=>setTimeout(()=>{
    clearTimeout(timer)
    resolve()
  }))
})

// Time counts only while somebody can see the page. A hidden one makes nothing,
// and a phone would switch its screen off after half a minute without a touch.
function limits() {
  let quiet=0, all=0, last=performance.now(), out=false, tell, light
  const over=new Promise(resolve=>{tell=resolve})
  const awake=()=>{light=navigator.wakeLock?.request('screen').catch(()=>null)}
  const back=()=>{
    last=performance.now()
    if (!document.hidden) awake()
  }
  awake()
  const timer=setInterval(()=>{
    const now=performance.now(), step=Math.min(5000,now-last)
    last=now
    if (document.hidden) return
    quiet+=step
    all+=step
    if (quiet<QUIET && all<MOST) return
    out=true
    tell()
  },1000)
  document.addEventListener('visibilitychange',back)
  return {
    feed(){quiet=0},over:()=>out,race:job=>Promise.race([job,over]),
    stop(){
      clearInterval(timer)
      document.removeEventListener('visibilitychange',back)
      light?.then(lock=>lock?.release()).catch(()=>{})
    },
  }
}
