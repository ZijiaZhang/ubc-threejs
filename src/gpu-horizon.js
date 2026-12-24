import * as T from 'three/webgpu'
import {
  Fn, If, abs, atan, cameraProjectionMatrix, cameraViewMatrix, clamp, dot, exp2,
  float, floor, fract, fwidth, length, max, min, mix, normalize, positionGeometry,
  select, smoothstep, step, texture, time, uniform, varying, vec2, vec3, vec4,
} from 'three/tsl'
import { ridgelines } from './horizon.js'
import { shoreOn } from './shore-files.js'
import { gpuFarShore } from './gpu-far-shore.js'

// Use the same angular hash and pixel footprint as horizon.js so the
// neighbourhood lights stay in place when switching renderers.
function settlement(t,h,blur,density,seed) {
  const x=t.mul(990).add(seed).toVar()
  const r=fract(vec3(floor(x)).mul(vec3(.1031,.1030,.0973))).toVar()
  r.addAssign(dot(r,r.yzx.add(33.33)))
  r.assign(fract(r.xxy.add(r.yzz).mul(r.zyx)))
  const radius=clamp(blur.mul(90).add(.15),.24,.48)
  const core=abs(fract(x).sub(.5).add(r.x.sub(.5).mul(radius.mul(-2).add(.96))))
  const dx=smoothstep(0,radius,core).oneMinus().mul(.30).div(radius)
  const dy=h.add(r.y.sub(.5).mul(.0022)).div(blur)
  const coverage=dx.mul(exp2(dy.mul(-1.25,dy)),min(1,float(.0011).div(blur)))
  const lamp=mix(vec3(1,.52,.20),vec3(.64,.76,1),smoothstep(.63,.93,r.x))
  return lamp.mul(coverage,r.y.mul(.42).add(.14),step(r.z,density))
}

export function gpuHorizon(scene) {
  if (shoreOn) return gpuFarShore(scene,settlement)
  // Shape the geometry itself so the TAA velocity pass sees the same rays
  // as the vertex shader, including when comparing with the previous frame.
  const geometry=new T.CylinderGeometry(1,1,.41,72,1,true,Math.PI*75/180,Math.PI*240/180)
  geometry.translate(0,-.065,0)
  const material=new T.NodeMaterial()
  Object.assign(material,{
    side:T.BackSide, depthWrite:false, fog:false, lights:false,
    blending:T.CustomBlending, blendSrc:T.SrcAlphaFactor,
    blendDst:T.OneMinusSrcAlphaFactor, blendSrcAlpha:T.OneFactor,
  })
  const horizon=new T.Mesh(geometry,material)
  horizon.name='North Shore • distant relief'
  horizon.frustumCulled=false
  horizon.renderOrder=1000

  const dusk=uniform(0), night=uniform(0)
  const observer=uniform(horizon.position), haze=uniform(scene.fog.color)
  const profile=ridgelines()
  // The profile has one level. Explicit LOD also permits sampling inside
  // non-uniform control flow in WGSL.
  const sample=u=>texture(profile,vec2(u,.5)).level(0)
  const palette=(day,gold,dark)=>select(night.greaterThan(0),dark,mix(day,gold,dusk))
  const ray=varying(positionGeometry)
  const view=cameraViewMatrix.mul(vec4(positionGeometry,0))
  const clip=cameraProjectionMatrix.mul(vec4(view.xyz,1))
  material.vertexNode=clip.setZ(clip.w)

  // Leave output and any additional MRT attachments to NodeMaterial. Only
  // the sky passes the far-depth test; the campus already owns nearer depth.
  material.colorNode=Fn(()=>{
    const direction=normalize(ray.xz).toVar()
    const elevation=ray.y.div(length(ray.xz)).toVar()
    const az=atan(direction.x,direction.y.negate())
    const u=az.add(Math.PI*135/180).div(Math.PI*240/180).toVar()
    const lateral=dot(observer.xz,vec2(direction.y.negate(),direction.x))
    const height=max(observer.y,0)
    const blur=max(.00065,fwidth(elevation)).toVar()
    const shore=height.div(-10500)
    const tide=time.mul(.55).sin().mul(.0013)
    const t=u.add(lateral.div(76000)).toVar()
    const alpha=smoothstep(.018,.24,u).mul(smoothstep(.79,.99,u).oneMinus()).toVar()
    const color=vec3(0).toVar()
    If(elevation.lessThan(shore),()=>{
      const surf=smoothstep(0,.09,shore.sub(elevation)).mul(.5).add(.5)
      const wake=sample(u.mul(.16).add(.13,tide).sub(elevation.mul(.72))).a
      const ripple=sample(u.mul(.09).add(.63,elevation.mul(3.6),wake.mul(.0013)).sub(tide)).a
      const water=palette(vec3(.205,.337,.46),vec3(.39,.368,.343),vec3(.006,.012,.024))
      color.assign(mix(water.mul(ripple.mul(.083).add(.935,wake.mul(.047))),haze,surf))
      alpha.mulAssign(smoothstep(.15,.264,elevation.negate()).oneMinus())
    }).Else(()=>{
      const crest=sample(t).rgb.mul(.135).sub(vec3(height).div(vec3(28000,19000,12200)))
      const visible=smoothstep(vec3(blur.negate()),vec3(blur),crest.sub(elevation)).toVar()
      alpha.mulAssign(max(max(visible.x,visible.y),visible.z))
      const at=t.add(crest.y.sub(elevation).mul(.092))
      const detail=sample(at), flank=sample(at.sub(.003)), gully=sample(at.add(.001))
      const relief=mix(detail.g.sub(flank.g),detail.b.sub(flank.b),visible.z)
      const shade=clamp(relief.mul(7),-.45,.45).add(.5,detail.a.sub(.5).mul(.09),gully.a.sub(.5).mul(.04))
      const far=palette(vec3(.38,.56,.78),vec3(.64,.562,.547),vec3(.011,.021,.046))
      const mid=palette(vec3(.18,.304,.438),vec3(.349,.305,.318),vec3(.006,.012,.026))
      const near=palette(vec3(.088,.176,.24),vec3(.189,.179,.184),vec3(.003,.007,.015))
      const mountains=mix(mix(far,mid,visible.y),near,visible.z).mul(shade.mul(.40).add(.80))
      color.assign(mix(mountains,haze,smoothstep(shore,.025,elevation).oneMinus().mul(.48)))
    })

    const rise=elevation.sub(shore).toVar()
    If(night.greaterThan(0).and(abs(rise).lessThan(.041)),()=>{
      const ridge=sample(t).z
      const city=smoothstep(.35,.51,t).mul(smoothstep(.72,.81,t).oneMinus())
      const district=city.mul(smoothstep(.045,.22,ridge)).toVar()
      const band=min(.017,ridge.mul(.058))
      const glow=exp2(abs(rise.sub(.004)).mul(-148)).mul(district)
      color.addAssign(vec3(.026,.014,.005).mul(glow))
      If(rise.greaterThanEqual(0),()=>{
        color.addAssign(settlement(t,rise.sub(.002),blur,district.mul(.7),0))
        color.addAssign(settlement(t,rise.sub(band),blur,district.mul(.53),37.37))
        color.addAssign(settlement(t,rise.sub(band.mul(1.65)),blur,district.mul(.21),119.68))
      }).Else(()=>{
        const ripple=sample(t.add(rise.mul(.81),tide)).a
        const lights=settlement(t,float(0),blur,district.mul(.7),0)
        color.addAssign(lights.mul(ripple.mul(.20).add(.06),exp2(rise.mul(225))))
      })
    })
    return vec4(color,alpha)
  })()
  scene.add(horizon)
  return {
    update(position,key) {
      horizon.position.copy(position)
      dusk.value=Number(key==='gold')
      night.value=Number(key==='night')
    }
  }
}
