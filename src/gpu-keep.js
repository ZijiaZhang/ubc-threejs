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

// The uniforms that all objects share stand in a shader in the order of their
// nodes' numbers. Some of these nodes are made anew with another sky, and then
// the same shader had another order and was compiled again. This is the order in
// which the shader meets them.
export function steadyOrder(renderer) {
  const bindings=renderer._bindings, share=bindings?.getSharedBindGroup
  if (!r187 || !has(bindings,'getSharedBindGroup')) return usual('shared uniforms in a steady order')
  const place=({nodeUniform:{name}})=>Number(name.match(/^nodeUniform(\d+)$/)?.[1] ?? -1)
  const order=(a,b)=>place(a)-place(b) || (a.nodeUniform.name<b.nodeUniform.name ? -1 : a.nodeUniform.name>b.nodeUniform.name ? 1 : 0)
  bindings.getSharedBindGroup=function(group,context) {
    for (const {isNodeUniformsGroup,uniforms} of group.bindings) if (isNodeUniformsGroup) uniforms.sort=()=>Array.prototype.sort.call(uniforms,order)
    return share.call(this,group,context)
  }
  return true
}

// three.js writes a TSL function with a layout once and keeps it for all shaders.
// While it does so, the functions called inside land in the shader at hand in
// another order than in every later one. The same material written again, for a
// new time of day or from a stand-in's successor, had another text by that and
// a pipeline of its own. Here the first writing goes to a builder that is thrown
// away, and every shader finds the function ready.
export function steadyFunctions(renderer) {
  const nodes=renderer._nodes, create=nodes?._createNodeBuilder, written=new WeakSet()
  if (!r187 || !has(nodes,'_createNodeBuilder')) return usual('functions in a steady order')
  nodes._createNodeBuilder=function(object,material) {
    const builder=create.call(this,object,material), write=builder.buildFunctionNode
    if (typeof write!=='function') return builder
    builder.buildFunctionNode=function(shaderNode) {
      if (!written.has(shaderNode)) {
        written.add(shaderNode)
        const spare=nodes._createNodeBuilder(object,material)
        spare.shaderStage=this.shaderStage
        spare.buildFunctionNode(shaderNode)
      }
      return write.call(this,shaderNode)
    }
    return builder
  }
  return true
}
