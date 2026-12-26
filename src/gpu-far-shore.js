// far-shore.js for the node renderers. Same functions, same numbers.
import * as T from 'three/webgpu'
import {
  Fn, If, abs, atan, cameraProjectionMatrix, cameraViewMatrix, clamp, degrees, dot, exp2,
  float, floor, fract, fwidth, length, max, min, mix, normalize, exp, positionGeometry,
  select, sin, smoothstep, step, texture, time, varying, vec2, vec3, vec4,
} from 'three/tsl'
import { uniform } from './gpu-uniform.js'
import { hazeAlong } from './gpu-air.js'
import { SPAN, START, TALL, TONES, shoreAir, skyline } from './far-shore.js'

const speck=p=>{
  const h=fract(p.xyx.mul(vec3(.1031,.11369,.13787))).toVar()
  h.addAssign(dot(h,h.yzx.add(19.19)))
  return fract(h.x.add(h.y).mul(h.z))
}
const valley=Fn(([p])=>{
  const c=floor(p).toVar(), q=fract(p), f=q.mul(q,q.mul(-2).add(3)).toVar()
  return mix(mix(speck(c),speck(c.add(vec2(1,0))),f.x),mix(speck(c.add(vec2(0,1))),speck(c.add(1)),f.x),f.y)
})
const crease=(p,x,y,o=0)=>valley(vec2(p.x.mul(x).add(o),p.y.mul(y))).mul(2).sub(1).abs().oneMinus()
const spurs=Fn(([at])=>{
  const p=vec2(at.x.add(valley(at.mul(vec2(.5,.9))).sub(.5).mul(1.5,at.y),valley(at.mul(vec2(2.1,2.6))).sub(.5).mul(.22)),at.y).toVar()
  return valley(p.mul(vec2(.62,.55))).mul(.95).add(crease(p,1.2,1.2,7).mul(.34),valley(p.mul(vec2(4.1,4.6)).add(vec2(3,0))).mul(.17))
})

// Towers of the city: cover of the pixel, own number, side.
const row=Fn(([bearing,level,blur,wide,seed])=>{
  const x=bearing.mul(wide).add(seed).toVar(), i=floor(x).toVar(), r=speck(vec2(i,seed)).toVar(), s=speck(vec2(i,seed.add(4.7))).toVar(), edge=degrees(blur).mul(wide,.5).toVar()
  const off=bearing.sub(82.5).div(2.9).toVar(), tall=exp(off.mul(off).negate()).toVar(), top=s.mul(.0034,tall.mul(.6).add(.4)).add(.0030,step(.24,r).mul(r.mul(r,tall,.0172).add(r.mul(.0030))))
  const across=fract(x).sub(.5).add(s.sub(.5).mul(.16)).toVar()
  return vec3(smoothstep(edge.negate(),edge,abs(across).sub(.27).sub(s.mul(.16))).oneMinus().mul(smoothstep(blur.negate(),blur,top.sub(level))),r,step(s.sub(.3).mul(.12),across))
})

export function gpuFarShore(scene,settlement) {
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

  const dusk=uniform(0), night=uniform(0), dark=night.greaterThan(0)
  const observer=uniform(horizon.position)
  const profile=skyline()
  // The profile has one level. Explicit LOD also permits sampling inside
  // non-uniform control flow in WGSL.
  const sample=u=>texture(profile,vec2(u,.5)).level(0)
  const tone=k=>select(dark,vec3(...TONES.night[k]),mix(vec3(...TONES.day[k]),vec3(...TONES.gold[k]),dusk))
  const between=(x,a,b,c,d)=>smoothstep(a,b,x).mul(smoothstep(c,d,x).oneMinus())
  const ray=varying(positionGeometry)
  const view=cameraViewMatrix.mul(vec4(positionGeometry,0))
  const clip=cameraProjectionMatrix.mul(vec4(view.xyz,1))
  material.vertexNode=clip.setZ(clip.w)

  // Leave output and any additional MRT attachments to NodeMaterial. Only
  // the sky passes the far-depth test; the campus already owns nearer depth.
  material.colorNode=Fn(()=>{
    const direction=normalize(ray.xz).toVar(), haze=hazeAlong(vec3(direction.x,0,direction.y)).toVar()
    const elevation=ray.y.div(length(ray.xz)).toVar()
    const az=atan(direction.x,direction.y.negate())
    const u=az.add(-START*Math.PI/180).div(SPAN*Math.PI/180).toVar()
    const lateral=dot(observer.xz,vec2(direction.y.negate(),direction.x))
    const height=max(observer.y,0)
    const blur=max(.00065,fwidth(elevation)).toVar()
    const shore=height.div(-10500).toVar()
    const tide=time.mul(.55).sin().mul(.0013)
    const t=u.add(lateral.div(76000)).toVar(), bearing=t.mul(SPAN).add(START).toVar()
    const alpha=between(u,0,.05,.93,.995).toVar()
    const color=vec3(0).toVar()
    const rise=elevation.sub(shore).toVar()
    If(elevation.lessThan(shore),()=>{
      color.assign(haze)
      alpha.mulAssign(exp2(rise.mul(260)).mul(select(dark,.18,.05)))
    }).Else(()=>{
      const crest=sample(t).rgb.mul(TALL).sub(vec3(height).div(vec3(28000,19000,12200))).toVar()
      const visible=smoothstep(vec3(blur.negate()),vec3(blur),crest.sub(elevation)).toVar()
      const rear=vec3(0).toVar(), fore=vec3(0).toVar()
      If(abs(bearing.sub(82.2)).lessThan(5.7),()=>{
        const level=elevation.add(height.div(12200)).toVar()
        rear.assign(row(bearing,level,blur,float(8.9),float(3.1)))
        fore.assign(row(bearing,level,blur,float(6.3),float(8.6)))
      })
      alpha.mulAssign(max(max(visible.x,visible.y),max(visible.z,max(rear.x,fore.x))))
      const front=max(visible.y,visible.z).toVar()
      const below=degrees(mix(crest.x,mix(crest.y,crest.z,visible.z),front).sub(elevation)).toVar()
      const at=vec2(bearing.add(visible.z.mul(31),front.mul(13)),max(below,0)).toVar()
      const relief=spurs(at).sub(spurs(at.sub(vec2(.24,-.10))))
      const shade=clamp(relief.mul(.66),-.18,.18).mul(mix(.7,1,front)).add(1,valley(at.mul(vec2(9,13))).sub(.5).mul(front,.10),exp2(below.mul(-3)).mul(front,-.06))
      const plain=tone(0), rock=plain.mul(mix(vec3(1),vec3(1.20,1.14,1.08),smoothstep(.0,.9,below).oneMinus().mul(valley(at.mul(vec2(5,3))))))
      color.assign(mix(mix(select(dark,plain,rock),tone(1),visible.y),tone(2),visible.z).mul(shade))
      If(dark.not(),()=>{
        const city=between(bearing,76.4,77,87.3,88)
        const wall=mix(vec3(.30,.34,.40),vec3(.20,.17,.19),dusk).toVar()
        color.assign(mix(color,wall.mul(speck(floor(vec2(bearing.mul(17),3))).mul(.40).add(.80)),city.mul(visible.z)))
        // The low sun lights the west side of some of them.
        const facade=t=>mix(wall.mul(fract(t.y.mul(7.3)).mul(.86).add(.52),t.z.mul(.24).add(.86)),vec3(.66,.43,.27),dusk.mul(step(.74,fract(t.y.mul(13.7))),t.z.mul(-.7).add(1)))
        color.assign(mix(color,mix(facade(rear),haze,.24),rear.x))
        color.assign(mix(color,mix(facade(fore),haze,.08),fore.x))
        // Houses climb a third of the slope of West and North Vancouver, in quarters with wood between.
        const climb=degrees(rise).toVar()
        const homes=between(bearing,-7,-3,44,62).mul(smoothstep(.25,1.75,climb).oneMinus(),smoothstep(.0012,.0032,blur).oneMinus()).toVar()
        If(homes.greaterThan(0),()=>{
          const quarter=valley(vec2(bearing.mul(.62),climb.mul(1.7).add(4)))
          const house=smoothstep(.58,.86,valley(vec2(bearing.mul(13),climb.mul(27))).add(quarter.sub(.55).mul(.55)))
          color.assign(mix(color,mix(vec3(.40,.43,.46),vec3(.52,.37,.28),dusk),homes.mul(house,front,.46)))
        })
      }).Else(()=>{ color.assign(mix(color,tone(2).mul(1.5),max(rear.x,fore.x))) })
      color.assign(mix(color,haze,smoothstep(-66,-50,bearing).oneMinus().mul(.42)))
      color.assign(mix(color,haze,exp2(rise.mul(-95)).mul(select(dark,.12,.10))))
    })

    If(dark.and(abs(rise).lessThan(.066)),()=>{
      const north=between(bearing,-9,-2,58,66).toVar(), downtown=between(bearing,76,78,86,89).toVar(), hills=between(bearing,4,12,44,56).toVar()
      // Quarters with dark wood and water between them. Few lamps on the islands.
      const air=north.toVar()
      north.mulAssign(smoothstep(.30,.68,valley(vec2(bearing.mul(.95),2.3))).mul(1.15).add(.10))
      hills.mulAssign(smoothstep(.35,.70,valley(vec2(bearing.mul(.70),7.9))).mul(1.10).add(.15))
      const isles=between(bearing,-128,-122,-96,-90).add(between(bearing,-52,-50,-24,-20))
      const glow=exp2(abs(rise.sub(.003)).mul(-150))
      color.addAssign(vec3(.026,.014,.005).mul(glow,max(air.mul(.55).add(min(north,1).mul(.25)),downtown.mul(1.6))))
      If(rise.greaterThanEqual(0),()=>{
        color.addAssign(settlement(t,rise.sub(.0014),blur,north.mul(.62).add(downtown.mul(.95),isles.mul(.035)),0))
        color.addAssign(settlement(t,rise.sub(.0052),blur,north.mul(.42).add(downtown.mul(.9)),37.37))
        color.addAssign(settlement(t,rise.sub(.0104),blur,hills.mul(.30).add(downtown.mul(.55)),119.68))
        color.addAssign(settlement(t,rise.sub(.0170),blur,hills.mul(.16),211.13))
        const run=bearing.sub(45.7).sub(rise.sub(.05).mul(11)).add(sin(rise.mul(300)).mul(.035)).toVar(), up=between(rise,.036,.040,.060,.063)
        color.addAssign(vec3(.95,.92,.80).mul(.30,up,exp2(run.mul(run,-420)),sin(rise.mul(5200)).mul(.55).add(.45)))
      }).Else(()=>{
        const ripple=sample(t.add(rise.mul(.81),tide)).a
        const lights=settlement(t,float(0),blur,north.mul(.62).add(downtown.mul(.95)),0)
        color.addAssign(lights.mul(ripple.mul(.20).add(.06)).div(.18))
      })
    })
    return vec4(color,alpha)
  })()
  scene.add(horizon)
  return {
    update(position,key) {
      shoreAir(scene.fog,position,key)
      horizon.position.copy(position)
      dusk.value=Number(key==='gold')
      night.value=Number(key==='night')
    },
  }
}
