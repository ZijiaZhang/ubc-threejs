// Walls of sheet metal. They were one grey with the sheen of plaster. A sheet is never quite flat: between its
// fixings it bulges by a millimetre or two, and the sky in it bends. Rain leaves dull runs, and what hangs beside
// another sheet came from another batch. Old red paint, copper and weathered steel have patches besides. In metres, without a
// picture of its own; finish 2 and the colour decide, so it holds for houses still to come. Thin bars have the same
// finish as the sheets, so nothing here draws a line: joints are modelled where there are some.
import { Fn, If, mix, property, sin, smoothstep, step, vec2, vec3 } from 'three/tsl'
import { noise } from './gpu-ground.js'

const gone=(a,b,x)=>smoothstep(a,b,x).oneMinus()

export function gpuMetal({metal,base,st,T,B,distance}) {
  const bump=property('vec3','sheetRelief'), dull=property('float','sheetDull')
  const color=Fn(()=>{
    const out=base.toVar()
    bump.assign(vec3(0))
    dull.assign(0)
    If(metal.greaterThan(.5).and(distance.lessThan(260)),()=>{
      // Old red paint, copper, weathered steel: red well above blue.
      const rust=smoothstep(1.45,2.1,base.r.div(base.b.max(.004))).mul(step(.02,base.r)).toVar()
      const broad=noise(st.mul(vec2(.63,.24)).add(3),true).toVar(), patch=noise(st.mul(vec2(2.3,.9)).add(11),true).toVar()
      const near=gone(25,110,distance).toVar(), a=broad.sub(.5).toVar(), b=patch.sub(.5).mul(near).toVar()
      out.mulAssign(a.mul(.16).add(1,b.mul(.10)))
      If(rust.greaterThan(0),()=>{
        const spot=noise(st.mul(vec2(7.1,2.1)),true).sub(.5).mul(gone(8,40,distance)).toVar()
        const old=smoothstep(.36,.74,broad.mul(.5).add(patch.mul(.35),.08).add(spot.mul(.4))).toVar()
        // Chalked by the sun where it is bleached, darker where the rain keeps it wet; thin runs of rust from the screws.
        const chalk=out.mul(.9).add(out.dot(vec3(.3,.5,.2)).mul(.42)).mul(1.12)
        out.assign(mix(out,mix(chalk,out.mul(vec3(.74,.72,.78)),old),rust.mul(.8)))
        const run=smoothstep(.70,.86,noise(st.mul(vec2(9,.55)).add(70),true)).mul(smoothstep(.45,.7,patch),gone(20,70,distance))
        out.assign(mix(out,vec3(.20,.075,.026),run.mul(rust,.5)))
        dull.addAssign(old.oneMinus().mul(.22).add(.08).mul(rust))
      })
      // The bulge of a sheet, by the slope of two soft waves that nowhere repeat in step.
      const w=st.add(vec2(sin(st.y.mul(1.13).add(st.x.mul(.31))),sin(st.x.mul(.87))).mul(.35)).toVar()
      const slope=vec2(sin(w.x.mul(4.7)).add(sin(w.x.mul(2.1).add(w.y.mul(1.7)))),sin(w.y.mul(3.1).add(1.3)).add(sin(w.y.mul(1.3).sub(w.x.mul(2.3)))))
      bump.assign(T.mul(slope.x).add(B.mul(slope.y)).mul(gone(40,140,distance),.011))
      // Fingerprints, dust and scratches in the sheen only, near by.
      dull.addAssign(a.mul(.16).add(b.mul(.22)))
    })
    return out
  })().toVar()
  return {color,bump,dull}
}
