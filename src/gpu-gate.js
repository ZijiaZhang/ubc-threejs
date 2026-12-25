import { Group } from 'three/webgpu'
import { features } from './features.js'
import { sampleKey, sampler } from './gpu-warmup.js'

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
// prepare: gives a mesh its node materials, as each picture does for the scene.
// shade: asks for the shadow map again, so that a caster's shadow shader is
// made in the same go.
const LONGEST=4000, PICTURES=2
export function gpuGate(scene,prepare,seen,shade) {
  const spares=new Group(), sample=sampler(spares,seen), live=new Set(), kept=[]
  spares.name='Spare samples'
  scene.add(spares)
  let added=0, round=0, turns=[]
  function finish(record) {
    if (!live.delete(record)) return
    clearTimeout(record.timer)
    spares.remove(record.proxy)
    kept.push(record.proxy)
    record.proxy.userData.spare=null
    record.done()
  }
  function add(mesh,material,atlas,casts) {
    const proxy=sample(mesh,material,atlas)
    if (!proxy) return seen.get(sampleKey(mesh,material,atlas))?.userData.spare?.wait
    const record={proxy,pending:0,pictures:0}
    record.wait=new Promise(resolve=>{record.done=resolve})
    // Never longer than this: then the mesh comes as it always did.
    record.timer=setTimeout(finish,LONGEST,record)
    proxy.userData.spare=record
    proxy.castShadow=casts
    live.add(record)
    added++
    if (casts) shade()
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
    open(mesh,casts=mesh.castShadow) {
      prepare(mesh)
      const {attributes}=mesh.geometry, todo=[], waits=[]
      const lit=features.atlas && attributes.finish && !attributes.atlasUV
      for (const first of [mesh.material].flat()) for (const material of [first,prepare.twin(first)]) {
        if (!material?.isNodeMaterial) continue
        for (const atlas of lit && /^(GPU site|GPU facade|Campus terrain)/.test(material.name) ? [false,true] : [false]) {
          const key=sampleKey(mesh,material,atlas)
          if (key===undefined) continue
          const known=seen.get(key)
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
