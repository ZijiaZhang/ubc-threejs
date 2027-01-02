// What a small thing (rack, bench, lamp, bin) shows to somebody who stands beside it: the shared
// picture of small-sheet.js on the parts that have a place on it, and on every thing dust where it
// faces the sky and thin marks of water down its sides. Within nine metres on a phone, twelve on a
// computer; beyond that nothing is read and the look is that of the street tiles.
import {
  Fn, If, abs, attribute, float, interleavedGradientNoise, inverseSqrt, length, max, mix, positionWorld, property,
  screenCoordinate, sign, smoothstep, step, texture, vec2, vec3,
} from 'three/tsl'
import { uniform, ofObject } from './gpu-uniform.js'
import { sheet, strength } from './small-sheet.js'

export function gpuSmall({wear,n,distance,tag}) {
  const small=ofObject(0).onObjectUpdate(({object})=>object.userData.small ? 1 : 0)
  const share=uniform(0).onRenderUpdate(()=>sheet.share.value)
  const at=attribute('paverEdge','vec4').mul(65535)
  const uv=vec2(at.x.add(at.z),at.y).div(8*2048), P=positionWorld
  // Outside every branch, or the card has none.
  const du=uv.dFdx().toVar(), dv=uv.dFdy().toVar(), px=P.dFdx().toVar(), py=P.dFdy().toVar()
  const close=small.mul(smoothstep(sheet.full,sheet.gone,distance).oneMinus()).toVar()
  const map=texture(sheet.map.value,vec2(0)).onRenderUpdate(()=>sheet.map.value)
  const read=layer=>map.sample(uv).depth(layer).grad(du,dv)

  const factor=property('vec3','smallFactor'), bump=property('vec3','smallBump'), gloss=property('float','smallGloss')
  const on=property('float','smallOn'), dust=property('float','smallDust'), water=property('float','smallWater')
  // Whether the pixel is there at all: 0 in a hole.
  const there=Fn(()=>{
    const kept=float(1).toVar()
    factor.assign(vec3(1))
    bump.assign(vec3(0))
    gloss.assign(1)
    on.assign(close.mul(share,step(8,at.y)))
    dust.assign(0)
    water.assign(0)
    const holes=small.mul(step(.5,at.w))
    If(on.add(holes).greaterThan(0),()=>{
      const c=read(0).toVar()
      If(holes.greaterThan(.5),()=>{
        // Near by half the pixel decides. Where a pixel of the screen covers several of the picture a net
        // gets thinner by a pattern of dots and does not break up. A mark keeps a clean border, its light is
        // already thinned out by the smaller pictures. With the distance it goes by the dots.
        const dots=interleavedGradientNoise(screenCoordinate.xy).toVar()
        const many=max(length(du),length(dv)).mul(2048)
        const mark=step(1.5,at.w)
        const limit=mix(.5,mix(dots.mul(.96).add(.02),.3,mark),smoothstep(1.2,3,many))
        kept.assign(step(limit,c.a).mul(step(dots,mix(share,on,mark).sub(.002))))
      })
      If(on.greaterThan(0),()=>{
        factor.assign(mix(vec3(1),c.rgb.mul(255/128).pow(2.2),on.mul(strength.colour)))
        gloss.assign(mix(1,mix(c.a.mul(255/128),1,holes),on.mul(strength.gloss)))
        const v=read(1).ra.mul(255).sub(128).div(127)
        const slope=v.mul(abs(v)).mul(on,strength.relief)
        // Along the picture as it lies on the face, however it is turned or mirrored.
        const way=sign(du.x.mul(dv.y).sub(dv.x.mul(du.y)))
        const T=px.mul(dv.y).sub(py.mul(du.y)).mul(way).toVar(), B=py.mul(du.x).sub(px.mul(dv.x)).mul(way).toVar()
        const unit=a=>a.mul(inverseSqrt(max(1e-24,a.dot(a))))
        bump.assign(unit(T).mul(slope.x).add(unit(B).mul(slope.y)).negate())
      })
    })
    if (wear) If(close.greaterThan(0),()=>{
      // The soil of the paving: seen from above as it is, drawn out in height on the sides, so that it runs down.
      const top=n.y.greaterThan(.7), east=abs(n.x).greaterThan(abs(n.z))
      const across=p=>top.select(vec2(p.x,p.z).div(.9),vec2(east.select(p.z,p.x).div(.55),p.y.div(6)))
      const g=texture(wear,across(P)).grad(across(px),across(py)).g.toVar()
      // No part of the picture is for it: handled paint, drawn from the same soil at the size of a hand. Its mean is 1.
      const bare=step(8,at.y).oneMinus().mul(step(tag,5.5),abs(tag.sub(1)).min(1)).toVar()
      If(bare.greaterThan(0),()=>{
        const close2=p=>top.select(vec2(p.x,p.z),vec2(east.select(p.z,p.x),p.y)).div(.47)
        const w=texture(wear,close2(P)).grad(close2(px),close2(py)).rgb.toVar()
        factor.mulAssign(w.g.sub(.46).mul(-.18).add(1,w.b.mul(-.22)).mul(close,bare).add(close.mul(bare).oneMinus()))
        gloss.mulAssign(w.g.sub(.46).mul(.9).add(w.b.mul(.5)).mul(close,bare).add(1))
      })
      dust.assign(smoothstep(.55,.95,n.y).mul(smoothstep(.32,.60,g).mul(.75).add(.25),close))
      // On a post the marks change from one side of the map to the other. None there, or a line would show.
      const turn=smoothstep(0,.2,abs(abs(n.x).sub(abs(n.z))))
      water.assign(smoothstep(.35,.6,abs(n.y)).oneMinus().mul(smoothstep(.40,.68,g),turn,close))
    })
    return kept
  })().toVar()
  return {small,there,factor,bump,gloss,on,dust,water}
}
