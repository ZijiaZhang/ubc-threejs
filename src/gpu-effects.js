import * as T from 'three/webgpu'
import {
  Fn, Loop, context, deltaTime, dot, float, getNormalFromDepth, mix,
  passTexture, perspectiveDepthToViewZ, rtt, sample, smoothstep, texture,
  interleavedGradientNoise, screenCoordinate, step, textureSize, uniform, uv, vec2, vec3, vec4,
} from 'three/tsl'
import {ssao} from 'three/addons/tsl/display/SSAONode.js'
import {bloom} from 'three/addons/tsl/display/BloomNode.js'
import {mobile} from './device.js'
import {GREY,KNEE,OPEN,ROOM,WIDE,indoors} from './eyes.js'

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
    const inside=uniform(0).onRenderUpdate(()=>indoors.value)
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
        energy.addAssign(valid.select(luminance,.128).clamp(mix(.014,.0005,inside),1.8).log2().mul(w))
        total.addAssign(w)
      })
      const target=mix(Math.log2(GREY),Math.log2(ROOM),inside).sub(energy.div(total)).mul(mix(.38,.85,inside)).exp2()
        .clamp(.82,mix(OPEN,WIDE,inside)).toVar()
      const old=this.history.sample(vec2(.5)).r.max(.01).toVar()
      // Even steps in stops. The eye takes longer to get used to the dark.
      const damp=deltaTime.clamp(0,.12).mul(old.greaterThan(target).select(-3.3,mix(-1.55,-1.1,inside))).exp()
      const adapted=this.valid.greaterThan(0).select(target.mul(old.div(target).pow(damp)),target)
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

// The WebGL 2 path and scenes without a comparison shadow map can still
// estimate sun visibility from the depth of the surrounding pixels.
function screenVisibility(p,light,projection,depth,distance) {
  const inside=uniform(0).onRenderUpdate(()=>indoors.value)
  const clip=projection.mul(vec4(light,0))
  const source=clip.xy.div(clip.w.max(.15)).mul(vec2(.5,-.5)).add(.5).toVar()
  const visible=float(0).toVar()
  Loop(16,({i})=>{
    const t=float(i).add(.5).div(16)
    const q=mix(p,source,t.mul(.8)).toVar()
    const edge=q.min(q.oneMinus())
    const weight=smoothstep(0,.04,edge.x.min(edge.y)).mul(t.mul(-.75).add(1))
    visible.addAssign(smoothstep(18,115,distance(depth.sample(q).r)).mul(weight))
  })
  return visible.div(10).mul(smoothstep(.12,.55,clip.w)).mul(.9)
    // Some haze stays outdoors where the sun is out of the picture.
    .add(inside.oneMinus().mul(.1))
}

// SunShadowNode packs two orthographic cameras side by side. Transform
// the eye and ray once per cascade, then march linearly in shadow space.
function integrateSun(sun,camera,atlas,ray,metres) {
  const {shadow}=sun
  function cascade(index) {
    const matrix=new T.Matrix4()
    const toShadow=uniform(matrix).onRenderUpdate(()=>
      matrix.multiplyMatrices(shadow.getMatrix(index),camera.matrixWorld))
    const origin=toShadow.mul(vec4(0,0,0,1)).xyz.toVar()
    const slope=toShadow.mul(vec4(ray,0)).xyz.toVar()
    return t=>origin.add(slope.mul(t))
  }
  const near=cascade(0), far=cascade(1)
  // Use the overlap midpoint to avoid paying for a second comparison
  // within the fade band. Cascade boundaries are axial, not ray lengths.
  const limits=new T.Vector2()
  const ranges=uniform(limits).onRenderUpdate(()=>{
    const [first,last]=shadow._cascadeData
    return limits.set((first.z+first.y)*.5,last.y)
  })
  const extent=ranges.div(ray.z.negate().max(.01)).toVar()
  const steps=24
  const stride=metres.min(extent.y).div(steps).toVar()
  const decay=stride.mul(-.019).exp().toVar()
  const weight=decay.sqrt().toVar()
  const integral=float(0).toVar()
  // Stable interleaving breaks up slice bands without animated grain or a
  // private history buffer. The camera's normal TAA pass can run afterwards.
  const jitter=interleavedGradientNoise(screenCoordinate.xy).toVar()
  Loop(steps,({i})=>{
    const t=float(i).add(jitter).mul(stride).toVar()
    const tile=step(extent.x,t)
    const q=mix(near(t),far(t),tile).toVar()
    // Keep the PCF footprint in the cleared border if the cached map
    // trails a head turn. Shadow projection is bottom-up, TSL is top-down.
    const left=tile.mul(.5)
    const u=q.x.clamp(left.add(.0005),left.add(.4995))
    const lit=texture(atlas,vec2(u,q.y.oneMinus())).compare(q.z.sub(.000012))
      .onRenderUpdate(()=>shadow.map?.depthTexture)
    integral.addAssign(weight.mul(lit))
    weight.mulAssign(decay)
  })
  return integral.mul(stride)
}

// The low-resolution RG16F buffer packs incident light and the distance
// to the first visible surface. Reject distant shafts on nearby silhouettes.
function resolveSun(shafts,ray,depth,light,late) {
  return Fn(()=>{
    const {direction,metres}=ray()
    const size=vec2(textureSize(shafts)).toVar()
    const p=uv().mul(size).sub(.5)
    const fraction=p.fract().toVar(), first=p.floor().toVar()
    const sum=vec2(0).toVar()
    for (let y=0;y<2;y++) for (let x=0;x<2;x++) {
      const corner=vec2(x,y)
      const tap=shafts.load(first.add(corner).clamp(0,size.sub(1))).rg.toVar()
      const b=mix(fraction.oneMinus(),fraction,corner)
      const error=tap.y.sub(metres).div(metres.mul(.065).add(.32))
      const weight=b.x.mul(b.y).div(error.mul(error).add(1))
      sum.addAssign(vec2(tap.x,1).mul(weight))
    }
    const haze=sum.x.div(sum.y.max(.013))
    const tint=mix(vec3(1,.84,.62),vec3(1,.415,.129),late)
    const mu=dot(light,direction).clamp(0,1).toVar()
    const disc=smoothstep(.999974,.999993,mu).mul(9).add(mu.pow(420).mul(1.25))
    const solar=mix(vec3(1,.84,.56),vec3(1,.41,.128),late)
    return haze.mul(tint).add(solar.mul(depth.r.greaterThanEqual(.9999999).select(disc,0)))
  })()
}

function sunShafts(camera,sun,depth,distance,keep,volume) {
  const direction=new T.Vector3()
  const light=uniform(direction).onRenderUpdate(()=>
    direction.copy(sun.isSunLight ? sun.position : sun.userData.campusDirection ?? sun.position)
      .transformDirection(camera.matrixWorldInverse))
  const inverse=uniform(camera.projectionMatrixInverse)
  const projection=uniform(camera.projectionMatrix)
  const late=uniform(0).onRenderUpdate(()=>sun.userData.gold ? 1 : 0)
  const native=camera.coordinateSystem===T.WebGPUCoordinateSystem
  function viewRay() {
    const ndc=uv().mul(vec2(2,-2)).add(vec2(-1,1))
    const direction=inverse.mul(vec4(ndc,1,1)).xyz.normalize().toVar()
    const metres=distance(depth.r).div(direction.z.negate().max(.01)).min(65).toVar()
    return {direction,metres}
  }
  const rays=Fn(()=>{
    const {direction:ray,metres}=viewRay()
    const mu=dot(light,ray).clamp(0,1).toVar()
    const phase=mu.pow(2).mul(.26).add(.12).add(mu.pow(9).mul(1.5)).add(mu.pow(55).mul(2.8))
    const strength=phase.mul(mix(.00162,.0036,late))
    // ShadowNode only allocates its texture while building the scene, so
    // inspect it here, when the subsequent RTT material is first compiled.
    const atlas=sun.shadow.map?.depthTexture
    if (volume && native && sun.isSunLight && atlas?.compareFunction===T.LessEqualCompare) {
      const integral=integrateSun(sun,camera,atlas,ray,metres)
      return vec4(strength.mul(integral),metres,0,1)
    }
    const scatter=screenVisibility(uv(),light,projection,depth,distance).mul(strength)
    if (native) return vec4(scatter.mul(metres.mul(-.019).exp().oneMinus().div(.019)),metres,0,1)
    return vec4(mix(vec3(1,.84,.62),vec3(1,.415,.129),late).mul(scatter),1)
  })()
  if (native) {
    const shafts=keep(rtt(rays,null,null,{
      depthBuffer:false,format:T.RGFormat,type:T.HalfFloatType,resolutionScale:mobile ? 1/3 : .5,
      minFilter:T.NearestFilter,magFilter:T.NearestFilter,
    }))
    return resolveSun(shafts,viewRay,depth,light,late)
  }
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
  if (active.fog) rgb=rgb.add(sunShafts(camera,sun,depth,distance,keep,active.volume))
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
    const seen=rgb.toVar(), gain=meter.r.toVar(), open=gain.min(OPEN)
    // openEye of eyes.js
    rgb=seen.mul(open.add(gain.sub(open).mul(KNEE).div(dot(seen.max(0),vec3(.2126,.7152,.0722)).add(KNEE))))
  }
  return {
    output:owned.length ? vec4(rgb,color.a) : color,
    reset(){if (meter) meter.valid.value=0},
    dispose(){for (const node of owned.splice(0)) node.dispose()},
  }
}
