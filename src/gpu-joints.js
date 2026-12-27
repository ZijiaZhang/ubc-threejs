// The joints of paving whose stones are one flat face each, see joints.js. The
// four distances of paver-edges.js spell the kind of joint in their top bits.
// Keep in step with drawnJoint() in paver-finish.js, the older drawing path.
import {
  Fn, If, abs, attribute, cameraPosition, dot, max, min, mix, positionWorld, property,
  sign, smoothstep, step, varying, vec2, vec3, vec4,
} from 'three/tsl'
import { joint, jointShapes, jointStart } from './joints.js'

const fade = (a,b,x) => smoothstep(a,b,x).oneMinus()

// distance: metres from the middle of the joint, or from the edge of the top where
// the stone is modelled as it is. shape: a row of jointShapes, zero then.
// small: 1 for a small thing, whose four numbers are a place on its shared picture.
export function jointLanes(small) {
  const all=attribute('paverEdge','vec4').mul(65535), lanes=small ? all.mul(small.oneMinus()) : all, flags=step(vec4(32500),lanes)
  const kind=dot(flags,vec4(1,2,4,8))
  return {distance:varying(lanes.sub(flags.mul(32768)).mul(.0001).sub(step(.5,kind).mul(jointStart))),
    shape:varying(jointShapes.reduce((sum,row,i)=>sum.add(vec4(...row).mul(step(abs(kind.sub(i+1)),.5))),vec4(0)))}
}

// Result: the tilt of the normal in xyz, in w the share of the pixel that is open joint.
// Besides what is left of the sky and of its mirror image, and the colour of what one
// sees in the joint as a share of the stone's own.
export const jointShade=property('float','jointShade'), jointGloss=property('float','jointGloss'), jointTone=property('vec3','jointTone')
// Whether chips and dirt are drawn along the edges.
export const jointWorn=shape=>step(shape.w,2)
// up: the normal of the stone, sun: the way to the sun, both in the world.
export function drawnJoints({distance:d,shape},up,sun) {
  return Fn(()=>{
    const out=vec4(0).toVar()
    jointShade.assign(1)
    jointGloss.assign(1)
    jointTone.assign(vec3(1))
    If(shape.x.greaterThan(0),()=>{
      const p=positionWorld, px=p.dFdx().toVar(), py=p.dFdy().toVar()
      const dx=d.xz.dFdx().toVar(), dy=d.xz.dFdy().toVar(), det=dx.x.mul(dy.y).sub(dy.x.mul(dx.y))
      If(abs(det).greaterThan(1e-12),()=>{
        const half=shape.x, run=shape.y
        const a=px.mul(dy.y).sub(py.mul(dx.y)).mul(sign(det)).normalize()
        const b=py.mul(dx.x).sub(px.mul(dy.x)).mul(sign(det)).normalize()
        const at=max(vec2(0),min(d.xz,d.yw)).toVar(), side=sign(d.xz.sub(d.yw)), pitch=d.xz.add(d.yw)
        const foot=max(vec2(.0003),abs(dx).add(abs(dy)).mul(.5)).toVar()
        const part=(lo,hi)=>max(vec2(0),min(at.add(foot),vec2(hi)).sub(max(at.sub(foot),vec2(lo)))).div(foot.mul(2))
        const fine=fade(vec2(.22),vec2(.62),foot.mul(2).div(pitch)).toVar()
        // Looked at slantwise the rounded edge that faces us covers more, the
        // one of this stone hides behind its top.
        const eye=cameraPosition.sub(p).toVar(), face=px.cross(py).normalize()
        const k=vec2(dot(a,eye).mul(side.x),dot(b,eye).mul(side.y)).div(max(.02,abs(dot(face,eye)))).toVar()
        const lo0=half.sub(run.mul(max(vec2(0),k.add(1)))), hi0=run.mul(max(vec2(0),k.oneMinus())).sub(half)
        const lo=max(lo0,mix(lo0,hi0,step(vec2(0),k))).toVar(), hi=min(hi0,mix(hi0,lo,step(k,vec2(0)))).toVar()
        const slit=mix(lo.sub(hi).div(pitch),part(hi,lo),fine)
        const own=mix(half.sub(lo).div(pitch),part(lo,half),fine), other=mix(hi.add(half).div(pitch),part(half.negate(),hi),fine)
        const open=slit.x.oneMinus().mul(slit.y.oneMinus()).oneMinus().toVar()
        const rim=max(own.x.add(other.x),own.y.add(other.y)).saturate().mul(open.oneMinus()).toVar()
        const across=slit.div(max(slit.x.add(slit.y),.0001)).toVar()
        // Straight from above one sees less of the dark sides of a deep joint.
        const shade=shape.w.fract().sub(.05).div(.9).mul(1.6).sub(.6).toVar()
        const steep=max(0,dot(abs(k),across).oneMinus()).mul(.5).toVar()
        const bed=max(-1,shape.z.sub(shape.z.oneMinus().max(0).mul(steep))).toVar()
        const deep=shape.w.floor().mod(2).toVar()
        jointTone.assign(mix(...joint.tone.map(v=>vec3(...v)),min(1,bed)).mul(max(0,bed.sub(1)).mul(.75).oneMinus()))
        // Of the light that the pixel returns this share comes from the joint.
        const back=open.mul(dot(jointTone,vec3(.33))), share=back.div(open.oneMinus().add(back)).toVar()
        const dim=rim.mul(mix(...joint.dim,shade)).toVar(), dark=steep.mul(deep,bed.negate().add(2).min(1),-joint.dark[1]).add(shape.z.add(2).min(1).mul(joint.dark[0]))
        jointShade.assign(share.mul(dark).add(dim).oneMinus())
        jointGloss.assign(open.add(max(0,dim)).oneMinus())
        // What one sees in a deep joint is the side that faces the eye, from straight above the bottom.
        const wall=across.mul(k.mul(abs(k)).clamp(-1,1),side).mul(deep,joint.wall).toVar()
        // Beside a joint full of sand the edges are worn down.
        const tilt=max(deep,shade.mul(.6).add(.6).min(1)).mul(joint.tilt).toVar()
        const lean=own.sub(other).mul(side,tilt).add(wall.mul(share)).toVar()
        // A pixel holds the top, edges and joint at once, and a low sun gives an edge
        // that faces it six times the light of the top, the one behind it nothing. That is
        // not the light of their mean normal: turn it until it gets the mean of their light.
        const high=max(0,up.dot(sun)).toVar(), low=vec2(a.dot(sun),b.dot(sun)).toVar()
        const slope=low.mul(side,tilt), long=tilt.mul(tilt).add(1).sqrt()
        const edges=dot(own,max(vec2(0),slope.add(high))).add(dot(other,max(vec2(0),slope.negate().add(high)))).div(long)
        const lit=mix(mix(high,edges.div(max(.0001,own.x.add(own.y,other.x,other.y))),rim),max(0,wall.dot(low).add(high)).mul(1-joint.sunk).div(wall.dot(wall).add(1).sqrt()),share)
        lean.addAssign(low.mul(lit.mul(lean.dot(lean).add(1).sqrt()).sub(high,lean.dot(low)).div(max(.02,low.dot(low)))))
        out.assign(vec4(a.mul(lean.x).add(b.mul(lean.y)),open))
      })
    })
    return out
  })()
}
