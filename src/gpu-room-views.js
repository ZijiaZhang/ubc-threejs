import {
  Break, Continue, If, Loop, float, int, mix, select, smoothstep, step, texture, vec2, vec3, vec4,
} from 'three/tsl'
import { uniform, uniformArray } from './gpu-uniform.js'
import { LIMIT } from './room-views.js'

// The TSL twin of room-views.js.
export function roomNodes(source) {
  const {roomMap,roomBoxes,roomFrame,roomFeet,roomPlan,...own}=source.uniforms
  const live=name=>uniform(0).onRenderUpdate(()=>own[name].value)
  const map=texture(roomMap.value,vec2(0)), boxes=uniformArray(roomBoxes.value,'vec4')
  const frame=uniform(roomFrame.value), key=live('roomKey'), lamps=live('lamps'), lens=live('lens')
  const axes=p=>vec3(frame.x.mul(p.x).sub(frame.y.mul(p.z)),frame.y.negate().mul(p.x).sub(frame.x.mul(p.z)),p.y)
  const world=q=>vec3(frame.x.mul(q.x).sub(frame.y.mul(q.y)),q.z,frame.y.negate().mul(q.x).sub(frame.x.mul(q.y)))
  function view(p,direction,rough) {
    const lod=boxes.element(0).w.add(rough)
    const total=vec3(0).toVar(), sum=float(0).toVar(), ray=direction.add(1e-5).toVar()
    const best=float(-1e9).toVar(), nearest=int(0).toVar()
    Loop(LIMIT+1,({i:k})=>{
      const beyond=float(k).greaterThanEqual(frame.z).toVar()
      If(beyond.and(sum.greaterThan(0)),()=>{Break()})
      const i=select(beyond,nearest,int(k)).toVar()
      const n=i.mul(3), lo=boxes.element(n).xyz.toVar(), hi=boxes.element(n.add(1)).xyz.toVar()
      const inside=p.sub(lo).min(hi.sub(p)).toVar()
      const least=inside.x.min(inside.y).min(inside.z).toVar()
      If(least.greaterThan(best),()=>{best.assign(least); nearest.assign(i)})
      const weight=select(beyond,1,smoothstep(-.6,.5,least)).toVar()
      If(weight.lessThanEqual(0),()=>{Continue()})
      lo.assign(lo.min(p.mul(2).sub(lo)))
      hi.assign(hi.max(p.mul(2).sub(hi)))
      const start=p.clamp(lo.add(.01),hi.sub(.01)).toVar()
      const far=mix(lo,hi,step(vec3(0),ray)).sub(start).div(ray).toVar()
      const d=start.add(ray.mul(far.x.min(far.y).min(far.z))).sub(boxes.element(n.add(2)).xyz).normalize().toVar()
      const uv=vec2(d.y.atan(d.x).mul(.1591549431),d.z.clamp(-1,1).asin().mul(.3183098862)).add(.5).toVar()
      const layer=i.mul(4)
      const sky=map.sample(uv).depth(layer.add(int(key))).level(lod).toVar()
      const glow=map.sample(uv).depth(layer.add(3)).level(lod).rgb.toVar()
      total.addAssign(weight.mul(sky.rgb.pow2().pow2().add(glow.pow2().pow2().mul(lamps)).mul(frame.w)
        .add(vec3(1,.87,.68).mul(lens,sky.a))))
      sum.addAssign(weight)
    })
    return total.div(sum)
  }
  // How much more light a bump gets than the wall it is on, from the brightness
  // of the room in the two directions
  function relief(p,flat,bump) {
    const k=vec3(.2126,.7152,.0722)
    return view(p,bump,float(5)).dot(k).add(.0004).div(view(p,flat,float(5)).dot(k).add(.0004)).clamp(.35,2.2)
  }
  // Darkness under furniture and along walls, for the ground floor and what
  // lies below the 18 mm from which export_rooms.py traced it
  const feet=roomFeet && texture(roomFeet.value,vec2(0)), plan=roomPlan && uniform(roomPlan.value)
  const contact=(p,up)=>select(p.z.abs().lessThan(.018).and(up.greaterThan(.9)),feet.sample(p.xy.sub(plan.xy).mul(plan.zw)).r,1)
  // Split-sum fit for the share of the surroundings a surface mirrors
  function mirrored(f0,rough,nv) {
    const r=rough.mul(vec4(-1,-.0275,-.572,.022)).add(vec4(1,.0425,1.04,-.04)).toVar()
    const a=r.x.mul(r.x).min(nv.mul(-9.28).exp2()).mul(r.x).add(r.y).toVar()
    return f0.mul(r.z.sub(a.mul(1.04))).add(r.w.add(a.mul(1.04)))
  }
  // How much of its surroundings a surface mirrors, and what, see room-views.js
  function share(n,eye,f0,sheen,rough,gloss) {
    const nv=n.dot(eye).saturate().toVar()
    return mirrored(f0,rough,nv).mul(gloss).add(sheen.mul(nv.oneMinus().pow(3)))
  }
  function seen(p,ray,rough) {
    const light=view(p,ray,rough.mul(7).sub(.4).clamp(0,5)).toVar()
    return light.div(light.dot(vec3(.2126,.7152,.0722)).mul(rough.mul(rough),2.5).add(1))
  }
  return {axes,world,view,relief,contact,share,seen,lamps}
}
