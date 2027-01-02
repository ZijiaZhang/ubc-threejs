import { If, floor, fract, mix, select, smoothstep, step, vec2, vec3, vec4 } from 'three/tsl'

// What a room shows in plain paint, gloss and laminate beside its walls. The first call chooses a pattern before the pictures are read, the second
// adds what use has left. Large faces are walls and ceilings (room-traces.js) and stay as they are, but for black gloss, which comes in panels.
//   tops: table tops, counters, sills: cup rings, a fine speckle in grey ones
//   fronts: cabinets, lockers, bins, door leaves: every piece a little different, shoes below, hands at the height of handles
//   leaves of plants: mottled, some yellower
export function plainThings({A,B,C,D,F,n,under,height,large,narrow,leaf,upright,color,piece}) {
  const light=color.dot(vec3(.2126,.7152,.0722)).toVar(), high=color.r.max(color.g).max(color.b), grey=high.sub(color.r.min(color.g).min(color.b)).lessThan(high.mul(.28))
  const faint=A.z.sub(3).abs().lessThan(.5).and(F.x.lessThan(.5)).toVar(), small=faint.and(large.not()).toVar()
  const leaves=small.and(color.g.greaterThan(color.r.mul(1.2)),color.g.greaterThan(color.b.mul(1.35)),light.lessThan(.3),height.lessThan(4)).toVar()
  const top=small.and(leaves.not(),under.greaterThan(.9),height.greaterThan(.34),height.lessThan(1.45)).toVar()
  const front=small.and(leaves.not(),upright,height.lessThan(2.3)).toVar()
  If(leaves,()=>{
    A.assign(vec4(.13,.13,3,.62))
    B.x.assign(.9)
  }).ElseIf(top,()=>{
    If(grey.and(light.greaterThan(.05),light.lessThan(.5)),()=>{A.assign(vec4(.42,.42,7,.26))}).Else(()=>{A.w.assign(A.w.max(.12))})
    D.x.assign(D.x.max(.035))
    D.y.assign(D.y.max(.45))
  }).ElseIf(front,()=>{
    A.xy.assign(vec2(.23))
    A.w.assign(A.w.max(.13))
    F.w.assign(F.w.max(.13))
    D.x.assign(D.x.max(.03))
  }).ElseIf(faint.and(large,upright,B.y.lessThan(.2),light.lessThan(.035)),()=>{
    C.assign(vec4(1.22,2.44,.005,.75))
    F.w.assign(.22)
    D.x.assign(.10)
    B.z.assign(.22)
  })
  return ({tint,g,foot,worn,dust,patch,pick,walked,hash,bright})=>{
    const span=foot.x.max(foot.y).toVar(), dark=smoothstep(.02,.14,bright).oneMinus().toVar()
    If(leaves,()=>{
      tint.mulAssign(mix(vec3(.74,.90,1.05),vec3(1.55,1.20,.62),pick.mul(pick)))
    }).ElseIf(top.and(narrow.not()),()=>{
      // A cup stood here, on a table but not on a seat. One place in five, every ring half wiped away.
      const at=g.add(piece.mul(3.1)).div(.29).toVar(), id=hash(floor(at).add(piece.mul(64))).toVar()
      const q=fract(at).sub(.5).mul(.29).sub(vec2(id.mul(7.3).fract(),id.mul(3.7).fract()).sub(.5).mul(.16)).toVar(), r=q.length().sub(id.mul(.05).add(.036)).abs()
      const ring=smoothstep(.0012,span.add(.0034),r).oneMinus().mul(step(id,.2),step(.62,height),patch.mul(1.2).add(dust.mul(.5),.5).clamp(0,1),smoothstep(.004,.012,span).oneMinus())
      tint.mulAssign(ring.mul(mix(-.26,.6,dark)).add(1))
      tint.mulAssign(worn.b.mul(smoothstep(.006,.02,span).oneMinus(),mix(-.28,.7,dark)).add(1))
    }).ElseIf(front,()=>{
      const shoes=smoothstep(.02,.07,height).mul(smoothstep(.16,.38,height).oneMinus()), hands=smoothstep(.65,.9,height).mul(smoothstep(1.1,1.45,height).oneMinus())
      tint.mulAssign(shoes.mul(worn.b.mul(.8).add(patch.mul(1.5).add(dust.mul(.5)).clamp(0,1).mul(.35)),mix(-.55,.7,dark)).add(1))
      // A door leaf has its marks already.
      tint.mulAssign(hands.mul(select(leaf,0,1),patch.mul(1.3).add(dust.mul(.7),.25).clamp(0,1),mix(-.15,.28,dark)).add(1))
    }).ElseIf(faint.and(walked.greaterThan(0)),()=>{
      tint.mulAssign(walked.mul(patch.mul(.6).add(.6),-.17).add(1))
    })
  }
}
