import { rough } from './tier.js'
import { SunLightNode } from 'three/addons/lights/SunLightNode.js'
import { SunShadowNode } from 'three/addons/lights/SunShadowNode.js'
import { DepthTexture, UnsignedShortType, GreaterEqualCompare, LessEqualCompare, Vector4, Matrix4, Frustum, OrthographicCamera, Scene, Mesh, PlaneGeometry, MeshBasicNodeMaterial, Camera } from 'three/webgpu'
import { If, float, positionGeometry, mix, normalWorld, positionView, positionWorld, reference, renderGroup, shadowPositionWorld, smoothstep, uniform, vec4 } from 'three/tsl'
import { has, r187, usual } from './gpu-internals.js'
import { farSun, farSunFits, farSunReady } from './gpu-sun-far.js'
import { restingShade, shadeMoves } from './tree-shade.js'

// Only with ?fast=1, see fast.js and gpu-renderer.js. Without it the sun is
// three's own SunLightNode.

// The callbacks of three's SunShadowNode r187 are written inside the function
// that receives the shader builder. Each of them kept that builder with every
// node of its shader for as long as the shader lived, about 0.6 MB of script
// memory per shader. Made out here they hold the shadow and a number.
const matrixOf=(shadow,i)=>uniform('mat4').setGroup(renderGroup).onRenderUpdate(()=>shadow.getMatrix(i))
const rangeOf=(shadow,i)=>uniform('vec4').setGroup(renderGroup).onRenderUpdate(()=>shadow._cascadeData[i])
// The last level gives way to the prepared shadows over the last fifth of its
// range. Where only the near level is drawn (the setting for distant shadows)
// they begin behind that one.
const last=new Vector4()
const lastOf=(shadow,i)=>uniform('vec4').setGroup(renderGroup).onRenderUpdate(()=>{
  last.copy(shadow._cascadeData[i])
  if (farSunReady()) {
    if (shadow.getCamera(i).layers.isEnabled(0)) last.z=Math.max(last.x,last.y*.8)
    else last.set(0,0,shadow._cascadeData[i-1].z,0)
  }
  return last
})

// The near and the far level of the sun's map share one picture, and three.js draws both together: twice as many
// draws in one picture of the screen, then none in the next few. shadow.parts (1 near, 2 far, 3 both) says what is
// due, see halves in gpu-renderer.js. The level that is not drawn keeps its camera as well, so what is in
// the map and where it is looked up stay together. WebGPU clears only whole pictures: one half is wiped by a sheet.
let wiper=null
function wipe(renderer) {
  if (!wiper) {
    const material=new MeshBasicNodeMaterial({depthTest:false,depthWrite:true,colorWrite:false,fog:false,lights:false})
    material.vertexNode=vec4(positionGeometry.xy,renderer.reversedDepthBuffer ? 0 : 1,1)
    const sheet=new Mesh(new PlaneGeometry(2,2),material)
    sheet.frustumCulled=false
    sheet.castShadow=true              // three.js draws nothing else while it is at the map of a sun
    wiper={scene:new Scene(),camera:new Camera()}
    wiper.scene.add(sheet)
    wiper.camera.coordinateSystem=renderer.coordinateSystem
  }
  renderer.render(wiper.scene,wiper.camera)
}
const kept={camera:new OrthographicCamera(),matrix:new Matrix4(),frustum:new Frustum()}

class CampusShadowNode extends SunShadowNode {
  static get type() {return 'CampusShadowNode'}

  // Nothing reads the colour of the shadow map: neither sunFilter nor the
  // light shafts. WebGPU can draw the depth without one.
  setupRenderTarget(shadow,builder) {
    const {renderer}=builder
    if (renderer.shadowMap.transmitted) return super.setupRenderTarget(shadow,builder)
    try {
      const extents=shadow.getFrameExtents(), width=shadow.mapSize.width*extents.x, height=shadow.mapSize.height*extents.y
      const depthTexture=rough() ? new DepthTexture(width,height,UnsignedShortType) : new DepthTexture(width,height)
      depthTexture.name='SunShadowDepthTexture'
      depthTexture.compareFunction=renderer.reversedDepthBuffer ? GreaterEqualCompare : LessEqualCompare
      const shadowMap=builder.createRenderTarget(width,height,{count:0})
      if (shadowMap.textures.length) throw Error('The shadow map has a colour texture')
      shadowMap.depthTexture=depthTexture
      return {shadowMap,depthTexture}
    } catch (error) {
      usual('the shadow map without colour',error)
      return super.setupRenderTarget(shadow,builder)
    }
  }

  // Three takes a new size from the colour texture, which is not there.
  renderShadow(frame) {
    const {shadow,shadowMap}=this
    if (shadowMap?.depthTexture?.image && !shadowMap.textures.length) {
      const {image}=shadowMap.depthTexture, extents=shadow.getFrameExtents()
      image.width=shadow.mapSize.width*extents.x
      image.height=shadow.mapSize.height*extents.y
    }
    if (!(shadow.parts===1 || shadow.parts===2) || !shadowMap?.depthTexture || shadowMap.textures.length) return super.renderShadow(frame)
    const {renderer,scene,camera}=frame, i=shadow.parts-1, other=1-i, still=shadow.getCamera(other)
    kept.camera.copy(still,false)
    kept.matrix.copy(shadow.getMatrix(other))
    kept.frustum.copy(shadow.getFrustum(other))
    shadow.updateMatrices(this.light,camera)
    still.copy(kept.camera,false)
    shadow.getMatrix(other).copy(kept.matrix)
    shadow.getFrustum(other).copy(kept.frustum)
    const w=shadow.mapSize.width, h=shadow.mapSize.height, view=shadow.getViewport(i), {name}=scene
    renderer.autoClear=false
    shadowMap.viewport.set(w*i,0,w,h)
    wipe(renderer)
    scene.name=`Shadow Map [ ${this.light.name || 'ID: '+this.light.id} ]`
    shadowMap.viewport.set(w*view.x,shadowMap.height-h*(view.y+view.w),w*view.z,h*view.w)
    renderer.render(scene,shadow.getCamera(i))
    scene.name=name
  }

  // As in three, but for the two callbacks above.
  _setupCascades(builder,filterFn) {
    const {shadow,shadowMap}=this
    // What the two callbacks read must be there, otherwise three's own.
    if (!has(shadow,'getMatrix','getViewportCount') || !Array.isArray(shadow._cascadeData) || !this._filterShadow ||
        !builder.observer || !shadowMap?.depthTexture) return super._setupCascades(builder,filterFn)
    // Full node updates refresh resized atlas bindings, even for stationary objects.
    builder.observer.hasNode=true
    const {depthTexture}=shadowMap
    const strength=reference('intensity','float',shadow).setGroup(renderGroup)
    const normalBias=reference('normalBias','float',shadow).setGroup(renderGroup)
    // Plants move themselves and ask at their own place.
    const own=builder.material.userData.ownSway || builder.material.isMeshLambertNodeMaterial && !builder.material.userData.lowSway, seen=shadeMoves && !own && farSunFits(builder) ? restingShade(shadowPositionWorld) : shadowPositionWorld
    const position=vec4(seen.add(normalWorld.mul(normalBias)),1).toVar()
    const depth=positionView.z.negate().toVar()
    const value=float(1).toVar('shadowValue')
    const count=shadow.getViewportCount(), beyond=farSunFits(builder) ? lastOf(shadow,count-1) : null
    if (beyond) If(depth.greaterThan(beyond.z),()=>{value.assign(farSun(shadowPositionWorld))})
    // Back to front, so each fade band can blend with the shadow behind it
    for (let i=count-1;i>=0;i--) {
      const matrix=matrixOf(shadow,i), range=i===count-1 && beyond || rangeOf(shadow,i)
      If(depth.greaterThanEqual(range.x).and(depth.lessThan(range.y)),()=>{
        const shadowCoord=this.setupShadowCoord(builder,matrix.mul(position))
        const cascade=this.setupShadowFilter(builder,{
          filterFn,shadowTexture:shadowMap.texture,depthTexture,shadowCoord,shadow:this._filterShadow,depthLayer:this.depthLayer
        })
        value.assign(mix(cascade,value,smoothstep(range.z,range.y,depth)))
      })
    }
    return mix(1,value,strength)
  }
}

class CampusSunNode extends SunLightNode {
  static get type() {return 'CampusSunNode'}
  setupShadowNode() {return new CampusShadowNode(this.light)}
  // Without live shadows the prepared ones begin at the visitor's feet.
  setupDirect(builder) {
    const direct=super.setupDirect(builder)
    if (!builder.renderer.shadowMap.enabled && builder.object.receiveShadow && farSunFits(builder)) direct.lightColor=direct.lightColor.mul(farSun(builder.material.receivedShadowPositionNode ?? positionWorld))
    return direct
  }
}

// The node for the sun: the one above where three.js is the r187 it was read
// against, three's own otherwise.
export function campusSun() {
  const shadow=SunShadowNode.prototype
  if (r187 && has(shadow,'setupRenderTarget','_setupCascades','renderShadow','setupShadowCoord','setupShadowFilter') &&
      has(SunLightNode.prototype,'setupShadowNode')) return CampusSunNode
  usual('the lean sun shadow')
  return SunLightNode
}
