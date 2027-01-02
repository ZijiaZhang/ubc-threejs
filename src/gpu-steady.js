// Only with ?fast=1 and WebGPU. In the middle of the campus a
// picture has two thousand draw calls and the map of the sun six hundred more. For
// each of them three.js (r187) finds the record of the mesh, compares its vertex
// layout, asks every uniform of its own and every texture whether it changed, and
// writes the matrices of small instanced meshes to the card again: ten microseconds,
// all day long for walls and paving that never change. That made 25 pictures a
// second out of a card that was ready for a hundred.
//
// Here a draw is repeated from its record of the last picture, and
// everything that could make it another one is compared first: the mesh, its
// geometry, matrix, buffers and instances, material, light, sky, target and textures.
// forget() drops every record: after a change of the light, the settings or the
// size of the picture nothing is repeated that was drawn before it. The uniforms of the whole picture are written by the first mesh of each shader,
// which always takes three's own way. And every 32nd picture so does each
// mesh, in turn. What three.js draws and in which order stays the same.
//
// It stands in for _renderObjectDirect() and builds on gpu-swift.js, which counts
// the meshes whose own uniforms changed.
import { has, r187, usual } from './gpu-internals.js'
import { own } from './gpu-swift.js'
import { drawsAny } from './gpu-parts.js'

// TURN: in turn each mesh goes three's own way; CALM: less often once that found nothing new four times in a row.
const PROOF=1, TURN=31, CALM=127, LIVELY=20
const FULL=2                        // RenderObjectRefreshType of r187: NONE 0, SHARED 1, FULL 2
// lost: how often its buffer left the card, see below. Another geometry may have had the same.
const lost=Symbol(), gone=Symbol()
function version(a) {
  if (a.isInterleavedBufferAttribute) a=a.data
  return a.version+1e7*(a[lost] ?? 0)
}

// Returns forget(), or null where three.js is not the one this was read against.
export function steadyDraws(renderer,writer=null) {
  const {_nodes:nodes,_bindings:bindings,_geometries:geometries,_attributes:attributes,_pipelines:pipelines,_objects:objects,backend,info}=renderer
  const slow=renderer._renderObjectDirect
  if (!r187 || typeof slow!=='function' || !has(nodes,'needsRefresh','updateBefore','updateForRender','updateAfter') || !has(bindings,'updateForRender','updateSharedForRender','getForRender','_update') ||
      !has(geometries,'updateForRender') || !has(pipelines,'updateForRender','isReady') || !has(objects,'get') || !has(backend,'draw','destroyTexture') || !has(attributes,'delete')) return usual('the steady draws') || null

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
  // A texture that leaves the card or takes another shape is counted at the texture itself: only the
  // meshes that show it are asked anew. Once all of them were, and every picture sharpened on the way
  // made one frame in fifty take twice as long.
  let age=1, slot=0, left=0
  const {destroyTexture}=backend
  backend.destroyTexture=function(texture,...args) {
    left++
    texture[gone]=(texture[gone] ?? 0)+1
    return destroyTexture.call(this,texture,...args)
  }

  // The textures of a shader and its material are asked once a picture for all meshes that have both. Each pass has
  // its own row: what is black while the reflections are drawn is the same as ever in the visitor's view.
  const known=new WeakMap()
  function textures(ro,state) {
    let of=known.get(ro.material)
    if (!of) known.set(ro.material,of=new WeakMap())
    let all=of.get(state)
    if (!all) of.set(state,all=new WeakMap())
    let row=all.get(ro.context)
    if (!row) {
      row={call:-1,left:0,turn:0,list:[]}
      for (const group of ro.getBindings()) for (const b of group.bindings)
        if (b.textureNode) row.list.push({node:b.textureNode,texture:b.textureNode.value,version:b.textureNode.value?.version,gone:b.textureNode.value?.[gone]})
      all.set(ro.context,row)
    }
    return row
  }
  // Kinds of trees and walls that share a shader share its texture nodes too, and a node shows the picture of whoever was
  // drawn last. So when a picture has left the card, a mesh is asked for those it has bound itself: three.js takes the
  // picture away from them. Without this it was drawn with a picture that was gone, and the browser threw the whole
  // frame away, for half a second each time a tree on a phone became sharper (tree-pictures.js).
  function loose(ro) {
    for (const group of ro.getBindings()) for (const b of group.bindings) if (b.isSampledTexture && (!b.texture || b.version!==b.texture.version)) return true
    return false
  }
  // Which textures those are: a number that changes with them.
  function turnOf(row) {
    if (row.call===info.calls && row.left===left) return row.turn
    row.call=info.calls
    row.left=left
    let same=true
    const {list}=row
    for (let i=0;i<list.length;i++) {
      const t=list[i], now=t.node.value
      if (now===t.texture && now?.version===t.version && now?.[gone]===t.gone) continue
      t.texture=now
      t.version=now?.version
      t.gone=now?.[gone]
      same=false
    }
    if (!same) row.turn++
    return row.turn
  }

  // What a material hands to its shader or its pipeline without a new version: a number that changes with it.
  const looks=new WeakMap()
  function lookOf(m) {
    let row=looks.get(m)
    if (!row) looks.set(m,row={call:-1,turn:0,now:[]})
    if (row.call===info.calls) return row.turn
    row.call=info.calls
    const {color:c,emissive:e,normalScale:n}=m, {now}=row
    let i=0, same=true
    const put=value=>{
      if (now[i]!==value) {
        now[i]=value
        same=false
      }
      i++
    }
    put(m.opacity); put(m.alphaTest); put(m.transparent); put(m.blending); put(m.depthWrite); put(m.depthTest); put(m.colorWrite)
    put(m.polygonOffset); put(m.polygonOffsetFactor); put(m.polygonOffsetUnits); put(m.alphaToCoverage)
    put(m.roughness); put(m.metalness); put(m.envMapIntensity); put(m.emissiveIntensity); put(m.aoMapIntensity); put(m.lightMapIntensity)
    put(c?.r); put(c?.g); put(c?.b); put(e?.r); put(e?.g); put(e?.b); put(n?.x); put(n?.y)
    if (!same) row.turn++
    return row.turn
  }
  // The same for the scene: its lights, fog and sky, as three.js counts them for a shader, and
  // how strong and which way round the sky is, which three.js writes for each mesh.
  const around={call:-1,key:0,sky:0,way:0}
  function surround(scene,lights) {
    if (around.call===info.calls && around.scene===scene && around.lights===lights) return
    around.call=info.calls
    around.scene=scene
    around.lights=lights
    around.key=nodes.getCacheKey(scene,lights)+'/'+renderer.contextNode?.id+'/'+renderer.contextNode?.version
    around.sky=scene.environmentIntensity
    around.way=scene.environmentRotation?.y
  }

  function record(ro,object,material,source,lights,target,context,passId,cut) {
    const r={ro,object,material,source,lights,target,context,passId,cut,geometry:null,state:null,textures:null,turn:-1,versions:null,list:null,index:null,indexVersion:0,
      proof:0,left:-1,draws:0,age:0,bound:0,mix:null,mixX:0,mixY:0,from:0,dead:false,plain:false,materialVersion:0,sourceVersion:0,receives:false,side:0,looks:0,key:'',sky:0,way:0,matrix:new Float64Array(12),matrices:0,colors:0,slot:slot++&CALM,calm:0}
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
    r.side=material.side
    r.looks=lookOf(source ?? material)
    r.key=around.key
    r.sky=around.sky
    r.way=around.way
    let same=r.geometry===geometry && r.state===state && r.list===list && r.index===index && (!index || r.indexVersion===version(index)) &&
      r.materialVersion===material.version && r.sourceVersion===(source?.version ?? 0) && r.receives===object.receiveShadow &&
      r.matrices===(object.instanceMatrix?.version ?? 0) && r.colors===(object.instanceColor?.version ?? 0) && stands(m,e)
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
      r.plain=!material.userData.restless && !object.isBatchedMesh && !object.isSkinnedMesh && !object.morphTexture && !geometry.morphAttributes?.position && !geometry.indirect &&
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
    m[0]=e[12]; m[1]=e[13]; m[2]=e[14]; m[3]=e[0]; m[4]=e[5]; m[5]=e[8]; m[6]=e[1]; m[7]=e[2]; m[8]=e[4]; m[9]=e[6]; m[10]=e[9]; m[11]=e[10]
    return false
  }
  const stands=(m,e)=>m[0]===e[12] && m[1]===e[13] && m[2]===e[14] && m[3]===e[0] && m[4]===e[5] && m[5]===e[8] &&
    m[6]===e[1] && m[7]===e[2] && m[8]===e[4] && m[9]===e[6] && m[10]===e[9] && m[11]===e[10]
  function steady(r) {
    if (r.proof<PROOF || r.age!==age || r.ro.bound!==r.bound || (info.frame+r.slot&(r.calm>3 ? CALM : TURN))===0) return false
    const {object,ro,state,list,versions,index,material,source}=r, {geometry}=object
    if (r.geometry!==geometry || ro.attributes!==list || geometry.index!==index ||
        material.version!==r.materialVersion || source && source.version!==r.sourceVersion || object.receiveShadow!==r.receives) return false
    if (r.key!==around.key || r.sky!==around.sky || r.way!==around.way || r.side!==material.side || r.looks!==lookOf(source ?? material)) return false
    if (object.isInstancedMesh && (object.instanceMatrix.version!==r.matrices || object.instanceColor && object.instanceColor.version!==r.colors)) return false
    if (!stands(r.matrix,object.matrixWorld.elements)) return false
    const mix=mixOf(object)
    if (mix!==r.mix || mix && (mix.x!==r.mixX || mix.y!==r.mixY) || (object.userData.siteFrom ?? 0)!==r.from) return false
    if (turnOf(r.textures)!==r.turn) return false
    if (r.left!==left) {
      if (loose(ro)) return false
      r.left=left
    }
    // Corners that changed in place only have to go to the card, as those that many meshes share.
    let sent=index!==null && version(index)!==r.indexVersion
    for (let i=0;!sent && i<list.length;i++) sent=version(list[i])!==versions[i]
    if (sent) {
      geometries.updateForRender(ro)
      for (let i=0;i<list.length;i++) versions[i]=version(list[i])
      if (index) r.indexVersion=version(index)
      r.sent=(r.sent ?? 0)+1
    }
    return true
  }
  // The first mesh of its shader in this picture writes the uniforms. Nothing else about it has to be asked: with a shader for
  // nearly every wall that was half of all meshes.
  function begin(r) {
    const {ro,state}=r
    if (state.updatedIn===nodes.nodeFrame.renderId && state.updatedInCall===info.calls) return
    nodes.updateBefore(ro)
    nodes.updateForRender(ro)
    // What it shares with others. Its own numbers were just found to be those of the last picture.
    const groups=bindings.getForRender(ro)
    for (let i=0;i<groups.length;i++) if (groups[i].bindings[0].groupNode?.shared===true) bindings._update(groups[i],groups)
  }

  function direct(object,material,scene,camera,lights,group,clipping,passId) {
    if (this._currentRenderBundle!==null) return slow.call(this,object,material,scene,camera,lights,group,clipping,passId)
    const context=this._currentRenderContext, cut=clipping===null ? '' : clipping.cacheKey, source=this._currentSourceMaterial, target=this._renderTarget, rows=object.steady
    surround(scene,lights)
    let r=null
    if (rows) for (let i=0;i<rows.length;i++) {
      const row=rows[i]
      if (row.material===material && row.context===context && row.source===source && row.passId===passId && row.lights===lights && (row.target===target || target!==null && target.kin!==undefined && row.target?.kin===target.kin) && row.cut===cut) {r=row;break}
    }
    // A mesh in parts of which none is in the picture. Its shader has been drawn with before, so nothing waits for it.
    if (r && object.userData.parts && !drawsAny(object.userData.parts,camera,!!material.isShadowPassMaterial)) {
      counts.none++
      return
    }
    if (r && steady(r)) {
      const {ro}=r
      ro.camera=camera
      ro.clippingContext=clipping
      begin(r)
      ro.drawRange=object.geometry.drawRange
      ro.group=group
      counts.steady++
      backend.draw(ro,info)
      return
    }
    // From here three's own _renderObjectDirect(), step by step.
    counts.full++
    const ro=objects.get(object,material,scene,camera,lights,context,clipping,passId)
    // Its shader is still being written beside the walk (gpu-writer.js).
    if (!r && writer?.later(ro,object,material,lights)) return
    ro.drawRange=object.geometry.drawRange
    ro.group=group
    const asked=nodes.needsRefresh(ro), kind=r && r.left!==left && loose(ro) ? FULL : asked, before=own.changes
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
    r.calm=look(r) && !moved ? r.calm+1 : 0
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
        !stands(k.m,e)) {
      k=object.sphereSeen={of:s,r:s.radius,x:center.x,y:center.y,z:center.z,m:[e[12],e[13],e[14],e[0],e[5],e[8],e[1],e[2],e[4],e[6],e[9],e[10]],
        world:(k?.world ?? s.clone()).copy(s).applyMatrix4(object.matrixWorld)}
    }
    return this.intersectsSphere(k.world)
  }
  const counts={steady:0,full:0,none:0}
  if (intersectsObject) frustum.intersectsObject=inFrustum
  renderer._renderObjectDirect=direct
  if (renderer._handleObjectFunction===slow) renderer._handleObjectFunction=direct
  return Object.assign(()=>{age++},{counts})
}
