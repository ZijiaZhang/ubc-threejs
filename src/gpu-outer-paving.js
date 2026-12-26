// Gardens and streets of the homes as node materials: the same as
// outer-paving.js, line by line. Change both.
import {
  If, abs, clamp, dFdx, dFdy, dot, exp, float, floor, fract, fwidth, int, length, max, min, mix, mod, normalize,
  select, sin, cos, sign, smoothstep, step, vec2, vec3, vec4,
} from 'three/tsl'
import { BIG_TINT, LOOKS, ROAD_TINT, TARRY } from './outer-paving.js'

const fade=(a,b,x)=>smoothstep(a,b,x).oneMinus()
const turn=p=>vec2(dot(p,vec2(.8,-.6)),dot(p,vec2(.6,.8)))
const grey=c=>dot(c,vec3(.3,.5,.2))

function fallen(hash,p,size,chance,pixel) {
  const q=p.div(size), cell=floor(q), h=hash(cell.add(19)).toVar(), r=hash(cell.add(71)).toVar()
  const a=r.x.mul(6.283), l=r.y.mul(.17).add(.24).mul(size).toVar(), c=cos(a), s=sin(a)
  const e=fract(q).sub(.5).sub(h.sub(.5).mul(.42)).mul(size).toVar()
  const d=vec2(c.mul(e.x).add(s.mul(e.y)),c.mul(e.y).sub(s.mul(e.x))).toVar()
  const y=clamp(d.x.div(l),-1,1).toVar(), aa=max(pixel.mul(.7),.0012)
  const body=fade(aa.negate(),aa,abs(d.y.add(l.mul(.12,y,y))).sub(l.mul(.44,y.mul(y).oneMinus(),y.mul(-.25).add(1))))
  const there=step(fract(h.y.mul(29.7).add(r.x.mul(7.3))),chance).mul(body,step(abs(d.x),l))
  return {cover:mix(there,chance.mul(.13),smoothstep(.012,.04,pixel)),tone:fract(h.x.mul(17.31).add(r.y.mul(5.17)))}
}
const leafColour=t=>select(t.lessThan(.45),mix(vec3(.105,.058,.024),vec3(.20,.118,.045),t.div(.45)),
  select(t.lessThan(.8),mix(vec3(.27,.165,.065),vec3(.36,.235,.06),t.sub(.45).div(.35)),mix(vec3(.19,.075,.028),vec3(.17,.19,.05),t.sub(.8).div(.2))))
export function scatter(hash,{color,grain},p,sizes,chance,thin,pixel) {
  for (const [at,size,share] of [[p,sizes[0],1],[turn(p).add(3.7),sizes[1],.8]]) {
    const {cover,tone}=fallen(hash,at,size,chance.mul(share,thin),pixel)
    color.assign(mix(color,leafColour(tone).mul(grain.mul(.4).add(.8)),cover))
  }
}

// Under the woods the chips of the campus beds turn into brown soil, needles, leaves and some moss.
export function woodFloor({hash},{color,p,coarse,medium,grain,pixel},state) {
  const on=smoothstep(.76,.92,min(state.z,state.w)).toVar()
  If(on.greaterThan(0),()=>{
    const ground=mix(vec3(.100,.066,.040),vec3(.062,.043,.028),smoothstep(.35,.65,medium)).mul(grey(color).div(.10).mul(.45).add(.45,grain.mul(.35))).toVar()
    ground.assign(mix(ground,vec3(.045,.070,.020).mul(grain.mul(.8).add(.6)),smoothstep(.60,.80,coarse.add(medium.sub(.5).mul(.45),grain.sub(.5).mul(.25))).mul(.8)))
    const many=smoothstep(.35,.65,medium).mul(.42).add(.10)
    for (const [at,size] of [[p,.115],[turn(p).add(3.7),.083]]) {
      const {cover,tone}=fallen(hash,at,size,many,pixel)
      ground.assign(mix(ground,leafColour(tone.mul(.62)).mul(grain.mul(.4).add(.55)),cover.mul(.8)))
    }
    color.assign(mix(color,ground,on))
  })
}

// A trail under the trees is trodden earth, needles and leaves where nobody walks.
export function woodPath({hash,noise},surface,state) {
  const {p,color,grain,rough}=surface, on=smoothstep(.62,.86,min(state.z,state.w)).toVar()
  If(on.greaterThan(0),()=>{
    const trod=vec3(.150,.106,.068).mul(grey(color).mul(3.1).add(.35),grain.mul(.4).add(.75)).toVar(), wild=trod.toVar()
    woodFloor({hash},{...surface,color:wild},vec4(1))
    const off=smoothstep(.46,.70,noise(p.mul(.8)).mul(.6).add(noise(p.mul(3.1)).mul(.4)))
    color.assign(mix(color,mix(trod,wild,off.mul(.8).add(.14)),on))
    rough.assign(mix(rough,.95,on))
  })
}

// The asphalt of the big roads, where the map of lawns has mown grass and no litter.
export function paleRoad({color,medium,coarse,rough},state) {
  const old=smoothstep(.14,.40,state.y).mul(fade(.012,.05,state.z),.88).toVar(), worn=mix(.072,grey(color),.62)
  rough.assign(mix(rough,max(rough,.94),old))
  color.assign(mix(color,vec3(worn).mul(vec3(...BIG_TINT),medium.mul(.11).add(.90,coarse.mul(.09))).sub(.004),old))
}

export function garden({hash,noise},surface,blades,state) {
  const {p,coarse,medium,grain,pixel,closeUp,color,rough,slope}=surface
  const spots=noise(p.mul(.83).add(17)).toVar(), wide=noise(p.mul(.137).add(5))
  const lush=smoothstep(.20,.66,state.y.add(coarse.sub(.5).mul(.44),medium.sub(.5).mul(.34),spots.sub(.5).mul(.36),grain.sub(.5).mul(.20))).toVar()
  const flat=vec3(dot(blades,vec3(.35,.5,.15)))
  const straw=mix(flat,blades,.78).mul(vec3(1.05,1.05,.66),grain.mul(.30).add(.80,spots.mul(.16)))
  const fresh=mix(flat,blades,.72).mul(vec3(.40,.88,.15),grain.mul(.34).add(.78,medium.mul(.22))).toVar()
  fresh.mulAssign(mix(vec3(1),vec3(1.24,1.04,.86),smoothstep(.35,.8,wide)))
  const clover=smoothstep(.52,.76,noise(p.mul(.37).add(41)).add(medium.sub(.5).mul(.22),grain.sub(.5).mul(.10))).mul(lush).toVar()
  const leaf=vec3(.092,.150,.028).mul(grain.mul(.56).add(.72)).toVar()
  If(closeUp.greaterThan(0),()=>{
    // The cells wander, or a lawn seen from close by looks woven.
    const c=vec2(dot(p,vec2(.88,.47)),dot(p,vec2(-.47,.88))).div(.031).add(vec2(noise(p.mul(8.3)),noise(p.mul(8.3).add(37))).mul(2.1),vec2(noise(p.mul(23)),noise(p.mul(23).add(19))).mul(.7)).toVar(), h=hash(floor(c))
    leaf.mulAssign(mix(1,fade(.30,.52,length(fract(c).sub(.5).sub(h.sub(.5).mul(.35)))).mul(.62).add(.62),closeUp))
  })
  fresh.assign(mix(fresh,leaf,clover.mul(.66)))
  color.assign(mix(straw,fresh,lush))
  const drift=max(clover,smoothstep(.60,.74,noise(p.mul(.53).add(77)))).mul(lush,state.y)
  If(drift.greaterThan(.01).and(pixel.lessThan(.05)),()=>{
    const c=p.div(.085), h=hash(floor(c).add(7)).toVar()
    const d=length(fract(c).sub(.5).sub(h.sub(.5).mul(.6))).mul(.085).toVar(), on=step(h.x.mul(.6).add(h.y.mul(.4)),drift.mul(.25)), aa=max(pixel.mul(.6),.0008)
    const head=on.mul(fade(float(.0105).sub(aa),aa.add(.0105),d),min(1,float(.0105).div(aa)))
    color.assign(mix(color,mix(vec3(.72,.71,.63),vec3(.62,.40,.04),fade(.003,.0045,d)),head.mul(.9)))
  })
  const bare=smoothstep(.60,.92,state.w.add(spots.sub(.5).mul(.30),grain.sub(.5).mul(.34),medium.sub(.5).mul(.22))).toVar()
  color.assign(mix(color,mix(vec3(.118,.083,.053),vec3(.070,.049,.032),smoothstep(.45,.8,state.z)).mul(grain.mul(.55).add(.72),spots.mul(.3).add(.85)),bare.mul(.88)))
  rough.assign(mix(rough,.94,bare))
  slope.mulAssign(bare.mul(-.45).add(1))
  If(state.z.greaterThan(.01),()=>{
    scatter(hash,surface,p,[.125,.094],state.z,smoothstep(.35,.65,spots).mul(.65).add(.35),pixel)
  })
}

const seam=(d,w,aa)=>clamp(float(w).add(aa).sub(d).div(aa.mul(2)),0,1).mul(min(1,float(w).mul(1.5).div(aa)))

// How far from the next crack of a crazed surface, in cells.
function crazed(hash,p) {
  const cell=floor(p).toVar(), f=fract(p).toVar(), a=float(9).toVar(), b=float(9).toVar()
  for (let j=-1;j<2;j++) for (let i=-1;i<2;i++) {
    const g=vec2(i,j), r=hash(cell.add(g)).mul(.8).add(g,.1).sub(f).toVar(), d=dot(r,r).toVar()
    b.assign(select(d.lessThan(a),a,min(b,d)))
    a.assign(min(a,d))
  }
  return b.sqrt().sub(a.sqrt())
}

function oldRoad({hash,noise},surface,w,fw,edge,state,detail,wx,wy) {
  const {p,medium,grain,coarse,pixel,color,rough,slope}=surface, old=state.y
  const close=fade(.0028,.014,pixel), grit=noise(w.mul(61)).mul(fade(.006,.02,pixel)).toVar()
  const side=step(0,w.y), at=w.x.div(43).add(side.mul(.37)).toVar(), year=hash(vec2(floor(at),side.add(61))).toVar()
  const worn=mix(.072,grey(color),close.mul(.26).add(.52))
  color.assign(mix(color,vec3(worn).mul(vec3(...ROAD_TINT),medium.mul(.11).add(.90,coarse.mul(.09)),year.x.mul(.15).add(.925)).add(grit.mul(.046)).sub(.020),old))
  rough.assign(mix(rough,max(rough,.94),old.mul(.95)))
  const sealed=smoothstep(.55,.61,noise(p.mul(.0091).add(vec2(...TARRY)))).toVar()
  const jog=noise(vec2(w.x.mul(.55),4)).sub(.5).mul(.05).add(noise(vec2(w.x.mul(3.1),9)).sub(.5).mul(.036),noise(vec2(w.x.mul(11),2)).sub(.5).mul(.02)).toVar()
  const ragged=noise(w.mul(7)).mul(.9).add(.55,grit.sub(.3).mul(.5)).toVar()
  const end=w.x.add(ragged.mul(.4))
  const run=hash(vec2(floor(end.div(11)),floor(w.y.div(1.9)).add(30))).toVar(), middle=hash(vec2(floor(end.div(9)),12)).toVar()
  const lane=abs(mod(w.y.add(jog.mul(1.6),run.y.sub(.5).mul(.6)),1.9).sub(.95)), has=step(run.x,old.mul(.14).add(.05))
  const wide=max(fw.y.mul(.6),.002), long=max(fw.x.mul(.6),.002)
  const tar=seam(abs(w.y.add(jog)),max(sealed.mul(step(middle.y,.62),.052),.0045).mul(ragged),wide).mul(step(middle.x,.86)).toVar()
  tar.assign(max(tar,seam(lane,max(sealed.mul(.045),.0040).mul(ragged,has),wide).mul(has)))
  const q=w.x.add(noise(vec2(w.y.mul(.9),floor(w.x.div(6.5)).mul(3.1))).sub(.5).mul(.16),noise(vec2(w.y.mul(3.7),w.x.mul(.1))).sub(.5).mul(.13),noise(vec2(w.y.mul(9.1),5)).sub(.5).mul(.05),noise(vec2(w.y.mul(31),8)).sub(.5).mul(.016)).div(6.5).toVar()
  const rung=hash(vec2(floor(q),11)).toVar()
  const across=abs(fract(q).sub(.5).sub(rung.y.sub(.5).mul(.5))).mul(6.5)
  const part=smoothstep(-.4,.2,select(rung.y.greaterThan(.5),w.y,w.y.negate()).add(fract(rung.x.mul(7.7)).mul(4)).sub(1.2))
  tar.assign(max(tar,seam(across,max(sealed.mul(step(fract(rung.x.mul(31)),.7),.050),.0036).mul(ragged),long).mul(step(rung.x,old.mul(.40).add(.10)),part)))
  tar.assign(max(tar,seam(min(fract(at),fract(at).oneMinus()).mul(43),ragged.mul(.006),long)))
  const weak=smoothstep(.55,.70,noise(w.mul(vec2(.13,.55)).add(90)).add(old.sub(.5).mul(.10),fade(.3,.9,abs(abs(w.y).sub(1.5))).mul(.07))).toVar()
  If(weak.greaterThan(0).and(pixel.lessThan(.05)),()=>{
    const fine=year.y.lessThan(.55), size=select(fine,.27,1.9)
    const bent=w.add(vec2(noise(w.mul(6.1)),noise(w.mul(6.1).add(31))).mul(.048),vec2(noise(w.mul(23)),noise(w.mul(23).add(31))).mul(.015)).div(size)
    tar.assign(max(tar,seam(crazed(hash,bent).mul(size,.5),ragged.mul(.0021),max(pixel.mul(.6),.0014)).mul(weak,select(fine,.85,1))))
  })
  const pick=hash(vec2(floor(w.x.div(19)),side).add(51)).toVar()
  const box=abs(vec2(fract(w.x.div(19)).mul(19).sub(5).sub(pick.y.mul(9)),abs(w.y).sub(1.75)))
    .sub(vec2(fract(pick.y.mul(9)).mul(fract(pick.x.mul(31)),3.4).add(.9),fract(pick.x.mul(13)).mul(.75).add(.55)))
  const d=max(box.x,box.y).add(noise(w.mul(3)).sub(.5).mul(.02)).toVar(), on=step(pick.x,.30).mul(old), aa=max(pixel,.004), inside=on.mul(fade(aa.negate(),aa,d)).toVar()
  tar.assign(max(tar.mul(inside.mul(-.9).add(1)),on.mul(seam(abs(d),max(sealed.mul(.026),.0045).mul(ragged),aa.mul(.6)))).mul(old,noise(w.mul(vec2(1.3,1.9)).add(60)).mul(.4).add(.74)))
  color.mulAssign(inside.mul(fract(pick.y.mul(17)).mul(.30).sub(.05)).oneMinus())
  color.assign(mix(color,vec3(.040,.040,.041),min(1,tar).mul(grain.mul(.2).add(.78))))
  rough.assign(mix(rough,.74,tar.mul(sealed,.7)))
  slope.mulAssign(tar.mul(sealed,-.7).add(1))
  const hair=detail(2,w.div(4.1),wx.div(4.1),wy.div(4.1)).a.mul(fade(.006,.03,pixel))
  color.mulAssign(hair.mul(old,smoothstep(.28,.60,coarse.add(medium.sub(.5).mul(.3))),inside.oneMinus(),-.75).add(1))
  color.mulAssign(old.mul(fade(.25,.6,abs(abs(w.y).sub(1.15))),-.07).add(1))
  color.mulAssign(old.mul(smoothstep(.66,.84,noise(w.mul(vec2(.62,1.3)).add(5)).mul(.8).add(grain.mul(.2))),fade(.5,1.1,abs(abs(w.y).sub(2.3))),-.17).add(1))
  If(state.w.greaterThan(.5),()=>{
    const lip=smoothstep(.235,.262,edge), silt=noise(w.mul(vec2(.7,3)).add(20))
    const cast=vec3(.272,.250,.208).mul(grain.mul(.62).add(.62),medium.mul(.32).add(.80),silt.mul(-.30).add(1))
    const joint=seam(abs(fract(w.x.div(3)).sub(.5)).mul(3),.004,max(fw.x.mul(.6),.0015))
    color.assign(mix(color,mix(cast,vec3(.05,.042,.032),joint.mul(.7)),lip))
    color.mulAssign(seam(abs(edge.sub(.245)),.012,max(fwidth(edge).mul(.6),.004)).mul(-.55).add(1))
    rough.assign(mix(rough,.88,lip))
  })
  color.assign(mix(color,color.mul(1.16).add(vec3(.022,.018,.012)),old.mul(smoothstep(.02,.40,edge.add(medium.sub(.5).mul(.25,step(.01,edge)))))))
  const dirt=smoothstep(.30,.95,edge.mul(grain.mul(.75).add(.62)).add(medium.sub(.5).mul(.35,step(.01,edge))))
  color.assign(mix(color,vec3(.072,.056,.038).mul(grain.mul(.8).add(.6)),dirt.mul(.80)))
  const moss=smoothstep(.62,.9,edge.mul(.75).add(coarse.sub(.5).mul(.55),grain.sub(.5).mul(.35),min(state.w,.3).mul(.35)))
  color.assign(mix(color,vec3(.050,.072,.022).mul(grain.mul(.6).add(.7)),moss.mul(.75)))
  rough.assign(mix(rough,.93,max(dirt,moss)))
}

// surface comes from gpu-ground.js, with the asphalt already in it for 30 and 33.
export function paving(tools,surface,k,w,edge,state) {
  const {hash,noise,sample,detail}=tools
  const {p,dx,dy,coarse,medium,grain,pixel,closeUp,color,rough,slope}=surface
  const wx=dFdx(w).toVar(), wy=dFdy(w).toVar(), fw=abs(wx).add(abs(wy)), fine=max(length(wx),length(wy)).toVar()
  If(k.equal(30),()=>oldRoad(tools,surface,w,fw,edge,state,detail,wx,wy))
  .ElseIf(k.equal(33),()=>{
    color.assign(mix(color,vec3(mix(.072,grey(color),.65)).mul(vec3(2.70,2.70,2.66)),state.y.mul(.70).add(.30)))
    const hair=detail(2,w.div(3.3),wx.div(3.3),wy.div(3.3)).a.mul(fade(.006,.03,pixel))
    color.mulAssign(hair.mul(smoothstep(.35,.7,medium),-.6).add(1))
    const crumb=smoothstep(.45,.95,edge.mul(grain.mul(.7).add(.6)).add(medium.sub(.5).mul(.4)))
    color.assign(mix(color,vec3(.082,.063,.042).mul(grain.mul(.8).add(.6)),crumb.mul(.8)))
    color.mulAssign(smoothstep(.60,.78,noise(w.mul(vec2(.45,1.7)).add(8))).mul(fade(.3,.9,abs(w.y)),-.30).add(1))
    rough.assign(mix(rough,.92,crumb))
  }).ElseIf(k.equal(37),()=>{
    const uv=p.div(1.7), ax=dx.div(1.7), ay=dy.div(1.7), chips=sample('mulchColor',uv,ax,ay).rgb
    const trod=fade(.2,.75,edge.add(medium.sub(.5).mul(.5)))
    const soil=vec3(.165,.118,.076).mul(grain.mul(.6).add(.70),dot(chips,vec3(1.6)).add(.8))
    color.assign(mix(chips.mul(vec3(.80,.86,.84)),soil,trod.mul(state.y,.85).add(.1)))
    slope.assign(sample('mulchDetail',uv,ax,ay).xy.mul(2).sub(1).mul(trod.mul(-.45).add(.75)))
    rough.assign(.93)
  }).ElseIf(k.equal(40),()=>{
    const r=length(w), aa=max(fine,.0008), g=w.div(.066).toVar()
    g.x.addAssign(mod(floor(g.y),2).mul(.5))
    const raised=fade(float(.012).sub(aa),aa.add(.012),length(fract(g).sub(.5)).mul(.066)).mul(step(r,.255)).oneMinus()
    color.assign(mix(vec3(.042,.036,.030),vec3(.190,.170,.148).mul(medium.mul(.35).add(.72)),mix(raised,.9,smoothstep(.006,.02,fine))).mul(grain.mul(.5).add(.75)))
    color.assign(mix(color,vec3(.022),seam(abs(r.sub(.285)),.008,aa)))
    color.assign(select(r.greaterThan(.30),vec3(.11,.105,.098).mul(grain.mul(.5).add(.7)),color))
    rough.assign(mix(.78,.52,raised))
    slope.assign(vec2(0))
  }).ElseIf(k.equal(41),()=>{
    const q=vec2(.31,.20).sub(abs(w)), aa=max(fine,.0008), inside=step(.03,min(q.x,q.y))
    const bars=smoothstep(float(.013).sub(aa),aa.add(.013),abs(fract(w.x.div(.052)).sub(.5)).mul(.052)).mul(inside,step(.012,abs(w.y)))
    color.assign(mix(vec3(.150,.132,.112).mul(grain.mul(.6).add(.7)),vec3(.008),mix(bars,inside.mul(.45),smoothstep(.006,.02,fine))))
    color.assign(mix(color,vec3(.085,.066,.044).mul(grain.mul(.8).add(.6)),smoothstep(.5,.85,medium.add(grain.sub(.5).mul(.4))).mul(.8)))
    rough.assign(.7)
    slope.assign(vec2(0))
  }).ElseIf(k.equal(42),()=>{
    const q=vec2(.23,.15).sub(abs(w)), rim=min(q.x,q.y), aa=max(fine,.0008)
    color.assign(vec3(.265,.245,.205).mul(grain.mul(.5).add(.75),state.y.mul(.5).add(.7)))
    color.assign(mix(color,vec3(.03,.026,.02),seam(abs(rim.sub(.032)),.0035,aa).add(seam(length(w.sub(vec2(.14,0))),.011,aa))))
    color.assign(mix(color,vec3(.060,.085,.028).mul(grain.mul(.8).add(.6)),fade(.004,.030,rim.add(grain.sub(.5).mul(.030)))))
    rough.assign(.9)
    slope.assign(vec2(0))
  }).ElseIf(k.equal(43),()=>{
    const kept=fade(.35,.75,grain.mul(.45).add(medium.mul(.55),state.y.sub(.5).mul(.35))).mul(.75).add(.12)
    color.assign(mix(vec3(mix(.072,grey(color),.52)).mul(vec3(...ROAD_TINT)),select(state.w.greaterThan(.5),vec3(.58,.36,.045),vec3(.60,.585,.53)).mul(grain.mul(.3).add(.8)),kept))
    rough.assign(mix(max(rough,.9),.72,kept))
  }).ElseIf(k.greaterThanEqual(31),()=>{
    // One row of numbers per look, picked by kind.
    const row=(make)=>[31,34,35,36,38].reduce((other,q)=>select(k.equal(q),make(LOOKS[q]),other),make(LOOKS[32])).toVar()
    const steps=k.equal(39), stone=k.equal(34), curb=k.equal(31), pebble=k.equal(35), flag=k.equal(36), slab=k.equal(32), cast=k.equal(38)
    const pitch=row(l=>vec2(...l[0])), joint=row(l=>float(l[1])), bond=row(l=>float(l[2])), base=row(l=>vec3(...l[3])), vary=row(l=>float(l[4]))
    const old=state.y
    base.assign(select(stone,select(old.lessThan(.02),vec3(.262,.256,.243),select(old.lessThan(.5),mix(vec3(.30,.268,.232),vec3(.36,.275,.205),old.mul(2)),mix(vec3(.30,.175,.118),vec3(.215,.115,.082),old.mul(2).sub(1)))),
      base.mul(old.mul(.42).add(.80))))
    const q=w.toVar()
    If(steps,()=>{
      pitch.assign(vec2(.68,9)); base.assign(vec3(...LOOKS[36][3]).mul(1.15)); vary.assign(.2)
      q.y.addAssign(4.5)
    })
    If(flag,()=>{ q.addAssign(vec2(noise(w.mul(2.3)),noise(w.mul(2.3).add(31))).sub(.5).mul(.055)) })
    q.y.addAssign(select(cast.or(pebble),pitch.y.mul(.5),select(curb.or(slab),3,0)))
    q.divAssign(pitch)
    q.x.addAssign(bond.mul(select(flag,hash(vec2(floor(q.y),3)).x.mul(2.6),mod(floor(q.y),2))))
    const cell=floor(q), pick=hash(cell.add(float(k))).toVar(), other=hash(cell.add(113)).toVar()
    const u=fract(q).toVar(), d=min(u,u.oneMinus()).mul(pitch).toVar(), aa=max(fw.mul(.6),vec2(.0007)).toVar()
    const far=fade(.10,.55,fine.div(min(pitch.x,pitch.y))).toVar()
    const gap=max(seam(d.x,joint,aa.x),seam(d.y,joint,aa.y)).mul(mix(.55,1,far)).toVar(), near=min(d.x,d.y)
    const uv=w.div(1.21).add(pick.mul(select(pebble,0,1))), vv=w.div(.43), vx=wx.div(.43), vy=wy.div(.43)
    const scan=grey(sample('gritColor',uv,wx.div(1.21),wy.div(1.21)).rgb).div(.196)
    const small=mix(1,grey(sample('gritColor',vv,vx,vy).rgb).div(.196),closeUp), relief=detail(2,vv,vx,vy).rgb.toVar()
    const share=select(pebble,.85,select(stone,.30,.42))
    const fines=clamp(scan.sub(1).mul(share).add(small.sub(1).mul(share,.62)),-.42,.5).toVar()
    color.assign(base.mul(fines.add(1),far.mul(vary,pick.x.mul(2).sub(1)).add(1),vec3(.06,.01,-.05).mul(far,pick.y.mul(2).sub(1)).add(1),medium.mul(.17).add(.84,coarse.mul(.15))))
    color.assign(mix(color,vec3(.44,.43,.395).mul(fines.mul(.5).add(1)),step(other.x,select(curb,.06,select(slab,.05,-1))).mul(.85)))
    const silt=detail(1,w.div(5.83),wx.div(5.83),wy.div(5.83)).a
    const stain=smoothstep(.36,.86,silt.add(medium.sub(.5).mul(.30),coarse.sub(.5).mul(.25))).toVar()
    color.mulAssign(mix(vec3(1),vec3(.60,.545,.47),stain.mul(select(stone,.45,.72))))
    const rim=select(stone,exp(near.div(-.007)),exp(near.div(-.024)).mul(grain.mul(.7).add(.5))).mul(far).toVar()
    color.mulAssign(rim.mul(select(stone,-.22,-.40)).add(1))
    const crack=float(0).toVar()
    If(slab.or(cast).or(curb),()=>{
      const bend=noise(w.mul(3.1)).sub(.5).mul(.16).add(noise(w.mul(11)).sub(.5).mul(.05))
      const line=abs(select(curb,u.x.sub(.2).sub(other.y.mul(.6)).mul(pitch.x),u.x.sub(.5).mul(pitch.x).add(w.y.sub(.6).mul(other.y.mul(2.4).sub(1.2)))).add(bend))
      crack.assign(seam(line,.0022,max(fine.mul(.6),.0007)).mul(step(fract(other.x.mul(7.13)),select(curb,.5,.26))))
      crack.assign(max(crack,detail(2,w.div(3.7).add(.3),wx.div(3.7),wy.div(3.7)).a.mul(.8,fade(.004,.02,pixel),step(.62,other.x))))
    })
    If(curb,()=>{
      const face=smoothstep(.012,medium.mul(.085).add(.055),w.y.add(grain.sub(.5).mul(.05))), knock=smoothstep(.62,.80,noise(vec2(w.x.mul(7),3)).add(grain.sub(.5).mul(.35))).mul(fade(.012,.035,abs(w.y.sub(.125))))
      color.mulAssign(mix(vec3(.38,.335,.265),vec3(1),face))
      color.assign(mix(color,vec3(.215,.18,.135).mul(fines.add(1)),knock.mul(.8)))
    })
    color.mulAssign(select(pebble,mix(vec3(.72,.70,.66),vec3(1.25,1.18,1.06),smoothstep(-.15,.25,fines)),vec3(1)))
    const dust=grain.mul(.8).add(.6), filled=mix(vec3(.052,.044,.033),vec3(.050,.070,.024),smoothstep(.40,.72,medium.mul(.7).add(state.w.mul(.6)))).mul(dust).toVar()
    filled.assign(select(stone,mix(vec3(.16,.135,.10),filled,smoothstep(.35,.75,state.w.add(medium.sub(.5).mul(.5)))),filled))
    color.assign(mix(color,filled,max(gap,crack.mul(.85))))
    const creep=smoothstep(.46,.98,edge.mul(grain.mul(.72).add(.58)).add(medium.sub(.5).mul(.42))).toVar()
    color.assign(mix(color,vec3(.085,.069,.044).mul(dust),creep.mul(select(curb,0,.72))))
    const moss=smoothstep(.60,.88,state.w.mul(.62).add(rim.mul(.30),edge.mul(select(curb,0,.34)),coarse.sub(.5).mul(.50),medium.sub(.5).mul(.42),grain.sub(.5).mul(.24),select(curb,noise(vec2(w.x.mul(.4),6)).mul(.34).sub(.075),0))).toVar()
    color.assign(mix(color,vec3(.058,.076,.026).mul(grain.mul(.72).add(.62)),moss.mul(.78)))
    color.mulAssign(select(cast,smoothstep(.62,.80,noise(w.mul(vec2(.40,1.5)).add(8))).mul(fade(.3,1,abs(w.y)),-.32).add(1),1))
    const bump=relief.xy.mul(2).sub(1).mul(select(stone,.30,select(pebble,.85,.46)),closeUp.mul(.65).add(.35)).toVar()
    const away=sign(u.sub(.5)).mul(fade(vec2(joint),vec2(joint.add(.006)),d)).mul(far)
    bump.addAssign(away.mul(.55,gap.oneMinus()).add(other.mul(2).sub(1).mul(select(stone.or(flag),.075,.02),far)))
    bump.mulAssign(max(moss,creep).mul(-.6).add(1))
    // From along and across the way to the axes of the map.
    const det=dx.x.mul(dy.y).sub(dx.y.mul(dy.x)), sure=abs(det).greaterThan(1e-12), by=select(sure,det,1)
    const a=vec2(wx.x.mul(dy.y).sub(wy.x.mul(dx.y)),wy.x.mul(dx.x).sub(wx.x.mul(dy.x))).div(by)
    const b=vec2(wx.y.mul(dy.y).sub(wy.y.mul(dx.y)),wy.y.mul(dx.x).sub(wx.y.mul(dy.x))).div(by)
    slope.assign(select(sure,a.mul(bump.x).div(max(1e-4,length(a))).add(b.mul(bump.y).div(max(1e-4,length(b)))),vec2(0)))
    rough.assign(clamp(relief.z.sub(.769).mul(.25).add(.80,fines.mul(-.10),max(moss,creep).mul(.10),stain.mul(.06)),.55,.96))
  })
  const litter=state.z.mul(select(k.equal(30),edge.mul(.94).add(.06),select(k.equal(31),.25,edge.mul(.70).add(.30)))).toVar()
  If(litter.greaterThan(.004).and(k.lessThan(40)),()=>{
    scatter(hash,surface,select(k.equal(31),w,p),[.118,.087],litter,smoothstep(.25,.65,medium.mul(.6).add(coarse.mul(.4))),fine)
  })
}
