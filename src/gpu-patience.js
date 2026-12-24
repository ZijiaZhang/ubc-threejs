// The materials of a ground floor are long shaders. Made in the middle of a
// frame, their pipelines hold up the picture for a second or more. For meshes
// whose parent has `waits` they are made beside the walk, and three.js leaves
// these meshes out of the picture until all of them are ready.
//
// `trial` does the same for the filters that a function draws, and tells when all
// of them could be drawn. The function's own picture has gaps. The campus waits
// only in `target`, which is not in the visitor's picture of that frame.
export function patientPipelines(backend,scene,camera,ready) {
  const make=backend.createRenderPipeline, jobs=new Set()
  let tried=null, own=null
  backend.createRenderPipeline=function(object,promises) {
    if (tried && !promises && (object.scene!==scene || own && object.context.renderTarget===own)) {
      const parts=[], made=this.get(object.pipeline)
      make.call(this,object,parts)
      made.error=true
      tried.push(Promise.all(parts).then(()=>{made.error=!made.pipeline}))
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
    trial(draw,target) {
      const parts=tried=[]
      own=target
      try {draw()} finally {tried=own=null}
      return Promise.all(parts)
    },
  }
}
