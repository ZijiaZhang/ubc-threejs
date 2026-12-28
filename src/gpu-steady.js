// Only while a film plays, with ?fast=1 and WebGPU. In the middle of the campus a
// picture has two thousand draw calls and the map of the sun six hundred more. For
// each of them three.js (r187) finds the record of the mesh, compares its vertex
// layout, asks every uniform of its own and every texture whether it changed, and
// writes the matrices of small instanced meshes to the card again: ten microseconds,
// all day long for walls and paving that never change. That made 25 pictures a
// second out of a card that was ready for a hundred.
//
// Here a draw is repeated from its record of the last picture, and
// everything that could make it another one is compared first: the mesh, its
// geometry, matrix, buffers and instances, material, light, target and textures.
// The uniforms of the whole picture are written by the first mesh of each shader,
// which always takes three's own way. And every 32nd picture so does each
// mesh, in turn. What three.js draws and in which order stays the same.
//
// It stands in for _renderObjectDirect() and builds on gpu-swift.js, which counts
// the meshes whose own uniforms changed.
import { has, r187, usual } from './gpu-internals.js'
import { own } from './gpu-swift.js'

const PROOF=1, TURN=31, LIVELY=20
const FULL=2                        // RenderObjectRefreshType of r187: NONE 0, SHARED 1, FULL 2
// lost: how often its buffer left the card, see below. Another geometry may have had the same.
const lost=Symbol()
function version(a) {
  if (a.isInterleavedBufferAttribute) a=a.data
  return a.version+1e7*(a[lost] ?? 0)
}

// Returns switch(on), or null where three.js is not the one this was read against.
export function steadyDraws(renderer) {
  const {_nodes:nodes,_bindings:bindings,_geometries:geometries,_attributes:attributes,_pipelines:pipelines,_objects:objects,backend,info}=renderer
  const slow=renderer._renderObjectDirect
  if (!r187 || typeof slow!=='function' || !has(nodes,'needsRefresh','updateBefore','updateForRender','updateAfter') || !has(bindings,'updateForRender','updateSharedForRender') ||
      !has(geometries,'updateForRender') || !has(pipelines,'updateForRender','isReady') || !has(objects,'get') || !has(backend,'draw','destroyTexture') || !has(attributes,'delete')) return usual('the steady draws of the film') || null

  const drop=attributes.delete
  attributes.delete=function(attribute) {
    attribute[lost]=(attribute[lost] ?? 0)+1
    if (attribute.data) attribute.data[lost]=(attribute.data[lost] ?? 0)+1
    return drop.call(this,attribute)
  }
  // A mesh can have its textures bound anew outside this file, as compileAsync() does
  // for one that two targets share.
  const {updateForRender:bind}=bindings
  bindings.updateForRender=function(ro) {
    ro.bound=(ro.bound ?? 0)+1
    return bind.call(this,ro)
  }
  // Any texture that leaves the card or takes another shape may be part of any record.
  let age=1, slot=0
  const {destroyTexture}=backend
  backend.destroyTexture=function(...args) {
    age++
    return destroyTexture.apply(this,args)
  }

  // The textures of a shader and its material are asked once a picture for all meshes that have both.
  const known=new WeakMap()
  function textures(ro,state) {
    let of=known.get(ro.material)
    if (!of) known.set(ro.material,of=new WeakMap())
    let row=of.get(state)
    if (!row) {
      row={call:-1,turn:0,list:[]}
      for (const group of ro.getBindings()) for (const b of group.bindings)
        if (b.textureNode) row.list.push({node:b.textureNode,texture:b.textureNode.value,version:b.textureNode.value?.version})
      of.set(state,row)
    }
    return row
  }
  // Which textures those are: a number that changes with them.
  function turnOf(row) {
    if (row.call===info.calls) return row.turn
    row.call=info.calls
    let same=true
    for (const t of row.list) {
      const now=t.node.value
      if (now===t.texture && now?.version===t.version) continue
      t.texture=now
      t.version=now?.version
      same=false
    }
    if (!same) row.turn++
    return row.turn
  }

  function record(ro,object,material,source,lights,target,context,passId,cut) {
    const r={ro,object,material,source,lights,target,context,passId,cut,geometry:null,state:null,textures:null,turn:-1,versions:null,list:null,index:null,indexVersion:0,
      proof:0,draws:0,age:0,bound:0,mix:null,mixX:0,mixY:0,from:0,dead:false,plain:false,materialVersion:0,sourceVersion:0,receives:false,matrix:new Float64Array(6),matrices:0,colors:0,slot:slot++&TURN}
    const {onDispose}=ro
    ro.onDispose=()=>{
      r.dead=true
      const list=object.steady, at=list ? list.indexOf(r) : -1
      if (at>=0) list.splice(at,1)
      onDispose.call(ro)
    }
    return r
  }
  // The numbers of its own that a mesh hands to its shader, see ofObject() in gpu-*.js.
  const mixOf=({userData})=>userData.fade ?? userData.share ?? null
  // Remember what this draw was made of. Returns whether it was the same as before.
  function look(r) {
    const {ro,object,material,source}=r, {geometry}=object, state=ro.getNodeBuilderState(), list=ro.getAttributes(), {index}=geometry
    const e=object.matrixWorld.elements, m=r.matrix
    let same=r.geometry===geometry && r.state===state && r.list===list && r.index===index && (!index || r.indexVersion===version(index)) &&
      r.materialVersion===material.version && r.sourceVersion===(source?.version ?? 0) && r.receives===object.receiveShadow &&
      r.matrices===(object.instanceMatrix?.version ?? 0) && r.colors===(object.instanceColor?.version ?? 0) &&
      m[0]===e[12] && m[1]===e[13] && m[2]===e[14] && m[3]===e[0] && m[4]===e[5] && m[5]===e[8]
    if (same) for (let i=0;i<list.length;i++) if (r.versions[i]!==version(list[i])) {same=false;break}
    // This draw has just bound the textures of now.
    r.turn=turnOf(r.textures && r.state===state ? r.textures : r.textures=textures(ro,state))
    r.age=age
    r.bound=ro.bound
    const mix=mixOf(object)
    r.mix=mix
    if (mix) {
      r.mixX=mix.x
      r.mixY=mix.y
    }
    r.from=object.userData.siteFrom ?? 0
    if (same) return true
    if (r.geometry!==geometry || r.state!==state) {
      r.plain=!object.isBatchedMesh && !object.isSkinnedMesh && !object.morphTexture && !geometry.morphAttributes?.position && !geometry.indirect && !geometry.isInstancedBufferGeometry &&
        !state.updateAfterNodes.length && !(state.ownBefore?.length>0) && ro.getMonitor().hasAnimation!==true
    }
    r.geometry=geometry
    r.state=state
    r.list=list
    r.versions=list.map(version)
    r.index=index
    r.indexVersion=index ? version(index) : 0
    r.materialVersion=material.version
    r.sourceVersion=source?.version ?? 0
    r.receives=object.receiveShadow
    r.matrices=object.instanceMatrix?.version ?? 0
    r.colors=object.instanceColor?.version ?? 0
    m[0]=e[12]; m[1]=e[13]; m[2]=e[14]; m[3]=e[0]; m[4]=e[5]; m[5]=e[8]
    return false
  }
  function steady(r) {
    if (r.proof<PROOF || r.age!==age || r.ro.bound!==r.bound || (info.frame+r.slot&TURN)===0) return false
    const {object,ro,state,list,versions,index,material,source}=r, {geometry}=object
    if (state.updatedIn!==nodes.nodeFrame.renderId || state.updatedInCall!==info.calls) return false
    if (r.geometry!==geometry || ro.attributes!==list || geometry.index!==index ||
        material.version!==r.materialVersion || source && source.version!==r.sourceVersion || object.receiveShadow!==r.receives) return false
    if (object.isInstancedMesh && (object.instanceMatrix.version!==r.matrices || object.instanceColor && object.instanceColor.version!==r.colors)) return false
    const e=object.matrixWorld.elements, m=r.matrix
    if (m[0]!==e[12] || m[1]!==e[13] || m[2]!==e[14] || m[3]!==e[0] || m[4]!==e[5] || m[5]!==e[8]) return false
    const mix=mixOf(object)
    if (mix!==r.mix || mix && (mix.x!==r.mixX || mix.y!==r.mixY) || (object.userData.siteFrom ?? 0)!==r.from) return false
    if (turnOf(r.textures)!==r.turn) return false
    // Corners that changed in place only have to go to the card, as those that many meshes share.
    let sent=index!==null && version(index)!==r.indexVersion
    for (let i=0;!sent && i<list.length;i++) sent=version(list[i])!==versions[i]
    if (sent) {
      geometries.updateForRender(ro)
      for (let i=0;i<list.length;i++) versions[i]=version(list[i])
      if (index) r.indexVersion=version(index)
    }
    return true
  }

  function direct(object,material,scene,camera,lights,group,clipping,passId) {
    if (this._currentRenderBundle!==null) return slow.call(this,object,material,scene,camera,lights,group,clipping,passId)
    const context=this._currentRenderContext, cut=clipping===null ? '' : clipping.cacheKey, source=this._currentSourceMaterial, target=this._renderTarget, rows=object.steady
    let r=null
    if (rows) for (let i=0;i<rows.length;i++) {
      const row=rows[i]
      if (row.material===material && row.context===context && row.source===source && row.passId===passId && row.lights===lights && row.target===target && row.cut===cut) {r=row;break}
    }
    if (r && steady(r)) {
      const {ro}=r
      ro.camera=camera
      ro.clippingContext=clipping
      ro.drawRange=object.geometry.drawRange
      ro.group=group
      backend.draw(ro,info)
      counts.steady++
      return
    }
    // From here three's own _renderObjectDirect(), step by step.
    counts.full++
    const ro=objects.get(object,material,scene,camera,lights,context,clipping,passId)
    ro.drawRange=object.geometry.drawRange
    ro.group=group
    const kind=nodes.needsRefresh(ro), before=own.changes
    if (kind===FULL) {
      nodes.updateBefore(ro)
      geometries.updateForRender(ro)
      nodes.updateForRender(ro)
      bindings.updateForRender(ro)
    } else if (kind!==0) {
      nodes.updateBefore(ro)
      nodes.updateForRender(ro)
      bindings.updateSharedForRender(ro)
    }
    const moved=own.changes!==before
    pipelines.updateForRender(ro)
    if (!pipelines.isReady(ro)) return
    backend.draw(ro,info)
    if (kind!==0) nodes.updateAfter(ro)
    if (!r || r.ro!==ro) {
      if (r) r.dead=true
      r=record(ro,object,material,source,lights,target,context,passId,cut)
      ;(object.steady??=[]).push(r)
      for (let i=object.steady.length-1;i>=0;i--) if (object.steady[i].dead) object.steady.splice(i,1)
    }
    look(r)
    // Whose own uniforms change is watched for longer before it counts as steady again.
    if (moved && r.draws++>2) r.proof=-LIVELY
    else if (!r.plain) r.proof=0
    else if (r.proof<PROOF) r.proof++
  }
  // Is it in view? Asked of every mesh for the camera and for both levels of the sun.
  // Its sphere in the world is kept as long as nothing moves it.
  const frustum=Object.getPrototypeOf(renderer.drawingPipeline?._frustum ?? {}), {intersectsObject}=frustum
  function inFrustum(object) {
    const s=object.boundingSphere===undefined ? object.geometry.boundingSphere : object.boundingSphere
    if (!s) return intersectsObject.call(this,object)
    const e=object.matrixWorld.elements, {center}=s
    let k=object.sphereSeen
    if (!k || k.of!==s || k.r!==s.radius || k.x!==center.x || k.y!==center.y || k.z!==center.z ||
        k.a!==e[0] || k.b!==e[5] || k.c!==e[8] || k.d!==e[12] || k.e!==e[13] || k.f!==e[14]) {
      k=object.sphereSeen={of:s,r:s.radius,x:center.x,y:center.y,z:center.z,a:e[0],b:e[5],c:e[8],d:e[12],e:e[13],f:e[14],
        world:(k?.world ?? s.clone()).copy(s).applyMatrix4(object.matrixWorld)}
    }
    return this.intersectsSphere(k.world)
  }
  const counts={steady:0,full:0}
  return Object.assign(on=>{
    if (intersectsObject) frustum.intersectsObject=on ? inFrustum : intersectsObject
    renderer._renderObjectDirect=on ? direct : slow
    if (renderer._handleObjectFunction===direct || renderer._handleObjectFunction===slow) renderer._handleObjectFunction=renderer._renderObjectDirect
  },{counts})
}
