// shore-skins.js for the node renderers. Same functions, same numbers.
import { MeshStandardNodeMaterial } from 'three/webgpu'
import {
  Fn, If, abs, atan, attribute, cameraPosition, clamp, cross, dFdx, dFdy, dot, exp, float, floor, fract,
  cos, length, max, min, mix, mod, normalGeometry, normalViewGeometry, normalWorldGeometry, faceDirection, positionGeometry,
  positionView, positionWorld, pow, property, referenceAttribute, select, sign, sin, smoothstep, step, texture, varying, vec2, vec3, vec4,
} from 'three/tsl'
import { uniform } from './gpu-uniform.js'
import { mobile } from './device.js'
import { seaHaze } from './far-sea.js'
import { airHaze } from './gpu-air.js'
import { shoreNoise as noise } from './gpu-shore.js'
import { SKIN_GAIN, SKIN_SIZE, noPicture, skins } from './shore-skins.js'

const hash=p=>{
  const h=fract(p.xyx.mul(vec3(.1031,.1130,.1370))).toVar()
  h.addAssign(dot(h,h.yzx.add(33.33)))
  return fract(h.x.add(h.y).mul(h.z))
}
const fade=(a,b,x)=>smoothstep(a,b,x).oneMinus()
const luma=c=>dot(c,vec3(.3,.5,.2))
const start=(test,then)=>If(test,then)
// Checks along the grain, see shore-skins.js: x how deep, y slope of the sides.
const thingCheck=(a,c,lane,run,wide,px,one)=>{
  const l=c.div(lane).add(one.mul(7.31)).toVar(), i=floor(l).toVar()
  const open=smoothstep(.46,.80,noise(vec2(a.div(run).add(i.mul(5.17),one.mul(43)),i.mul(3))))
  const d=l.sub(i).sub(.5).sub(noise(vec2(a.div(run).mul(1.1).add(i.mul(9.7)),i.mul(2).add(31))).sub(.5).mul(.52)).mul(lane)
    .add(noise(vec2(a.mul(21),i.mul(5).add(13))).sub(.5).mul(wide*.9)).toVar()
  const w=open.mul(wide).toVar(), soft=px.mul(.6).add(.0005).toVar()
  const dark=fade(w.sub(soft),w.add(soft),abs(d)).mul(min(1,w.div(soft))).toVar()
  return vec2(dark,clamp(d.div(w.add(soft)),-1,1).mul(dark))
}

export function gpuShoreSkins() {
  const caches=[new WeakMap(),new WeakMap()]
  return function convert(mesh,source) {
    const kind=source?.shoreThing
    if (!kind) return
    const worn=!!mesh.geometry.getAttribute('uv'), cache=caches[+worn]
    if (!cache.has(source)) cache.set(source,thing(source,kind,worn))
    return cache.get(source)
  }
}

function thing(source,{instanced,far,picture},worn) {
  const mat=new MeshStandardNodeMaterial({side:source.side})
  mat.name=source.name
  // Nothing of it is cut out, see gpu-shadow-plain.js.
  mat.userData.plainShadow=true
  skins.load({isWebGPURenderer:true,getMaxAnisotropy:()=>8}).catch(error=>console.warn('The things of the shore stay plain',error))
  const ink=attribute('ink','vec4'), tint=instanced ? attribute('tint','vec4') : vec4(128/255,128/255,128/255,0)
  const code=floor(ink.a.mul(255).add(.5)), piece=floor(tint.a.mul(255).add(.5))
  const vInk=varying(pow(ink.rgb,vec3(2.2)).mul(tint.rgb,255/128))
  const vKind=varying(vec4(mod(code,32),mod(floor(code.div(32)),4),step(127.5,code),fract(piece.mul(.37))))
  // Metres on the thing itself: the grain of a stone does not grow with it.
  const axes=instanced ? referenceAttribute('instanceMatrix','mat4') : null
  const size=axes ? vec3(length(axes.element(0).xyz),length(axes.element(1).xyz),length(axes.element(2).xyz)) : vec3(1)
  const vPiece=varying(positionGeometry.mul(size).add(piece.mul(vec3(.731,.417,.583)))), vSpot=varying(positionGeometry.mul(size))
  const vFace=varying(normalGeometry.div(size)), vWear=worn ? varying(instanced ? attribute('uv','vec2').sub(.5).mul(size.xy).add(.5) : attribute('uv','vec2')) : vec2(0)
  const bumpV=property('vec3','thingBump'), roughV=property('float','thingRough'), glowV=property('vec3','thingGlow'), liftV=property('float','thingLift')
  const map=texture(skins.uniform.value,vec2(0)), haze=uniform(seaHaze), night=fade(.05,.15,haze.g)

  // Ships lie half a kilometre away: paint, rust in streaks, a dark water line.
  const ship=()=>{
    const kind=floor(vKind.x.add(.5)).toVar(), s=positionWorld
    const broad=noise(vec2(s.x.add(s.z.mul(.6)),s.z.sub(s.x.mul(.35))).mul(.09).add(vec2(.07,.13).mul(s.y)))
    const drip=smoothstep(.62,.9,noise(vec2(s.x.add(s.z).mul(.8),s.y.mul(.07))))
    const tone=vInk.mul(broad.mul(.30).add(.84)).toVar()
    If(kind.equal(8).or(kind.equal(9)),()=>{ tone.assign(mix(tone,vec3(.13,.055,.022),drip.mul(.45))) })
    tone.mulAssign(mix(.45,1,smoothstep(.2,1.4,s.y)))
    bumpV.assign(vec3(0))
    roughV.assign(.78)
    // Full lamps at night, a third of them in the evening (its haze is reddish).
    glowV.assign(select(kind.equal(14),vInk.mul(7,max(night,smoothstep(1.2,1.8,haze.r.div(haze.b)).mul(.33))),vec3(0)))
    return tone
  }
  mat.colorNode=Fn(()=>{
    if (far) return ship()
    const kind=floor(vKind.x.add(.5)).toVar(), axis=floor(vKind.y.add(.5)).toVar()
    const q=vec3(vPiece).toVar(), qx=dFdx(vPiece).toVar(), qy=dFdy(vPiece).toVar(), n=vFace.normalize().toVar()
    const w=vec2(vWear).toVar(), wx=(worn ? dFdx(vWear) : vec2(0)).toVar(), wy=(worn ? dFdy(vWear) : vec2(0)).toVar()
    const pixel=max(length(qx),length(qy)).toVar(), y=positionWorld.y.toVar(), up=normalWorldGeometry.y.toVar()
    const tone=vec3(vInk).toVar(), bump=vec3(0).toVar(), b=float(1).toVar(), rough=float(.88).toVar()
    glowV.assign(vec3(0))
    const is=(...list)=>list.map(i=>kind.equal(i)).reduce((a,c)=>a.or(c))
    const site=positionWorld
    const field=vec2(site.x.add(site.z.mul(.6),y.mul(-.31)),site.z.sub(site.x.mul(.35)).add(y.mul(.85))).toVar()
    // A wall that faces one way would draw this map out into streaks: there a
    // second one, leaning the other way, takes over.
    const other=vec2(site.x.sub(site.z.mul(.6)).add(y.mul(.31)),site.z.add(site.x.mul(.35),y.mul(.85))).toVar()
    const fit=smoothstep(.25,.55,abs(normalWorldGeometry.x.mul(.82).sub(normalWorldGeometry.z.mul(.74))).add(abs(up))).toVar()
    const patch=(a,b,k)=>{
      const r=float(0).toVar()
      If(fit.greaterThan(0),()=>{ r.assign(noise(a.mul(k))) })
      If(fit.lessThan(1),()=>{ r.assign(mix(noise(b.mul(k).add(.37)),r,fit)) })
      return r
    }
    const broad=patch(field,other,1.7), spots=patch(field,other,13.7)
    // xy slope across and down, z brightness, 1 on average.
    const skin=(k,uv,dx,dy)=>{
      const size=vec2(...SKIN_SIZE[k])
      const t=map.sample(uv.div(size)).depth(k).grad(dx.div(size),dy.div(size)).rgb
      return vec3(t.xy.mul(2).sub(1.004).mul(SKIN_GAIN[k]),t.z.mul(2))
    }
    // The layer is chosen by the kind: one call for each, only one runs.
    const either=(test,a,c,uv,dx,dy)=>{
      const r=vec3(0,0,1).toVar()
      If(test,()=>{ r.assign(skin(a,uv,dx,dy)) }).Else(()=>{ r.assign(skin(c,uv,dx,dy)) })
      return r
    }

    start(is(0,1,3,11,15),()=>{
      const scale=select(is(11),3,1).toVar()
      // Metres along and across the grain, for what is too long for the scan.
      const run=vec2(0).toVar(), across_=float(0).toVar(), over=vec3(0).toVar()
      const grain=()=>{
        const a=select(axis.equal(0),vec3(1,0,0),select(axis.equal(1),vec3(0,1,0),vec3(0,0,1))).toVar()
        const e=select(axis.equal(0),vec3(0,1,0),vec3(1,0,0)).toVar(), f=select(axis.equal(2),vec3(0,1,0),vec3(0,0,1)).toVar()
        const we=abs(dot(n,e)).pow(5).add(1e-4).toVar()
        we.divAssign(we.add(abs(dot(n,f)).pow(5),1e-4))
        const s=vec3(0,0,1).toVar(), t=vec3(0,0,1).toVar(), on=(v,c)=>vec2(dot(v,c),dot(v,a)).mul(scale)
        If(we.greaterThan(.03),()=>{ s.assign(either(is(1),1,0,on(q,f),on(qx,f),on(qy,f))) })
        If(we.lessThan(.97),()=>{ t.assign(either(is(1),1,0,on(q,e).add(.37),on(qx,e),on(qy,e))) })
        bump.assign(f.mul(s.x).add(a.mul(s.y)).mul(we).add(e.mul(t.x).add(a.mul(t.y)).mul(we.oneMinus())))
        b.assign(mix(t.z,s.z,we))
        over.assign(select(we.greaterThan(.5),f,e))
        run.assign(vec2(dot(q,a),dot(q,over)))
        across_.assign(max(abs(dot(qx,over)),abs(dot(qy,over))))
      }
      if (worn) If(axis.equal(3),()=>{
        const s=either(is(1),1,0,w.yx.mul(scale).add(vKind.w),wx.yx.mul(scale),wy.yx.mul(scale))
        const along=qx.mul(wy.y).sub(qy.mul(wx.y)), across=qy.mul(wx.x).sub(qx.mul(wy.x))
        const turn=sign(wx.x.mul(wy.y).sub(wx.y.mul(wy.x)))
        over.assign(across.add(1e-9).normalize().mul(turn))
        bump.assign(over.mul(s.x).add(along.add(1e-9).normalize().mul(s.y,turn)))
        b.assign(s.z)
        run.assign(w)
        across_.assign(max(abs(wx.y),abs(wy.y)))
      }).Else(grain)
      else grain()
      start(is(0),()=>{
        const px=across_, keep=fade(.007,.026,pixel).toVar(), one=vKind.w
        run.y.addAssign(run.x.mul(one.sub(.5),.16))
        b.assign(mix(1,b,keep))
        bump.mulAssign(keep)
        const sun=smoothstep(-.9,.35,up.add(broad.sub(.5).mul(.7))).toVar()
        // Under the grey skin the wood is still brown, in long tongues.
        const fibre=noise(vec2(run.x.mul(1.9),run.y.mul(37).add(one.mul(7)))).toVar()
        const worn=noise(vec2(run.x.mul(.62).add(one.mul(31)),run.y.mul(9).add(one.mul(17)))).mul(.65).add(fibre.mul(.35)).toVar()
        // Cedar and fir that came down last winter keep their own colour much longer.
        const hued=smoothstep(.40,.64,tone.b.div(max(tone.r,.001)).oneMinus()).toVar()
        tone.assign(mix(tone,vec3(1.05,1.03,.98).mul(luma(tone)),sun.mul(.40).add(.50).mul(hued.mul(-.66).add(1),smoothstep(.08,.55,worn.add(one.sub(.5).mul(.25))))))
        tone.mulAssign(mix(vec3(.86,.82,.76),vec3(1),sun).mul(broad.mul(.28).add(.86),worn.mul(.40).add(.80)))
        tone.mulAssign(b.mul(b,.55).add(.45))
        // Even bleached wood is a middle grey beside the sand.
        const pale=luma(tone).toVar()
        tone.mulAssign(float(1.26).div(pale.mul(1.2).add(1)).mul(sun.mul(smoothstep(.10,.32,pale),-.20).add(1)))
        const check=thingCheck(run.x,run.y,.17,1.5,.0085,px,one).toVar()
        const thin=thingCheck(run.x,run.y.add(.07),.037,.45,.0024,px,one.add(.37)).toVar()
        // Rails and posts are thinner and dried without splitting so deep.
        const hard=select(axis.equal(3),1,.45).toVar()
        tone.mulAssign(check.x.mul(hard,-.80).add(1).mul(thin.x.mul(hard,-.62).add(1)))
        bump.addAssign(over.mul(check.y.mul(hard,1.5).add(thin.y.mul(hard,.9),fibre.sub(.5).mul(fade(.008,.03,px),.75))))
      }).ElseIf(is(1),()=>{
        tone.assign(mix(tone,vec3(1.08,.99,.88).mul(luma(tone)),.45))
        tone.mulAssign(mix(.35,1.2,smoothstep(.35,1.25,b)).mul(broad.mul(.5).add(.75)))
        rough.assign(.95)
      }).ElseIf(is(3),()=>{
        tone.assign(mix(tone,vec3(1.05,1.02,.97).mul(luma(tone)),smoothstep(.2,.9,up).mul(.30)).mul(b.mul(b,.76).add(.24),broad.mul(.44).add(.78)))
        tone.mulAssign(mix(vec3(1),vec3(.72,.46,.30),smoothstep(.80,.93,noise(field.mul(vec2(2.3,.9)))).mul(.7)))
        bump.mulAssign(.6)
      }).ElseIf(is(11),()=>{
        const a=select(axis.equal(0),vSpot.xyz,select(axis.equal(1),vSpot.yzx,vSpot.zxy))
        const lay=select(axis.equal(3),w.x.div(.045).add(w.y.mul(9)),a.x.div(.045).add(atan(a.z,a.y).div(6.283)))
        const strand=mix(sin(lay.mul(18.85)).mul(.5).add(.5),.6,smoothstep(.004,.016,pixel))
        tone.mulAssign(strand.mul(.75).add(.40).mul(b.mul(.3).add(.7)))
        bump.mulAssign(.4)
      }).Else(()=>{
        tone.mulAssign(b.mul(.45).add(.55).mul(spots.mul(.8).add(.6)).mul(mix(vec3(1),vec3(1.25,1.05,.6),smoothstep(.5,.8,broad).mul(.5))))
        bump.mulAssign(.5)
        rough.assign(mix(.38,.8,smoothstep(1,2.2,y)))
      })
    }).ElseIf(is(2),()=>{
      const c=select(axis.equal(0),vSpot.yz,select(axis.equal(1),vSpot.xz,select(axis.equal(2),vSpot.xy,w.sub(.5)))).toVar()
      const r=length(c).toVar(), angle=atan(c.y,c.x).add(vKind.w.mul(6.283)).toVar()
      const wave=r.add(sin(angle.mul(3)).mul(.006),sin(angle.mul(7).add(2)).mul(.004)).toVar()
      const ring=mix(sin(wave.mul(sin(wave.mul(23)).mul(160).add(520))).mul(.5).add(.5),.5,smoothstep(.0025,.009,pixel))
      const near=fade(.0012,.005,pixel), saw=dot(c,vec2(cos(vKind.w.mul(50)),sin(vKind.w.mul(50))))
      const cut=ring.add(near.mul(sin(wave.mul(1900).add(noise(c.mul(31)).mul(9))).mul(.5).add(.5).pow(3).mul(.55)
        .add(noise(vec2(saw.mul(420),dot(c,vec2(19)))).mul(.50),noise(c.mul(390)).mul(.7),-.75)))
      const sector=angle.mul(.955).toVar(), one=floor(sector).toVar(), h=hash(vec2(one,floor(vKind.w.mul(61)).add(3))).toVar()
      const wander=noise(vec2(r.mul(11),one.mul(5.3).add(vKind.w.mul(40)))).sub(.5).mul(.075).add(noise(vec2(r.mul(47),one.mul(3.1))).sub(.5).mul(.016))
      const gap=abs(fract(sector).sub(.5).add(h.sub(.5).mul(.62)).mul(r).div(.955).add(wander.mul(smoothstep(0,.12,r))))
      const from=fract(h.mul(7)).mul(.10).toVar()
      const split=fade(.2,1,gap.div(max(0,r.sub(from)).mul(.024).add(pixel.mul(.6),.0012))).mul(smoothstep(from,from.add(.05),r),step(.42,fract(h.mul(13))))
      const fuzz=noise(c.div(max(r,.004)).mul(5).add(r.mul(vec2(5,3)),one)).toVar()
      tone.assign(mix(tone,vec3(1.04,1,.93).mul(luma(tone)),fract(vKind.w.mul(3.7)).mul(.55).add(.35)))
      tone.mulAssign(cut.mul(.17).add(.84).mul(.86).mul(mix(.78,1,smoothstep(0,.05,r)),split.mul(-.78).add(1),broad.mul(.34).add(fuzz.mul(.14),noise(vec2(wave.mul(46),vKind.w.mul(19))).mul(.34),.60),spots.mul(.24).add(.88)))
      // The mesh meets in one point at the heart. Light the face as nearly flat,
      // or its corners look like the folds of an umbrella.
      If(axis.lessThan(3),()=>{
        const a=select(axis.equal(0),vec3(1,0,0),select(axis.equal(1),vec3(0,1,0),vec3(0,0,1))).toVar(), lean=dot(a,n).toVar()
        bump.subAssign(a.mul(sign(lean).mul(.93).div(max(abs(lean),.25))))
      })
      bump.addAssign(vec3(1,-1,1).mul(fuzz.sub(.5).mul(.12)))
      rough.assign(.92)
    }).ElseIf(is(4,5,6,7,8,9,12,13),()=>{
      const steel=is(8,9), scale=select(is(13),2.6,select(is(5),1.7,1)).toVar()
      // Phones read one side only, and two in the narrow seam where they meet.
      const p=abs(n).pow(mobile?8:5).toVar(), least=mobile?.28:.04
      p.divAssign(p.x.add(p.y,p.z))
      b.assign(0)
      const seen=float(0).toVar()
      // Rock breaks in broad faces: half the fine grain, and the same map four times larger.
      const coarse=select(is(4),fade(.02,.06,pixel),0).toVar()
      const face=(share,plane,shift,spread,far_)=>If(share.greaterThan(least),()=>{
        const s=either(steel,3,2,plane(q).mul(scale).add(shift),plane(qx).mul(scale),plane(qy).mul(scale)).toVar()
        if (!mobile) If(coarse.greaterThan(0),()=>{
          s.assign(mix(s,s.mul(vec3(.42,.42,1)).add(vec3(.95,.95,0).mul(skin(2,plane(q).mul(.21).add(far_),plane(qx).mul(.21),plane(qy).mul(.21)))),coarse))
        })
        bump.addAssign(spread(s).mul(share))
        b.addAssign(s.z.mul(share))
        seen.addAssign(share)
      })
      face(p.x,v=>v.zy,0,s=>vec3(0,s.y,s.x),.53)
      face(p.y,v=>v.xz,.31,s=>vec3(s.x,0,s.y),.17)
      face(p.z,v=>v.xy,.67,s=>vec3(s.x,s.y,0),.83)
      b.assign(select(seen.greaterThan(0),b.div(max(seen,1e-4)),1))
      // The grains look at the side that faces out, so that they never smear into lines.
      const grain=select(p.y.greaterThan(max(p.x,p.z)),q.xz,select(p.x.greaterThan(p.z),q.zy,q.xy)).toVar()
      start(is(4),()=>{
        // Granite and basalt, washed for years: pale and cool, a little rust.
        tone.assign(mix(tone,vec3(.97,1,1.04).mul(luma(tone)),.72))
        // Contact shadows are off on phones unless somebody turns them on (features.js),
        // so the same tone looks paler there.
        tone.mulAssign(b.mul(b,.50).add(.50).mul(broad.mul(.40).add(.80),mobile?.74:.90).mul(mix(vec3(1),vec3(.95,1,1.07),smoothstep(.45,.75,spots).mul(.5))))
        tone.assign(mix(tone,tone.mul(vec3(1.12,.86,.62)),smoothstep(.70,.80,noise(field.mul(.9).add(21)).mul(.7).add(spots.mul(.3))).mul(.55)))
        // No stone out here is white: salt, dust and lichen dull the palest.
        tone.divAssign(max(0,luma(tone).sub(.27)).mul(1.5).add(1))
        // Black and white grains of the granite, for a hand's distance.
        tone.mulAssign(noise(grain.mul(170)).sub(.5).mul(fade(.0015,.006,pixel),.75).add(1))
        bump.mulAssign(mobile?.62:.80)
        rough.assign(.90)
      }).ElseIf(is(5),()=>{
        const vein=noise(vec2(dot(q,vec3(9,13,5)),dot(q,vec3(2,-1.5,3))))
        const speck=noise(grain.mul(230)).mul(fade(.0015,.006,pixel)).toVar()
        tone.assign(mix(tone,vec3(1.01,1,.98).mul(luma(tone)),.40).mul(mix(1,b.mul(b),.65),spots.mul(.24).add(.80)))
        // Granite: black and white grains on a third of them.
        tone.mulAssign(step(.66,vKind.w).mul(smoothstep(.62,.80,speck).mul(1.1).sub(fade(.16,.30,speck).mul(step(.001,speck),.55))).add(1))
        tone.assign(mix(tone,vec3(.46,.45,.42),fade(0,.03,abs(vein.sub(.5))).mul(step(.92,fract(vKind.w.mul(3.1))),.6)))
        tone.divAssign(max(0,luma(tone).sub(.25)).mul(1.7).add(1))
        bump.mulAssign(.22)
        rough.assign(.74)
      }).ElseIf(is(6,7),()=>{
        const board=q.y.div(.148).toVar(), edge=abs(fract(board).sub(.5)), one=hash(vec2(floor(board),7)).toVar()
        const side=select(abs(n.x).greaterThan(abs(n.z)),q.z,q.x), upright=abs(n.y).oneMinus().toVar()
        const open=smoothstep(.34,.66,noise(vec2(side.mul(2.3).add(one.mul(17)),floor(board).mul(1.7))))
        const line=smoothstep(pixel.mul(-3.4).add(.482),.496,edge).mul(upright,fade(.02,.08,pixel),open).toVar()
        // One board stood half a centimetre prouder than the next.
        const way=sign(fract(board).sub(.5)).toVar()
        const lip=upright.mul(fade(.006,.03,pixel),smoothstep(.40,.49,edge),way,one.sub(hash(vec2(floor(board).add(way),7)))).toVar()
        // Pores of air, three to ten millimetres.
        const hole=select(abs(n.y).greaterThan(.7),q.xz,vec2(side,q.y)).div(.043).toVar(), at=floor(hole).toVar(), dice=vec2(hash(at.add(3)),hash(at.add(71))).toVar()
        const off=length(fract(hole).sub(.5).sub(dice.sub(.5).mul(.7))).mul(.043), wide=mix(.0015,.005,fract(dice.x.mul(9))).toVar()
        const pore=fade(wide.mul(.7),wide.add(pixel.mul(.5)),off).mul(step(.45,dice.y),fade(.0015,.005,pixel))
        const runs=smoothstep(.45,.85,noise(vec2(side.mul(5.3),y.mul(.35))).mul(.65).add(broad.mul(.35))).mul(upright)
        tone.mulAssign(b.mul(.34).add(.66).mul(one.mul(.24).add(.88),broad.mul(.36).add(.80),line.mul(-.50).add(1),runs.mul(-.38).add(1),pore.mul(-.62).add(1)))
        // A gap in the skin shows gravel, hardly any where people walk.
        const gap=smoothstep(.80,.88,patch(field,other,3.1).add(b.sub(1).mul(.12))).mul(smoothstep(.75,.95,n.y).mul(-.82).add(1)).toVar()
        tone.assign(mix(tone,vec3(.20,.185,.165).mul(b,b),gap.mul(.6)))
        bump.mulAssign(gap.mul(.6).add(.20))
        bump.y.subAssign(lip.mul(.9))
        rough.assign(.90)
        // A wall without a picture runs the same program.
        if (!instanced && worn) If(is(7),()=>{
          const paint=texture(picture??noPicture).sample(w).grad(wx,wy).toVar()
          const hold=paint.a.mul(gap.mul(-.85).add(1),line.mul(-.60).add(1),smoothstep(.62,.78,spots.add(broad).mul(.5)).mul(-.5).add(1)).toVar()
          tone.assign(mix(tone,paint.rgb.mul(b.mul(.38).add(.62),broad.mul(.2).add(.86)),hold))
          rough.assign(mix(rough,.62,hold))
        })
      }).ElseIf(is(8),()=>{
        tone.mulAssign(mix(vec3(.50,.36,.32),vec3(1.40,1.08,.80),smoothstep(.75,1.15,b)).mul(broad.mul(.6).add(.70)))
        rough.assign(.92)
      }).ElseIf(is(9),()=>{
        const flake=smoothstep(.75,1.15,b).toVar(), gone=smoothstep(.56,.70,broad.mul(.55).add(spots.mul(.25),flake.mul(.20))).toVar()
        const drip=smoothstep(.62,.9,noise(vec2(field.x.mul(7),y.mul(.6)))).mul(.35)
        tone.assign(mix(tone.mul(spots.mul(.2).add(.86)),mix(vec3(.055,.024,.012),vec3(.20,.085,.030),flake),max(gone,drip)))
        bump.mulAssign(gone.mul(.75).add(.25))
        rough.assign(mix(.46,.90,gone))
      }).ElseIf(is(12),()=>{
        const weave=mix(sin(dot(q,vec3(2900,0,1700))).mul(sin(q.y.mul(3100))),0,smoothstep(.0008,.003,pixel))
        tone.mulAssign(b.mul(.3).add(.72,weave.mul(.12)).mul(broad.mul(.5).add(.70)))
        bump.mulAssign(.5)
        rough.assign(.94)
      }).Else(()=>{
        tone.assign(mix(tone,vec3(.215,.165,.112),.55).mul(b.mul(b,b,.90).add(.10),spots.mul(.6).add(.70)))
        tone.assign(mix(tone,vec3(.075,.050,.028),smoothstep(.60,.80,broad.mul(.6).add(spots.mul(.4))).mul(.6)))
        rough.assign(.93)
      })
    }).ElseIf(is(14),()=>{
      glowV.assign(vInk.mul(7,night))
      rough.assign(.35)
    }).Else(()=>{
      tone.mulAssign(broad.mul(.30).add(.84))
    })

    // The sea: wet, damp, growth, barnacles.
    const level=y.add(broad.sub(.5).mul(.45),spots.sub(.5).mul(.12)).toVar()
    If(level.lessThan(1.5).and(is(14).not()),()=>{
      const damp=fade(.35,1.30,level).toVar(), wet=fade(.05,.45,level)
      tone.mulAssign(mix(vec3(1),vec3(.55,.53,.50),damp))
      // The film of water breaks on the grain: only patches of it shine.
      rough.assign(mix(rough,mix(.70,mix(.52,.32,smoothstep(.50,.80,spots)),wet),damp))
      If(is(15).not(),()=>{
        // A closed dark belt of weed up to the mean of the tides, patches above it.
        const grow=fade(.10,.85,level).mul(max(smoothstep(.22,.60,spots.add(broad).mul(.5)),fade(.02,.38,level)),select(is(5),.72,1)).toVar()
        tone.assign(mix(tone,mix(vec3(.030,.040,.020),vec3(.075,.102,.042),smoothstep(.40,.75,broad.add(up.mul(.2)))),grow.mul(.80)))
        bump.mulAssign(grow.mul(-.4).add(1))
      })
      If(is(3,4,5,6,7,8,9,13),()=>{
        // Barnacles sit in patches of a hand or two, not one by one.
        const crust=smoothstep(.54,.66,patch(field.add(.7),other,4.3).mul(.55).add(broad.mul(.30),spots.mul(.15))).mul(smoothstep(-.10,.12,level),fade(.55,.85,level))
        const side=abs(n).toVar(), skin=select(side.y.greaterThan(max(side.x,side.z)),q.xz,select(side.x.greaterThan(side.z),q.zy,q.xy)).toVar()
        const shell=mix(smoothstep(.56,.70,noise(skin.mul(108)).mul(.80).add(noise(skin.mul(31).add(5)).mul(.20))),.28,smoothstep(.006,.02,pixel))
        tone.assign(mix(tone,vec3(.42,.415,.385),crust.mul(shell.mul(.65).add(.35),.75)))
        rough.assign(mix(rough,.90,crust.mul(.8)))
      })
    })
    If(y.greaterThan(2.2).and(is(4,6)),()=>{
      // Two maps, turned against each other: a slope that one draws long, the other cuts.
      const cross_=vec2(dot(site,vec3(.55,1.05,-.25)),dot(site,vec3(.80,-.20,.75))).toVar()
      const crust=smoothstep(.56,.68,noise(field.mul(6.1)).mul(.34).add(noise(cross_.mul(5.7)).mul(.40),noise(cross_.mul(17.3)).mul(.26)))
      const lichen=mix(vec3(.40,.41,.37),vec3(.30,.20,.085),smoothstep(.70,.76,noise(field.mul(2.3).add(9)).add(noise(cross_.mul(2.9))).mul(.5)))
      tone.assign(mix(tone,lichen,smoothstep(2.2,3.4,y).mul(crust,.42)))
    })
    If(vKind.z.greaterThan(.5),()=>{
      const cushion=smoothstep(.30,.62,up.mul(.45).add(spots.mul(.35),broad.mul(.35))).toVar()
      tone.assign(mix(tone,vec3(.050,.078,.014).mul(spots.mul(.9).add(.55)),cushion.mul(.88)))
      bump.mulAssign(cushion.mul(-.6).add(1))
      rough.assign(mix(rough,.96,cushion))
    })
    // Little colour is left to the eye at night.
    tone.assign(mix(tone,vec3(.95,1,1.08).mul(luma(tone)),night.mul(.55)))
    bumpV.assign(bump)
    roughV.assign(rough)
    // Bright sand throws light at the sides and the belly. The bake keeps one
    // mean value for a whole piece, so the lower half would be too dark.
    const day=smoothstep(.05,.15,haze.g).mul(smoothstep(1.2,1.8,haze.r.div(haze.b)).mul(-.62).add(1))
    const amount=select(kind.lessThan(4),1.4,select(kind.lessThan(6),.5,0)).mul(fade(5,11,y))
    liftV.assign(amount.mul(day.mul(1.05).add(.10),max(up,0).mul(-.8).add(1)).add(1))
    return max(tone,vec3(.004))
  })()
  mat.roughnessNode=roughV
  mat.emissiveNode=glowV
  if (!far) mat.aoNode=liftV
  // Slope on the object to slope on the screen, without the matrix of the piece.
  mat.normalNode=Fn(()=>{
    const N=normalViewGeometry.mul(faceDirection).toVar(), px=dFdx(positionView).toVar(), py=dFdy(positionView).toVar()
    const hx=dot(bumpV,dFdx(vPiece)), hy=dot(bumpV,dFdy(vPiece))
    const r1=cross(py,N).toVar(), r2=cross(N,px), area=dot(px,r1).toVar()
    const slope=r1.mul(hx).add(r2.mul(hy)).mul(sign(area)).div(max(abs(area),1e-12))
    return N.sub(slope.mul(min(1,float(4).div(max(length(slope),1e-4))))).normalize()
  })()
  if (far) {
    mat.setupVertex=builder=>{
      const clip=MeshStandardNodeMaterial.prototype.setupVertex.call(mat,builder)
      return vec4(clip.xy,clip.w.mul(float(-.02).div(length(positionView).add(1500)).add(1)),clip.w)
    }
    mat.setupFog=(builder,plain)=>vec4(mix(plain.rgb,airHaze,exp(length(cameraPosition.sub(positionWorld)).mul(-.00005)).mul(-.95).add(1)),plain.a)
  }
  return mat
}
