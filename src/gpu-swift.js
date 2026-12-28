// three asks the same questions before every draw call: has a texture of this
// mesh changed, a buffer, the light, the camera? In a picture of 700 meshes the
// answer is known after the first mesh of a kind, or from the picture before.
// These functions stand in for five of three's own (r187). They remember the
// answers and call the original as soon as anything differs, so what reaches the
// graphics card is the same, command by command.
//
// Only with ?fast=1 and WebGPU, see fast.js and gpu-renderer.js. Returns false
// and changes nothing where three.js is not the one this was read against.
import { has, r187, usual } from './gpu-internals.js'

// How often a mesh changed a uniform of its own, for gpu-steady.js.
export const own={changes:0}

export function swiftDraws(renderer) {
  const {_nodes:nodes,_bindings:bindings,_geometries:geometries,_attributes:attributes,_objects:objects,backend,info}=renderer
  if (!r187 || !has(nodes,'updateForRender','updateBefore','getNodeFrameForRender','getCacheKey') ||
      typeof nodes.nodeFrame?.renderId!=='number' || !has(bindings,'_update') || !has(geometries,'updateForRender','getIndex') ||
      typeof attributes?.disposeVersion!=='number' || !has(objects,'createRenderObject') || !has(backend,'updateBinding') ||
      typeof info?.calls!=='number') return usual('the shorter draw path')

  // Uniforms that hold for a whole picture are updated by the first mesh that
  // uses a shader. three asks each of them again for every later mesh. A picture
  // drawn in between, such as the shadow map, leaves its own camera in them.
  function ofMesh(state,all,type) {
    return all.filter(node=>node[type]==='object' || node[type]!=='render' && node[type]!=='frame' && node[type]!=='none')
  }
  const {updateForRender,updateBefore}=nodes
  nodes.updateForRender=function(object) {
    const state=object.getNodeBuilderState(), {renderId}=this.nodeFrame
    if (state.updatedIn!==renderId || state.updatedInCall!==info.calls) {
      updateForRender.call(this,object)
      state.updatedIn=renderId
      state.updatedInCall=info.calls
      return
    }
    const list=state.ownUpdates??=ofMesh(state,state.updateNodes,'updateType')
    if (!list.length) return
    const frame=this.getNodeFrameForRender(object)
    for (let i=0;i<list.length;i++) frame.updateNode(list[i])
  }
  nodes.updateBefore=function(object) {
    const state=object.getNodeBuilderState(), {renderId}=this.nodeFrame
    if (state.preparedIn!==renderId || state.preparedInCall!==info.calls) {
      updateBefore.call(this,object)
      state.preparedIn=renderId
      state.preparedInCall=info.calls
      return
    }
    const list=state.ownBefore??=ofMesh(state,state.updateBeforeNodes,'updateBeforeType')
    for (let i=0;i<list.length;i++) this.getNodeFrameForRender(object).updateBeforeNode(list[i])
  }

  // One group of uniforms, textures and samplers.
  const {_update}=bindings
  bindings._update=function(group,all) {
    const list=group.bindings, {groupNode}=list[0]
    if (groupNode?.shared) {
      if (group.updatedTo===groupNode.version) return
      _update.call(this,group,all)
      group.updatedTo=groupNode.version
      return
    }
    for (let i=0;i<list.length;i++) {
      const b=list[i]
      if (b.isNodeUniformsGroup) {
        if (b.update()) {
          backend.updateBinding(b)
          own.changes++
        }
        if (b.updateRanges.length) b.clearUpdateRanges()
      } else if (b.textureNode) {
        const texture=b.textureNode.value
        if (b.texture!==texture || b.version!==texture.version || texture.isStorageTexture) return _update.call(this,group,all)
      } else return _update.call(this,group,all)
    }
  }

  // Vertex and index buffers, uploaded when their version changes.
  const {updateForRender:updateGeometry}=geometries, DYNAMIC=35048
  const version=a=>(a.isInterleavedBufferAttribute ? a.data : a).version
  geometries.updateForRender=function(object) {
    const list=object.getAttributes(), index=this.getIndex(object), seen=object.seenBuffers
    if (seen && seen.list===list && seen.index===index && seen.disposed===attributes.disposeVersion && !object.geometry.indirect) {
      let same=!index || index.version===seen.indexVersion
      for (let i=0;same && i<list.length;i++) same=version(list[i])===seen.versions[i]
      if (same) return
    }
    updateGeometry.call(this,object)
    const steady=list.every(a=>(a.isInterleavedBufferAttribute ? a.data : a).usage!==DYNAMIC && !a.isStorageBufferAttribute) && index?.usage!==DYNAMIC
    object.seenBuffers=steady ? {list,index,disposed:attributes.disposeVersion,indexVersion:index?.version,versions:list.map(version)} : null
  }

  // The rest are methods of the render objects themselves.
  const {createRenderObject}=objects
  let scene, lights, call=-1, surroundings
  function surround(object) {
    if (info.calls!==call || object.scene!==scene || object.lightsNode!==lights) {
      surroundings=nodes.getCacheKey(object.scene,object.lightsNode)
      scene=object.scene
      lights=object.lightsNode
      call=info.calls
    }
    return surroundings
  }
  objects.createRenderObject=function(...args) {
    const made=createRenderObject.apply(this,args), proto=Object.getPrototypeOf(made)
    objects.createRenderObject=createRenderObject
    const {getDynamicCacheKey}=proto, slow=Object.getOwnPropertyDescriptor(proto,'needsGeometryUpdate')?.get
    // The two methods of the render objects stay three's own.
    if (!has(proto,'getDynamicCacheKey','getNodeBuilderState','getAttributes') || !slow || !made.renderer?.contextNode) {
      usual('the remembered keys of the draw path')
      return made
    }
    proto.getDynamicCacheKey=function() {
      const around=this.material.isShadowPassMaterial ? 0 : surround(this), {contextNode}=this.renderer
      const views=this.camera.isArrayCamera ? this.camera.cameras.length : 0, receives=this.object.receiveShadow
      const k=this.dynamicKey
      if (k && k.around===around && k.views===views && k.receives===receives && k.id===contextNode.id && k.version===contextNode.version) return k.key
      const key=getDynamicCacheKey.call(this)
      this.dynamicKey={around,views,receives,id:contextNode.id,version:contextNode.version,key}
      return key
    }
    Object.defineProperty(proto,'needsGeometryUpdate',{configurable:true,get() {
      const {geometry,object,attributes,attributesId}=this
      if (!attributes || geometry!==object.geometry) return slow.call(this)
      const state=this.getNodeBuilderState()
      let k=this.knownIds
      if (k?.of!==attributesId) k=this.knownIds={of:attributesId,names:Object.keys(attributesId),ids:Object.values(attributesId)}
      const {names,ids}=k, now=geometry.attributes
      for (let i=0;i<names.length;i++) {
        const a=now[names[i]]
        if (a===undefined || (a.isInterleavedBufferAttribute ? a.data.uuid : a.id)!==ids[i]) return true
      }
      const nodesOfMesh=state.meshAttributes??=state.nodeAttributes.filter(({node})=>node?.attribute).map(({node})=>node)
      for (let i=0;i<nodesOfMesh.length;i++) {
        const a=nodesOfMesh[i].getObjectAttribute(object)
        if (a && !attributes.includes(a)) return true
      }
      return false
    }})
    return made
  }
  return true
}
