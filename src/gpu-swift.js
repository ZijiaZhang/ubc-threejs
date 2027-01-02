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
  // A number of one certain object, such as the strength of the sun's shade: three asks it for every mesh.
  const certain=node=>node.isReferenceNodeOfOne??=node.type==='ReferenceNode' && node.object!==null && node.group?.shared===true && node.updateType==='object'
  function ofMesh(state,all,type) {
    return all.filter(node=>node[type]==='object' && !(type==='updateType' && certain(node)) || node[type]!=='object' && node[type]!=='render' && node[type]!=='frame' && node[type]!=='none')
  }
  const {updateBefore}=nodes
  // Most of these uniforms belong to many shaders: the camera, the sun, the haze. Each is
  // asked once in a picture, by the first shader that has it. `mark` is the picture, or the part
  // of it after another one was drawn in between.
  let mark=0, markIn=-1, markCall=-1
  // What the shaders of a pass ask of the whole picture is gathered once and asked in one go. A shader
  // that has joined has only the rest of its list left: what is read from the mesh or its material.
  const passes=new WeakMap(), AGAIN=256        // pictures until the gathering starts anew, without shaders that are gone
  function ofPicture(object,state,renderId) {
    if (markIn!==renderId || markCall!==info.calls) {mark++;markIn=renderId;markCall=info.calls}
    const context=renderer._currentRenderContext ?? renderer, frame=this.getNodeFrameForRender(object)
    let pass=passes.get(context)
    if (!pass || renderId-pass.since>AGAIN) passes.set(context,pass={since:renderId,mark,list:[],joined:new WeakSet()})
    if (pass.mark!==mark) {
      pass.mark=mark
      for (const node of pass.list) if (node.askedIn!==mark) {
        node.askedIn=mark
        frame.updateNode(node)
      }
    }
    if (pass.joined.has(state)) {
      const {rest}=state
      for (let i=0;i<rest.length;i++) if (rest[i].askedIn!==mark) frame.updateNode(rest[i])
      return
    }
    pass.joined.add(state)
    state.rest=[]
    for (const node of state.updateNodes) {
      const type=node.updateType
      if (node.askedIn!==mark) frame.updateNode(node)
      // A value that is read from the mesh or its material has to be read for each.
      if ((type==='render' || type==='frame') && node.updateReference(frame)===node || type==='object' && certain(node)) {
        node.askedIn=mark
        if (node.gatheredIn!==pass) {
          node.gatheredIn=pass
          pass.list.push(node)
        }
      } else state.rest.push(node)
    }
  }
  nodes.updateForRender=function(object) {
    const state=object.getNodeBuilderState(), {renderId}=this.nodeFrame
    if (state.updatedIn!==renderId || state.updatedInCall!==info.calls) {
      ofPicture.call(this,object,state,renderId)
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

  // A group of uniforms is compared with what the card has, number by number. three asks each uniform
  // for its kind and its value through five calls; here the kinds are known, and only a value that
  // did change goes three's way.
  const NUMBER=1, TWO=2, THREE=3, FOUR=4, COLOUR=5, MATRIX=6, OTHER=0
  const kindOf=u=>u.isNumberUniform ? NUMBER : u.isVector2Uniform ? TWO : u.isVector3Uniform ? THREE : u.isVector4Uniform ? FOUR : u.isColorUniform ? COLOUR : u.isMatrix4Uniform ? MATRIX : OTHER
  // What did change is kept at once, and all of a group goes to the card in one piece from the first
  // change to the last: three sends each run of neighbours by itself.
  function compare() {
    const {uniforms}=this, a=this.values, n=uniforms.length
    let kinds=this.kindsOf, low=Infinity, high=0
    if (!kinds || kinds.length!==n || this.firstOf!==uniforms[0] || this.lastOf!==uniforms[n-1] || this.numbersOf!==this.buffer) {
      kinds=this.kindsOf=uniforms.map(u=>u.nodeUniform ? kindOf(u) : OTHER)
      this.firstOf=uniforms[0]
      this.lastOf=uniforms[n-1]
      this.numbersOf=this.buffer
      this.typed=uniforms.map((u,i)=>kinds[i]===OTHER || kinds[i]===MATRIX || kinds[i]===COLOUR ? this.buffer : this._getBufferForType(u.getType()))
    }
    const {typed}=this
    for (let i=0;i<n;i++) {
      const u=uniforms[i], kind=kinds[i], o=u.offset, b=typed[i]
      let size=0
      if (kind===OTHER) {
        if (this.updateByType(u)===true) size=u.itemSize
      } else {
        const v=u.nodeUniform.node.value
        if (kind===NUMBER) {
          if (a[o]===v) continue
          b[o]=a[o]=v
          size=1
        } else if (kind===MATRIX) {
          const e=v.elements
          let k=0
          while (k<16 && a[o+k]===e[k]) k++
          if (k===16) continue
          for (;k<16;k++) b[o+k]=a[o+k]=e[k]
          size=16
        } else if (kind===COLOUR) {
          if (a[o]===v.r && a[o+1]===v.g && a[o+2]===v.b) continue
          b[o]=a[o]=v.r
          b[o+1]=a[o+1]=v.g
          b[o+2]=a[o+2]=v.b
          size=3
        } else {
          if (a[o]===v.x && a[o+1]===v.y && (kind===TWO || a[o+2]===v.z && (kind===THREE || a[o+3]===v.w))) continue
          b[o]=a[o]=v.x
          b[o+1]=a[o+1]=v.y
          if (kind!==TWO) b[o+2]=a[o+2]=v.z
          if (kind===FOUR) b[o+3]=a[o+3]=v.w
          size=kind===TWO ? 2 : kind===THREE ? 3 : 4
        }
      }
      if (size) {
        if (o<low) low=o
        if (o+size>high) high=o+size
      }
    }
    if (!high) return false
    if (this.updateRanges.length) this.clearUpdateRanges()
    const range=this.changed??={start:0,count:0}
    range.start=low
    range.count=high-low
    this.updateRanges.push(range)
    return true
  }
  // Lists of numbers, such as the table of the light's pages or the places of a small group of meshes.
  // three sends them whole in every picture.
  function listChanged(b) {
    const now=b.buffer, {buffer:place}=backend.get(b), sent=b.sentNumbers
    if (!ArrayBuffer.isView(now) || b.updateRanges.length) {
      b.sentNumbers=null
      return true
    }
    if (!sent || b.sentTo!==place || sent.length!==now.length || sent.constructor!==now.constructor) {
      b.sentNumbers=now.slice()
      b.sentTo=place
      return true
    }
    for (let i=0;i<now.length;i++) if (sent[i]!==now[i]) {
      sent.set(now)
      return true
    }
    return false
  }
  let compared=false
  // One group of uniforms, textures and samplers.
  const {_update}=bindings
  bindings._update=function(group,all) {
    const list=group.bindings, {groupNode}=list[0]
    if (!compared) for (const b of list) if (b.isNodeUniformsGroup) {
      // The way three groups its uniforms, for all of them.
      let proto=Object.getPrototypeOf(b)
      while (proto && !Object.hasOwn(proto,'update')) proto=Object.getPrototypeOf(proto)
      if (proto && has(proto,'update','updateByType') && 'values' in proto) proto.update=compare
      compared=true
      break
    }
    const shared=groupNode?.shared===true
    if (shared && group.updatedTo===groupNode.version) return
    if (shared) group.updatedTo=groupNode.version
    for (let i=0;i<list.length;i++) {
      const b=list[i]
      if (b.isNodeUniformsGroup) {
        if (b.update()) {
          backend.updateBinding(b)
          if (!shared) own.changes++
        }
        if (b.updateRanges.length) b.clearUpdateRanges()
      } else if (b.isNodeUniformBuffer && b.update()) {
        if (listChanged(b)) backend.updateBinding(b)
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
