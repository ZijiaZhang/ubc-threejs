// outer-shops.js for the node renderers. Keep them together, line by line.
import {
  Fn, If, abs, clamp, cos, exp, float, floor, fract, length, max, min, mix, mod, select, smoothstep, step, vec2, vec3,
} from 'three/tsl'
import { hash } from './gpu-outer-skins.js'

const less=(a,b,v)=>smoothstep(a,b,v).oneMinus()
const shopGoods=Fn(([p,seed,size,px])=>{
  const row=floor(p.y.div(size.y)).toVar(), y=p.y.sub(row.mul(size.y)).toVar()
  const x=p.x.div(size.x).add(hash(vec2(row,seed)).x.mul(17)).toVar(), i=floor(x).toVar(), f=x.sub(i)
  const own=hash(vec2(i,row.add(seed.mul(3)))).toVar(), lot=hash(vec2(floor(i.mul(.29)),row.mul(5).add(seed))).toVar()
  const high=size.y.mul(lot.y.mul(.42).add(own.x.mul(.08),.40)).toVar()
  const c=cos(select(lot.y.greaterThan(.90),.36,select(lot.y.greaterThan(.80),.66,lot.x.mul(.14).add(.885))).add(vec3(0,.33,.67)).mul(6.2832)).mul(.5).add(.5).toVar()
  c.assign(mix(vec3(c.dot(vec3(.33))),c,lot.x.mul(7.3).fract().mul(.62).add(own.y.mul(.1),.08)).mul(lot.y.mul(5.7).fract().mul(.44).add(.09)))
  c.assign(mix(c,vec3(.42,.405,.375),step(abs(y.div(high).sub(.55)),.17).mul(step(.4,lot.x),.8)))
  const seen=mix(vec3(.050,.046,.040),c,step(y,high).mul(step(.06,f))).toVar()
  seen.assign(mix(seen,vec3(.36,.34,.31),step(y,.028)))
  return mix(seen,vec3(.17,.155,.135),smoothstep(.3,1.1,px.div(size.x)))
}).setLayout({name:'shopGoods',type:'vec3',inputs:[{name:'p',type:'vec2'},{name:'seed',type:'float'},{name:'size',type:'vec2'},{name:'px',type:'float'}]})

// By what is sold: walls, floor, lamps, height of the shelves behind, how far
// in and how high the middle piece is, what stands at the pane, depth.
const plain=[[.40,.37,.32],[.20,.175,.15],[1,.84,.64],0,2.3,1.06,0,4.4]
const kinds=[
  [[.36,.25,.155],[.12,.075,.045],[1,.75,.50],0,2.3,1.06,1,5.2],
  [[.44,.43,.40],plain[1],[.97,.96,.90],2.05,1.9,1.42,2,4.4],
  [[.42,.43,.43],[.13,.135,.14],[.98,.95,.88],0,2.3,1.06,0,4.4],
  [[.48,.46,.43],plain[1],[1,.90,.76],1.55,1.5,1.38,3,4.4],
  [[.19,.112,.078],[.06,.045,.04],[1,.72,.47],0,2.3,1.06,1,5.2],
  [[.40,.40,.39],plain[1],[1,.93,.82],2.3,2.0,1.15,2,4.4],
  [[.33,.30,.26],[.24,.22,.20],[1,.80,.56],0,2.3,0,0,5.5],
  plain,
]
const pick=(style,k)=>kinds.slice(0,-1).reduceRight((rest,row,i)=>{
  const v=Array.isArray(row[k]) ? vec3(...row[k]) : float(row[k])
  return select(style.lessThan(i+.5),v,rest)
},Array.isArray(plain[k]) ? vec3(...plain[k]) : float(plain[k]))

const shopRoom=Fn(([at,id,d,metres,day,night])=>{
  const style=mod(id,8).toVar(), open=mod(floor(id.div(8)),2).toVar(), W=floor(id.div(16)).mul(.5).add(3).toVar(), H=3.1
  const wall=pick(style,0).toVar(), ground=pick(style,1), lamp=pick(style,2).toVar(), shelf=pick(style,3).toVar()
  const in2=pick(style,4).toVar(), high2=pick(style,5).toVar(), front=pick(style,6).toVar(), D=pick(style,7)
  const px=metres.mul(.0013).div(max(d.z,.25)).toVar(), hot=float(0).toVar()
  const tb=D.div(d.z).toVar(), tf=select(d.y.lessThan(0),at.y.div(d.y.negate()),float(H).sub(at.y).div(max(d.y,1e-4))).toVar()
  const ts=select(d.x.greaterThan(0),W.sub(at.x).div(d.x),at.x.div(max(d.x.negate(),1e-4)))
  const t=max(min(tb,min(tf,ts)),0).toVar()
  const p=vec3(at,0).add(d.mul(t)).toVar(), colour=wall.toVar()
  const q=p.xy.toVar(), size=vec2(.085,.34).toVar()
  const goods=float(0).toVar(), seed=floor(id.div(8)).add(3).toVar()
  If(t.equal(tb),()=>{
    goods.assign(step(p.y,shelf).mul(step(.12,p.y)))
    If(shelf.lessThan(.5),()=>{
      const text=mix(step(.62,fract(p.y.mul(9))).mul(step(.35,hash(floor(p.xy.mul(vec2(14,9)))).x)),.25,smoothstep(.02,.08,px))
      const board=step(abs(p.y.sub(2.28)),.27).mul(step(.08,fract(p.x.mul(.83)))).mul(step(style,5.5))
      colour.assign(mix(colour,mix(vec3(.035),vec3(.42,.39,.33),text),board))
      colour.assign(mix(colour,vec3(.055,.05,.045),step(abs(p.x.sub(W.mul(.78))),.45).mul(step(p.y,2.05))))
    }).Else(()=>{
      // A painted board over the shelves with what is where.
      const board=cos(seed.mul(.13).add(vec3(0,.33,.67)).mul(6.2832)).mul(.5).add(.5)
      const text=mix(step(.45,fract(p.y.mul(5.6).add(.3))).mul(step(.4,hash(floor(p.xy.mul(vec2(11,1)))).x)),.3,smoothstep(.02,.08,px))
      colour.assign(mix(colour,mix(mix(vec3(.12),board.mul(.24),.6),vec3(.5,.48,.44),text.mul(.7)),step(abs(p.y.sub(max(shelf.add(.3),2.42))),.17)))
    })
    colour.mulAssign(step(.1,p.y).mul(.14).add(.86))
  }).ElseIf(t.equal(tf),()=>{
    If(d.y.lessThan(0),()=>{
      const tile=abs(fract(p.xz.div(.6)).sub(.5))
      colour.assign(ground.mul(step(.488,max(tile.x,tile.y)).mul(less(.01,.05,px),.35).oneMinus(),hash(floor(p.xz.div(.6))).x.mul(.16).add(.92)))
    }).Else(()=>{
      colour.assign(vec3(.46,.45,.43))
      const cell=abs(vec2(fract(p.x.div(2.4)).sub(.5),fract(p.z.sub(.3).div(1.7)).sub(.5))).mul(vec2(2.4,1.7)).toVar()
      const warm=style.lessThan(.5).or(style.greaterThan(3.5).and(style.lessThan(4.5))).or(style.greaterThan(5.5))
      hot.assign(select(warm,less(.05,.09,length(cell)).mul(.9),step(cell.x,.58).mul(step(cell.y,.15))))
    })
  }).Else(()=>{
    q.assign(p.zy)
    goods.assign(step(p.y,shelf).mul(step(.12,p.y),step(.9,p.z)))
  })
  const z=p.z.toVar()
  const t2=in2.div(d.z).toVar(), t1=select(front.equal(1),.85,select(front.equal(3),.7,.38)).div(d.z).toVar()
  const m=at.add(d.xy.mul(t2)).toVar(), n=at.add(d.xy.mul(t1)).toVar()
  If(t2.lessThan(t).and(high2.greaterThan(0)),()=>{
    const run=select(style.lessThan(.5).or(style.greaterThan(3.5)),step(m.x,W.mul(.66)),step(.16,fract(m.x.div(3.1).add(seed.mul(.13))))).toVar()
    If(m.y.lessThan(high2).and(run.greaterThan(.5)),()=>{
      goods.assign(select(front.greaterThan(1.5),step(.1,m.y),0))
      q.assign(m)
      z.assign(in2)
      size.assign(select(front.equal(3),vec2(.055,1.3),size))
      colour.assign(mix(wall.mul(.75),vec3(.30,.29,.27),step(high2.sub(.05),m.y)).mul(step(.03,abs(fract(m.x.mul(1.1)).sub(.5))).mul(.08).add(.92)))
    }).ElseIf(front.lessThan(1.5).and(m.y.lessThan(high2.add(.36))).and(run.greaterThan(.5)).and(abs(fract(m.x.mul(.55)).sub(.5)).lessThan(.13)),()=>{
      colour.assign(vec3(.03,.034,.038))
      goods.assign(0)
      z.assign(in2)
    })
  })
  If(t1.lessThan(t).and(front.greaterThan(0)),()=>{
    If(front.equal(1),()=>{
      const u=fract(n.x.div(1.75).add(seed.mul(.21))).sub(.5).mul(1.75).abs().toVar(), c=u.sub(.60).abs().toVar(), l=max(.018,px).toVar()
      const table=u.lessThan(.36).and(abs(n.y.sub(.735)).lessThan(px.mul(.5).add(.018))).or(u.lessThan(l.mul(1.3)).and(n.y.lessThan(.73))).toVar()
      const back=n.y.greaterThan(.43).and(n.y.lessThan(.47)).or(n.y.greaterThan(.66).and(n.y.lessThan(.88)).and(fract(n.y.mul(11)).greaterThan(.3)))
      const chair=c.lessThan(.19).and(back).or(abs(c.sub(.18)).lessThan(l).and(n.y.lessThan(.88)))
      If(table.or(chair),()=>{
        colour.assign(select(table,vec3(.20,.13,.075),vec3(.05,.036,.028)))
        goods.assign(0)
        z.assign(.8)
        hot.assign(0)
      })
    }).ElseIf(front.equal(2),()=>{
      const h=floor(hash(vec2(floor(n.x.div(1.15)),seed)).x.mul(3)).mul(.25).add(.62)
      If(n.y.lessThan(h).and(fract(n.x.div(1.15)).greaterThan(.12)),()=>{
        goods.assign(step(.05,n.y))
        q.assign(n)
        size.assign(vec2(.13,.31))
        z.assign(.4)
        hot.assign(0)
      })
    }).Else(()=>{
      const u=fract(n.x.div(1.5).add(seed.mul(.3))).sub(.5).mul(1.5).abs()
      const wide=select(n.y.greaterThan(1.42),step(n.y,1.68).mul(.075),select(n.y.greaterThan(.75),smoothstep(1,1.36,n.y).mul(.10).add(.13),.15))
      If(u.lessThan(wide).and(n.y.greaterThan(.12)),()=>{
        // Cloth is dark blue, grey, sand or rust.
        const own=hash(vec2(floor(n.x.div(1.5).add(seed.mul(.3))),step(1.02,n.y).add(1))).toVar()
        const cloth=select(own.y.lessThan(.35),vec3(.055,.075,.13),select(own.y.lessThan(.6),vec3(.13,.13,.135),select(own.y.lessThan(.85),vec3(.34,.30,.23),vec3(.26,.09,.055)))).mul(own.x.mul(.8).add(.6))
        colour.assign(mix(vec3(.40,.385,.36),cloth,step(n.y,1.4).mul(step(.3,n.y))).mul(smoothstep(.3,1,u.div(wide)).mul(-.45).add(1)))
        goods.assign(0)
        z.assign(.7)
        hot.assign(0)
      })
    })
  })
  If(goods.greaterThan(.5),()=>{colour.assign(shopGoods(q,seed.add(z),size,px))})
  const t3=float(1.45).div(d.z).toVar(), h=at.add(d.xy.mul(t3)).toVar()
  If(t3.lessThan(t).and(front.equal(1)),()=>{
    const u=fract(h.x.div(1.25).add(seed.mul(.1))).sub(.5).mul(1.25).toVar(), r=length(vec2(u,h.y.sub(2.12).mul(1.25))).toVar()
    hot.assign(max(hot,less(.09,px.add(.10),r)))
    colour.assign(mix(colour,vec3(.03),step(abs(u),px.mul(.5).add(.006)).mul(step(2.2,h.y))))
    colour.addAssign(lamp.mul(exp(r.mul(-9)).mul(.10)))
  })
  const light=lamp.mul(smoothstep(-.2,2.6,p.y).mul(.45).add(.55),open.mul(.9).add(.1),mix(.13,.36,night).add(night.mul(night.oneMinus(),.9))).toVar()
  // Pools of light under the small lamps.
  light.mulAssign(select(front.equal(1).or(style.greaterThan(5.5)),cos(p.x.div(1.25).add(seed.mul(.1)).mul(6.2832)).mul(.5).add(.5).pow(2).mul(.62,smoothstep(-.6,2,p.y)).add(.62),1))
  light.addAssign(vec3(.80,.92,1.05).mul(day.mul(.30),exp(z.mul(-.75)),clamp(p.y.div(H),0,1).mul(.45).oneMinus()))
  const seen=colour.mul(light).add(lamp.mul(hot,open.mul(.95).add(.05),mix(.9,1.2,night))).toVar()
  If(style.greaterThan(6.5),()=>{
    const k=floor(id.div(16)).toVar()
    const signs=[[.80,.77,.70],[.62,.035,.025],[.035,.10,.36],[.03,.25,.10],[.80,.46,.04],[.72,.18,.02]]
    const sign=signs.reduceRight((rest,c,i)=>select(k.lessThan(i+1.5),vec3(...c),rest),vec3(.03,.028,.026))
    const slat=smoothstep(.1,.5,fract(at.y.div(.05))).mul(less(.006,.03,px),.14).add(.86)
    seen.assign(select(k.greaterThan(.5),sign.mul(day.mul(.30).add(open.mul(.95).add(.05).mul(mix(.18,.62,night)))),vec3(.42,.41,.38).mul(slat).mul(vec3(.80,.92,1.05).mul(day.mul(.42)).add(lamp.mul(mix(.03,open.mul(.10).add(.01),night))))))
  })
  return select(at.y.greaterThan(H).and(style.lessThan(6.5)),vec3(.02),seen)
}).setLayout({name:'shopRoom',type:'vec3',inputs:[{name:'at',type:'vec2'},{name:'id',type:'float'},{name:'d',type:'vec3'},
  {name:'metres',type:'float'},{name:'day',type:'float'},{name:'night',type:'float'}]})

// code: the three bytes of the pane as they come from the corners, 0 to 1.
// Returns the light that comes out through the pane.
export function gpuShops({mask,code,eye,T,B,N,distance,day,night}) {
  return Fn(()=>{
    const out=vec3(0).toVar()
    If(mask.greaterThan(.5),()=>{
      const d=vec3(eye.dot(T),eye.dot(B),max(eye.dot(N),.12)).negate().toVar()
      d.z.assign(max(eye.dot(N),.12))
      out.assign(shopRoom(vec2(code.y.mul(10.2),code.x.mul(5.1).sub(.16)),floor(code.z.mul(255).add(.5)),d,distance,day,night))
    })
    return out
  })()
}
