import { Group } from 'three/webgpu'
import { litLater, sampleKey, sampler } from './gpu-warmup.js'

// Only with ?fast=1 and WebGPU: the gate of arrival.js. A mesh that arrives in
// the walk asks here before it joins the scene. For each of its materials with
// its vertex layout, and for the layouts and materials it will change to (the
// light map that comes later, the other material of a street tile's pair),
// there must be a sample: a mesh of three corners in one point, which draws
// nothing. A new sample is drawn with the scene, so three.js writes its shaders,
// and gpu-patience.js has its pipelines made beside the walk. When they are
// there the sample leaves the scene, is kept so that three.js keeps what was
// made for it, and the mesh may come: it finds everything ready.
//
// The writing of a shader by three.js still happens in a picture, so one new
// sample a picture at most. What was sampled behind the loading screen
// (gpu-warmup.js, `seen`) needs nothing here.
//
// A sample is drawn wherever the walker looks: three.js tests no bounds for it.
// So a mesh that arrives behind the walker is made ready like one in front of
// him. Left to itself three.js writes the shader of such a mesh and has its
// pipeline made in the frame in which the walker first turns to it, for all such
// kinds in that one frame: with the walker looking around after 50 s the harness
// showed 1.1 to 1.4 s without a picture there (2.0 s at a fifth of the speed),
// and 0.11 s (0.28 s) with the samples drawn at once. The price: the shader of a
// kind that arrives out of view is written when it arrives, in a frame of a
// walker who may never turn to it, once for each kind. A walker who does turn
// has the same shaders written either way.
//
// A sample that the walker's camera did not draw all the same (a loading screen
// came first, or it is on none of the camera's layers) has had nothing made for
// that camera: its mesh joins as it always did, and the next one of its kind
// asks again and is given the same sample. One sample of a kind at most.
//
// A mesh waits LONGEST at most. Only while a pipeline of its sample is still
// being made does it wait on, to LAST: it would get that same pipeline, three.js
// would leave it out of the picture until the pipeline is there, and what it
// replaces would be gone already.
//
// prepare: gives a mesh its node materials, as each picture does for the scene.
// camera: the walker's, whose pictures count.
const LONGEST=4000, LAST=12000, PICTURES=2
export function gpuGate(scene,prepare,seen,camera) {
  // kept: the samples that the walker's camera drew. idle: by their keys, those
  // it never drew, until the next mesh of their kind.
  const spares=new Group(), sample=sampler(spares,seen), live=new Set(), kept=new Set(), idle=new Map()
  spares.name='Spare samples'
  scene.add(spares)
  let added=0, round=0, turns=[]
  function finish(record) {
    if (!live.delete(record)) return
    clearTimeout(record.timer)
    spares.remove(record.proxy)
    record.proxy.userData.spare=null
    if (record.drawn) kept.add(record.proxy)
    else {
      // Never drawn by the walker's camera: nothing was made for it.
      if (seen.get(record.key)===record.proxy) seen.delete(record.key)
      idle.set(record.key,record.proxy)
    }
    record.done()
  }
  function limit(record) {
    if (record.pending && performance.now()-record.since<LAST) record.timer=setTimeout(limit,250,record)
    else finish(record)
  }
  function add(mesh,material,atlas,casts) {
    const key=sampleKey(mesh,material,atlas,casts)
    let proxy=seen.has(key) ? undefined : idle.get(key)
    if (proxy) {
      idle.delete(key)
      proxy.name='Warm '+mesh.name
      seen.set(key,proxy)
      spares.add(proxy)
    } else {
      proxy=sample(mesh,material,atlas,casts)
      if (!proxy) return seen.get(key)?.userData.spare?.wait
      // A room takes its materials and pictures along when it goes.
      const mine=proxy
      material.addEventListener('dispose',function gone() {
        material.removeEventListener('dispose',gone)
        if (seen.get(key)===mine) seen.delete(key)
        kept.delete(mine)
        idle.delete(key)
        mine.geometry.dispose()
      })
    }
    const record={proxy,key,pending:0,pictures:0,drawn:false,since:performance.now()}
    record.wait=new Promise(resolve=>{record.done=resolve})
    // Then the mesh comes as it always did.
    record.timer=setTimeout(limit,LONGEST,record)
    // The sampler has given it the shadow and the cameras of the mesh, and
    // turned off the test of its bounds.
    proxy.userData.spare=record
    proxy.onBeforeRender=(renderer,drawn,eye)=>{
      if (eye===camera) record.drawn=true
    }
    live.add(record)
    added++
    return record.wait
  }
  const turn=()=>new Promise(resolve=>{
    turns.push(resolve)
    // No picture is being drawn: go on.
    setTimeout(resolve,300)
  })
  async function settle(mesh,todo,waits,casts) {
    const mine=round
    for (const [material,atlas] of todo) {
      while (added && mine===round) await turn()
      if (mine!==round) return
      const wait=add(mesh,material,atlas,casts)
      if (wait) waits.push(wait)
    }
    await Promise.all(waits)
  }
  return {
    // Nothing if the mesh may join at once, else a promise for that moment.
    // casts: whether it will cast a shadow. lit: whether it is on the list for
    // a light map, whose coordinates change its layout when they arrive.
    open(mesh,{casts=mesh.castShadow,lit=false}={}) {
      prepare(mesh)
      const todo=[], waits=[]
      for (const first of [mesh.material].flat()) for (const material of [first,prepare.twin(first)]) {
        if (!material?.isNodeMaterial) continue
        for (const atlas of lit && litLater(mesh.geometry,material) ? [false,true] : [false]) {
          const key=sampleKey(mesh,material,atlas,casts)
          if (key===undefined) continue
          // The sample of a mesh that casts has all that one without a shadow needs.
          const known=seen.get(key) ?? (casts ? undefined : seen.get(sampleKey(mesh,material,atlas,true)))
          if (!known) todo.push([material,atlas])
          else if (known.userData.spare) waits.push(known.userData.spare.wait)
        }
      }
      return todo.length || waits.length ? settle(mesh,todo,waits,casts) : null
    },
    // At the start of every picture.
    frame() {
      added=0
      for (const record of live) if (++record.pictures>PICTURES && !record.pending) finish(record)
      for (const resolve of turns.splice(0)) resolve()
    },
    // A loading screen: nothing waits.
    release() {
      round++
      for (const record of [...live]) finish(record)
      for (const resolve of turns.splice(0)) resolve()
    },
  }
}
