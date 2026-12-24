// outer-skins.js for the node renderers. Keep them together, line by line.
import {
  Fn, If, cos, cross, dFdx, dFdy, dot, float, floor, fract, int, mat3, max, min, mix, mod, normalize, select,
  sin, smoothstep, step, vec2, vec3, vec4,
} from 'three/tsl'

const less=(a,b,v)=>smoothstep(a,b,v).oneMinus()
// Two independent values in 0..1 for a cell.
export const hash=Fn(([a])=>{
  const p=fract(mod(a,vec2(1021,1019)).xyx.mul(vec3(.1031,.1030,.0973))).toVar()
  p.addAssign(dot(p,p.yzx.add(33.33)))
  return fract(p.xx.add(p.yz).mul(p.zy))
}).setLayout({name:'skinHash',type:'vec2',inputs:[{name:'a',type:'vec2'}]})
export const noise=Fn(([p])=>{
  const i=floor(p).toVar(), f=p.sub(i).toVar()
  f.assign(f.mul(f).mul(f.mul(-2).add(3)))
  return mix(mix(hash(i),hash(i.add(vec2(1,0))),f.x),mix(hash(i.add(vec2(0,1))),hash(i.add(1)),f.x),f.y)
}).setLayout({name:'skinNoise',type:'vec2',inputs:[{name:'p',type:'vec2'}]})
// Brick from close by: shade of the fired face, how far its edges are worn.
export const brickFace=Fn(([st,near])=>{
  const face=vec3(1,0,0).toVar()
  If(near.greaterThan(.01),()=>{
    const worn=noise(st.mul(64)).toVar(), sand=noise(st.mul(vec2(230,310))).toVar(), burnt=noise(st.mul(vec2(11,17))).x
    face.assign(vec3(sand.x.mul(.26).add(worn.x.mul(.22)).add(smoothstep(.80,.92,sand.y).mul(-.22)).add(burnt.mul(.16)).sub(.32).mul(near).add(1),worn.sub(.5).mul(.0042).mul(near)))
  })
  return face
}).setLayout({name:'brickFace',type:'vec3',inputs:[{name:'st',type:'vec2'},{name:'near',type:'float'}]})
const band=Fn(([y,a,b,r,pitch])=>{
  const cover=min(y.add(r),b).sub(max(y.sub(r),a)).div(r.mul(2)).clamp(0,1)
  return mix(b.sub(a).div(pitch),cover,less(.3,.75,r.mul(2).div(pitch)))
}).setLayout({name:'skinBand',type:'float',inputs:['y','a','b','r','pitch'].map(name=>({name,type:'float'}))})
const stones=Fn(([p])=>{
  const c=floor(p).toVar(), f=p.sub(c).toVar(), way=vec2(0).toVar(), cell=c.toVar(), first=float(9).toVar(), second=float(9).toVar()
  for (let k=0;k<9;k++) {
    const o=vec2(k%3-1,Math.floor(k/3)-1), n=c.add(o).toVar()
    const v=o.add(.14).add(hash(n).mul(.72)).sub(f).toVar(), d=dot(v,v).toVar()
    If(d.lessThan(first),()=>{
      second.assign(first)
      first.assign(d)
      way.assign(v)
      cell.assign(n)
    }).Else(()=>{second.assign(min(second,d))})
  }
  return vec4(way,second.sqrt().sub(first.sqrt()),hash(cell.add(7.3)).x)
}).setLayout({name:'skinStone',type:'vec4',inputs:[{name:'p',type:'vec2'}]})

// The way along the courses.
const along=N=>select(dot(N.xz,N.xz).lessThan(.0004),vec3(1,0,0),normalize(vec3(N.z,.00001,N.x.negate())))

// By pattern, 0 to 7 on walls, 8 three-tab, 9 laminated, 10 shake, 11 flat
// tile, 12 barrel tile, 13 standing seam, 14 to 17 blocks: course height, width of a piece, how
// uneven the widths are, shift from course to course; half width of the joint,
// how dark the joint, the course line, how different the pieces; line, foot.
const siding=[.20,3.66,0,7,.0015,.5,.56,.055,.015,.005], plain=[.20,3.66,0,7,0,0,0,0,.015,.005]
const rows={
  0:[.114,3.66,0,7,.0015,.5,.56,.055,.011,.005], 2:[.145,.135,.62,9,.0022,.55,.56,.30,.010,.021], 3:[9,.305,0,0,0,0,0,.16,.015,.005],
  4:plain, 5:plain, 6:plain, 7:plain, 8:[.143,.305,0,.08,.004,.5,.50,.15,.005,.005], 9:[.143,.21,.8,9,.003,.45,.50,.10,.008,.005],
  10:[.235,.165,.75,9,.005,.60,.52,.42,.022,.034], 11:[.33,.315,0,0,.004,.55,.58,.13,.020,.005],
  12:[.36,.245,0,0,0,0,.50,.24,.024,.005], 13:[9,.42,0,0,0,0,0,.05,.015,.005],
  14:[.203,.406,0,0,.005,.40,.36,.13,.010,.005], 15:[.60,1.20,0,0,.003,.42,.42,.07,.006,.005],
  16:[.203,.406,0,0,.004,.24,.22,.06,.008,.005], 17:[.15,.15,0,0,.0025,-.5,-.5,.12,.005,.005],
}

// Columns: the colour, the turn of the normal, then roughness and metal.
const pattern=Fn(([kind,look,P,dx,dy,N,base])=>{
  const T=along(N).toVar(), B=cross(N,T).toVar()
  const st=vec2(dot(T,P),dot(B,P)).toVar()
  const r=vec2(dot(T,dx),dot(B,dx)).abs().add(vec2(dot(T,dy),dot(B,dy)).abs()).mul(.5).add(.0002).toVar()
  const pixel=max(r.x,r.y).toVar(), fine=less(.002,.009,pixel).toVar()
  const rough=float(.84).toVar(), metal=float(0).toVar(), colour=base.toVar()
  const blocks=kind.equal(int(13)).and(look.greaterThan(int(3))).toVar(), wall=kind.equal(int(12)).or(blocks).toVar(), asphalt=kind.equal(int(13)).toVar()
  const what=select(blocks,look.add(int(10)),select(wall,look,select(asphalt,look.bitAnd(int(1)).add(int(8)),look.bitAnd(int(3)).add(int(10))))).toVar()
  const old=select(wall,0,select(asphalt,select(look.greaterThan(int(1)),1,0),select(look.greaterThan(int(3)),1,0))).toVar()
  const is=n=>what.equal(int(n)), below=n=>what.lessThan(int(n))

  const grid=vec4(...siding.slice(0,4)).toVar(), dark=vec4(...siding.slice(4,8)).toVar(), hem=vec2(...siding.slice(8)).toVar()
  let chain
  for (const [n,row] of Object.entries(rows)) {
    const set=()=>{
      grid.assign(vec4(...row.slice(0,4)))
      dark.assign(vec4(...row.slice(4,8)))
      hem.assign(vec2(...row.slice(8)))
    }
    chain=chain ? chain.ElseIf(is(n),set) : If(is(n),set)
  }
  const lap=hem.x, upright=is(3).or(is(13)).toVar()
  const row=select(upright,0,floor(st.y.div(grid.x))).toVar(), y=st.y.sub(row.mul(grid.x)).toVar()
  const uneven=select(is(3),sin(st.x.mul(1.7)).mul(.030).add(sin(st.x.mul(4.1).add(2)).mul(.012)),0)
  const x=st.x.add(uneven).div(grid.y).add(grid.w.mul(hash(vec2(row,3)).x),select(is(8).or(is(11)).or(blocks.and(below(17))),mod(row,2).mul(.5),0)).toVar()
  const i=floor(x).toVar(), f=x.sub(i).toVar()
  const shift=n=>grid.z.mul(hash(vec2(n,row)).y.sub(.5))
  const from=shift(i).toVar(), to=shift(i.add(1)).add(1).toVar(), before=f.lessThan(from).toVar(), after=f.greaterThan(to).toVar()
  const next=shift(select(before,i.sub(1),i.add(2))).toVar()
  const left=select(before,f.add(1).sub(next),select(after,f.sub(to),f.sub(from)))
  const right=select(before,from.sub(f),select(after,next.add(2).sub(f),to.sub(f)))
  const gap=min(left,right).mul(grid.y).toVar(), resolved=less(.28,.75,r.x.div(grid.y)).toVar()
  i.addAssign(select(before,-1,select(after,1,0)))
  const own=hash(vec2(i,row.add(11))).toVar(), other=hash(vec2(i,row.add(23))).x
  const foot=hem.y.mul(select(is(2).or(is(10)),other,1))
  const top=dark.z.mul(band(y,grid.x.sub(lap),grid.x,r.y,grid.x)).toVar(), low=band(y,0,foot,r.y,grid.x).toVar()
  const joint=dark.y.mul(less(dark.x.sub(r.x),dark.x.add(r.x),gap),min(1,dark.x.mul(2).div(r.x))).toVar()
  const shade=dark.w.mul(own.x.sub(.5),select(below(2),1,resolved)).add(1).toVar(), seam=max(top,joint).toVar()

  const broad=noise(st.mul(.43).add(vec2(5,11))).toVar(), half=noise(st.mul(1.25).add(vec2(31.5,48.9))).toVar()
  const cloud=broad.x.mul(.51).add(half.x.mul(.37),.06).toVar()
  const run=noise(st.mul(select(wall,vec2(2.1,.21),vec2(1.4,.13)))).toVar()
  const spots=noise(st.mul(select(wall,vec2(11.3,.62),vec2(5.7)))).toVar()
  shade.mulAssign(select(wall,smoothstep(.42,.80,run.x).mul(smoothstep(.34,.86,spots.x),select(is(6),-.11,-.19)).add(1).mul(cloud.mul(.20).add(.88)),1))

  const at=st.mul(140).toVar(), by=st.mul(23).toVar(), grit=vec2(0).toVar(), rub=vec2(0).toVar(), slope=vec2(0).toVar()
  const ga=float(0).toVar(), ma=float(0).toVar(), tint=vec3(1).toVar()
  If(below(3),()=>{
    at.assign(st.mul(select(is(2),vec2(150,11),vec2(9,140))))
    ga.assign(fine.mul(.10))
    shade.mulAssign(select(is(2),low.mul(less(.02,.06,r.y),-.35),low.mul(.10)).add(1))
    slope.assign(vec2(select(is(2),own.x.sub(.5).mul(.10),0),low.mul(less(.02,.05,r.y),-.55).add(.10)))
  }).ElseIf(upright,()=>{
    const d=f.mul(grid.y).toVar(), w=select(is(3),.048,.026).toVar(), s=select(is(3),.010,.016)
    const edge=band(d,w,w.add(s),r.x,grid.y).toVar()
    shade.mulAssign(edge.mul(select(is(3),smoothstep(.008,.03,pixel).mul(.24).sub(.50),-.34)).add(1).mul(band(d,0,w,r.x,grid.y).mul(.07).add(1)))
    slope.x.assign(band(d,w.sub(.008),w.add(.004),r.x,grid.y).sub(band(d,-.004,.007,r.x,grid.y)).mul(.78))
    If(is(3),()=>{
      at.assign(st.mul(vec2(95,3.1)).add(own.x.mul(40)))
      by.assign(vec2(own.x.mul(50),st.y.mul(.6)))
      ga.assign(less(.004,.02,pixel).mul(.22))
      ma.assign(.06)
      seam.assign(edge)
    }).Else(()=>{
      at.assign(vec2(i.mul(3.7),st.y.mul(1.1)))
      grit.y.assign(.05)
      shade.mulAssign(cloud.mul(.14).add(.93))
      rough.assign(.46)
      metal.assign(.32)
    })
  }).ElseIf(is(4),()=>{
    const s=stones(st.div(vec2(.36,.25))).toVar(), seen=less(.05,.16,pixel).toVar(), mortar=less(.05,.13,s.z).mul(seen).toVar(), face=seen.sub(mortar).toVar()
    tint.assign(mix(vec3(1.12,1,.86),vec3(.90,.98,1.10),fract(s.w.mul(91.7))))
    tint.assign(mix(mix(vec3(1),tint.mul(s.w.mul(.62).add(.72)),seen),vec3(.66,.64,.60),mortar))
    shade.mulAssign(mix(.95,1,seen))
    slope.assign(s.xy.mul(vec2(-.55,-.75)).mul(face))
    at.assign(st.mul(57).add(s.w.mul(30)))
    by.assign(st.mul(22).add(s.w.mul(30)))
    ga.assign(face.mul(.14))
    ma.assign(face.mul(.24))
    grit.assign(vec2(face.mul(.18)))
    rub.assign(vec2(face.mul(.30)))
    seam.assign(mortar)
  }).ElseIf(is(5),()=>{
    const q=vec2(st.x.div(.62),st.y.div(.30)).toVar(), course=floor(q.y).toVar()
    q.x.addAssign(mod(course,2).mul(.5).add(hash(vec2(course,8)).x.mul(.3)))
    const c=floor(q).toVar(), g=q.sub(c).toVar(), n=floor(hash(c).x.mul(2.99)).add(1).toVar(), k=floor(g.y.mul(n)).toVar()
    const v=fract(g.y.mul(n)).mul(.30).div(n).toVar(), cut=hash(c.add(vec2(k,19))).x.mul(.5).add(.25).toVar(), side=step(cut,g.x)
    const edge=min(min(g.x.sub(cut).abs(),min(g.x,g.x.oneMinus())).mul(.62),min(v,float(.30).div(n).sub(v))), seen=less(.03,.12,pixel).toVar()
    const id=hash(c.mul(3).add(vec2(k.mul(7).add(side),n))).toVar()
    const line=less(float(.0035).sub(pixel),pixel.add(.0035),edge).mul(min(1,float(.007).div(pixel))).toVar()
    tint.assign(mix(vec3(1),mix(vec3(1.10,1,.88),vec3(.92,.99,1.08),id.y).mul(id.x.mul(.52).add(.74)),seen))
    shade.mulAssign(line.mul(-.68).add(1))
    slope.assign(fract(id.mul(53.7)).sub(.5).mul(seen,.34))
    at.assign(st.mul(vec2(26,75)).add(id.x.mul(50)))
    by.assign(st.mul(vec2(10,29)).add(id.x.mul(50)))
    ga.assign(seen.mul(.16))
    ma.assign(seen.mul(.26))
    grit.assign(vec2(seen.mul(.16)))
    rub.assign(vec2(seen.mul(.22)))
    seam.assign(line)
  }).ElseIf(is(6),()=>{
    const near=less(.0015,.006,pixel).toVar()
    at.assign(st.mul(170))
    by.assign(st.mul(46))
    ga.assign(near.mul(.13))
    ma.assign(.05)
    grit.assign(vec2(near.mul(.14)))
    rub.assign(vec2(less(.002,.008,pixel).mul(.10)))
    shade.mulAssign(smoothstep(.62,pixel.add(.635),broad.y).mul(.055).sub(smoothstep(float(.345).sub(pixel),.36,broad.y).oneMinus().mul(.05)).add(1))
    tint.assign(mix(vec3(1),vec3(.965,.98,.94),smoothstep(.45,.8,cloud)))
  }).ElseIf(is(7),()=>{
    const size=vec2(1.22,2.44), q=st.div(size), c=floor(q).toVar(), d=float(.5).sub(q.sub(c).sub(.5).abs()).mul(size)
    const j=less(vec2(.004).sub(r),r.add(.004),d).mul(min(vec2(1),vec2(.008).div(r))), id=hash(c).toVar()
    seam.assign(max(j.x,j.y))
    shade.mulAssign(seam.mul(-.62).add(1).mul(id.x.sub(.5).mul(.04).add(1)))
    slope.assign(id.sub(.5).mul(.035))
    rough.assign(.55)
  }).ElseIf(below(10),()=>{
    const near=less(.0012,.004,pixel).toVar(), raised=select(is(9),step(.48,own.x),0).toVar()
    shade.mulAssign(select(is(9),raised.mul(.17).sub(.09).mul(resolved).add(1),1))
    joint.mulAssign(raised.oneMinus())
    at.assign(floor(st.mul(230)))
    ga.assign(near.mul(.34))
    grit.assign(vec2(near.mul(.5)))
    ma.assign(less(.006,.03,pixel).mul(.09))
    shade.mulAssign(hash(floor(vec2(st.x.mul(.52).add(row.mul(.31)),row.mul(.25)))).x.mul(.10).add(.95))
    const patch=vec2(st.x.div(2.3),row.div(9)).toVar(), again=hash(floor(patch).add(41)).toVar(), inner=fract(patch).sub(.5).abs()
    const repaired=step(again.x,.055).mul(step(inner.x,again.y.mul(.22).add(.24)),step(inner.y,.34))
    shade.mulAssign(repaired.mul(select(again.y.greaterThan(.5),.20,-.20)).add(1))
    slope.y.assign(.03)
  }).ElseIf(is(10),()=>{
    at.assign(vec2(st.x.mul(120).add(own.x.mul(90)),st.y.mul(4)))
    ga.assign(less(.004,.02,pixel).mul(.42))
    grit.x.assign(fine.mul(.35))
    shade.mulAssign(low.mul(resolved,-.60).add(1).mul(smoothstep(.5,.9,y.div(grid.x)).mul(-.12).add(1)))
    tint.assign(mix(vec3(1),mix(vec3(1.10,1,.88),vec3(.93,1,1.06),own.y),resolved.mul(.8)))
    slope.assign(vec2(own.x.sub(.5).mul(.34),.09).mul(resolved))
  }).ElseIf(blocks,()=>{
    const near=less(.002,.010,pixel).toVar(), split=select(is(14),1,0).toVar()
    at.assign(st.mul(mix(110,62,split)))
    by.assign(st.mul(mix(17,24,split)))
    ga.assign(mix(.09,.26,split).mul(near))
    ma.assign(mix(.06,.22,split).mul(less(.012,.05,pixel)))
    grit.assign(vec2(mix(.08,.42,split).mul(near)))
    rub.assign(vec2(mix(.05,.40,split).mul(near)))
    slope.assign(own.sub(.5).mul(.03).mul(resolved))
    rough.assign(select(is(17),.42,rough))
  }).ElseIf(is(11),()=>{
    ga.assign(fine.mul(.10))
    slope.assign(vec2(f.sub(.5).mul(.16),own.x.sub(.5).mul(.10).add(.05)).mul(resolved))
  }).Else(()=>{
    shade.mulAssign(mix(.80,sin(f.mul(3.14159)).mul(.58).add(.42),resolved))
    slope.assign(vec2(cos(f.mul(3.14159)).mul(resolved,-.95),.05))
  })
  const grain=noise(at).sub(.5).toVar(), tufts=noise(by).toVar()
  shade.mulAssign(top.oneMinus().mul(joint.oneMinus(),ga.mul(grain.x).add(ma.mul(tufts.x.sub(.5)),1)))
  slope.addAssign(grit.mul(grain).add(rub.mul(tufts.sub(.5))))

  const north=select(wall,smoothstep(.2,.8,N.z.negate()),smoothstep(-.12,.42,N.z.negate())).toVar()
  tint.mulAssign(select(wall,mix(vec3(1),vec3(.92,.955,.88),north.mul(smoothstep(.42,.75,cloud))),vec3(1)))
  const roof=select(wall.or(is(13)),0,1).toVar()
  shade.mulAssign(mix(1,old.mul(.24).add(.10).mul(smoothstep(.48,.86,run.x)).oneMinus().mul(cloud.mul(.16).add(.92,old.mul(spots.x.sub(.5),.05))),roof))
  const moss=roof.mul(old,smoothstep(.56,.80,cloud.mul(.72).add(spots.x.mul(.20),tufts.x.mul(.10),north.mul(.20),
    min(1,seam.mul(4)).mul(less(.02,.08,pixel),.14)).sub(.06))).toVar()
  const lichen=roof.mul(old,fine,north.oneMinus(),smoothstep(.80,.84,tufts.y),.45)
  colour.mulAssign(tint.mul(shade))
  colour.assign(mix(colour,vec3(.36,.37,.30),lichen))
  colour.assign(mix(colour,mix(vec3(.050,.066,.020),vec3(.135,.158,.052),tufts.x.mul(.7).add(spots.x.mul(.3))),moss.mul(.88)))
  slope.assign(mix(slope,tufts.sub(.5).mul(1.3),moss.mul(less(.008,.05,pixel))))
  rough.assign(mix(rough,1,roof.mul(max(moss,.4))))
  return mat3(colour,T.mul(slope.x).add(B.mul(slope.y)),vec3(rough,metal,0))
})

const weathered=Fn(([P,N])=>{
  const st=vec2(dot(normalize(vec3(N.z.add(.0001),0,N.x.negate())),P),P.y).toVar(), up=smoothstep(.5,.8,N.y.abs()).toVar()
  const run=noise(select(up.greaterThan(.5),P.xz.mul(1.3),vec2(st.x.mul(2.9),st.y.mul(.3)))).toVar(), broad=noise(mix(st,P.xz,up).mul(.6))
  const thin=mix(noise(st.mul(vec2(11.3,.62))).x,.75,up)
  return smoothstep(.42,.80,run.x).mul(smoothstep(.34,.86,thin),mix(.19,.12,up)).oneMinus().mul(broad.x.mul(.7).add(run.y.mul(.3)).mul(.21).add(.89))
})

// {kind, look, base, n, P} -> {mask, color, bump, rough, metal, wear}. Only
// where a face wears one of the three kinds does its pattern cost anything.
export function gpuSkins({kind,look,base,n:N,P}) {
  const mask=step(11.5,kind).mul(step(14.5,kind).oneMinus()).toVar(), dx=dFdx(P).toVar(), dy=dFdy(P).toVar()
  const skin=Fn(()=>{
    const out=mat3(base,vec3(0),vec3(.84,0,0)).toVar()
    If(mask.greaterThan(.5),()=>{out.assign(pattern(int(kind.add(.5)),int(look.add(.5)),P,dx,dy,N,base))})
    return out
  })().toVar()
  const wear=Fn(()=>{
    const out=float(1).toVar()
    If(mask.lessThan(.5),()=>{out.assign(weathered(P,N))})
    return out
  })().toVar()
  return {mask,color:skin.element(0),bump:skin.element(1),rough:skin.element(2).x,metal:skin.element(2).y,wear}
}
