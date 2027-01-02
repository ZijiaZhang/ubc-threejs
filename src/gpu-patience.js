// The materials of a ground floor are long shaders. Made in the middle of a
// frame, their pipelines hold up the picture for a second or more. For meshes
// whose parent has `waits` they are made beside the walk, and three.js leaves
// these meshes out of the picture until all of them are ready.
//
// `trial` does the same for the filters that a function draws, and tells when all
// of them could be drawn. The function's own picture has gaps.
export function patientPipelines(backend,scene,camera,ready) {
  const make=backend.createRenderPipeline, jobs=new Set()
  let tried=null, every=false, asked=null
  // three.js makes two pictures of the sky once and keeps them: the cube behind
  // the scene, and the light on everything, filtered for each roughness. A gap in
  // them would stay, so their pipelines are never waited for beside the walk.
  const once=object=>object.scene!==scene && object.camera?.parent?.type==='CubeCamera'
  backend.createRenderPipeline=function(object,promises) {
    globalThis.madeFor?.push([object.object.name,object.material.name||object.material.type,object.material.defines?Object.keys(object.material.defines).join('+'):''])      // for tests
    if (tried && !promises && (every || object.scene!==scene) && !once(object)) {
      const parts=[], made=this.get(object.pipeline), since=performance.now()
      make.call(this,object,parts)
      made.error=true
      const over=asked?.(object,performance.now()-since)
      tried.push(Promise.all(parts).then(()=>{
        made.error=!made.pipeline
        over?.()
      }))
      return
    }
    // With ?fast=1: a sample of the gate (gpu-gate.js) draws nothing, so nothing
    // is missed while its pipeline is made beside the walk. three.js leaves a
    // mesh out as long as its pipeline is not there.
    const spare=object.object.userData.spare
    if (spare && !promises) {
      const parts=[]
      make.call(this,object,parts)
      spare.pending++
      const over=()=>{
        jobs.delete(job)
        spare.pending--
      }
      const job=Promise.all(parts).then(over,over)
      jobs.add(job)
      return
    }
    // What a mirror shows, and whose shader was written beside the walk too (gpu-writer.js).
    if (object.mirrored && !promises) {
      const parts=[], made=this.get(object.pipeline)
      make.call(this,object,parts)
      made.error=true
      const over=()=>{
        jobs.delete(job)
        made.error=!made.pipeline
      }
      const job=Promise.all(parts).then(over,over)
      jobs.add(job)
      return
    }
    const waits=object.object.parent?.userData.waits
    // A room that is open never vanishes from the visitor's own view.
    if (promises || !waits || waits.open && object.camera===camera) return make.call(this,object,promises)
    const parts=[], made=this.get(object.pipeline)
    make.call(this,object,parts)
    made.error=true     // draw() passes over it
    waits.made.push(made)
    waits.count++
    const job=Promise.all(parts).then(()=>{
      jobs.delete(job)
      if (--waits.count) return
      for (const m of waits.made.splice(0)) m.error=!m.pipeline
      ready()
    })
    jobs.add(job)
  }
  return {
    settled:()=>Promise.all(jobs),
    trial(draw) {
      const parts=tried=[]
      try {draw()} finally {tried=null}
      return Promise.all(parts)
    },
    // For a picture that nobody sees: the graphics card gets all new pipelines at
    // once and makes them side by side. Asked for one by one in the middle of a
    // frame they hold up everything behind them. Returns nothing if none was new.
    // ask: called for each new pipeline with the milliseconds that asking took, may
    // return a function for the moment it is there.
    rehearse(draw,ask) {
      const before=tried, parts=tried=[]
      every=true
      asked=ask
      try {draw()} finally {tried=before;every=false;asked=null}
      return parts.length ? Promise.all(parts) : null
    },
  }
}
