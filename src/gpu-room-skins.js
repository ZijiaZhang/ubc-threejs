import {
  Fn, If, attribute, dFdx, dFdy, float, floor, fract, int, mix, property, select, sign, smoothstep, step, texture,
  varying, vec2, vec3, vec4,
} from 'three/tsl'
import { uniform, uniformArray } from './gpu-uniform.js'
import { ROW } from './room-skins.js'
import { textured } from './beaty-skins.js'
import { plainThings } from './gpu-room-things.js'

const KINDS=32     // as many as the five bits of a vertex can name

const hash=Fn(([p])=>{
  const q=p.xyx.mul(vec3(.1031,.1030,.0973)).fract().toVar()
  q.addAssign(q.dot(q.yzx.add(33.33)))
  return q.x.add(q.y).mul(q.z).fract()
})
// The share of a pixel that a line of this width covers
const cover=(d,aa,width)=>d.add(aa).min(vec2(width.mul(.5))).sub(d.sub(aa).max(vec2(width.mul(-.5)))).max(0).div(aa.mul(2))

// The TSL twin of room-skins.js, where the reasons are written down. Two reads
// of the tiles and one of the paths people take.
export function skinNodes(source) {
  const {skinMap,skinFine,skinRows,roomUse,roomPaths,roomLevels}=source.uniforms
  const wide=texture(skinMap.value,vec2(0)), fine=texture(skinFine.value,vec2(0)), paths=texture(roomUse.value,vec2(0))
  // One length for all buildings. Another length is another shader, and the walk
  // would stand still for a second when a building with more kinds opens.
  const rows=uniformArray(Array.from({length:KINDS*ROW},(_,i)=>skinRows.value[i] ?? skinRows.value[0]),'vec4')
  const plan=uniform(roomPaths.value), levels=uniform(roomLevels.value)
  const code=varying(attribute('grain','vec4').mul(255))
  const f0=property('vec3','roomF0'), sheen=property('vec3','roomSheen')
  function skin(p,normal,eye,alloy,color,rise,rough,gloss,relief) {
    const first=code.x.add(.5).floor().toVar(), second=code.y.add(.5).floor().toVar()
    const sort=first.div(32).floor().toVar(), piece=second.div(4).floor().div(64).toVar(), grain=second.mod(4)
    const row=int(first.mod(32).add(.5)).mul(ROW).toVar(), read=i=>rows.element(row.add(i)).toVar()
    const [A,B,C,D,E,F]=[0,1,2,3,4,5].map(read)
    const height=p.z.sub(code.zw.dot(vec2(.256,.001))).add(10).toVar()
    const under=normal.z.mul(sign(eye.dot(normal))).toVar()
    const narrow=sort.sub(1).abs().lessThan(.5), large=sort.sub(2).abs().lessThan(.5), leaf=sort.sub(3).abs().lessThan(.5)
    const n=normal.abs().toVar(), u=vec3(1,0,0), v=vec3(0,1,0), h=vec3(0,0,1)
    const upright=n.z.lessThan(.5).toVar(), slab=A.z.lessThan(1.5).and(C.x.greaterThan(0)).toVar()
    const wood=A.z.sub(2).abs().lessThan(.5).and(F.x.lessThan(.5)).toVar(), cast=A.z.lessThan(.5).and(C.x.greaterThan(0)).toVar()
    const things=textured() && plainThings({A,B,C,D,F,n,under,height,large,narrow,leaf,upright,color,piece})
    const level=n.z.greaterThan(n.x.max(n.y)), east=n.x.greaterThan(n.y)
    const along=select(level,u,select(east,v,u)).toVar(), across=select(level,v,h).toVar()
    const axis=select(grain.lessThan(.5),u,select(grain.lessThan(1.5),v,h)).toVar()
    If(axis.dot(across).greaterThan(.5),()=>{
      const swap=along.toVar()
      along.assign(across)
      across.assign(swap)
    })
    const out=along.cross(across).toVar()
    const third=select(n.x.max(n.y).max(n.z).greaterThan(.99).and(sort.lessThan(3.5)),p.dot(out).mul(2).add(.137).floor(),0).toVar()
    const g=vec2(along.dot(p),across.dot(p)).toVar(), gx=dFdx(g).toVar(), gy=dFdy(g).toVar()
    const foot=gx.abs().add(gy.abs()).toVar(), aa=foot.mul(.5).max(1e-5).toVar()
    const ceiling=wood.and(E.x.greaterThan(.1),E.x.lessThan(.4),under.lessThan(-.5)).toVar()
    If(ceiling,()=>{
      C.xyz.assign(vec3(-1.9,.031,.0007))
      E.xyz.assign(vec3(0,.03125,8))
    })
    If(cast.and(large.not()),()=>{C.xyz.assign(vec3(0))})
    const none=C.xy.equal(vec2(0)).toVar(), pitch=select(none,vec2(1e4),C.xy.abs()).toVar(), random=C.x.lessThan(0).toVar()
    const line=floor(g.y.div(pitch.y)).toVar(), own=hash(vec2(line.add(third.mul(3)),piece.mul(64).add(53))).toVar()
    If(random.and(pitch.x.lessThan(99)),()=>{pitch.x.mulAssign(own.mul(.8).add(.6))})
    const cell=g.div(pitch).add(vec2(select(none.x,.5,0),0)).toVar()
    cell.x.addAssign(select(random,hash(vec2(line,third.add(7))),select(E.z.lessThan(.5),E.x.mul(line.mod(2)),0)))
    If(wood.and(pitch.y.lessThan(.05)),()=>{cell.x.addAssign(fract(g.y.div(.0062)).sub(.5).abs().sub(.25).mul(.026).div(pitch.x).mul(smoothstep(.0015,.004,foot.y).oneMinus()))})
    const pick=hash(vec2(line.add(third.mul(3)),floor(cell.x).add(31,select(none.x.or(random),piece.mul(64),0)))).toVar()
    const part=fract(cell).sub(.5).toVar(), d=part.abs().oneMinus().sub(.5).mul(pitch).toVar()
    const resolve=smoothstep(vec2(.25),vec2(.6),foot.div(pitch)).oneMinus().toVar()
    const seam=select(none,vec2(0),mix(vec2(C.z).div(pitch),cover(d,aa,C.z),resolve)).toVar()
    const rim=C.z.mul(.5), deep=E.w.greaterThan(.05).toVar(), soft=select(deep,.002,E.w).toVar()
    const bevel=select(C.z.greaterThan(0),sign(part).negate().mul(smoothstep(vec2(rim),vec2(rim.add(soft)).add(foot),d).oneMinus())
      .mul(soft.div(foot.add(soft)).min(1),resolve,step(vec2(1e-6),seam),.6),vec2(0)).toVar()
    If(ceiling,()=>{
      const edge=fract(g.y.div(1.22)).sub(.5).abs().oneMinus().sub(.5).mul(1.22)
      seam.y.assign(seam.y.max(cover(vec2(edge),aa.yy,float(.004)).x.mul(1.5)))
    })
    const lean=eye.dot(across).abs().div(eye.dot(out).abs().max(.05)).toVar()
    const sides=select(E.w.greaterThan(.01).and(deep.not()),lean.mul(1.1,lean.max(.02).reciprocal().mul(-.9).exp().oneMinus()).min(.92),0)
    seam.assign(seam.min(1))
    const joint=seam.x.oneMinus().mul(seam.y.oneMinus()).oneMinus().mul(sides.oneMinus()).toVar()
    const shift=vec2(7.31,3.77).mul(select(random.or(slab,narrow),pick,0)).add(vec2(.37,.61).mul(third)).toVar(), uv=vec2(0).toVar()
    If(E.z.greaterThan(0),()=>{
      const room=E.y.mul(A.y).sub(pitch.y).max(0), other=fract(pick.mul(17.3).add(piece.mul(5.7)))
      uv.assign(vec2(g.x.div(A.x).add(shift.x,piece.mul(3.7),select(E.z.lessThan(1.5),own.mul(1.9),0)),
        E.x.add(E.y.mul(floor(other.mul(E.z))),room.mul(fract(pick.mul(7.9))).add(fract(g.y.div(pitch.y)).mul(pitch.y).min(E.y.mul(A.y))).div(A.y))))
    }).Else(()=>{
      const turned=A.z.sub(5).abs().lessThan(.5).and(C.x.greaterThan(0),line.add(floor(cell.x)).mod(2).greaterThan(.5)).toVar()
      uv.assign(select(turned,g.yx,g).div(A.xy).add(shift,vec2(1.7,2.3).mul(piece,select(large,0,1))))
      If(turned,()=>{
        gx.assign(gx.yx)
        gy.assign(gy.yx)
      })
    })
    const near=vec4(0).toVar(), dx=gx.div(A.xy).toVar(), dy=gy.div(A.xy).toVar()
    If(A.z.lessThan(2.5),()=>{near.assign(wide.sample(uv).depth(int(A.z.add(.5))).grad(dx,dy))})
      .Else(()=>{near.assign(fine.sample(uv).depth(int(A.z.sub(2.5))).grad(dx,dy))})
    // The derivatives may have been exchanged for the tile alone.
    const spin=q=>vec2(q.x.mul(.6).sub(q.y.mul(.8)),q.x.mul(.8).add(q.y.mul(.6))).div(5.3)
    const worn=fine.sample(spin(g).add(third.mul(.17))).depth(int(3)).grad(spin(gx),spin(gy)).toVar()
    const floors=step(levels.sub(p.z.sub(height)).abs(),vec4(.4)).toVar(), any=floors.dot(vec4(1)).greaterThan(.5)
    const use=select(any,paths.sample(p.xy.sub(plan.xy).mul(plan.zw)).depth(int(floors.dot(vec4(0,1,2,3)).add(.5))).level(0).rg,vec2(.4,0)).toVar()
    const stain=worn.r.mul(2).sub(1).toVar(), dust=worn.a.mul(2).sub(1).toVar(), patch=worn.g.mul(2).sub(1).toVar()
    const back=select(upright,smoothstep(.66,.74,height).mul(smoothstep(.90,1,height).oneMinus()),0)
    const reach=select(upright,smoothstep(1.1,1.9,height).oneMinus()
      .mul(back.mul(1.4).add(.35,smoothstep(.1,.35,height).oneMinus().mul(.9))),select(under.lessThan(-.5),0,select(height.lessThan(.3),use.r.mul(1.3).add(.2),.8)))
    const scratch=worn.b.mul(D.y,reach).min(1).toVar()
    const shade=near.r.mul(2).sub(1).mul(A.w).add(dust.mul(B.w),stain.mul(D.x),
      pick.sub(.5).mul(F.w,select(C.y.greaterThan(0),resolve.y,1))).add(1).max(.05).toVar()
    const tint=vec3(shade).toVar()
    If(wood,()=>{
      tint.assign(tint.pow(vec3(.90,1.06,1.30)))
      If(F.w.greaterThan(.2),()=>{tint.mulAssign(mix(vec3(1),vec3(1.10,1.13,1.10),smoothstep(.80,.86,fract(pick.mul(11.7))).mul(resolve.y)))})
      If(axis.dot(n).greaterThan(.8).and(narrow.and(E.z.lessThan(1.5)).not()),()=>{tint.mulAssign(vec3(.76,.72,.66))})
    })
    const low=select(upright,height.max(0).mul(-13).exp().mul(D.z,dust.mul(.9).sub(stain.mul(.7)).add(.75).clamp(0,1.5),step(-.3,height)),0)
    const hand=select(upright,select(leaf,.8,0).max(use.g).mul(smoothstep(.70,1,height),smoothstep(1.15,1.5,height).oneMinus(),
      patch.mul(1.5).add(dust.mul(.6),.35).clamp(0,1)),0).toVar()
    const bright=color.dot(vec3(.2126,.7152,.0722)).toVar()
    tint.mulAssign(mix(vec3(1),vec3(.52,.48,.43),low.add(hand.mul(.22,smoothstep(.1,.5,bright))).min(.85)))
    tint.mulAssign(mix(vec3(1),select(n.z.greaterThan(.5).and(wood.not(),bright.greaterThan(.12)),vec3(.66,.64,.61),
      select(bright.lessThan(.12),vec3(1.7),vec3(.80,.78,.75))),scratch))
    const rubbed=select(narrow.and(F.x.lessThan(.5),height.lessThan(1.6)),patch.mul(.9).add(dust.mul(.5),.55).clamp(0,1),0).toVar()
    tint.mulAssign(rubbed.mul(select(wood,.16,.10)).add(1))
    const walked=select(n.z.greaterThan(.5).and(under.greaterThan(.5),height.lessThan(.3)),use.r,0).toVar()
    If(A.z.sub(4.5).abs().lessThan(1),()=>{tint.mulAssign(walked.mul(-.16).add(1))})
    if (things) things({tint,g,foot,worn,stain,dust,patch,pick,walked,hash,bright})
    If(cast.and(large,upright,foot.x.add(foot.y).lessThan(.05)),()=>{
      const w=vec2(select(n.x.greaterThan(n.y),p.y,p.x),p.z).div(.61).toVar(), q=fract(w).sub(.5).mul(.61).toVar()
      const id=hash(floor(w).add(vec2(third.mul(17),5))).toVar(), r=q.length().toVar(), soft=foot.x.max(foot.y).mul(.5).add(.0007).toVar()
      const filled=step(.80,id).toVar(), far=r.sub(mix(.0125,.027,filled)).toVar()
      const hole=smoothstep(soft.negate(),soft,far).oneMinus(), ring=smoothstep(0,soft.add(.0022),far.abs()).oneMinus().toVar()
      tint.mulAssign(hole.mul(mix(-.42,.10,filled)).add(1).sub(ring.mul(mix(.30,.14,filled))))
      near.yz.addAssign(select(along.z.greaterThan(.5),q.yx,q).div(r.max(1e-4)).mul(filled.oneMinus(),ring,.12))
      const run=step(id,.10).mul(q.x.mul(q.x).div(-.00012).exp(),smoothstep(-.30,-.03,q.y),step(q.y,0))
      tint.mulAssign(run.mul(-.16).add(1))
    })
    const s=near.gb.sub(.5).mul(B.x).add(bevel).toVar()
    rise.assign(along.mul(s.x).add(across.mul(s.y)))
    relief.assign(D.w)
    const fitting=()=>smoothstep(.10,.26,bright).mul(step(A.z.sub(3).abs(),.5),.7)
    const metal=F.x.max(alloy.isNode ? fitting().mul(alloy) : alloy ? fitting() : 0).toVar()
    rough.assign(B.y.add(near.a.sub(.5).mul(B.z,2),joint.mul(.25),patch.mul(D.x,.6),dust.mul(B.w,.4),scratch.mul(.2),
      walked.mul(patch.mul(.06).add(.05),step(B.y,.5)),hand.mul(-.12),rubbed.mul(.08)).clamp(.08,1))
    If(F.x.greaterThan(.5),()=>{rough.assign(rough.add(patch.mul(.025),dust.mul(.015)).clamp(.12,.8))})
    const dark=C.w.toVar()
    If(deep,()=>{
      const across_=lean.mul(E.w).div(C.z).toVar(), mean=select(across_.greaterThan(1),across_.reciprocal().sub(across_.mul(across_,3).reciprocal()),across_.div(-3).add(1))
      const q=sign(eye.dot(across)).mul(sign(part.y),d.y).div(C.z).negate().add(.5).div(across_.max(1e-3)).clamp(0,1).toVar()
      dark.mulAssign(mix(mean,q.mul(q.negate().add(2)),smoothstep(.2,.7,foot.y.div(C.z)).oneMinus()))
      dark.assign(mix(.42,1,dark))
    })
    color.mulAssign(tint.mul(joint.mul(dark).oneMinus()))
    f0.assign(mix(vec3(.04),color.mul(1.6).min(.92),metal))
    sheen.assign(color.mul(F.y))
    color.mulAssign(metal.mul(-.70).add(1))
    gloss.assign(select(F.z.greaterThanEqual(0),F.z,F.z.negate().mul(metal.max(smoothstep(.08,.25,bright).oneMinus()))).mul(joint.mul(-.8).add(1),
      select(under.lessThan(-.5).and(wood.not(),F.x.lessThan(.5)),.25,1)))
  }
  return {skin,f0,sheen}
}
