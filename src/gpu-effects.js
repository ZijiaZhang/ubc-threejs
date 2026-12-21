import * as T from 'three/webgpu'
import {
  Fn, Loop, context, deltaTime, dot, float, getNormalFromDepth, mix,
  passTexture, perspectiveDepthToViewZ, rtt, sample, smoothstep, texture,
  uniform, uv, vec2, vec3, vec4,
} from 'three/tsl'
import {ssao} from 'three/addons/tsl/display/SSAONode.js'
import {bloom} from 'three/addons/tsl/display/BloomNode.js'

// Keep the meter entirely on the GPU. Only two 1×1 pixels of history, even
// when the drawing buffer changes size. The scene pass owns both inputs.
class ExposureMeter extends T.Node {
  constructor(color,depth,skyDepth) {
    super('vec4')
    this.updateBeforeType=T.NodeUpdateType.FRAME
    this.previous=new T.RenderTarget(1,1,{depthBuffer:false,type:T.HalfFloatType})
    this.current=this.previous.clone()
    this.reading=passTexture(this,this.current.texture)
    this.history=texture(this.previous.texture)
    this.valid=uniform(0)
    this.quad=new T.QuadMesh(new T.NodeMaterial())
    this.quad.name='Campus exposure'
    this.quad.material.fragmentNode=Fn(()=>{
      const energy=float(0).toVar(), total=float(0).toVar()
      // As in atmosphere.js, meter log luminance around the centre of the
      // frame and give sky pixels less weight than paths and buildings.
      Loop(144,({i})=>{
        const at=vec2(float(i).mod(16),float(i).div(16).floor())
        const p=at.add(.5).add(at.yx.mul(4.47).sin().mul(.32)).div(vec2(16,9)).toVar()
        const d=p.sub(.5)
        const luminance=dot(color.sample(p).rgb,vec3(.2126,.7152,.0722)).toVar()
        const sky=depth.sample(p).r.greaterThan(skyDepth)
        const w=dot(d,d).mul(-5).exp().mul(sky.select(.22,1))
        const valid=luminance.greaterThanEqual(0).and(luminance.lessThan(65505))
        energy.addAssign(valid.select(luminance,.128).clamp(.014,1.8).log2().mul(w))
        total.addAssign(w)
      })
      const target=float(Math.log2(.128)).sub(energy.div(total)).mul(.38).exp2().clamp(.82,1.52).toVar()
      const old=this.history.sample(vec2(.5)).r.toVar()
      const damp=deltaTime.clamp(0,.12).mul(old.greaterThan(target).select(-3.3,-1.55)).exp()
      const adapted=this.valid.greaterThan(0).select(mix(target,old,damp),target)
      return vec4(vec3(adapted),1)
    })()
  }

  setup(builder) {
    this.quad.material.contextNode=context(builder.getSharedContext())
    return this.reading
  }

  updateBefore({renderer}) {
    this.state=T.RendererUtils.resetRendererState(renderer,this.state)
    try {
      this.reading.value=this.current.texture
      this.history.value=this.previous.texture
      renderer.setRenderTarget(this.current)
      this.quad.render(renderer)
      const old=this.previous
      this.previous=this.current
      this.current=old
      this.valid.value=1
    } finally {
      T.RendererUtils.restoreRendererState(renderer,this.state)
    }
  }

  dispose() {
    this.current.dispose()
    this.previous.dispose()
    this.quad.material.dispose()
    super.dispose()
  }
}

// Screen-space shafts. March towards the projected sun at quarter size,
// but integrate only up to the full-resolution surface at the destination.
// This keeps nearby benches, leaves and other silhouettes in front of the glow.
function sunShafts(camera,sun,depth,distance,keep) {
  const direction=new T.Vector3()
  const light=uniform(direction).onRenderUpdate(()=>
    direction.subVectors(sun.position,sun.target.position).transformDirection(camera.matrixWorldInverse))
  const inverse=uniform(camera.projectionMatrixInverse)
  const projection=uniform(camera.projectionMatrix)
  const late=uniform(0).onRenderUpdate(()=>sun.userData.gold ? 1 : 0)
  const rays=Fn(()=>{
    const p=uv()
    const ndc=p.mul(vec2(2,-2)).add(vec2(-1,1))
    const ray=inverse.mul(vec4(ndc,1,1)).xyz.normalize().toVar()
    const clip=projection.mul(vec4(light,0))
    const source=clip.xy.div(clip.w.max(.15)).mul(vec2(.5,-.5)).add(.5).toVar()
    const visible=float(0).toVar()
    Loop(16,({i})=>{
      const t=float(i).add(.5).div(16)
      const q=mix(p,source,t.mul(.8)).toVar()
      // Reduce edge streaks when the sun moves outside of the view.
      const edge=q.min(q.oneMinus())
      const weight=smoothstep(0,.04,edge.x.min(edge.y)).mul(t.mul(-.75).add(1))
      visible.addAssign(smoothstep(18,115,distance(depth.sample(q).r)).mul(weight))
    })
    const mu=dot(light,ray).clamp(0,1).toVar()
    const phase=mu.pow(2).mul(.26).add(.12).add(mu.pow(9).mul(1.5)).add(mu.pow(55).mul(2.8))
    const tint=mix(vec3(1,.84,.62),vec3(1,.415,.129),late)
    const strength=phase.mul(mix(.00162,.0036,late))
    const scatter=visible.div(10).mul(smoothstep(.12,.55,clip.w)).mul(.9).add(.1)
    return vec4(tint.mul(strength).mul(scatter),1)
  })()
  const shafts=keep(rtt(rays,null,null,{depthBuffer:false,resolutionScale:.25}))
  const length=distance(depth.r).min(65)
  return shafts.rgb.mul(length.mul(-.019).exp().oneMinus().div(.019))
}

export function gpuEffects({color,depth,camera,sun,active}) {
  const owned=[]
  const keep=node=>{owned.push(node); return node}
  const {near,far}=camera
  const distance=z=>perspectiveDepthToViewZ(z,float(near),float(far)).negate()
  let rgb=color.rgb, meter
  if (active.ao) {
    const inverse=uniform(camera.projectionMatrixInverse)
    const normals=sample(p=>getNormalFromDepth(p,depth.value,inverse))
    const ambient=keep(ssao(depth,normals,camera))
    ambient.resolutionScale=.5
    ambient.samples.value=12
    ambient.radius.value=1.4
    ambient.intensity.value=1.65
    rgb=rgb.mul(ambient.r)
  }
  if (active.fog) rgb=rgb.add(sunShafts(camera,sun,depth,distance,keep))
  if (active.bloom) {
    const threshold=uniform(1.44).onRenderUpdate(()=>sun.userData.night ? .34 : 1.44)
    const glow=keep(bloom(color,.079,.60,threshold))
    glow.setResolutionScale(.25)
    glow.smoothWidth.value=.25
    rgb=rgb.add(glow.rgb)
  }
  if (active.exposure) {
    const skyDepth=far*(1-near/Math.min(500,far))/(far-near)
    meter=keep(new ExposureMeter(color,depth,skyDepth))
    rgb=rgb.mul(meter.r)
  }
  return {
    output:owned.length ? vec4(rgb,color.a) : color,
    reset(){if (meter) meter.valid.value=0},
    dispose(){for (const node of owned.splice(0)) node.dispose()},
  }
}
