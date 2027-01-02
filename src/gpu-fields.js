// What lies on the sports fields. All of it was one flat colour.
//   turf    artificial grass, green or red: tufts that lean every way, glossy blades, dark between them;
//           from further off the rolls it was laid in and the places where it is played most
//   earth   raked sand of a ball diamond, soil of beds
//   court   paint with sand in it, and painted lines
// A few lines of arithmetic and no picture of their own. Everything is in metres and goes over into its
// mean before it is smaller than a pixel. By finish and colour, so it holds for houses still to come.
import { Fn, If, abs, cameraPosition, cos, float, floor, fract, length, max, min, mix, property, sin, smoothstep, step, vec2, vec3 } from 'three/tsl'
import { noise } from './gpu-ground.js'
import { mobile } from './device.js'
import { blades } from './pitch.js'

const gone=(a,b,x)=>smoothstep(a,b,x).oneMinus()
const pair=p=>{
  const h=fract(vec3(p.x,p.y,p.x).mul(vec3(.1031,.1030,.0973))).toVar()
  h.addAssign(h.dot(h.yzx.add(33.33)))
  return fract(h.xx.add(h.yz).mul(h.zy))
}

// Which of them a face is, by its finish (0) and the bytes of its colour. Only faces that look up.
export function fieldKinds(ink,tag,n) {
  const c=ink.rgb.mul(255), r=c.x, g=c.y, b=c.z
  const up=step(.9,n.y).mul(step(tag,.5))
  const inside=(v,a,z)=>step(a,v).mul(step(v,z))
  const green=inside(r,42,62).mul(inside(g,76,94),inside(b,28,52))
  const red=inside(r,110,124).mul(inside(g,50,60),inside(b,28,38)).mul(up)
  const sand=inside(r,146,154).mul(inside(g,108,116),inside(b,79,87)).mul(up)
  const soil=inside(r,60,96).mul(inside(g,44,82),inside(b,32,73),step(g.add(5),r),step(b.add(7),g)).mul(up)
  const court=inside(r,20,70).mul(inside(g,90,136),inside(b,125,172),step(r.add(45),b)).mul(up)
  const navy=inside(r,20,24).mul(inside(g,44,48),inside(b,90,94)).mul(up)
  const turf=green.mul(up).add(red,navy).min(1)
  const paint=step(188,max(r,g)).mul(up)
  return {turf,red:red.add(navy).min(1),sand,soil,court,paint,any:turf.add(sand,soil,court,paint).min(1)}
}

// One layer of tufts: in every square one bundle of blades side by side, turned its own way.
// How light, the two parts of its slope, and how much of the pixel it covers.
const tufts=(p,size,pixel)=>{
  const row=floor(p.y.div(size)), q=vec2(p.x.div(size).add(pair(vec2(row,size*997)).y),p.y.div(size)).toVar(), cell=floor(q).toVar(), k=pair(cell).toVar(), turn=k.x.mul(6.2832).toVar()
  const way=vec2(cos(turn),sin(turn)).toVar(), at=q.sub(cell).sub(.5).sub(k.sub(.5).mul(.24)).toVar()
  const along=at.dot(way).toVar(), across=at.y.mul(way.x).sub(at.x.mul(way.y)).add(along.mul(along).mul(k.y.sub(.5).mul(1.8))).toVar()
  const lane=across.mul(10.5).toVar(), id=floor(lane).toVar(), own=pair(cell.mul(3.7).add(vec2(id,id.mul(1.9)))).toVar()
  const aa=pixel.div(size).mul(5.2).toVar(), x=lane.sub(id).sub(.5).toVar()
  const body=gone(aa.negate().add(.42),aa.add(.42),abs(x)).mul(step(abs(id.add(.5)),3.6))
  const long=own.x.mul(.20).add(.30), tip=gone(-.05,.05,abs(along).sub(long))
  // Paler towards the tip and along one side of its rib.
  const light=own.y.mul(.55).add(.72).add(along.mul(.85),x.mul(.35))
  const lean=way.mul(.55).add(vec2(way.y.negate(),way.x).mul(x.mul(1.3)))
  return {light,lean,cover:body.mul(tip)}
}

export function gpuField({kinds,base,P,px,pz}) {
  const bump=property('vec3','fieldRelief'), rough=property('float','fieldRough')
  const color=Fn(()=>{
    const out=base.toVar(), p=P.xz, pixel=max(length(px),length(pz)).toVar()
    bump.assign(vec3(0))
    rough.assign(.9)
    If(kinds.any.greaterThan(.5),()=>{
      const wide=noise(p.mul(.21),true).toVar(), mid=noise(p.mul(1.3).add(19),true).toVar()
      If(kinds.turf.greaterThan(.5),()=>{
        // Rolls of 4.57 m (15 feet), each brushed its own way, with a dark hair between two.
        const lane=p.dot(vec2(.883,-.469)).div(4.57).toVar(), roll=pair(vec2(floor(lane),5)).x
        const edge=fract(lane).sub(.5).abs().oneMinus().sub(.5).mul(4.57)
        const joint=gone(.005,pixel.mul(.7).add(.012),edge).mul(min(1,float(.009).div(pixel.max(.001)))).mul(.34)
        out.mulAssign(roll.sub(.5).mul(.06).add(1,wide.sub(.5).mul(.20),mid.sub(.5).mul(.12)).sub(joint))
        // Green in the sun is not as pure as its dye: pale fibres, dust and sand.
        out.assign(mix(out.mul(vec3(1.75,1.02,1.5)),out,kinds.red))
        // Worn: the blades lie flat and the crumbs show.
        const worn=smoothstep(.50,.80,wide.mul(.55).add(mid.mul(.45))).toVar()
        out.assign(mix(out,out.mul(vec3(1.16,.97,1.12)),worn.mul(.7)))
        // A handful of tufts has something in common, and a stride of them: footsteps and the brush.
        const hand=gone(.02,.06,pixel).toVar()
        If(hand.greaterThan(0),()=>{out.mulAssign(noise(p.mul(13),true).sub(.5).mul(.46).add(noise(p.mul(4.3).add(31),true).sub(.5).mul(.30)).mul(hand).add(1))})
        const near=gone(.0045,.019,pixel).toVar()
        If(near.greaterThan(0),()=>{
          // The squares of the tufts bent out of line.
          const at=p.add(vec2(noise(p.mul(11),true),noise(p.mul(11).add(50),true)).sub(.5).mul(.07)).toVar()
          // Between the blades it is dark: crumbs of rubber and sand.
          const grit=pair(floor(p.div(.0035))).x
          const light=mix(.34,grit.mul(.5).add(.18),gone(.0018,.004,pixel)).toVar(), lean=vec2(0).toVar(), there=float(0).toVar()
          const lay=(from,size,turn)=>{
            const t=tufts(from,size,pixel)
            light.assign(mix(light,t.light,t.cover))
            lean.assign(mix(lean,turn(t.lean),t.cover))
            there.assign(max(there,t.cover))
          }
          lay(at.add(vec2(.013,.017)),.031,v=>v)
          lay(vec2(at.dot(vec2(.8,-.6)),at.dot(vec2(.6,.8))),.027,v=>vec2(v.dot(vec2(.8,.6)),v.dot(vec2(-.6,.8))))
          if (!mobile) lay(vec2(at.dot(vec2(.28,.96)),at.dot(vec2(-.96,.28))).add(.41),.034,v=>vec2(v.dot(vec2(.28,-.96)),v.dot(vec2(.96,.28))))
          out.mulAssign(mix(1,light.mul(1.12),near))
          // The tips are yellower, the ground brown.
          out.mulAssign(mix(vec3(1),mix(vec3(1.25,1,1.1),vec3(1.06,1,.80),there),near.mul(kinds.red.oneMinus())))
          bump.assign(vec3(lean.x,0,lean.y).mul(near,.42))
          rough.assign(mix(.9,mix(.95,.52,there),near))
        })
        // Where blades stand it is dark between them, as on the lawns (gpu-ground.js).
        if (blades()) {
          const under=gone(6,26,length(P.sub(cameraPosition))).toVar()
          out.mulAssign(mix(1,.44,under))
          bump.mulAssign(under.oneMinus())
          rough.assign(mix(rough,.97,under))
        }
      }).ElseIf(kinds.sand.add(kinds.soil).greaterThan(.5),()=>{
        // Grains, crumbs and small stones; where it was raked, fine furrows.
        const s=kinds.soil
        out.mulAssign(wide.sub(.5).mul(.26).add(1,mid.sub(.5).mul(.22)))
        const near=gone(.006,.03,pixel).toVar()
        If(near.greaterThan(0),()=>{
          const a=noise(p.mul(41),true).toVar(), b=noise(p.mul(137).add(7),true).toVar(), fine=gone(.0015,.006,pixel).toVar()
          const furrow=sin(p.dot(vec2(.88,.47)).add(noise(p.mul(.9),true).mul(.25)).mul(105)).mul(.5).add(.5)
          const lump=smoothstep(.55,.82,a.mul(.6).add(b.mul(.4))).toVar()
          const shade=a.sub(.5).mul(mix(.16,.34,s)).add(b.sub(.5).mul(fine,.5),furrow.sub(.5).mul(.16,s.oneMinus()),lump.mul(s,.35))
          out.mulAssign(shade.mul(near).add(1))
          const e=.004, slope=vec2(noise(p.add(vec2(e,0)).mul(41),true).sub(a),noise(p.add(vec2(0,e)).mul(41),true).sub(a))
          bump.assign(vec3(slope.x,0,slope.y).mul(near,mix(-.9,-2,s)))
        })
      }).Else(()=>{
        // Court paint: sand in it, rubbed pale where people run, marks of shoes.
        out.mulAssign(wide.sub(.5).mul(.12).add(1,mid.sub(.5).mul(.08)))
        const near=gone(.002,.010,pixel).toVar()
        If(near.greaterThan(0),()=>{
          out.mulAssign(pair(floor(p.div(.0022))).x.sub(.5).mul(.22).add(noise(p.mul(61),true).sub(.5).mul(.12)).mul(near).add(1))
        })
        rough.assign(.78)
        // White and yellow lines: rubbed thin in places, the ground shows through.
        const thin=smoothstep(.60,.80,noise(p.mul(23),true).mul(.55).add(mid.mul(.45))).mul(gone(.006,.05,pixel).mul(.7).add(.3),kinds.paint)
        out.mulAssign(thin.mul(-.34).add(1))
      })
    })
    return out
  })().toVar()
  return {color,bump,rough}
}

// The underside of floors, roofs and canopies: sheets or the boards of the formwork, 1.22 by 2.44 m, a hair of shade
// between two and no two quite alike; old damp at some of the joints. st and its rate of change, in metres.
export const underside=(st,pixel,mask)=>Fn(()=>{
  const out=float(1).toVar()
  If(mask.greaterThan(.01),()=>{
    const size=vec2(2.44,1.22), q=st.div(size).toVar(), cell=floor(q).toVar(), f=q.sub(cell).sub(.5).abs().oneMinus().sub(.5).mul(size)
    const d=min(f.x,f.y).toVar(), own=pair(cell.add(171)).toVar()
    const line=gone(.003,pixel.mul(.8).add(.007),d).mul(min(1,float(.006).div(pixel.max(.001))))
    const damp=noise(st.mul(.9),true).mul(.6).add(noise(st.mul(4.1).add(9),true).mul(.4)).toVar()
    const stain=smoothstep(.52,.78,damp.add(gone(.02,.30,d).mul(.16)))
    out.assign(own.x.sub(.5).mul(.07).add(1).sub(line.mul(.5),stain.mul(.13)).sub(damp.sub(.5).mul(.10)))
    out.assign(mix(1,out,mask))
  })
  return out
})()
