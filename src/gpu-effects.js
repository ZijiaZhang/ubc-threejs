import * as T from 'three/webgpu'
import {
  Fn, If, Loop, array, context, deltaTime, dot, float, getNormalFromDepth, int, mix,
  passTexture, perspectiveDepthToViewZ, rtt, sample, smoothstep, texture,
  interleavedGradientNoise, screenCoordinate, step, textureSize, uniform, uv, vec2, vec3, vec4,
} from 'three/tsl'
import {ssao} from 'three/addons/tsl/display/SSAONode.js'
import {bloom} from 'three/addons/tsl/display/BloomNode.js'
import {mobile} from './device.js'
import {AIM,BINS,CLOSES,FALL,GIVE,GREY,HELD,LAMP,LEAST,LOW,MOST,NEAR,OPENS,PLACES,SPAN,STEP,calm,compensation,eyes,glow,haste,inside,limits,share} from './eyes.js'

const luma=vec3(.2126,.7152,.0722)
const now=source=>uniform(source.value).onRenderUpdate(()=>source.value)
const nowFour=source=>{
  const four=new T.Vector4().copy(source.value)
  return uniform(four).onRenderUpdate(()=>four.copy(source.value))
}
const within=()=>now(inside)
const ease=x=>x.clamp(0,1).mul(x.clamp(0,1)).mul(float(3).sub(x.clamp(0,1).mul(2)))

// openEye of eyes.js
export function openEye(color,gain,white,awake) {
  const y=color.max(0).dot(luma).mul(gain).toVar(), own=y.mul(.5)
  return color.mul(mix(vec3(1),white,awake.div(own.mul(own).add(1))),gain,y.div(HELD).pow(4).add(1).pow(-GIVE/4))
}

// Keep the meter entirely on the GPU. Only two 1×1 pixels of history, even
// when the drawing buffer changes size. The scene pass owns the input.
class ExposureMeter extends T.Node {
  constructor(color) {
    super('vec4')
    this.updateBeforeType=T.NodeUpdateType.FRAME
    this.previous=new T.RenderTarget(1,1,{depthBuffer:false,type:T.HalfFloatType})
    this.current=this.previous.clone()
    this.reading=passTexture(this,this.current.texture)
    this.history=texture(this.previous.texture)
    this.valid=uniform(0)
    const {x:first,y:way,z:from,w:more}=nowFour(compensation), {x:least,y:most,z:sleep,w:wake}=nowFour(limits)
    const portion=now(share), hurry=now(haste)
    this.quad=new T.QuadMesh(new T.NodeMaterial())
    this.quad.name='Campus exposure'
    this.quad.material.fragmentNode=Fn(()=>{
      // One of the `places` of eyes.js. Here the picture begins at the top.
      const glance=i=>{
        const p=vec2(...STEP).mul(float(i)).add(.5).fract().toVar(), d=p.sub(vec2(.5,AIM))
        const seen=color.sample(vec2(p.x,p.y.oneMinus())).level(0).rgb.toVar(), luminance=seen.dot(luma).toVar()
        return {seen,luminance,w:luminance.greaterThanEqual(0).and(luminance.lessThan(65505)).select(dot(d,d).mul(-FALL).exp(),0).toVar()}
      }
      // average() of eyes.js
      const bins=array('float',BINS).toVar(), total=float(0).toVar()
      Loop(PLACES,({i})=>{
        const {luminance,w}=glance(i)
        const at=luminance.clamp(1e-6,65504).log2().sub(LOW).mul(BINS/SPAN).sub(.5).clamp(0,BINS-1.001).toVar(), k=int(at).toVar(), over=at.sub(float(k)).mul(w).toVar()
        bins.element(k).addAssign(w.sub(over))
        bins.element(k.add(1)).addAssign(over)
        total.addAssign(w)
      })
      const below=float(0).toVar(), sum=float(0).toVar()
      Loop(BINS,({i})=>{
        const above=below.add(bins.element(i)).toVar()
        sum.addAssign(above.min(total.mul(MOST)).sub(below.max(total.mul(LEAST))).max(0).mul(float(i).add(.5)))
        below.assign(above)
      })
      const energy=total.greaterThan(1e-6).select(sum.div(total.max(1e-6)).mul(SPAN/BINS/(MOST-LEAST)).add(LOW),GREY).toVar()
      // respond() of eyes.js
      const dark=float(GREY).sub(energy).toVar(), awake=ease(dark.sub(sleep).div(wake.sub(sleep))).toVar()
      const target=dark.mul(way).add(first,dark.sub(from).max(0).mul(more)).clamp(least,most).exp2().toVar()
      // The colour of the light, from what is about as bright as most of the
      // picture. The greyer a thing, the more it tells.
      const tones=vec4(0).toVar(), white=vec3(1).toVar()
      If(awake.greaterThan(0),()=>{
        // A third of the places is enough, and the first ones fill the frame as well.
        Loop(PLACES/3,({i})=>{
          const {seen,luminance,w}=glance(i), y=luminance.max(1e-6).toVar()
          const x=y.mul(energy.negate().exp2()), near=x.mul(2).div(x.mul(x).add(1))
          const grey=seen.r.min(seen.g).min(seen.b).max(0).div(seen.r.max(seen.g).max(seen.b).max(1e-6))
          tones.addAssign(w.greaterThan(0).select(vec4(seen.div(y),1).mul(w,near.mul(grey).pow2()),vec4(0)))
        })
        const cast=tones.a.greaterThan(1e-6).select(tones.rgb.div(tones.a.max(1e-6)).clamp(.4,1.8),vec3(1)).toVar()
        // LAMP of eyes.js: red and blue in stops over green
        const tint=cast.div(cast.g).log2().mul(portion.negate()).toVar(), warm=tint.r.mul(-LAMP).toVar(), cool=tint.b.negate().toVar()
        white.assign(vec3(tint.r.clamp(cool.min(0),cool.max(0)),0,tint.b.clamp(warm.min(0),warm.max(0))).exp2())
        white.divAssign(white.dot(luma))
      })
      const seen=vec3(white.r,white.b,awake), old=this.history.sample(vec2(.5)).toVar(), time=deltaTime.clamp(0,.12)
      // pace() of eyes.js, in even steps of stops
      const stops=target.div(old.r.max(1e-3)).log2().toVar(), pace=stops.lessThan(0).select(CLOSES,OPENS).div(stops.abs().max(NEAR)).add(hurry)
      const kept=time.mul(pace).negate().exp(), away=time.mul(hurry.add(1.55)).negate().exp()
      return this.valid.greaterThan(0).select(vec4(target.mul(stops.mul(kept).negate().exp2()),mix(seen,old.gba,away)),vec4(target,seen))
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

// Scenes without a comparison shadow map can still
// estimate sun visibility from the depth of the surrounding pixels.
function screenVisibility(p,light,projection,depth,distance) {
  const inside=within()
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
  // The far end moves with the view distance, see far-view.js.
  const near=uniform(camera.near).onRenderUpdate(()=>camera.near), far=uniform(camera.far).onRenderUpdate(()=>camera.far)
  const distance=z=>perspectiveDepthToViewZ(z,near,far).negate()
  const indoors=within()
  let rgb=color.rgb, meter
  if (active.exposure) meter=keep(new ExposureMeter(color))
  if (active.ao) {
    const inverse=uniform(camera.projectionMatrixInverse)
    const normals=sample(p=>getNormalFromDepth(p,depth.value,inverse))
    const ambient=keep(ssao(depth,normals,camera))
    ambient.resolutionScale=.5
    ambient.samples.value=12
    ambient.radius.onRenderUpdate(()=>1.4-.7*inside.value)
    ambient.intensity.value=1.65
    // The baked light of a room already holds the wide shade in its corners. In
    // there the occlusion only marks where small things touch, and leaves
    // sunlight and lamps alone.
    const bright=color.rgb.dot(luma).mul(meter ? meter.r : uniform(1).onRenderUpdate(()=>eyes.gain),1.6)
    // The steps of the depth grow with the distance: two centimetres at 190 m, enough to darken a
    // level sea in stripes. What they can amount to is taken off; real corners keep their shade.
    const metres=distance(depth.r).toVar()
    const shade=mix(ambient.r.add(metres.sub(30).max(0).mul(.0008)).min(1),1,smoothstep(250,500,metres))
    rgb=rgb.mul(mix(1,shade,mix(1,bright.mul(bright).add(1).reciprocal().mul(.45),indoors)))
  }
  if (active.fog) rgb=rgb.add(sunShafts(camera,sun,depth,distance,keep,active.volume))
  if (active.bloom) {
    const threshold=uniform(1.44).onRenderUpdate(()=>sun.userData.night ? .34 : 1.44)
    // glow() of eyes.js, by the meter
    const halo=keep(bloom(color,meter ? .079 : uniform(.079).onRenderUpdate(glow),.60,threshold))
    halo.setResolutionScale(.25)
    halo.smoothWidth.value=.25
    rgb=rgb.add(meter ? halo.rgb.mul(now(calm).div(meter.r).min(1)) : halo.rgb)
  }
  if (active.exposure) {
    const eye=meter.toVar()
    const white=vec3(eye.g,eye.g.mul(-.2126).add(1).sub(eye.b.mul(.0722)).div(.7152),eye.b)
    rgb=openEye(rgb.toVar(),eye.r,white,eye.a)
  }
  return {
    output:owned.length ? vec4(rgb,color.a) : color,
    reset(){if (meter) meter.valid.value=0},
    dispose(){for (const node of owned.splice(0)) node.dispose()},
  }
}
