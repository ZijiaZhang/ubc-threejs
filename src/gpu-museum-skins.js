import { Fn, If, attribute, dFdx, dFdy, float, floor, fract, fwidth, int, mix, normalize, property, select, smoothstep, step, texture, varying, vec2, vec3 } from 'three/tsl'
import { uniformArray } from './gpu-uniform.js'
import { KINDS, ROWS, skinList } from './beaty-skins.js'

// The axes of the building stand 28 degrees off the map's.
const C=.88294759, S=.46947156
const axes=p=>vec3(p.x.mul(C).sub(p.z.mul(S)),p.x.mul(S).add(p.z.mul(C)),p.y), world=q=>vec3(q.x.mul(C).add(q.y.mul(S)),q.z,q.y.mul(C).sub(q.x.mul(S)))
const hash=Fn(([p])=>{
  const q=p.xyx.mul(vec3(.1031,.1030,.0973)).fract().toVar()
  q.addAssign(q.dot(q.yzx.add(33.33)))
  return q.x.add(q.y).mul(q.z).fract()
})

// Two reads of the pictures of the rooms: the material itself and what years have left on it. The colour stays the same on average, the light of
// the museum is baked with it. Gives the factor for the colour and leaves for the lamps how the face leans, how sharp and how strong they show.
export function museumSkin(source) {
  const {skinMap,skinFine}=source.uniforms, wide=texture(skinMap.value,vec2(0)), fine=texture(skinFine.value,vec2(0))
  const rows=uniformArray(skinList(),'vec4'), code=varying(attribute('skin','vec4').mul(255))
  const lean=property('vec3','museumLean'), sharp=property('float','museumSharp'), strong=property('float','museumStrong')
  const tint=Fn(([point,face,bright])=>{
    const first=code.x.add(.5).floor().toVar(), kind=first.mod(32), axis=first.div(32).floor(), piece=code.y.add(.5).floor().toVar()
    const row=int(kind.min(KINDS-1).add(.5)).mul(ROWS).toVar(), [A,B,D,J]=[0,1,2,3].map(i=>rows.element(row.add(i)).toVar())
    const p=axes(point).toVar(), n=axes(face).toVar(), m=n.abs().toVar(), out=vec3(1).toVar()
    lean.assign(face);sharp.assign(B.y);strong.assign(B.z)
    const level=m.z.greaterThan(m.x.max(m.y)).toVar(), east=m.x.greaterThan(m.y)
    const u=vec3(1,0,0), v=vec3(0,1,0), h=vec3(0,0,1), along=select(level,u,select(east,v,u)).toVar(), across=select(level,v,h).toVar()
    const g=vec2(along.dot(p),across.dot(p)).toVar(), gx=dFdx(g).toVar(), gy=dFdy(g).toVar(), edge=code.zw.div(255).toVar(), grow=fwidth(edge).toVar()
    const foot=gx.abs().add(gy.abs()).toVar(), span=foot.x.max(foot.y).toVar()
    // How far it is to the nearest edge of a rectangular face, in metres
    const rim=edge.min(edge.oneMinus()).mul(foot).div(grow.max(1e-6)), d=select(grow.x.add(grow.y).lessThan(1e-6),9,rim.x.min(rim.y)).toVar()
    If(kind.greaterThan(.5),()=>{
      const wood=A.z.sub(2).abs().lessThan(.5).toVar(), cast=A.z.lessThan(.5).toVar(), shift=piece.mul(vec2(.3719,.6173)).fract().toVar()
      const grain=select(axis.lessThan(.5),u,select(axis.lessThan(1.5),v,h)).toVar(), turned=wood.and(grain.dot(across).greaterThan(.5)).toVar()
      const q=select(turned,g.yx,g).toVar(), dx=select(turned,gx.yx,gx).toVar(), dy=select(turned,gy.yx,gy).toVar(), pick=piece.mul(.6180).fract().toVar()
      const joint=float(0).toVar()
      If(cast,()=>{
        // Every panel of the formwork shows a part of its own of the scan.
        const cell=g.div(J.xy).add(vec2(.5,.31)).toVar(), id=floor(cell).toVar(), part=fract(cell).sub(.5).abs().oneMinus().sub(.5).mul(J.xy), near=part.x.min(part.y)
        pick.assign(hash(id.add(vec2(select(level,7,select(east,31,53)),piece))))
        shift.assign(vec2(pick,pick.mul(7.13).fract()))
        joint.assign(smoothstep(J.z.mul(.5).add(span),J.z.mul(.5).sub(span.min(J.z.mul(.5))),near).mul(J.z.div(span.add(J.z))).mul(1.6).min(1).mul(J.w,select(level,0,1)))
      })
      const uv=q.div(A.xy).add(shift).toVar(), s=vec2(0).toVar()
      If(wood,()=>{
        // The lower half of the tile is one wide board: there and back, so that no seam crosses a piece.
        uv.y.assign(fract(q.y.div(1.18).add(shift.y)).mul(2).sub(1).abs().oneMinus().mul(.44).add(.53))
      })
      dx.divAssign(A.xy);dy.divAssign(A.xy)
      const seen=vec3(0).toVar(), gloss=float(0).toVar()
      If(A.z.lessThan(2.5),()=>{const t=wide.sample(uv).depth(int(A.z.add(.5))).grad(dx,dy).toVar();seen.assign(t.rgb);gloss.assign(t.a)})
        .Else(()=>{const t=fine.sample(uv).depth(int(A.z.sub(2.5))).grad(dx,dy).toVar();seen.assign(t.rgb);gloss.assign(t.a)})
      const spin=w=>vec2(w.x.mul(.6).sub(w.y.mul(.8)),w.x.mul(.8).add(w.y.mul(.6))).div(3.7)
      const worn=fine.sample(spin(g).add(pick.mul(.63))).depth(int(3)).grad(spin(gx),spin(gy)).toVar(), dust=worn.a.mul(2).sub(1).toVar(), patch=worn.g.mul(2).sub(1).toVar()
      const up=n.z.greaterThan(.5), upright=m.z.lessThan(.5).toVar(), height=p.z.add(select(p.z.lessThan(-.9),4.1,0)).toVar(), dark=smoothstep(.02,.16,bright).oneMinus().toVar()
      const shade=seen.r.mul(2).sub(1).mul(A.w).add(dust.mul(D.x),pick.sub(.5).mul(D.y)).add(1).max(.1).toVar()
      out.assign(vec3(shade))
      If(wood.and(A.w.greaterThan(.2)),()=>{
        out.assign(out.pow(vec3(.90,1.06,1.30)))
        If(grain.dot(n).abs().greaterThan(.8),()=>{out.mulAssign(vec3(.80,.75,.68))})
      })
      If(cast.and(upright,span.lessThan(.06)),()=>{
        // The holes of the ties, filled a little lower than the face
        const w=g.add(vec2(.305,.15)).div(.61).toVar(), c=fract(w).sub(.5).mul(.61), r=c.length().toVar(), soft=span.mul(.6).add(.0008), id=hash(floor(w).add(3))
        const show=step(.06,id).mul(smoothstep(.02,.06,span).oneMinus()), hole=smoothstep(soft.negate(),soft,r.sub(.015)).oneMinus()
        const run=step(id,.22).mul(c.x.mul(c.x).div(-.00018).exp(),smoothstep(-.28,-.02,c.y),step(c.y,0))
        out.mulAssign(hole.mul(show,-.42).add(1).sub(run.mul(show,.10)))
      })
      // Dirt from mops and shoes, hands at the height of handles, rubbed edges, scratches
      const low=select(upright,height.max(0).mul(-11).exp().mul(D.w,dust.mul(.7).add(.8).clamp(0,1.5)),0)
      const hand=select(upright.and(D.z.greaterThan(.25)),smoothstep(.55,.95,height).mul(smoothstep(1.25,1.75,height).oneMinus(),patch.mul(1.4).add(dust.mul(.8),.3).clamp(0,1)),0).toVar()
      out.mulAssign(mix(vec3(1),mix(vec3(.55,.51,.46),vec3(1.9,1.8,1.6),dark),low))
      out.mulAssign(hand.mul(mix(-.07,.14,dark)).add(1))
      const scratch=worn.b.mul(select(upright,select(height.lessThan(1.9),.5,0),select(up,.4,0))).mul(select(wood.or(cast),.4,1),step(B.x,1)).toVar()
      out.mulAssign(scratch.mul(mix(-.13,.30,dark)).add(1))
      const rub=smoothstep(.0015,.0065,d.add(patch.mul(.0022)).add(span.mul(.3))).oneMinus().mul(D.z,patch.mul(.7).add(.75).clamp(.1,1),smoothstep(.012,.004,span)).toVar()
      out.addAssign(rub.mul(mix(.7,6.,dark)))
      out.mulAssign(joint.oneMinus().mul(select(cast,1.03,1)))
      // The relief is lost first when a face is far away.
      s.assign(seen.gb.sub(.5).mul(B.x,smoothstep(.004,.02,span).oneMinus()))
      If(turned,()=>{s.assign(s.yx)})
      lean.assign(normalize(face.sub(world(along.mul(s.x).add(across.mul(s.y))))))
      const even=gloss.sub(.5).mul(2).add(patch.mul(.35),dust.mul(.35),hand.mul(.8)).mul(B.w).toVar()
      sharp.assign(B.y.mul(even.mul(-1.1).exp()))
      strong.assign(B.z.mul(even.mul(-.7).exp(),joint.oneMinus()))
    })
    return out
  })
  return {tint,lean,sharp,strong}
}
