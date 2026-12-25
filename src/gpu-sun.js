import { SunLightNode } from 'three/addons/lights/SunLightNode.js'
import { SunShadowNode } from 'three/addons/lights/SunShadowNode.js'
import { DepthTexture, GreaterEqualCompare, LessEqualCompare } from 'three/webgpu'
import { If, float, mix, normalWorld, positionView, reference, renderGroup, shadowPositionWorld, smoothstep, uniform, vec4 } from 'three/tsl'
import { has, r187, usual } from './gpu-internals.js'

// Only with ?fast=1, see fast.js and gpu-renderer.js. Without it the sun is
// three's own SunLightNode.

// The callbacks of three's SunShadowNode r187 are written inside the function
// that receives the shader builder. Each of them kept that builder with every
// node of its shader for as long as the shader lived, about 0.6 MB of script
// memory per shader. Made out here they hold the shadow and a number.
const matrixOf=(shadow,i)=>uniform('mat4').setGroup(renderGroup).onRenderUpdate(()=>shadow.getMatrix(i))
const rangeOf=(shadow,i)=>uniform('vec4').setGroup(renderGroup).onRenderUpdate(()=>shadow._cascadeData[i])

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
    // Back to front, so each fade band can blend with the shadow behind it
    for (let i=shadow.getViewportCount()-1;i>=0;i--) {
      const matrix=matrixOf(shadow,i), range=rangeOf(shadow,i)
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
