// outer-panes.js for the node renderers. Keep them together, line by line.
import { PhysicalLightingModel } from 'three/webgpu'
import {
  Fn, If, cameraPosition, cameraWorldMatrix, dFdx, dFdy, dot, exp, float, floor, fract, int, length, mat4, max, min, mix,
  normalView, normalize, positionView, positionViewDirection, reflect, select, sin, smoothstep, step, varying, vec2, vec3, vec4,
} from 'three/tsl'
import { hash, noise } from './gpu-outer-skins.js'

const less=(a,b,v)=>smoothstep(a,b,v).oneMinus()
// How much of d-r..d+r lies on a line of half width h around 0, and on a rim.
const line=(d,h,r)=>float(h).add(r).sub(d.abs()).div(r.mul(2)).clamp(0,1).mul(min(1,float(h).div(r)))
const border=(d,w,r)=>{const from=max(d.sub(r),0); return min(d.add(r),w).sub(from).div(max(d.add(r).sub(from),.00001)).clamp(0,1)}
const sideways=N=>normalize(vec3(N.z.add(.00001),0,N.x.negate()))

// Columns: the colour and how much of the pixel is glass; the lamp and how much
// of the sun meets something there; the turn of the normal.
const pane=Fn(([code,more,spread,P,dx,dy,N,eye,room,lit])=>{
  const T=sideways(N).toVar()
  const number=int(code.b.mul(255).add(.5)).sub(int(128)).toVar(), hangs=number.bitAnd(int(7)).toVar()
  const lights=number.shiftRight(int(3)).bitAnd(int(3)).toVar(), cloth=number.shiftRight(int(5)).bitAnd(int(3)).toVar()
  const bars=more.bitAnd(int(7)).toVar(), paint=more.shiftRight(int(3)).bitAnd(int(3)).toVar()
  const q=code.rg.toVar()
  const size=vec2(length(vec2(dot(T,dx),dot(T,dy))),length(vec2(dx.y,dy.y)))
    .div(max(vec2(length(spread.xz),length(spread.yw)),vec2(.00001))).clamp(.2,8).toVar()
  const pixel=length(dx).add(length(dy)).mul(.5).toVar(), front=max(dot(N,eye),.2).toVar()
  const r=vec2(dot(T,dx),dx.y).abs().add(vec2(dot(T,dy),dy.y).abs()).mul(.5).add(.0001).toVar()
  const rim=select(paint.equal(int(3)),0,select(more.greaterThan(int(31)),.145,.055)).toVar()
  const id=float(number).toVar(), seed=hash(vec2(id.add(.5),room.mul(7).add(3))).toVar()
  const at=q.sub(.5).mul(size).toVar(), into=vec2(dot(T,eye),eye.y).div(front).negate().toVar()

  const light=select(lights.equal(int(1)),step(.5,q.x),select(lights.equal(int(2)),step(.5,q.y),select(lights.equal(int(3)),step(.72,q.y),0)))
  const lean=hash(vec2(id.add(light.mul(31)),room.add(11))).sub(.5).mul(.026).add(q.sub(.5).mul(vec2(.010,.012))).toVar()

  const is=n=>hangs.equal(int(n))
  const s=at.add(into.mul(.07)).toVar(), w=s.div(size.sub(rim.mul(2))).add(.5).toVar(), side0=min(w.x,w.x.oneMinus()).mul(size.x).toVar()
  const drop=float(cloth).mul(.17).add(.28,seed.x.mul(.12)), side=seed.x.mul(.09).add(.10).mul(size.x).add(.05)
  const slats=is(1).or(is(2)).toVar(), drapes=hangs.greaterThan(int(2)).and(hangs.lessThan(int(6))).toVar()
  const inside=select(is(1).or(is(4)),1,select(is(2).or(is(6)),w.y.sub(1).add(drop).mul(size.y),
    select(is(5),w.x.sub(.46).sub(seed.y.mul(.08)).abs().mul(size.x).sub(.012),
      select(is(3),side.sub(side0).add(sin(w.y.mul(4).add(seed.y.mul(6))).mul(.03)),-1)))).toVar()
  const cover=smoothstep(pixel.mul(-.5).sub(.004),pixel.mul(.5).add(.004),inside).mul(select(is(4),.74,1)).toVar()
  const slat=fract(s.y.div(.05)).toVar(), near=less(.007,.022,pixel).toVar()
  const fold=sin(s.x.mul(38).add(sin(s.x.mul(9).add(seed.x.mul(6))).mul(1.7),sin(s.x.mul(23)).mul(.7))).mul(.5).add(.5)
  const weave=select(slats,mix(.90,smoothstep(.66,.95,slat).mul(-.42).add(1,slat.mul(.05)),near),
    select(drapes,mix(.80,fold.mul(.40).add(.60),less(.02,.07,pixel)).mul(sin(s.x.mul(4.3).add(seed.y.mul(9))).mul(.07).add(.93)),1)).toVar()
  const stuff=select(cloth.equal(int(0)),vec3(.66,.655,.635),select(cloth.equal(int(1)),vec3(.46,.47,.48),
    select(cloth.equal(int(2)),vec3(.58,.55,.50),vec3(.32,.31,.295)))).toVar()
  weave.mulAssign(mix(.52,1,smoothstep(-.01,.13,min(side0,w.y.oneMinus().mul(size.y)))))

  const deep=seed.y.mul(1.9).add(3.3).toVar(), high=size.y.mul(.5).add(.26).toVar(), low=high.sub(2.5).toVar()
  const up=select(into.y.greaterThan(.001),high.sub(at.y).div(into.y),99).toVar()
  const down=select(into.y.lessThan(-.001),low.sub(at.y).div(into.y),99).toVar()
  const depth=min(deep,min(up,down)).toVar(), hit=at.add(into.mul(depth)).toVar()
  const blot=noise(vec2(hit.x.mul(1.25).add(seed.x.mul(40)),hit.y.mul(1.7).add(room.mul(9)))).toVar()
  const ceiling=up.lessThan(min(deep,down)).toVar(), ground=down.lessThan(min(deep,up)).toVar()
  const things=select(ceiling.or(ground),0,less(-.05,.12,hit.y.sub(low).sub(.45).sub(blot.y.mul(1.1)))).toVar()
  const surface=select(ceiling,.100,select(ground,.045,mix(blot.x.mul(.075).add(.030),.022,things)))
  const colour=mix(vec3(1,.96,.90).mul(surface.mul(mix(1.35,.42,depth.div(deep)))),stuff.mul(weave),cover).mul(.76).toVar()

  const lamp=vec3(0).toVar()
  If(lit.greaterThan(0),()=>{
    const warm=select(room.sub(5).abs().lessThan(.1),vec3(.86,.92,1),mix(vec3(1,.63,.33),vec3(1,.80,.56),fract(room.mul(.618).add(.24))))
    const bulb=vec2(seed.x.sub(.5).mul(size.x,.5),high.sub(.55).sub(seed.y.mul(.9))).toVar()
    const off=hit.sub(bulb).toVar(), shade=at.add(into.mul(deep,.62)).sub(bulb), close=s.sub(bulb).toVar()
    const pool=exp(dot(off,off).mul(-.7)), glow=exp(dot(close,close).mul(-1.1))
    const open=select(ceiling,.19,select(ground,.06,mix(blot.x.mul(.07).add(.13),.028,things))).mul(pool.mul(1.1).add(.55))
      .add(select(seed.y.greaterThan(.45),less(.09,.13,length(shade.mul(vec2(.8,1)))).mul(1.1),0))
    const behind=glow.mul(.10).add(.085).mul(stuff.g.mul(.8).add(.55),weave,select(slats,smoothstep(.80,.95,slat).mul(near,.6).add(.9),1))
    // To an eye that is used to daylight lamps are more orange.
    lamp.assign(warm.mul(mix(vec3(1),vec3(1,.72,.42),lit.sub(1).clamp(0,1))).mul(fract(room.mul(.391).add(.29)).mul(.62).add(.72),mix(open,behind,cover),lit))
  })

  const edge=min(q,q.oneMinus()).mul(size).toVar(), two=lights.equal(int(2)), strip=lights.equal(int(3)), halves=lights.equal(int(1))
  const solid=select(rim.greaterThan(0),max(border(edge.x,rim,r.x),border(edge.y,rim,r.y)),0).toVar()
  const upper=select(two,q.y.greaterThan(.5),select(strip,q.y.greaterThan(.72),true)).toVar()
  const one=vec2(select(halves,size.x.mul(.5),size.x),select(two,size.y.mul(.5),select(strip,select(upper,.28,.72).mul(size.y),size.y)))
  const from=vec2(select(halves.and(q.x.greaterThan(.5)),size.x.mul(.5),0),select(two.and(upper),size.y.mul(.5),select(strip.and(upper),size.y.mul(.72),0)))
  const some=(when,v)=>solid.assign(max(solid,select(when,v,0)))
  some(halves,line(at.x,.035,r.x))
  some(lights.greaterThan(int(1)),line(q.y.sub(select(two,.5,.72)).mul(size.y),.025,r.y))
  some(bars.equal(int(6)),line(edge.x.sub(min(.62,size.x.mul(.22))),.030,r.x))
  some(bars.equal(int(7)),max(line(at.x.abs().sub(size.x.div(6)),.038,r.x),line(q.y.sub(.32).mul(size.y),.02,r.y)))
  const large=bars.equal(int(5)), fine=bars.equal(int(3))
  const cell=select(large,vec2(1.15,1.5),select(fine,vec2(.17,.24),vec2(.30,select(bars.equal(int(4)),9,.38))))
  const pitch=one.div(max(vec2(1),floor(one.div(cell).add(.437)))).toVar()
  const d=fract(q.mul(size).sub(from).div(pitch).add(.5)).sub(.5).abs().mul(pitch).toVar(), h=select(large,.028,.011)
  some(bars.greaterThan(int(0)).and(bars.lessThan(int(6))).and(bars.equal(int(2)).or(fine).or(large).or(upper)),max(line(d.x,h,r.x),line(d.y,h,r.y)))
  const clear=solid.oneMinus(), sunny=mix(mix(.14,1,cover),1,solid)
  colour.assign(mix(colour,select(paint.equal(int(0)),vec3(.74,.735,.705),select(paint.equal(int(1)),vec3(.040,.036,.034),vec3(.27,.265,.255))),solid))
  lamp.mulAssign(clear)
  return mat4(vec4(colour,clear),vec4(lamp,sunny),vec4(lean,0,0),vec4(0))
})

const street=Fn(([P,N,R,evening,night,pixel])=>{
  const T=sideways(N), away=float(17).div(max(dot(R,N),.09)).toVar(), feet=min(cameraPosition.y.sub(1.65),P.y.sub(1))
  const q=vec2(dot(T,P).add(dot(R,T).mul(away),N.x.mul(37)),P.y.sub(feet).add(R.y.mul(away))).toVar()
  const blur=pixel.mul(away,.35).toVar()
  const crowns=noise(vec2(q.x.mul(.12),N.z.mul(2).add(3.5))).toVar(), clumps=mix(noise(q.mul(vec2(.45,.6))),vec2(.5),smoothstep(.8,3,blur)).toVar()
  const leaves=mix(noise(vec2(q.x.mul(1.6).add(q.y.mul(1.2)),q.y.mul(1.8).sub(q.x.mul(1.1))).add(clumps.mul(2.2))),vec2(.5),smoothstep(.2,.8,blur)).toVar()
  const top=crowns.x.mul(crowns.x.sqrt(),11).add(3.4,clumps.x.sub(.5).mul(2.4),leaves.x.sub(.5).mul(1.1)).toVar(), tree=less(top.sub(.2).sub(blur),top.add(.2).add(blur),q.y)
  const plot=floor(q.x.div(15)).toVar(), middle=q.x.div(15).sub(plot).sub(.5).abs().mul(15).toVar()
  const own=hash(vec2(plot,N.x.mul(5).add(9))).toVar()
  const house=step(.35,own.x).mul(less(4.8,blur.add(5),middle),less(0,blur.add(.2),q.y.sub(3).sub(own.y.mul(2.2)).sub(float(4.8).sub(middle).mul(.4))),
    smoothstep(.40,.46,crowns.y.mul(.62).add(clumps.y.mul(.26),leaves.y.mul(.12)))).toVar()
  const green=mix(vec3(.022,.030,.014),vec3(.105,.125,.060),clumps.y.mul(.9).add(.4).mul(leaves.y))
  const seen=mix(green,vec3(.52,.50,.46).mul(own.y.mul(.75).add(.45)),house)
  const light=mix(mix(vec3(1),vec3(.52,.40,.31),smoothstep(0,.5,evening)),vec3(.010,.013,.020),night)
  return vec4(mix(seen,vec3(.19,.195,.17),less(0,blur.add(.5),q.y)).mul(light),tree.oneMinus().mul(house.oneMinus()))
})

// {ink: the finish as it comes, glass: mask, kind: the
// kind byte, N, P, evening, night, lit} -> what the facade needs for its panes.
export function gpuPanes({ink,coat,glass,kind,n:N,P,evening,night,lit}) {
  const corner=ink.rg.mul(255).add(.5).floor(), low=corner.mod(8), off=corner.sub(127.5).abs()
  const dressed=varying(step(120,min(off.x,off.y)).mul(step(.5,ink.b)).mul(low.x.add(low.y.mul(8),1)))
  const code=varying(vec3(corner.sub(low).div(248),ink.b))
  // The step from pixel to pixel comes from the view: 900 m from the origin
  // the difference of two world positions is too coarse to count panes with.
  const step3=d=>cameraWorldMatrix.mul(vec4(d,0)).xyz
  const dx=step3(dFdx(positionView)).toVar(), dy=step3(dFdy(positionView)).toVar(), spread=vec4(dFdx(code.rg),dFdy(code.rg)).toVar()
  const eye=normalize(cameraPosition.sub(P)), room=floor(kind.sub(9).div(32))
  const mask=glass.mul(step(.5,dressed)).toVar()
  const shown=Fn(()=>{
    const out=mat4(vec4(0,0,0,1),vec4(0,0,0,1),vec4(0),vec4(0)).toVar()
    If(mask.greaterThan(.5),()=>{out.assign(pane(code,int(dressed.sub(.5)),spread,P,dx,dy,N,eye,room,lit))})
    return out
  })().toVar()
  const lean=shown.element(2), clear=shown.element(0).w, sunny=shown.element(1).w
  return {
    mask,rough:mix(.5,.12,clear),color:shown.element(0).xyz,lamp:shown.element(1).xyz,bump:sideways(N).mul(lean.x).add(vec3(0,lean.y,0)).mul(mask),
    // The panoramas of the campus know nothing of these streets, and the low
    // sun in them set whole house fronts on fire. The sky comes from the
    // environment, as bright as it is drawn and not dimmed as it is for light.
    lighting:()=>new class extends PhysicalLightingModel {
      indirect(builder) {
        super.indirect(builder)
        const {radiance,reflectedLight}=builder.context
        const turn=normalView.dot(positionViewDirection).abs().oneMinus()
        const R=cameraWorldMatrix.mul(vec4(reflect(positionViewDirection.negate(),normalView),0)).xyz
        const over=Fn(()=>{
          const out=vec4(0).toVar()
          If(glass.add(coat).greaterThan(.5),()=>{
            const s=street(P,N,R,evening,night,length(dx).add(length(dy)).mul(.5)).toVar()
            const above=radiance.mul(mix(mix(2.6,3.7,evening.mul(2).clamp(0,1)),.84,night)).toVar()
            const sun=max(above.r,max(above.g,above.b)).toVar()
            above.mulAssign(min(1,float(.95).div(max(sun,.001))))
            above.assign(mix(above,vec3(dot(above,vec3(.3,.6,.1))),max(.3,smoothstep(.3,.95,sun).mul(evening,.45))).mul(.9))
            out.assign(vec4(mix(s.rgb,above,s.a),mix(clear.mul(mix(turn.pow(3.2).mul(.85).add(.15),turn.pow(5).mul(.96).add(.04),smoothstep(.08,.25,N.y))),turn.pow(4).mul(.55).add(.05),coat)))
          })
          return out
        })().toVar()
        reflectedLight.indirectSpecular.assign(mix(reflectedLight.indirectSpecular,over.rgb.mul(over.a),glass.add(coat)))
        reflectedLight.indirectDiffuse.mulAssign(over.a.oneMinus())
        reflectedLight.directDiffuse.mulAssign(over.a.oneMinus().mul(mix(sunny,1,coat)))
      }
    }(),
  }
}
