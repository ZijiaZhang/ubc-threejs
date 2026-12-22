import {
  Fn, If, attribute, dFdx, dFdy, floor, fract, int, mix, select, smoothstep, texture, uniformArray, varying,
  vec2, vec3,
} from 'three/tsl'

const hash=Fn(([p])=>{
  const q=p.xyx.mul(vec3(.1031,.1030,.0973)).fract().toVar()
  q.addAssign(q.dot(q.yzx.add(33.33)))
  return q.x.add(q.y).mul(q.z).fract()
})

// The TSL twin of room-skins.js. Two reads of one texture array.
export function skinNodes(source) {
  const map=texture(source.uniforms.skinMap.value,vec2(0)), rows=uniformArray(source.uniforms.skinRows.value,'vec4')
  const code=varying(attribute('grain','vec4').xy.mul(255))
  return function skin(p,normal,color,rise,rough,gloss,relief) {
    const row=int(code.x.add(.5)).mul(4).toVar(), grain=code.y
    const A=rows.element(row).toVar(), B=rows.element(row.add(1)).toVar(), C=rows.element(row.add(2)).toVar(), D=rows.element(row.add(3)).toVar()
    // Only smooth materials mirror the room. The choice is the material's, not
    // the pixel's, which would speckle.
    gloss.assign(smoothstep(.42,.60,B.y).oneMinus())
    const n=normal.abs().toVar(), u=vec3(1,0,0), v=vec3(0,1,0), h=vec3(0,0,1)
    const level=n.z.greaterThan(n.x.max(n.y)), east=n.x.greaterThan(n.y)
    // The two axes of the surface, the one closer to the grain first.
    const along=select(level,u,select(east,v,u)).toVar(), across=select(level,v,h).toVar()
    const axis=select(grain.lessThan(.5),u,select(grain.lessThan(1.5),v,h))
    If(axis.dot(across).greaterThan(.5),()=>{
      const swap=along.toVar()
      along.assign(across)
      across.assign(swap)
    })
    // Shift by the third axis, so that opposite and parallel faces differ, but
    // never on a round number, where whole walls would flicker.
    const third=select(n.x.max(n.y).max(n.z).greaterThan(.99),p.dot(along.cross(across)).mul(2).add(.137).floor(),0).toVar()
    const g=vec2(along.dot(p),across.dot(p)).toVar(), gx=dFdx(g).toVar(), gy=dFdy(g).toVar(), foot=gx.abs().add(gy.abs()).toVar()
    const none=C.xy.equal(vec2(0)), pitch=select(none,vec2(1e4),C.xy.abs()).toVar(), random=C.x.lessThan(0)
    const line=floor(g.y.div(pitch.y)).toVar(), cell=g.div(pitch).add(vec2(select(none.x,.5,0),0)).toVar()
    cell.x.addAssign(select(random,hash(vec2(line,third.add(7))),0))
    const pick=select(C.y.greaterThan(0),hash(vec2(line.add(third.mul(3)),floor(cell.x).add(31))),.5).toVar()
    const d=fract(cell).sub(.5).abs().oneMinus().sub(.5).mul(pitch), aa=foot.mul(.5).max(1e-5).toVar(), w=C.z.mul(.5)
    const cover=d.add(aa).min(vec2(w)).sub(d.sub(aa).max(vec2(w.negate()))).max(0).div(aa.mul(2))
    const resolve=smoothstep(vec2(.25),vec2(.6),foot.div(pitch)).oneMinus().toVar()
    const seam=select(none,vec2(0),mix(vec2(C.z).div(pitch),cover,resolve)).toVar()
    const joint=seam.x.oneMinus().mul(seam.y.oneMinus()).oneMinus().toVar()
    const uv=g.div(A.xy).add(vec2(7.31,3.77).mul(select(random,pick,0)),vec2(.37,.61).mul(third)).toVar()
    const near=map.sample(uv).depth(int(A.z)).grad(gx.div(A.xy),gy.div(A.xy)).toVar()
    // Years of use, on five metres that turn against the building: stains,
    // worn patches, scratches, dust.
    const turn=q=>vec2(q.x.mul(.6).sub(q.y.mul(.8)),q.x.mul(.8).add(q.y.mul(.6))).div(5.3)
    const worn=map.sample(turn(g).add(third.mul(.17))).depth(int(5)).grad(turn(gx),turn(gy)).toVar()
    const stain=worn.r.mul(2).sub(1).toVar(), dust=worn.a.mul(2).sub(1).toVar(), scratch=worn.b.mul(D.y).toVar()
    const shade=near.r.mul(2).sub(1).mul(A.w).add(dust.mul(B.w),stain.mul(D.x),
      pick.sub(.5).mul(select(random,.26,.07),resolve.y)).add(1).max(.05).toVar()
    // Late wood is not only darker but redder.
    const wood=A.z.lessThan(.5).or(A.z.greaterThan(3.5)), mineral=n.z.greaterThan(.5).and(A.z.greaterThan(.5),A.z.lessThan(1.5))
    const tint=select(wood,vec3(shade).pow(vec3(.8,1.15,1.6)),vec3(shade)).toVar()
    // Shoes, trolleys and mops leave their mark on the lowest part of a wall.
    const low=select(n.z.lessThan(.5),p.z.max(0).mul(-7).exp().mul(D.z,dust.mul(.9).sub(stain.mul(.7)).add(.55).clamp(0,1.4)),0)
    tint.mulAssign(mix(vec3(1),vec3(.50,.45,.39),low.min(.85)))
    tint.mulAssign(mix(vec3(1),select(mineral,vec3(.55,.52,.48),vec3(1.16,1.14,1.10)),scratch.min(1)))
    const s=near.gb.sub(.5).mul(B.x)
    rise.assign(along.mul(s.x).add(across.mul(s.y)))
    relief.assign(D.w)
    rough.assign(B.y.add(near.a.sub(.5).mul(B.z,2),joint.mul(.25),worn.g.mul(2).sub(1).mul(D.x,.45),dust.mul(B.w,.3),scratch.mul(.22)).clamp(.08,1))
    color.mulAssign(tint.mul(joint.mul(C.w).oneMinus()))
  }
}
