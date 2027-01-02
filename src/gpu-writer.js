// three.js writes the shader of a new material in the picture that first draws it: 10 to 15
// milliseconds for a material of a ground floor, and at a cut of the film ten of them fell into one
// picture. three has a way of its own to write in parts with pauses (compileAsync()). Here it is used
// for whatever can wait: the samples of gpu-gate.js, which draw nothing, and what a mirror shows.
// Such a mesh is left out of the pictures until its shader is written, a few milliseconds after each
// picture. What the visitor's own view needs at once is still written at once.
//
// Only with ?fast=1 and WebGPU. Returns null where three.js is not the one this was read against.
import { has, r187, usual } from './gpu-internals.js'
import { pace, shared } from './arrival.js'

const SLICE=4                       // milliseconds after a picture
const LOOK=400                      // milliseconds between two looks for what was never drawn
// Whether it is still part of the scene. A ground floor that was let go keeps its meshes, but their
// pictures have left the card: made ready then, they would be sent again, or fail.
function stands(mesh,scene) {
  while (mesh.parent) mesh=mesh.parent
  return mesh===scene
}
export function shaderWriter(renderer,camera,campus) {
  const {_nodes:nodes,_objects:objects,_geometries:geometries,_bindings:bindings,_pipelines:pipelines}=renderer
  if (!r187 || !has(nodes,'getForRenderAsync','getForRenderCacheKey','get') || !nodes.nodeBuilderCache || !has(renderer,'_beginPreCompile','_finishPreCompile') || !has(objects,'get')) return usual('writing shaders in parts') || null
  const waiting=new WeakMap(), queue=[]
  let on=false, busy=false, go=null, since=0, doing=null
  // The renderer as it stood when the mesh was drawn, for the time of one part.
  function enter(job) {
    job.context=renderer.contextNode
    renderer.contextNode=job.contextNode
    renderer._beginPreCompile({useFrameBufferTarget:true,renderTarget:job.target,mrt:job.mrt,renderContext:job.renderContext,item:job.item,
      outputRenderTarget:renderer.getRenderTarget(),activeCubeFace:renderer.getActiveCubeFace(),activeMipmapLevel:renderer.getActiveMipmapLevel(),outputMRT:renderer.getMRT()})
  }
  function leave(job) {
    renderer._finishPreCompile()
    renderer.contextNode=job.context
  }
  const own=pace('shade')
  const turn=()=>shared() ? Promise.resolve(own.turn()).then(()=>{since=performance.now()}) : new Promise(resolve=>{
    const begin=()=>{
      since=performance.now()
      resolve()
    }
    go=begin
    setTimeout(begin,250)         // no picture is being drawn
  })
  async function work() {
    busy=true
    await turn()
    while (queue.length || (fetch(),queue.length)) {
      const job=queue.shift(), {ro}=job
      if (job.dropped) continue
      if (job.gone?.()) {
        job.done()
        continue
      }
      doing=job
      if (performance.now()-since>(shared() ? 1 : SLICE)) await turn()
      try {
        enter(job)
        try {
          await nodes.getForRenderAsync(ro,async()=>{
            if (performance.now()-since<(shared() ? 1 : SLICE)) return
            leave(job)
            await turn()
            enter(job)
          })
          if (!job.gone?.()) job.whole?.()
        } finally {leave(job)}
      } catch (error) {console.warn('Writing a shader beside the walk',error)}
      doing=null
      job.done()
    }
    busy=false
    own.end()
  }
  // What stands in the scene and was never drawn: in a film it comes at the next cut, with all its
  // buffers, pictures and pipelines at once. Each is made ready here by itself, as compileAsync() does.
  const known=new WeakMap()         // mesh: the material it was made ready with
  let ahead=null, view=null, looked=0, list=[]
  function look() {
    looked=performance.now()
    list=[]
    ahead.traverse(mesh=>{
      const {material,geometry}=mesh
      if (!mesh.isMesh || mesh.steady || mesh.userData.spare || known.get(mesh)===material || !geometry?.attributes.position || !mesh.layers.test(camera.layers)) return
      list.push(mesh)
    })
    // Plants first: each kind has a shader of its own.
    list.sort((a,b)=>!!b.isInstancedMesh-!!a.isInstancedMesh)
  }
  function fetch() {
    if (!ahead || !view) return
    if (!list.length && performance.now()-looked>LOOK) look()
    while (list.length) {
      const mesh=list.shift(), {geometry}=mesh
      if (mesh.steady || !stands(mesh,ahead)) continue
      known.set(mesh,mesh.material)
      let some=false
      const scene=ahead, gone=()=>!stands(mesh,scene) && (known.delete(mesh),true)
      const parts=Array.isArray(mesh.material) ? geometry.groups.map(group=>[mesh.material[group.materialIndex],group]) : [[mesh.material,null]]
      for (const [material,group] of parts) {
        if (!material?.isNodeMaterial || !material.visible || material.transparent && material.side===2 && material.forceSinglePass===false) continue
        // Its key names the surroundings of the pass, and whether there is more than one of it: a kind of
        // tree that stands nowhere near has none yet.
        const was=renderer.contextNode, {count}=mesh
        if (count===0 && !mesh.isInstancedMesh) mesh.count=2
        renderer.contextNode=view.contextNode
        const ro=objects.get(mesh,material,ahead,camera,view.lights,view.renderContext,view.clipping)
        renderer.contextNode=was
        if (mesh.count!==count) mesh.count=count
        if (waiting.has(ro)) continue
        ro.drawRange=geometry.drawRange
        ro.group=group
        const job={...view,ro,gone,item:{material,side:material.side},whole() {
          const own=[]
          geometries.updateForRender(ro)
          nodes.updateForRender(ro)
          bindings.updateForRender(ro)
          pipelines.getForRender(ro,own)
          Promise.all(own).catch(()=>{})
        },done:()=>waiting.delete(ro)}
        waiting.set(ro,job)
        queue.push(job)
        some=true
      }
      if (some) return
    }
  }
  return {
    // For a film on a computer: the scene whose things are made ready before the camera comes, or nothing.
    ahead(scene) {
      ahead=scene && has(geometries,'updateForRender') && has(pipelines,'getForRender') && has(bindings,'updateForRender') ? scene : null
      list=[]
    },
    // Whether this mesh is left out of the picture that is being drawn.
    later(ro,object,material,lights) {
      const {spare}=object.userData, own=ro.camera===camera && renderer.getMRT()!==null
      if (own) view={lights,clipping:ro.clippingContext,target:renderer.getRenderTarget(),mrt:renderer.getMRT(),renderContext:renderer._currentRenderContext,contextNode:renderer.contextNode}
      const job=waiting.get(ro)
      if (job) {
        if (!job.whole || job===doing) return true
        // The visitor sees it now, before its turn came.
        job.dropped=true
        waiting.delete(ro)
      }
      if (!on || material.isShadowPassMaterial || !spare && (ro.camera===camera || renderer.getMRT()!==null || !renderer.getRenderTarget())) return false
      if (ro._nodeBuilderState || nodes.get(ro).nodeBuilderState || nodes.nodeBuilderCache.has(nodes.getForRenderCacheKey(ro))) return false
      if (spare) spare.pending++; else ro.mirrored=true      // its pipeline too is made beside the walk, see gpu-patience.js
      // three.js draws the cube behind the scene and the light from the sky once, in scenes of its own, and keeps them. Left
      // out of them, the sky stayed black after every change of the light (2027-01-01).
      if (!spare && ro.scene!==campus) return false
      const late={ro,item:{material,side:material.side},target:renderer.getRenderTarget(),mrt:renderer.getMRT(),renderContext:renderer._currentRenderContext,contextNode:renderer.contextNode,done() {
        waiting.delete(ro)
        if (spare) {spare.pending--;spare.pictures=0}        // the sample is still to be drawn
      }}
      waiting.set(ro,late)
      queue.push(late)
      if (!busy) work()
      return true
    },
    // rehearsal: the picture that nobody sees, which has to have everything in it.
    picture(rehearsal) {on=!rehearsal},
    // After every picture: a part of the work, once the picture is on its way.
    drawn() {
      if (!busy) {
        fetch()
        if (queue.length) work()
      }
      if (!go) return
      const begin=go
      go=null
      setTimeout(begin)
    },
    counts:()=>queue.length+(busy ? 1 : 0)+list.length,
  }
}
