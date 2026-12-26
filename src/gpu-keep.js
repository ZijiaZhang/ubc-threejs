import { has, r187, usual } from './gpu-internals.js'

// Only with ?fast=1 and WebGPU, see fast.js. three.js counts the meshes that use
// a shader and drops it, and its pipeline, with the last of them. The next mesh
// of the kind starts from nothing: on the way through the campus nine of ten
// pipelines were made a second, third or tenth time, and on an iPhone each one
// holds up the picture for about a second. Here they stay for the whole visit.
// three.js finds them again by the text of the shader, so a room or a building
// that comes back needs nothing new.
//
// A shader must never go before its pipeline: written again it has a new number,
// and the pipeline kept under the old one is not found. So shaders always stay
// (all kinds together are 6 to 12 MB of text), and pipelines go back to three's
// own rule only beyond `most`, about twice what all kinds of the campus need in
// one display mode.
export function keepPipelines(renderer,most=900) {
  const own=renderer._pipelines
  if (!r187 || !has(own,'_releasePipeline','_releaseProgram','getForRender') || !(own.caches instanceof Map)) {
    return usual('keeping shaders and pipelines for the visit')
  }
  const drop=own._releasePipeline
  own._releasePipeline=function(pipeline) {
    if (this.caches.size>most) drop.call(this,pipeline)
  }
  own._releaseProgram=()=>{}
  return true
}
