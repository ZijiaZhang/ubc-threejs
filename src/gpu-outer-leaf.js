// The skin of hedges and shrubs.
import { Fn, If, dFdx, dFdy, dot, float, floor, fract, mat3, max, mix, mod, select, smoothstep, sqrt, step, varying, vec2, vec3, vec4 } from 'three/tsl'
import { greenTint, seasons } from './season.js'

const hash=Fn(([at])=>{
  const p=mod(at,vec3(271,283,277)).mul(vec3(.1031,.1030,.0973)).fract().toVar()
  p.addAssign(dot(p,p.yxz.add(33.33)))
  return fract(p.xxy.add(p.yxx).mul(p.zyx))
}).setLayout({name:'leafHash',type:'vec3',inputs:[{name:'at',type:'vec3'}]})

// Gradient noise about .5 with its slope in xyz.
const foldAt=Fn(([p])=>{
  const i=floor(p).toVar(), f=p.sub(i).toVar()
  const u=f.mul(f).mul(f.mul(-2).add(3)).toVar(), d=f.mul(f.oneMinus()).mul(6)
  const ways=[], values=[]
  for (let k=0;k<8;k++) {
    const o=vec3(k&1,k>>1&1,k>>2), way=hash(i.add(o)).sub(.5).toVar()
    ways.push(way)
    values.push(dot(way,f.sub(o)))
  }
  const low=vec4(...values.slice(0,4)).toVar(), high=vec4(...values.slice(4)).toVar()
  const w=mix(low,high,u.z).toVar(), v=mix(w.xz,w.yw,u.x).toVar(), rise=high.sub(low).toVar()
  const [a,b,c,e,g,h,k,l]=ways
  const way=mix(mix(mix(a,b,u.x),mix(c,e,u.x),u.y),mix(mix(g,h,u.x),mix(k,l,u.x),u.y),u.z)
  const slope=way.add(d.mul(vec3(mix(w.y.sub(w.x),w.w.sub(w.z),u.y),v.y.sub(v.x),
    mix(mix(rise.x,rise.y,u.x),mix(rise.z,rise.w,u.x),u.y))))
  return vec4(slope.mul(1.7),mix(v.x,v.y,u.y).mul(1.7).add(.5))
}).setLayout({name:'leafFold',type:'vec4',inputs:[{name:'p',type:'vec3'}]})

// Turned, so that the cells do not lie in rows along the hedge.
const TURN=mat3(.7071,-.4082,.5774,0,.8165,.5774,-.7071,-.4082,.5774)

// Three columns: what the colour is multiplied by, the turn of the normal and
// the roughness. The remarks are in outer-leaf.js.
const pattern=Fn(([P,N,ratio,pixel])=>{
  const broad=step(ratio,.385).toVar(), size=mix(.023,.064,broad).toVar()
  const gone=(from,to,scale)=>smoothstep(from,to,pixel.div(scale)).oneMinus().toVar()
  const near=gone(.30,1.05,size), tufts=gone(.4,1.2,.045), middle=gone(.3,1,.19), wide=gone(.3,1,.45)
  const heap=foldAt(P.div(.43)).toVar(), fold=foldAt(P.div(.115).add(heap.w.mul(1.3))).toVar()
  const tuft=vec4(0,0,0,.5).toVar()
  If(tufts.greaterThan(0),()=>{tuft.assign(foldAt(P.div(mix(.042,.075,broad)).add(fold.w.mul(.8))))})
  const hollow=smoothstep(.20,.62,fold.w.mul(.62).add(tuft.w.mul(.38)))
  const shade=mix(.90,.83,broad).mul(mix(1,hollow.mul(1.02).add(.36),middle)).mul(mix(1,tuft.w.mul(1.48).add(.26),tufts))
    .mul(mix(1,heap.w.mul(.64).add(.70),wide)).toVar()
  shade.mulAssign(smoothstep(.30,.39,fold.w.mul(.62).add(tuft.w.mul(.38))).oneMinus().mul(middle,-.50).add(1))
  shade.mulAssign(N.y.max(0).mul(smoothstep(.45,.75,tuft.w),.22).add(1))
  const bend=fold.xyz.mul(middle.mul(.40)).add(heap.xyz.mul(wide.mul(.22)),tuft.xyz.mul(tufts.mul(.22))).negate().toVar()
  const fresh=mix(vec3(.82,.93,1),vec3(1.14,1.11,.92),heap.w.mul(.6).add(fold.w.sub(.3).mul(middle)).saturate()).toVar()
  If(near.greaterThan(0),()=>{
    const p=TURN.mul(P.div(size)).add(fold.xyz.add(heap.xyz).mul(mix(.45,.22,broad))).toVar()
    const n=TURN.mul(N).toVar(), grow=TURN.mul(vec3(0,mix(.45,.20,broad),0)).toVar(), slim=mix(.60,.52,broad).toVar()
    const i=floor(p.sub(.5)).toVar(), f=p.sub(i).toVar()
    const own=vec3(.5).toVar(), leaf=vec2(9,1).toVar(), most=float(-9).toVar()
    for (let k=0;k<8;k++) {
      const o=vec3(k&1,k>>1&1,k>>2), r=hash(i.add(o)).toVar(), v=f.sub(o).sub(.15).sub(r.mul(.7)).toVar()
      const lean=r.zxy.sub(.5).add(grow).toVar(), a=lean.sub(n.mul(dot(lean,n))).normalize().toVar()
      const deep=dot(v,n).toVar(), u=dot(v,a).toVar(), w=v.sub(n.mul(deep)).sub(a.mul(u)).length()
      const reach=deep.abs().mul(-.25).add(.72).toVar(), across=w.div(max(slim.mul(reach.sub(u.mul(.35))),.05)).toVar()
      const edge=vec2(u.div(reach),across).length().toVar(), top=select(edge.lessThan(1),r.x.add(r.y),edge.negate()).toVar()
      If(top.greaterThan(most),()=>{
        most.assign(top)
        own.assign(r)
        leaf.assign(vec2(edge,across))
      })
    }
    const over=smoothstep(.86,1,leaf.x).oneMinus().toVar()
    const lit=mix(own.y.mul(.36).add(.42),own.z.mul(.50).add(.88),over)
    shade.mulAssign(mix(1,lit.mul(.97),near))
    fresh.assign(mix(fresh,mix(vec3(.84,.94,1.02),vec3(1.24,1.10,.84),own.x),near.mul(.5)))
    fresh.assign(mix(fresh,vec3(1.75,1.02,.66),near.mul(over,step(.965,own.y),broad.oneMinus()).mul(.8)))
    bend.addAssign(own.sub(.5).mul(near.mul(mix(.80,.66,broad))))
    fresh.addAssign(near.mul(broad,over).mul(.26).mul(smoothstep(.04,.16,leaf.y).oneMinus()))
  })
  bend.subAssign(N.mul(bend.dot(N)))
  return mat3(fresh.mul(shade),bend,vec3(mix(.84,mix(.76,.66,broad),near)))
})

// {base, n, P, distance, mask} -> {color, bump, rough}. Only where mask is set
// does the pattern cost anything.
export function gpuLeaf({mask,base,n:N,P,distance}) {
  // A face seen at a flat angle keeps the detail of its steep side.
  const px=dFdx(P).length(), py=dFdy(P).length()
  const pixel=max(max(sqrt(px.mul(py)),max(px,py).mul(.4)),distance.mul(.0004)).toVar()
  const ratio=sqrt(max(base.b,0).div(max(base.g,.0001)))
  const leaf=Fn(()=>{
    const out=mat3(vec3(1),vec3(0),vec3(.84)).toVar()
    If(mask.greaterThan(.5),()=>{out.assign(pattern(P,N,ratio,pixel))})
    return out
  })().toVar()
  return {color:seasons ? base.mul(leaf.element(0)).mul(varying(greenTint(P.xz))) : base.mul(leaf.element(0)),bump:leaf.element(1),rough:leaf.element(2).x}
}
