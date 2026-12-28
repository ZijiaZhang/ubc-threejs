import { SunLightNode } from 'three/addons/lights/SunLightNode.js'
import { SunShadowNode } from 'three/addons/lights/SunShadowNode.js'
import { DepthTexture, GreaterEqualCompare, LessEqualCompare, Vector4 } from 'three/webgpu'
import { If, float, mix, normalWorld, positionView, positionWorld, reference, renderGroup, shadowPositionWorld, smoothstep, uniform, vec4 } from 'three/tsl'
import { has, r187, usual } from './gpu-internals.js'
import { farSun, farSunFits, farSunReady } from './gpu-sun-far.js'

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

class CampusShadowNode extends SunShadowNode {
  static get type() {return 'CampusShadowNode'}

  // Nothing reads the colour of the shadow map: neither sunFilter nor the
  // light shafts. WebGPU can draw the depth without one.
  setupRenderTarget(shadow,builder) {
    const {renderer}=builder
    if (!renderer.backend.isWebGPUBackend || renderer.shadowMap.transmitted) return super.setupRenderTarget(shadow,builder)
    try {
      const extents=shadow.getFrameExtents(), width=shadow.mapSize.width*extents.x, height=shadow.mapSize.height*extents.y
      const depthTexture=new DepthTexture(width,height)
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
    super.renderShadow(frame)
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
    const position=vec4(shadowPositionWorld.add(normalWorld.mul(normalBias)),1).toVar()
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
