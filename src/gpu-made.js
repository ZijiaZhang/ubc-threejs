import { notes } from './frame-notes.js'

// For the debug overlay, see frame-notes.js: how many pipelines were asked for
// since the last picture, how long the calls took, and what the last one was
// for. A call without a list of promises makes its pipeline at once, in the
// middle of a picture; with a list the graphics card makes it beside the walk.
export function countPipelines(backend) {
  const make=backend?.createRenderPipeline
  if (typeof make!=='function') return
  backend.createRenderPipeline=function(object,promises) {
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
