import { notes } from './frame-notes.js'

function hash(text) {
  let a=0
  for (let i=0;i<text.length;i++) a=Math.imul(a^text.charCodeAt(i),16777619)
  return (a>>>0)+'/'+text.length
}

// For the debug overlay, see frame-notes.js: how many pipelines were asked for
// since the last picture, how long the calls took, and what the last one was
// for. A call without a list of promises makes its pipeline at once, in the
// middle of a picture; with a list the graphics card makes it beside the walk.
// While the overlay is open it also counts those that were made before, with the
// same text and the same state. all: three's own list of the pipelines that exist,
// only with ?fast=1, whose line of the overlay shows the number.
export function countPipelines(backend,all) {
  const make=backend?.createRenderPipeline
  if (typeof make!=='function') return
  const sums=new WeakMap(), content=({vertexProgram,fragmentProgram,cacheKey})=>[vertexProgram,fragmentProgram].map(stage=>{
    if (!sums.has(stage)) sums.set(stage,hash(stage.code))
    return sums.get(stage)
  })+cacheKey.replace(/^\d+,\d+/,'')
  let known=null
  function again({pipeline}) {
    if (!known) {
      known=new Set()
      for (const old of all()?.values() ?? []) if (old!==pipeline && old.vertexProgram) known.add(content(old))
    }
    const key=content(pipeline)
    if (known.has(key)) notes.twice++
    known.add(key)
  }
  backend.createRenderPipeline=function(object,promises) {
    if (!all || !notes.watched) known=null
    else if (object.pipeline?.vertexProgram) again(object)
    const since=performance.now()
    try {return make.call(this,object,promises)} finally {
      notes.call+=performance.now()-since
      if (promises) notes.beside++
      else notes.made++
      // The material and the end of the mesh's name, a file as a rule. A sample
      // that stands for a mesh (gpu-warmup.js, gpu-gate.js) says so.
      const material=object.material, name=String(object.object?.name || '').replace(/\?.*$/,'')
      notes.last=String(material?.name || material?.type || '').slice(0,18)+' '+
        (name.startsWith('Warm ') ? 'sample '+name.slice(5).slice(-14) : name.slice(-18))
    }
  }
}
