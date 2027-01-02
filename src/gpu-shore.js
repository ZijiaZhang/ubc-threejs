// shore.js. Same functions, same numbers, same names.
import {
  If, abs, clamp, cos, dot, exp, float, floor, fract, length, max, min, mix, normalize,
  distance, select, sign, sin, smoothstep, sqrt, step, vec2, vec3, vec4,
  Fn, dFdx, dFdy, texture, cameraPosition,
} from 'three/tsl'
import { uniform } from './gpu-uniform.js'
import { mobile } from './device.js'
import { NOISE, noiseMap } from './shore-reliefs.js'
import { RELIEF, SAND, TIDE } from './shore.js'
import { seaHaze } from './far-sea.js'
import { air } from './wind.js'

const X=vec4(.86,.47,.99,.12), Y=vec4(-.51,-.88,.12,-.99)
const K=vec4(1.21,1.93,2.94,4.62), W=vec4(3.445,4.351,5.370,6.732)
const fade=(a,b,x)=>smoothstep(a,b,x).oneMinus()
const turn=p=>vec2(dot(p,vec2(.6,-.8)),dot(p,vec2(.8,.6)))
const back=p=>vec2(dot(p,vec2(.6,.8)),dot(p,vec2(-.8,.6)))
const across=a=>vec2(a.y.negate(),a.x)
const local=(p,a)=>vec2(dot(p,a),dot(p,across(a)))
const world=(l,a)=>a.mul(l.x).add(across(a).mul(l.y))
const spin=a=>vec2(cos(a),sin(a))

// Smooth noise as one read, see shore-reliefs.js.
export const shoreNoise=Fn(([p])=>{
  const f=fract(p).toVar()
  return texture(noiseMap).sample(p.sub(f).add(f.mul(f,f.mul(-2).add(3)),.5).div(NOISE)).level(0).r
})

// ---------------------------------------------------------------- open sea --
const seaLoss=silt=>mix(vec3(.62,.26,.31),vec3(.95,.80,1.35),silt)
export const seaSilt=p=>smoothstep(-1300,900,p.y).mul(-.46).add(.60)
const haze=uniform(seaHaze)
// The user wants the bluer water of before (1 January 2027), not the brown grey mud of the river.
const seaBody=silt=>mix(vec3(.012,.043,.041),vec3(.058,.100,.072),silt).add(vec3(0,.060,.20).mul(smoothstep(1.2,1.8,haze.r.div(haze.b))))

// tools: gusts(vec2)->float computed noise that the campus has as well,
// noise(vec2)->float, hash(vec2)->vec2, detail(layer,uv,dx,dy), sample(name,uv,dx,dy)
// surface: p, dx, dy, pixel, coarse, medium, t
// returns {body,tilt,rough}
export function seaSurface({gusts,detail},{p,dx,dy,pixel,coarse,medium,t},silt,rake,reach) {
  const gust=mix(smoothstep(.12,.88,gusts(vec2(dot(p,vec2(.0190,-.0113)),dot(p,vec2(.0052,.0088)))
    .add(vec2(-.021,.004).mul(t)))),.5,smoothstep(15,90,pixel)).toVar()
  // Who looks down from high up sees a flat grey sheet, no ranks of waves: the four waves and the picture of the ripples would
  // show as a grid. over: 1 from above, 0 from the beach and towards the horizon.
  const over=fade(2.6,7,length(rake)).mul(smoothstep(.035,.11,pixel),smoothstep(.14,.36,silt).mul(.45).add(.55)).toVar(), calm=over.mul(-.86).add(1)
  const phase=X.mul(p.x).add(Y.mul(p.y)).mul(K).sub(W.mul(t))
    .add(vec4(3.1,-2.3,1.7,-1.1).mul(coarse),vec4(.4,1.1,-1.6,2).mul(medium))
  const seen=fade(vec4(.26),vec4(1.6),K.mul(pixel)).mul(calm).toVar()
  // Steeper in a strong wind, nearly smooth in none; 1 in a light one.
  const swell=air.w.mul(.4).pow(.35).toVar()
  const crest=cos(phase).mul(seen,vec4(.043,.047,.046,.040)).mul(swell).mul(gust.mul(.95).add(.42).mul(reach)).toVar()
  const tilt=vec2(dot(crest,X),dot(crest,Y)).negate().toVar()
  const small=fade(.024,.22,pixel).mul(max(reach,.55),calm).mul(swell).toVar()
  If(small.greaterThan(0),()=>{
    const a=detail(2,p.mul(.163).add(vec2(-.087,.019).mul(t)),dx.mul(.163),dy.mul(.163)).xy
    const b=detail(2,turn(p).mul(.415).add(vec2(.023,-.142).mul(t)),turn(dx).mul(.415),turn(dy).mul(.415)).xy
    tilt.addAssign(a.sub(.5).add(back(b.sub(.5)).mul(.61)).mul(small,gust.mul(.13).add(.09)))
  })
  const lost=dot(seen,vec4(.25)).oneMinus().mul(reach).toVar()
  tilt.addAssign(rake.div(max(1,length(rake))).mul(lost.mul(.72).add(reach.mul(.28)),gust.mul(.09).add(.10)))
  const rough=gust.mul(.055,reach).add(.085,lost.mul(.125))
  // Instead there are broad faint clouds of mud, drawn out along the coast.
  // Off Wreck Beach the arm of the river keeps its mud a long way out.
  const body=seaBody(silt).mul(mix(coarse.mul(.28).add(.86),1,over)).toVar()
  If(over.greaterThan(0),()=>{
    const a=gusts(p.mul(vec2(.021,.011)).add(vec2(t.mul(.003),17))), b=gusts(turn(p).mul(.057).add(vec2(5,9)))
    body.mulAssign(a.mul(.62).add(b.mul(.38)).sub(.5).mul(.62,over,smoothstep(.12,.4,silt)).add(1))
  })
  return {body,tilt,rough}
}

// ------------------------------------------------------------------- shore --
export function shorePlace(p) {
  const along=p.x.add(p.y)
  const sand=mix(mix(vec3(...SAND.wreck),vec3(...SAND.north),smoothstep(-480,-280,along)),vec3(...SAND.banks),smoothstep(2520,2720,along))
  return mix(vec3(...SAND.oasis),sand,smoothstep(60,170,distance(p,vec2(-135,-1228))))
}

function shoreRelief({relief},k,q,dx,dy,field) {
  const size=1/RELIEF.size[k], gain=2/RELIEF.gain[k], ux=dx.mul(size), uy=dy.mul(size)
  const l=field.mul(mobile?1:5).toVar(), i=floor(l).toVar(), f=l.sub(i), uv=q.mul(size).toVar()
  const at=n=>uv.add(fract(vec2(.37,.71).mul(n)))
  const a=relief(k,at(i),ux,uy).toVar()
  if (!mobile) If(f.greaterThan(.76),()=>{
    const b=relief(k,at(i.add(1)),ux,uy)
    a.assign(mix(a,b,smoothstep(-.10,.10,f.sub(.88).mul(4).add(b.a.sub(a.a).mul(.8)))))
  })
  return vec4(a.xy.sub(.502).mul(gain),a.zw).toVar()
}

function shoreLight({hash},a,t) {
  const cell=floor(a.sub(.5)).toVar(), one=float(9).toVar(), two=float(9).toVar()
  for (const [i,j] of [[0,0],[1,0],[0,1],[1,1]]) {
    const c=cell.add(vec2(i,j)), r=hash(c.add(73)).toVar()
    const d=a.sub(c).sub(.5).sub(sin(r.mul(6.283).add(r.yx.mul(.6).add(.7).mul(t))).mul(.33)).toVar(), l=dot(d,d).toVar()
    two.assign(min(two,max(one,l)))
    one.assign(min(one,l))
  }
  const seam=sqrt(two).sub(sqrt(one)).toVar()
  return seam.mul(seam).add(.0012).reciprocal().mul(.0012).add(fade(0,.50,seam).mul(.38))
}

function shoreCell({hash},a,size) {
  const cell=floor(a.sub(.5)).toVar(), best=float(9).toVar(), seam=float(9).toVar()
  for (const [i,j] of [[0,0],[1,0],[0,1],[1,1]]) {
    const c=cell.add(vec2(i,j)), r=hash(c.add(31)).toVar(), axis=spin(r.x.mul(17)).toVar()
    const d=local(a.sub(c).sub(.5).sub(r.sub(.5).mul(.62)),axis).mul(vec2(1,r.y.mul(.5).add(1.15)))
    const l=length(d).div(fract(r.x.mul(7).add(r.y.mul(13))).mul(.76).add(.62).mul(size)).toVar()
    seam.assign(min(seam,max(l,best)))
    best.assign(min(best,l))
  }
  return {d:best,seam:seam.sub(best)}
}

function shoreRun(p,coarse,medium,t) {
  const at=sin(dot(p,vec2(.061,.043))).mul(2.1).add(sin(dot(p,vec2(-.037,.071)).add(1.3)).mul(1.7),coarse.mul(2.2))
  const u=fract(vec2(t.div(7.3),t.div(11.1)).add(vec2(.159,.111).mul(at),vec2(0,.37))).toVar()
  const run=smoothstep(vec2(0),vec2(.27),u).mul(fade(vec2(.27),vec2(1),u)).toVar()
  const wet=mix(max(run,u.div(.27).oneMinus().mul(.35)),smoothstep(vec2(.3),vec2(1),u).mul(-.65).add(1),step(vec2(.27),u))
  // The ground has faces of metres, so its height alone would draw straight edges.
  const lobe=coarse.sub(.5).mul(.030).add(medium.sub(.5).mul(.030),shoreNoise(p.mul(.67)).sub(.5).mul(.050),shoreNoise(p.mul(2.5).add(9)).sub(.5).mul(.034),-.050).toVar()
  const front=smoothstep(0,.10,u.x).mul(fade(.27,.66,u.x)).toVar()
  return {front,soak:lobe.add(dot(wet,vec2(.085,.050)),.010).toVar(),level:lobe.add(dot(run,vec2(.085,.050))).toVar()}
}

function stoneTone(t) {
  const grey=mix(vec3(.034,.038,.046),vec3(.205,.202,.192),smoothstep(.06,.44,t))
  const warm=mix(grey,vec3(.218,.150,.108),smoothstep(.60,.65,t).mul(fade(.76,.82,t)))
  return mix(warm,vec3(.49,.47,.42),smoothstep(.79,.87,t))
}
function leafTone(t) {
  const soil=mix(vec3(.013,.0095,.0065),vec3(.060,.036,.020),smoothstep(.04,.36,t))
  const dry=mix(mix(soil,vec3(.165,.098,.048),smoothstep(.36,.62,t)),vec3(.270,.185,.092),smoothstep(.62,.80,t))
  return mix(dry,vec3(.110,.150,.036),smoothstep(.84,.90,t))
}
const GRIT=vec3(.262,.203,.142)

function shoreBank(tools,s,o,{q,h,dh,up,steep,clay,cavity}) {
  const {noise,sample,hash}=tools, {dx,dy,pixel,coarse,medium,grain,age,wide}=s
  const hard=smoothstep(.70,1.15,steep).toVar(), wall=smoothstep(1.15,1.65,steep).toVar(), near=fade(.022,.15,pixel).toVar()
  const east=abs(up.x).greaterThan(abs(up.y)), face=(p,z)=>vec2(select(east,p.y,p.x),z.mul(-1.22))
  const uv=face(q,h).toVar(), ax=face(dx,dh.x).toVar(), ay=face(dy,dh.y).toVar(), cut=vec4(0,0,.5,.35).toVar()
  If(near.greaterThan(0),()=>{
    const r=shoreRelief(tools,3,uv,ax,ay,wide)
    cut.assign(mix(vec4(0,0,.5,.35),r,near))
  })
  const dip=h.add(q.x.mul(.030),q.y.mul(-.021),wide.sub(.5).mul(.9),coarse.sub(.5).mul(.10)).toVar()
  const level=dip.mul(.42).add(noise(vec2(dip.mul(.21),uv.x.mul(.013).add(3.5))).mul(.75)), set=floor(level).toVar()
  const r=hash(vec2(set,31)).toVar(), k=hash(vec2(set,77)).toVar()
  const lean=step(.30,k.x).mul(select(r.x.lessThan(.5),-1,1),mix(.18,.46,fract(r.x.mul(2)))).toVar(), gap=mix(.07,.42,r.y.mul(r.y)).toVar()
  const line=h.add(uv.x.mul(lean),coarse.sub(.5).mul(.14)).div(gap).toVar()
  const seen=fade(.30,.90,max(abs(dh.x.add(lean.mul(ax.x))),abs(dh.y.add(lean.mul(ay.x)))).div(gap)).toVar()
  const low=mix(.5,noise(vec2(line,set.mul(7.3))),seen).toVar(), high=mix(.5,noise(vec2(line.add(.45),set.mul(7.3))),seen).toVar()
  const tone=mix(vec3(.232,.206,.174),vec3(.352,.310,.262),smoothstep(.15,.80,low.mul(.55).add(fract(k.y.mul(5)).mul(.45)))).toVar()
  // Now and then a set of grey silt; four metres of it at the south end of the great cliff.
  const slab=fade(-168,-140,q.y).mul(fade(-620,-580,q.x),smoothstep(-.4,.3,abs(h.sub(13.5).sub(wide.sub(.5).mul(3))).negate().add(2)))
  tone.assign(mix(tone,vec3(.150,.146,.138).mul(low.mul(.40).add(.80)),max(step(.82,fract(r.y.mul(9))).mul(.7),slab.mul(.9))))
  // The beds show where the face is steep; dust and slips veil them.
  const veil=smoothstep(.30,.62,wide.mul(.5).add(coarse.mul(.3),noise(vec2(uv.x.mul(.8),h.mul(.12))).mul(.2)))
  const pale=vec3(.345,.301,.250).mul(noise(vec2(uv.x.mul(.9).add(coarse.mul(2)),h.mul(.10))).mul(.20).add(.90))
  tone.assign(mix(tone,pale,hard.oneMinus().mul(.88).add(veil.mul(hard,.34))))
  const weep=wall.mul(smoothstep(.60,.86,noise(vec2(uv.x.mul(.31).add(wide.mul(4)),h.mul(.09))).mul(.62).add(noise(vec2(uv.x.mul(1.9),h.mul(.23))).mul(.38))))
  tone.assign(mix(tone,tone.mul(vec3(1.02,.76,.50)),weep.mul(low.mul(.45).add(.25))))
  const crumb=sample('gritColor',uv.mul(.83),dx.yx.mul(.83),dy.yx.mul(.83)).rgb.div(GRIT)
  tone.mulAssign(mix(vec3(1),crumb,fade(.02,.07,pixel).mul(.42)).mul(mix(1,cut.z.mul(.76).add(.62),wall.mul(.65).add(.35))))
  tone.mulAssign(mix(1,.82,smoothstep(.25,.85,cut.w).mul(wall)))
  // A harder bed stands out as a small ledge with shade below it.
  tone.mulAssign(hard.mul(smoothstep(.04,.42,high.sub(low)),-.40).add(1))
  tone.mulAssign(mix(.70,1.10,smoothstep(.25,.65,cavity)))
  const side=select(east,vec2(0,1),vec2(1,0))
  const tilt=up.mul(cut.y,wall.mul(.35).add(.45)).sub(side.mul(cut.x,wall.mul(.55).add(.28))).add(up.mul(low.sub(high),hard,.95)).toVar()
  const on=smoothstep(mix(.34,.42,near),mix(.60,.52,near),clay.add(age.sub(.5).mul(.42),grain.sub(.5).mul(.22),cut.z.sub(.5).mul(.30))).toVar()
  o.albedo.assign(mix(o.albedo,tone,on))
  o.tilt.assign(mix(o.tilt,tilt.add(o.tilt.mul(.25)),on))
  o.rough.assign(mix(o.rough,.92,on))
}

function shoreWood(tools,s,o,{q:flat,h,dh,up,steep,forest,trail,cavity}) {
  const {sample,detail}=tools, {pixel,coarse,medium,grain,age,wide}=s
  // On a steep bank the map from above would smear the leaves.
  const wall=steep.greaterThan(1), east=abs(up.x).greaterThan(abs(up.y)), face=(p,z)=>select(wall,vec2(select(east,p.y,p.x),z.mul(-1.22)),p).toVar()
  const q=face(flat,h), dx=face(s.dx,dh.x), dy=face(s.dy,dh.y)
  const side=select(wall.and(east),vec2(0,1),vec2(1,0)), rise=select(wall,up.negate(),vec2(0,1))
  const tilted=v=>side.mul(v.x).add(rise.mul(v.y))
  const near=fade(.02,.075,pixel).toVar(), leaf=vec4(0,0,.27,.5).toVar()
  If(near.greaterThan(0),()=>{ leaf.assign(mix(leaf,shoreRelief(tools,2,q,dx,dy,wide),near)) })
  const chips=sample('mulchColor',q.mul(.61),dx.mul(.61),dy.mul(.61)).rgb
  // Many leaves have rotted dark already.
  const shed=smoothstep(.36,.60,medium.mul(.6).add(grain.mul(.4))).mul(.75)
  const ground=mix(leafTone(mix(min(leaf.z,.46),leaf.z,shed).toVar()).mul(leaf.w.mul(.9).add(.55)),chips.mul(vec3(.60,.66,.62)),.38).toVar()
  const moss=smoothstep(.56,.80,coarse.mul(.55).add(medium.mul(.45),grain.sub(.5).mul(.16))).mul(near.mul(-.6,smoothstep(.45,.7,leaf.z)).add(1))
  ground.assign(mix(ground,vec3(.036,.050,.017).mul(grain.mul(.9).add(.6)),moss.mul(.52)))
  ground.mulAssign(mix(.50,1.25,smoothstep(.22,.74,grain.mul(.55).add(medium.mul(.45)))))
  // From afar moss and low plants close over it.
  ground.mulAssign(mix(vec3(1.36,1.40,1.10),vec3(1.09,1.34,.78),smoothstep(.05,.15,pixel)).mul(age.mul(.5).add(.62),mix(.62,1.12,smoothstep(.2,.7,cavity))))
  // Open slopes of the cliff are green with grass and horsetail, not brown.
  const turf=smoothstep(.35,.6,steep).mul(fade(-620,-560,flat.x),smoothstep(.012,.05,pixel))
  ground.assign(mix(ground,vec3(.066,.080,.034).mul(grain.mul(1.1).add(.45),medium.mul(.6).add(.7)),turf.mul(.80)))
  const tilt=tilted(leaf.xy).mul(-.8).toVar(), rough=float(.90).toVar()
  // Beyond the reach of the low plants (shore-woods.js, low) the floor itself takes their place: salmonberry, fern and young maple in
  // rounded masses, light green where they look at the sky. The masses are estimated after an air picture.
  const under=smoothstep(46,74,distance(vec3(flat.x,h,flat.y.negate()),cameraPosition)).toVar()
  If(under.greaterThan(0),()=>{
    const lump=u=>shoreNoise(u.mul(.46)).mul(.50).add(shoreNoise(turn(u).mul(1.17).add(9)).mul(.34),shoreNoise(u.mul(3.3).add(4)).mul(.16))
    const a=lump(q).toVar(), e=.35, bx=lump(q.add(vec2(e,0))).sub(a), by=lump(q.add(vec2(0,e))).sub(a)
    const sort=shoreNoise(flat.mul(.085).add(31)).toVar(), top=smoothstep(.34,.68,a).toVar()
    const green=mix(mix(vec3(.018,.034,.009),vec3(.024,.040,.011),sort),mix(vec3(.066,.104,.022),vec3(.100,.108,.026),smoothstep(.45,.75,sort)),top)
    ground.assign(mix(ground,green,under.mul(.93)))
    tilt.assign(mix(tilt,tilted(vec2(bx,by)).mul(-.95/e).clamp(-.8,.8),under))
  })
  const way=trail.add(grain.sub(.5).mul(.50),medium.sub(.5).mul(.34),leaf.w.sub(.5).mul(near,-.30)).toVar()
  const bare=smoothstep(.43,.64,way).toVar()
  If(bare.greaterThan(0),()=>{
    const uv=q.mul(.74), ux=dx.mul(.74), uy=dy.mul(.74)
    const grit=sample('gritColor',uv,ux,uy).rgb.div(GRIT), fine=detail(2,uv,ux,uy).xy.mul(2).sub(1)
    const strip=mix(vec3(.060,.045,.031),vec3(.158,.124,.090),smoothstep(.25,.8,age.mul(.6).add(grain.mul(.4)))).mul(mix(vec3(1),grit,.75))
    const blown=near.mul(smoothstep(.66,.74,leaf.w.add(fade(.6,1,way).mul(.12))),step(.3,leaf.z)).toVar()
    ground.assign(mix(ground,mix(strip,ground,blown.mul(.9)),bare))
    tilt.assign(mix(tilt,mix(fine.mul(.55),tilt,blown),bare))
    rough.assign(.91)
  })
  // Up close the edge is made of single leaves.
  const on=smoothstep(mix(.36,.455,near),mix(.60,.505,near),forest.add(age.sub(.5).mul(.34),grain.sub(.5).mul(.26),leaf.w.sub(.5).mul(near,.42))).toVar()
  o.albedo.assign(mix(o.albedo,ground,on))
  o.tilt.assign(mix(o.tilt,tilt,on))
  o.rough.assign(mix(o.rough,rough,on))
  o.stone.mulAssign(on.oneMinus())
}

function shoreBed(tools,spot,{q,h,dh,zones,forest,trail,cavity,place,up,steep}) {
  const s={...spot,medium:spot.medium.toVar(),grain:spot.grain.toVar(),age:spot.age.toVar()}
  const {noise,hash,detail,sample}=tools, {dx,dy,pixel,coarse,medium,grain,age,wide}=s
  const uv=turn(q).mul(.57), ux=turn(dx).mul(.57), uy=turn(dy).mul(.57)
  // The mip levels flatten a relief by themselves; these only save the reads
  // where nothing is left of it.
  const fine=fade(.008,.040,pixel).toVar(), feet=fade(.25,3,pixel).toVar(), near=fade(.15,1.2,pixel).toVar()
  const scan=sample('gritColor',uv,ux,uy).rgb.div(GRIT).toVar()
  const grit=back(detail(2,uv,ux,uy).xy.mul(2).sub(1)).toVar(), speck=scan.g.sub(1).toVar()
  const o={albedo:vec3(0).toVar(),rough:float(.93).toVar(),tilt:grit.mul(.34).toVar(),stone:float(0).toVar()}

  const streak=noise(vec2(h.mul(10.5).add(coarse.mul(1.4)),dot(q,vec2(.16,-.11)).add(coarse.mul(3)))).toVar()
  const sand=place.mul(age.mul(.26).add(.80,wide.mul(.16))).toVar()
  sand.mulAssign(mix(vec3(1),vec3(.66,.68,.73),smoothstep(.52,.86,streak).mul(medium.mul(.60).add(.30),fade(1.1,2.2,h))))
  sand.assign(mix(sand,sand.mul(vec3(1.08,1.01,.91)),smoothstep(.45,.8,coarse)))
  sand.mulAssign(mix(vec3(1),scan,fine.mul(.26).add(.16)))

  const loose=smoothstep(.95,1.55,h.add(coarse.sub(.5).mul(.35))).mul(smoothstep(.15,.6,zones.x).mul(-.55).add(1))
  const crowd=smoothstep(.40,.66,noise(q.mul(.107).add(17))).toVar()
  const trod=max(loose.mul(crowd.mul(.45).add(.55)),smoothstep(.10,.45,h).mul(crowd,.42)).mul(fade(.5,.9,forest),smoothstep(.34,.66,steep).mul(-.9).add(1)).toVar()
  // Wheels of the beach tractor on the wide sand of Spanish Banks: pairs of
  // tracks with cross bars in long curves along the beach.
  If(q.x.greaterThan(1930).and(q.x.lessThan(2480),trod.greaterThan(.05)),()=>{
    const along=vec2(.988,-.154), aside=vec2(.154,.988), a=dot(q,along).toVar(), b=dot(q,aside)
    const wa=max(abs(dot(dx,along)),abs(dot(dy,along))), wb=max(abs(dot(dx,aside)),abs(dot(dy,aside))).toVar()
    const lane=vec4(b).sub(vec4(1521,1531,1542,1556)).sub(sin(vec4(a.mul(.021)).add(vec4(0,2.1,4.2,6.3))).mul(6)).sub(sin(vec4(a.mul(.053)).add(vec4(0,4,8,12))).mul(2.2))
    const on=fade(vec4(wb.mul(-.5).add(.18)),vec4(wb.mul(.5).add(.25)),abs(abs(lane).sub(.9))).mul(vec4(.75,1,.65,.85)).toVar()
    const rut=max(max(on.x,on.y),max(on.z,on.w)).div(wb.mul(1.6).add(1)).mul(smoothstep(1930,1965,q.x),fade(2420,2480,q.x),smoothstep(.05,.3,trod)).toVar()
    const round=fract(a.div(.12)).mul(6.283).toVar(), bar=fade(.6,2.2,wa.mul(52.36)).toVar()
    sand.mulAssign(rut.mul(bar.mul(sin(round),.10).add(.19)).oneMinus())
    o.tilt.addAssign(along.mul(cos(round).mul(bar,rut,.22)))
    trod.mulAssign(rut.mul(-.80).add(1))
  })
  // Trodden sand is uneven at every size: the same relief four and nineteen
  // times as large carries on where a single step is less than a pixel.
  const cone=smoothstep(.32,.52,steep).mul(smoothstep(1.7,2.8,h),fade(.2,.5,forest)).toVar()
  const uneven=max(trod,fade(.5,.9,forest).mul(max(fade(.34,.66,steep).mul(.30),cone.mul(.60)))).toVar()
  If(pixel.greaterThan(.012).and(uneven.greaterThan(0)),()=>{
    const open=smoothstep(.012,.06,pixel).mul(uneven).toVar()
    const heap=shoreRelief(tools,0,turn(q).mul(.241),turn(dx).mul(.241),turn(dy).mul(.241),coarse)
    o.tilt.subAssign(back(heap.xy).mul(open,.36))
    sand.mulAssign(clamp(heap.z.sub(.5).mul(1.3),-.24,.13).mul(open).add(1))
    const field=tools.relief(0,q.mul(.0127).add(.4),dx.mul(.0127),dy.mul(.0127)).z
    sand.mulAssign(clamp(field.sub(.5).mul(.9),-.13,.10).mul(open).add(1))
    // Of a rough surface one sees mostly the sides that face the eye.
    o.tilt.addAssign(s.rake.mul(smoothstep(.05,.6,pixel).mul(uneven,.13)))
  })
  // Loose sand that has come down a cliff is dry, pale and grey. What still is
  // damp from the wall lies in tongues with ragged edges, clods on top of it.
  If(cone.greaterThan(0),()=>{
    sand.assign(mix(sand,vec3(1.07,1,.90).mul(dot(sand,vec3(.3,.5,.2))),cone.mul(.50)))
    const lobe=noise(q.mul(.23).add(vec2(h.mul(.11),3))).mul(.62).add(noise(q.mul(.9).add(h.mul(.2))).mul(.38))
    const clod=noise(q.mul(2.9).add(h.mul(.7))).mul(.6).add(noise(q.mul(8.3).add(h.mul(1.9))).mul(.4))
    const lump=smoothstep(.60,.73,clod).mul(fade(.12,.5,pixel),cone).toVar()
    sand.mulAssign(mix(vec3(1),vec3(.81,.79,.75),cone.mul(smoothstep(.46,.66,lobe),.70)).mul(lump.mul(-.13).add(1)))
    o.tilt.addAssign(up.mul(lump,.24))
  })
  // Runnels here and there along the fall line. Their coordinate stays the same
  // down a slope, on a cone too; where the slope bends too much they would close to rings.
  const slide=cone.mul(fade(.30,1.1,s.slip)).toVar()
  If(slide.greaterThan(0),()=>{
    const east=abs(up.x).greaterThan(abs(up.y)), c=s.fall
    const wc=fade(.10,.45,pixel), broad=noise(vec2(c.mul(.62),h.mul(.19))).toVar()
    const run=noise(vec2(c.mul(1.7).add(noise(vec2(h.mul(.7),c.mul(.3))).mul(1.6)),h.mul(.46).add(broad.mul(3)))).toVar()
    const thread=mix(.5,noise(vec2(c.mul(6.1).add(run),h.mul(1.7))),wc).toVar()
    const open=slide.mul(smoothstep(.40,.66,noise(vec2(c.mul(.41).add(7),h.mul(.31)))).mul(.75).add(.25)).toVar()
    sand.mulAssign(mix(1,broad.mul(.16).add(run.mul(.10),thread.mul(.05),.86),open))
    o.tilt.addAssign(select(east,vec2(0,1),vec2(1,0)).mul(run.sub(.5).mul(.24).add(thread.sub(.5).mul(.12,wc)),open))
  })
  If(feet.greaterThan(0).and(trod.greaterThan(0)),()=>{
    const foot=shoreRelief(tools,0,q,dx,dy,wide)
    o.tilt.subAssign(foot.xy.mul(trod,feet,1.05))
    sand.mulAssign(clamp(foot.z.sub(.5).mul(1.5),-.42,.16).mul(trod,feet).add(1))
    const gate=zones.z.mul(age.mul(.65).add(.35),smoothstep(.9,1.5,h)).mul(-.62).add(1.02).toVar()
    const chip=smoothstep(gate.sub(.05),gate.add(.05),foot.w).mul(feet).toVar()
    const bark=select(fract(foot.w.mul(19)).lessThan(.62),vec3(.052,.036,.024),vec3(.25,.215,.165))
    sand.assign(mix(sand,bark.mul(grain.mul(.4).add(.8)),chip.mul(.92)))
    o.tilt.assign(mix(o.tilt,o.tilt.mul(.6),chip))
  })
  const ripple=fade(.03,.25,pixel).mul(zones.x.mul(-.8).add(1),fade(.15,.75,h.add(medium.sub(.5).mul(.5))))
    .mul(smoothstep(.34,.62,medium.mul(.55).add(coarse.mul(.45))),trod.mul(-.7).add(1)).toVar()
  If(ripple.greaterThan(0),()=>{
    const bend=noise(q.mul(2.3).add(9)).toVar()
    ripple.mulAssign(bend.mul(1.1).add(.30))
    const rx=vec4(1,.7071,0,-.7071), ry=vec4(0,.7071,1,.7071)
    const w=rx.mul(up.x).add(ry.mul(up.y)).pow2().pow2().pow2().toVar()
    const ph=rx.mul(q.x).add(ry.mul(q.y)).mul(78).add(medium.mul(6.5),bend.mul(7.5),grain.mul(1.1)).add(vec4(0,1.7,3.1,4.4)).toVar()
    // Each train of ripples lasts as long as its own crests can be told apart.
    const run=max(abs(rx.mul(dx.x).add(ry.mul(dx.y))),abs(rx.mul(dy.x).add(ry.mul(dy.y)))).mul(78)
    const m=w.div(dot(w,vec4(1))).mul(fade(vec4(1),vec4(2.8),run)).toVar(), c=sin(ph).mul(m).toVar()
    o.tilt.addAssign(vec2(dot(c,rx),dot(c,ry)).mul(ripple,.30))
    sand.mulAssign(dot(cos(ph),m).mul(ripple,.13).add(1))
  })
  o.albedo.assign(sand)

  // The sea sorts the stones along the beach: gravel here, cobbles there, most
  // of the time big ones that lie in small ones, and bare places.
  const sort=noise(vec2(h.mul(1.9).add(coarse.mul(1.1)),q.x.mul(.031).add(q.y.mul(.047),4))).mul(.72).add(noise(q.mul(.17).add(31)).mul(.28)).toVar()
  const large=smoothstep(.34,.66,sort.add(grain.sub(.5).mul(.22))).toVar()
  // From .9 on the shingle is closed from the logs to the water.
  const closed=smoothstep(.76,.92,zones.x).toVar()
  const open=mix(smoothstep(.32,.56,noise(q.mul(.071).add(53)).mul(.55).add(streak.mul(.45))),1,closed)
  const cobble=zones.x.mul(open.mul(.56).add(.26)).add(age.sub(.5).mul(.44).add(medium.sub(.5).mul(.30),grain.sub(.5).mul(.20)).mul(closed.mul(-.45).add(1)))
  const share=min(cobble,cobble.mul(.24).add(.50)).mul(fade(.3,.6,forest),slide.mul(-.85).add(1)).toVar()
  const gravel=clamp(zones.x.mul(1.2).add(smoothstep(.60,.86,age.add(streak.sub(.5).mul(.18))).mul(.50)),0,1)
    .mul(fade(.2,.5,zones.y),fade(.2,.5,forest),slide.mul(-.70).add(1)).toVar()
  If(pixel.lessThan(.028),()=>{
    const a=q.div(.113), cell=floor(a), r=hash(cell.add(7)).toVar(), k=hash(cell.add(91)).toVar()
    If(r.x.lessThan(gravel.mul(.60).add(.020).mul(smoothstep(.40,.62,grain.mul(.4).add(medium.mul(.6),gravel.mul(.35))))),()=>{
      const R=mix(.08,.30,k.x.pow2()).toVar(), axis=spin(k.y.mul(6.283)).toVar()
      const l=local(fract(a).sub(.5).sub(vec2(r.y,fract(r.x.mul(37))).sub(.5).mul(R.mul(-2.2).add(1))).div(R),axis).mul(vec2(1,1.45)).toVar()
      const e=length(l).toVar(), soft=clamp(pixel.div(R.mul(.113)),.08,.9)
      const on=fade(soft.oneMinus(),soft.add(1),e).mul(fade(.018,.028,pixel)).toVar()
      o.albedo.mulAssign(fade(1,1.7,e).mul(on.oneMinus(),-.42).add(1))
      o.albedo.assign(mix(o.albedo,stoneTone(fract(k.y.mul(7.3))).mul(r.y.mul(.36).add(.82,speck.mul(.25))),on))
      o.tilt.assign(mix(o.tilt,world(l,axis).mul(.62).add(grit.mul(.12)),on))
      o.rough.assign(mix(o.rough,.72,on))
      o.stone.assign(on)
    })
  })
  If(share.greaterThan(.04),()=>{
    // The height channel holds the rank of a point: above 1-w lies a share w.
    const cover=min(share.mul(share,1.5),.84).mul(smoothstep(.03,.30,zones.x).mul(.70).add(.30)).toVar(), none=vec4(0,0,.40,.45), r=none.toVar(), on=float(cover).toVar()
    If(near.greaterThan(0),()=>{
      const k=mobile ? 2 : 2.9
      r.assign(shoreRelief(tools,1,q.mul(k),dx.mul(k),dy.mul(k),wide))
      const gate=cover.mul(-1.02,mobile ? 1 : large.mul(-.40).add(1)).add(1.02).toVar(), soft=pixel.mul(.8*k).add(.035)
      const stone=smoothstep(gate.sub(soft),gate.add(soft),r.w).toVar(), foot=smoothstep(gate.sub(.16),gate,r.w).mul(stone.oneMinus()).toVar()
      if (!mobile) If(large.greaterThan(.02),()=>{
        // The big ones, on a map turned against the first.
        const c=shoreRelief(tools,1,turn(q).mul(1.13),turn(dx).mul(1.13),turn(dy).mul(1.13),coarse)
        const gate=cover.mul(large,-.86).add(1.03).toVar(), soft=pixel.mul(.9).add(.03)
        const over=smoothstep(gate.sub(soft),gate.add(soft),c.w).toVar(), below=smoothstep(gate.sub(.20),gate,c.w).mul(over.oneMinus()).toVar()
        r.assign(mix(vec4(r.xyz,r.w.mul(below.mul(-.55).add(1))),vec4(back(c.xy),c.zw),over))
        foot.assign(max(foot,below))
        stone.assign(max(stone,over))
      })
      on.assign(mix(on,stone,near))
      // Grit instead of plain sand between them, shade and damp round each foot.
      o.albedo.assign(mix(o.albedo,stoneTone(r.z.mul(.55)).mul(grain.mul(.5).add(.70)),near.mul(on.oneMinus(),smoothstep(.16,.52,share),.72)))
      o.albedo.mulAssign(near.mul(foot,on.oneMinus()).mul(-.38).add(1))
      r.assign(mix(none,r,near))
    })
    const rock=mix(vec3(.150,.146,.137),stoneTone(r.z),near).mul(age.mul(.44).add(.74,wide.mul(.12),speck.mul(.30))).toVar()
    rock.mulAssign(mix(1,smoothstep(.05,.75,r.w).mul(.68).add(.40),near))
    rock.assign(mix(rock,rock.mul(.58).add(vec3(.098,.092,.080)),smoothstep(.8,1.9,h).mul(.90)))
    const barnacle=smoothstep(.60,.80,grain.add(speck.mul(.35))).mul(smoothstep(-.15,.25,h),fade(.75,1.15,h),smoothstep(.35,.6,r.w))
    rock.assign(mix(rock,vec3(.36,.35,.31),barnacle.mul(.55)))
    const slime=fade(-.25,.60,h.add(medium.sub(.5).mul(.7)))
    rock.assign(mix(rock,mix(vec3(.056,.056,.030),vec3(.110,.150,.036),smoothstep(.58,.84,age).mul(smoothstep(-.4,.1,h))),slime.mul(medium.mul(.62).add(.22))))
    o.albedo.assign(mix(o.albedo,rock,on))
    o.tilt.assign(mix(o.tilt,r.xy.mul(-.95).add(grit.mul(.10)),on))
    o.rough.assign(mix(o.rough,.78,on))
    o.stone.assign(max(o.stone,on))
  })
  If(steep.greaterThan(.75).and(zones.y.add(forest).greaterThan(.02)),()=>{
    const face=vec2(select(abs(up.x).greaterThan(abs(up.y)),q.y,q.x),h.mul(-1.22)).toVar(), wall=smoothstep(.75,1.25,steep).toVar()
    medium.assign(mix(medium,noise(face.mul(1.153).add(5)),wall))
    grain.assign(mix(grain,mix(.5,noise(face.mul(9.481)),fade(.035,.22,pixel)),wall))
    age.assign(coarse.mul(.60).add(medium.mul(.40)))
  })
  If(zones.y.greaterThan(.02),()=>{ shoreBank(tools,s,o,{q,h,dh,up,steep,clay:zones.y,cavity}) })
  If(forest.greaterThan(.02),()=>{
    shoreWood(tools,s,o,{q,h,dh,up,steep,forest:max(forest,trail.mul(.9)).toVar(),trail,cavity})
  })
  return o
}

function shoreWrack({sample},{dx,dy,pixel,coarse,medium,grain,age},q,h,litter) {
  const swing=sin(dot(q,vec2(.043,.029))).mul(.11).add(coarse.sub(.5).mul(.20),medium.sub(.5).mul(.09)).toVar()
  const last=fade(0,coarse.mul(.07).add(.075),abs(h.sub(TIDE.wrack).sub(swing).sub(grain.sub(.5).mul(.03))))
  const storm=fade(0,.15,abs(h.sub(TIDE.storm).sub(swing.mul(1.3))))
  const ebb=h.sub(.22).mul(6.5).add(coarse.mul(.55),medium.mul(.42),grain.mul(.10)).toVar(), line=abs(fract(ebb).sub(.5))
  const thin=fade(.01,.10,line).mul(smoothstep(.2,.35,h),fade(1.05,1.3,h),step(.35,fract(floor(ebb).mul(.618))),fade(.015,.09,pixel))
  const amount=max(max(last.mul(age.mul(.62).add(.40)),storm.mul(age.mul(.75).add(.10))),thin.mul(age.mul(.50).add(.12))).mul(litter).toVar()
  const albedo=vec3(.05).toVar(), tilt=vec2(0).toVar(), cover=float(0).toVar()
  If(amount.greaterThan(.02),()=>{
    const uv=q.mul(1.07), ux=dx.mul(1.07), uy=dy.mul(1.07)
    const chips=sample('mulchColor',uv,ux,uy).rgb.toVar(), fibre=sample('mulchDetail',uv,ux,uy).rgb
    const scrap=mix(smoothstep(.045,.225,chips.r),.5,smoothstep(.02,.10,pixel))
    const field=scrap.mul(.52).add(grain.mul(.30),medium.mul(.18)), gate=amount.mul(-.80).add(1.02).toVar()
    const dry=smoothstep(TIDE.wrack-.1,TIDE.storm,h)
    cover.assign(smoothstep(gate.sub(.05),gate.add(.09),field).mul(.92))
    albedo.assign(mix(chips.mul(vec3(.34,.44,.40)).add(vec3(.006,.007,.003)),chips.mul(vec3(.80,1,1.25)),dry.mul(smoothstep(.35,.75,grain))))
    tilt.assign(fibre.xy.mul(2).sub(1).mul(.95))
  })
  return {albedo,tilt,cover}
}

// A coordinate that stays the same down a slope or a cone, and how much it still
// changes on a metre of the way down. Derivatives must not stand in a branch, so
// gpu-ground.js asks for this ahead and hands it to shoreFinish as way.
export function shoreWay({p,dx,dy},h,slope) {
  const steep=length(slope).toVar(), up=slope.div(max(steep,1e-5)).toVar()
  const at=p.sub(up.mul(h.sub(5).div(max(steep,.5)))), fall=select(abs(up.x).greaterThan(abs(up.y)),at.y,at.x).toVar()
  const dc=vec2(dFdx(fall),dFdy(fall)).toVar(), area=dx.x.mul(dy.y).sub(dx.y.mul(dy.x))
  const slip=abs(dot(vec2(dc.x.mul(dy.y).sub(dc.y.mul(dx.y)),dc.y.mul(dx.x).sub(dc.x.mul(dy.x))),up)).div(max(abs(area),1e-9)).toVar()
  return {fall,slip}
}

// surface: as seaSurface plus grain, age. h: height of the bed over the sea,
// dh its screen derivatives, slope its gradient. zones: cobble, clay, litter.
// view: eye minus point (east, north, up). out: vars color, rough, slope
// (tilt), foam, water.
export function shoreFinish(tools,surface,{h,dh,slope,zones,forest,trail:mark,cavity,place,view,way},out) {
  const {p,pixel,coarse,medium,grain,age,t}=surface
  // A negative trail marks the water of the creek: no tide and no waves there.
  const trail=max(mark,0).toVar(), brook=max(mark.negate(),0).toVar(), still=brook.oneMinus().toVar(), dark=fade(.05,.15,haze.g).toVar()
  const steep=length(slope).toVar()
  const up=select(steep.greaterThan(1e-5),slope.div(max(steep,1e-5)),vec2(0,1)).toVar()
  const {front,soak,level}=shoreRun(p,coarse,medium,t)
  level.mulAssign(still); front.mulAssign(still)
  const depth=level.sub(h).toVar(), blur=max(.0012,pixel.mul(steep,.75)).toVar()
  const water=smoothstep(blur.negate(),blur,depth).toVar()
  depth.assign(max(depth,0))
  const foam=float(0).toVar(), s={...surface,wide:tools.noise(p.mul(.043).add(vec2(11.3,4.7))).toVar(),rake:normalize(view.xy.add(1e-4)).toVar(),...way}

  const eye=normalize(view).toVar()
  const down=sqrt(eye.z.pow2().oneMinus().div(1.77).oneMinus()).toVar()
  const bent=eye.xy.mul(depth.div(down.mul(1.33)))
  const reach=smoothstep(.04,1.3,depth).toVar()
  // Every wave stirs up the mud of the river. Close to the sand the water is
  // milky and one does not see the bed at half a metre.
  const clear=seaSilt(p).toVar(), muddy=smoothstep(.16,.42,clear).mul(.4).add(.6).toVar(), stir=fade(.10,1.25,depth).mul(muddy,still).toVar()
  const silt=mix(clear,1,fade(.2,2.8,depth).mul(muddy)).toVar(), body=vec3(0).toVar(), waves=vec2(0).toVar(), gloss=float(.1).toVar()
  If(water.greaterThan(0),()=>{
    const sea=seaSurface(tools,surface,silt,view.xy.div(max(view.z,.05)),reach)
    body.assign(sea.body); waves.assign(sea.tilt); gloss.assign(sea.rough)
    body.assign(mix(body,vec3(.150,.158,.108).mul(coarse.mul(.28).add(.86)),stir.mul(.92)))
    const mean=max(h.negate(),0).add(.02).toVar(), root=sqrt(mean).toVar()
    const phase=root.mul(27).add(t.mul(2.9),coarse.mul(1.7),medium.mul(1.3),sin(dot(p,vec2(.31,-.23))).mul(.9)).toVar()
    const number=steep.mul(13.5).div(root)
    const shoal=smoothstep(0,.09,mean).mul(fade(.45,1.4,mean),fade(.3,1.6,pixel.mul(number)),smoothstep(.006,.05,steep)).mul(still)
    waves.subAssign(up.mul(sin(phase).add(sin(phase.mul(2)).mul(.6))).mul(shoal,age.mul(age,.17).add(.02)))
    const crest=cos(phase.sub(.5)).mul(.5).add(.5)
    foam.assign(crest.pow(6).mul(smoothstep(.03,.07,mean),fade(.13,.30,mean),smoothstep(.42,.70,age),fade(.10,.5,pixel)))
    // Breakers: three or four lines behind each other, steep in front and
    // fraying out behind, each torn in its own places.
    const roll=root.mul(6.5).add(t.mul(.17),coarse.mul(.35),tools.noise(p.mul(.043).add(vec2(3.7,8.1))).mul(1.6),tools.noise(p.mul(.31).add(2)).mul(.34),grain.mul(.03)).toVar(), row=floor(roll).toVar(), behind=roll.sub(row).toVar()
    const torn=smoothstep(.34,.62,tools.noise(p.mul(.085).add(vec2(3.7,1.9).mul(row))).mul(.72).add(tools.noise(p.mul(.41).add(vec2(1.3,5.1).mul(row))).mul(.28))).toVar()
    foam.assign(max(foam,smoothstep(0,.05,behind).mul(exp(behind.mul(-5.5)),torn,smoothstep(.03,.10,mean),fade(.34,.62,mean),1.25)))
    waves.subAssign(up.mul(fade(0,.14,abs(behind.sub(.03))).mul(torn,.16,smoothstep(.04,.12,mean)).mul(fade(.4,.7,mean),smoothstep(.004,.03,steep),still)))
    // From high up the torn lines run together to one soft pale band.
    const high=smoothstep(.05,.13,pixel).toVar()
    If(high.greaterThan(0),()=>{
      const wisps=tools.noise(p.mul(.17).add(vec2(t.mul(.02),5))).mul(.55).add(tools.noise(p.mul(.63).add(7)).mul(.45)).toVar()
      const band=smoothstep(0,.05,mean).mul(fade(.10,.52,mean.add(wisps.sub(.5).mul(.34)))).mul(wisps.mul(.75).add(.12)).mul(.62)
      foam.assign(mix(foam,foam.mul(.42).add(band),high))
    })
    foam.mulAssign(still)
    If(brook.greaterThan(0),()=>{
      // Dark clear water that slides over stones towards the sea.
      const flow=vec2(.42,.907), over=vec2(-.907,.42), a=dot(p,flow).toVar(), c=dot(p,over).toVar()
      body.assign(mix(body,vec3(.040,.047,.040),brook))
      const curl=tools.noise(vec2(a.mul(4.1).sub(t.mul(1.9)),c.mul(9).add(3))).mul(.56).add(tools.noise(vec2(a.mul(5).sub(c.mul(7.3),t.mul(2.6)),c.mul(7.9).add(a.mul(3.1)))).mul(.44)).toVar(), fine=fade(.006,.03,pixel)
      waves.assign(mix(waves,over.mul(tools.noise(vec2(a.mul(1.7).sub(t.mul(.55)),c.mul(7))).sub(.5).mul(.46)
        .add(tools.noise(vec2(a.mul(13).sub(t.mul(3.6)),c.mul(23))).sub(.5).mul(fine,.34))).add(flow.mul(curl.sub(.5).mul(.42))),brook))
      waves.mulAssign(brook.mul(smoothstep(.003,.030,pixel),-.78).add(1))
      // White water stands where the bed is rough, and flickers.
      foam.assign(max(foam,brook.mul(.62,smoothstep(.60,.80,tools.noise(vec2(a.mul(.8).add(9),c.mul(2.3))))
        .mul(smoothstep(.46,.72,curl.mul(.55).add(tools.noise(vec2(a.mul(21).sub(t.mul(5.2)),c.mul(17))).mul(.45)))))))
      // The edge runs out between the pebbles.
      water.mulAssign(mix(1,smoothstep(.004,.050,depth.add(grain.sub(.5).mul(.055),medium.sub(.5).mul(.030))),brook))
    })
  })

  const bed=vec3(body).toVar(), bedRough=float(.9).toVar(), bedTilt=vec2(0).toVar()
  const through=exp(seaLoss(silt).mul(brook.mul(2).add(1)).add(vec3(2.5,2.3,3.0).mul(stir)).mul(depth).mul(float(.5).div(down).add(.5)).negate()).mul(fade(2.2,3.4,depth)).toVar() // no bed where its sheet ends, or its rim shows
  If(depth.lessThanEqual(0).or(through.g.greaterThan(.015)),()=>{
    const q=p.sub(bent).add(waves.mul(depth,.45)).toVar()
    const ground=shoreBed(tools,s,{q,h,dh,zones,forest,trail,cavity,place,up,steep}), stone=ground.stone
    bed.assign(ground.albedo); bedRough.assign(ground.rough); bedTilt.assign(ground.tilt)
    bed.divAssign(dot(bedTilt,bedTilt).mul(.20).add(1))
    If(h.greaterThan(.15).and(h.lessThan(2.6)),()=>{
      const {albedo,tilt,cover}=shoreWrack(tools,s,q,h,zones.z)
      bed.assign(mix(bed,albedo,cover))
      bedTilt.assign(mix(bedTilt,tilt,cover))
      bedRough.assign(mix(bedRough,.90,cover))
    })
    const edge=h.add(age.sub(.5).mul(.26),grain.sub(.5).mul(.04)).toVar()
    const pool=fade(.25,.60,h).mul(fade(.10,.30,steep),smoothstep(.2,.6,zones.x).mul(-.8).add(1),smoothstep(.62,.70,coarse.mul(-.62).add(1,medium.mul(-.38),grain.sub(.5).mul(.05)))).toVar()
    const film=max(fade(soak.sub(.012),soak.add(.030),h),pool.mul(stone.mul(-.8).add(1))).toVar()
    const sat=fade(TIDE.soaked*.35,TIDE.soaked*2.2,edge).toVar()
    const damp=fade(TIDE.damp*.42,TIDE.damp*1.18,edge.add(stone.mul(.12))).toVar()
    // The banks of the creek are wet from its water.
    const seep=trail.mul(step(.02,forest).oneMinus()).toVar()
    // It lies between pebbles and in the tracks of the water, never as one mirror.
    const gleam=sat.mul(min(seep.mul(2),1).mul(-.75).add(1)).toVar()
    damp.assign(max(damp,seep)); sat.assign(max(sat,smoothstep(.55,.95,seep)))
    bed.mulAssign(mix(vec3(1),vec3(.565,.57,.54),damp))
    bed.mulAssign(mix(vec3(1),vec3(.67,.70,.67),max(sat,pool)))
    bedRough.assign(mix(bedRough,bedRough.mul(.80),damp))
    bedRough.assign(mix(bedRough,stone.mul(.12).add(.36),gleam))
    bedRough.assign(mix(bedRough,stone.mul(.10).add(.20),film))
    bedTilt.mulAssign(sat.mul(stone.oneMinus(),-.35).add(1,film.mul(stone.mul(-.7).add(1),-.62)))
    const sunk=smoothstep(.02,.5,depth).toVar()
    bed.mulAssign(mix(vec3(1),vec3(.74,.80,.66),sunk))
    bed.mulAssign(clamp(dot(bedTilt,vec2(-.6,-.8)),-1,1).mul(smoothstep(0,.05,depth),.55).add(1))
    if (mobile) return
    const clear=sunk.mul(fade(.010,.050,pixel)).toVar()
    If(clear.greaterThan(0),()=>{
      const c=q.mul(3.1).add(waves.mul(1.6)).toVar()
      c.addAssign(vec2(sin(c.y.mul(1.31).add(t.mul(.5),medium.mul(4))),sin(c.x.mul(1.13).add(t.mul(-.4),coarse.mul(5)))).mul(.62))
      c.addAssign(vec2(sin(c.y.mul(3.7).sub(t.mul(.8))),sin(c.x.mul(3.3).add(t.mul(.7)))).mul(.24))
      const net=shoreLight(tools,c,t).mul(smoothstep(.15,.75,grain))
      bed.mulAssign(net.mul(.70).sub(.12).mul(silt.negate().add(1.05),clear,fade(.8,2.4,depth)).add(1))
    })
  })

  const lace=fade(.035,.10,pixel).toVar()
  const strip=fade(.004,blur.add(.024),depth).mul(water,front,smoothstep(.36,.60,age.add(grain.sub(.5).mul(.35)))).toVar()
  const wake=water.mul(fade(.02,.085,depth),front.mul(.75).add(.25))
    .add(water.oneMinus().mul(fade(0,.05,h.sub(level)),step(h,soak),.5)).toVar()
  const net=float(.35).toVar()
  If(lace.greaterThan(0).and(foam.add(wake).greaterThan(.01)),()=>{
    const {d,seam}=shoreCell(tools,p.div(.045).add(vec2(medium,coarse).mul(3.6),vec2(grain,grain.negate()).mul(.6),up.mul(level,14)),float(.62))
    // The threads are made of bubbles and break into them as they age.
    const near=fade(.004,.014,pixel).toVar(), bead=float(.55).toVar()
    If(near.greaterThan(0),()=>{ bead.assign(mix(.55,fade(.35,.95,shoreCell(tools,p.div(.011).add(vec2(coarse,medium).mul(5)),float(.8)).d),near)) })
    const web=max(smoothstep(.70,1.06,d).mul(bead.mul(.70).add(.30)),fade(.01,.10,seam).mul(bead,.30))
    net.assign(mix(net,web.mul(smoothstep(.38,.86,front.mul(.20).add(grain.mul(.7),age.mul(.3))),.72),lace))
  })
  strip.mulAssign(mix(.55,smoothstep(.20,.60,grain.sub(.3).mul(.3).add(net)).mul(.70).add(.30),lace))
  foam.assign(clamp(max(strip,max(foam.mul(net.mul(.9).add(.35)),
    wake.mul(net,smoothstep(.46,.82,age.add(medium.sub(.5).mul(.3))),.55))),0,1))

  const skin=smoothstep(0,.02,depth).toVar()
  out.color.assign(mix(mix(bed,mix(body,bed,through),water),vec3(.72,.70,.64),foam.mul(dark.mul(-.28).add(.92))).mul(mix(vec3(1),vec3(1,.955,1.03),dark)))
  out.rough.assign(mix(mix(bedRough,mix(.09,gloss,reach),water.mul(skin.mul(.65).add(.35))),.62,foam))
  out.slope.assign(mix(bedTilt,mix(bedTilt.mul(.25),waves,skin),water))
  out.water.assign(water.mul(foam.oneMinus()))
  out.foam.assign(foam)
}
