import {
  If, Loop, cos, exp, float, fwidth, int, mix, refract, select, sin, smoothstep, step, time, vec2, vec3,
} from 'three/tsl'
import { uniformArray } from './gpu-uniform.js'
import { EDGES, PARTS, WAVES, edges, floors, waves } from './room-pool.js'

// The pools of the Aquatic Centre. The model has a closed sheet where the water
// stands. Here the eye looks through it: waves bend the view down to a floor and
// walls of white tiles with the swimmers' lines, the water takes the red out of
// what comes back, and the same waves gather the light into moving nets on the floor.

const hash=p=>sin(p.dot(vec2(12.9898,78.233))).mul(43758.5453).fract()
// The share of a pixel within `half` of a line at distance d
const near=(d,half,foot)=>smoothstep(float(half).sub(foot),float(half).add(foot),d.abs()).oneMinus()

// Slow and smooth noise, -1 to 1
function noise(p) {
  const i=p.floor().toVar(), f=p.fract().toVar(), w=f.mul(f).mul(f.mul(-2).add(3)).toVar()
  const a=hash(i), b=hash(i.add(vec2(1,0))), c=hash(i.add(vec2(0,1))), d=hash(i.add(vec2(1,1)))
  return mix(mix(a,b,w.x),mix(c,d,w.x),w.y).mul(2).sub(1)
}

export function waterNodes() {
  const wave=uniformArray(waves,'vec4'), edge=uniformArray(edges,'vec4'), floor=uniformArray(floors,'vec4')
  // at and eye in the axes of the room, height upwards. Fills in the colour below
  // and the normal of the surface.
  return function water(at,eye,color,normal) {
    const p=at.xy.toVar(), t=time.toVar()
    const long=p.x.greaterThan(50), short=p.y.greaterThan(34).and(p.x.lessThan(50))
    const tub=p.x.greaterThan(40.3).and(p.x.sub(40.4).mul(4.8).add(p.y.sub(26.9).mul(3.9)).greaterThan(-.6),p.y.lessThan(34),long.not())
    const pool=int(select(long,3,select(short,2,select(tub,1,0)))).toVar()
    const form=floor.element(pool).toVar(), foot=fwidth(p).length().toVar()
    // Slopes of the surface. What a pixel cannot show is left out.
    const calm=noise(p.mul(.21).add(t.mul(.03))).mul(.35).add(.85).toVar(), slope=vec2(0).toVar()
    Loop(WAVES,({i})=>{
      const w=wave.element(i).toVar(), k=w.xy.length()
      slope.addAssign(w.xy.div(k).mul(w.w,cos(p.dot(w.xy).add(t.mul(w.z),float(i).mul(2.4))),exp(k.mul(foot).pow2().mul(-.18))))
    })
    slope.mulAssign(calm.mul(form.w))
    normal.assign(vec3(slope.negate(),1).normalize())
    // Down to the floor, or to the wall before it
    const bent=refract(eye.negate(),normal,float(.752)).toVar(), plain=refract(eye.negate(),vec3(0,0,1),float(.752)).toVar()
    const reach=r=>form.x.add(form.y.mul(p.y.sub(form.z))).div(r.z.negate().sub(form.y.mul(r.y)).max(.05))
    const path=reach(bent).toVar(), wall=vec3(0).toVar()
    const span=fwidth(p.add(plain.xy.mul(reach(plain)))).toVar(), blur=span.length().mul(.5).add(.0015).toVar()
    Loop(EDGES,({i})=>{
      const e=edge.element(pool.mul(EDGES).add(i)).toVar(), run=e.xy.dot(bent.xy).toVar()
      If(run.greaterThan(1e-4),()=>{
        const d=e.z.sub(e.xy.dot(p)).max(0).div(run)
        If(d.lessThan(path),()=>{
          path.assign(d)
          wall.assign(vec3(e.xy,1))
        })
      })
    })
    const hit=at.add(bent.mul(path)).toVar(), under=hit.z.negate().max(0).toVar(), onWall=wall.z.greaterThan(.5).toVar()
    const deepest=under.min(4)
    const g=select(onWall,vec2(hit.xy.dot(vec2(wall.y.negate(),wall.x)),hit.z),hit.xy).toVar()
    // Tiles of ten centimetres, each a little different, their joints darker with age
    const q=g.div(.1).toVar(), fine=smoothstep(.01,.06,blur).oneMinus().toVar(), one=q.fract().sub(.5).abs().toVar()
    const joint=near(one.x.max(one.y).sub(.5).mul(.1),.0022,blur.min(.02)).mul(fine).toVar()
    const tile=vec3(.80,.835,.82).mul(hash(q.floor()).sub(.5).mul(.11,fine).add(1)).mul(noise(hit.xy.mul(.6)).mul(.045).add(1)).toVar()
    tile.mulAssign(joint.mul(-.34).add(1))
    // The lines of the lanes with their bars, a cross on the wall at either end
    const wide=select(long,2.514,2.7938), first=select(long,51.96,22.95), v0=select(long,9.74,36.05), v1=select(long,59.75,61.1)
    const off=hit.x.sub(first).div(wide).fract().sub(.5).mul(wide).toVar(), v=hit.y
    const bar=c=>near(v.sub(c),.125,blur).mul(near(off,.5,blur))
    const lane=near(off,.125,blur).mul(smoothstep(v0.add(1.85),v0.add(1.9),v),smoothstep(v1.sub(1.9),v1.sub(1.85),v).oneMinus())
      .max(bar(v0.add(2))).max(bar(v1.sub(2))).max(select(long,bar(v0.add(20.5)).max(bar(v0.add(29.5))),0))
    const cross=near(off,.125,blur).mul(step(.3,under)).max(near(under.sub(.55),.125,blur).mul(near(off,.5,blur))).mul(step(.5,wall.y.abs()))
    // The leisure pool: two lines and the ring for ball games
    const play=near(hit.y.sub(15.7),.1,blur).max(near(hit.y.sub(18.2),.1,blur)).mul(smoothstep(24.3,24.35,hit.x),smoothstep(36.1,36.15,hit.x).oneMinus())
      .max(near(hit.xy.sub(vec2(33.2,24.4)).length().sub(2.03),.09,blur))
    const dark=select(long.or(short),select(onWall,cross,lane),select(onWall.or(tub),0,play)).toVar()
    // A dark row along the surface shows where the water ends
    dark.assign(dark.max(select(onWall,smoothstep(.10,.11,under).oneMinus(),0)))
    // The ropes above throw their shadows, softer the deeper the water
    const lane_=hit.x.sub(first).div(wide).toVar(), which=lane_.round().toVar(), last=select(long,9.5,7.5)
    const rope=which.greaterThan(.5).and(which.lessThan(last)).and(long.or(short)).and(long.or(which.lessThan(3.5)).or(which.mod(2).greaterThan(.5)))
    tile.mulAssign(near(lane_.sub(which).mul(wide),.07,deepest.mul(.05).add(.03)).mul(select(rope,-.42,0)).add(1))
    tile.assign(mix(tile,vec3(.012,.026,.075).mul(joint.mul(.7).add(1)),dark))
    // Pale steps climb out of the leisure pool
    const stair=select(pool.equal(0).and(hit.x.lessThan(24.42),hit.y.greaterThan(11.4),hit.y.lessThan(13.7)),hit.x.sub(22.96).div(.36).floor().add(1).mul(.25),9).toVar()
    const deep=under.min(stair).toVar(), way=path.mul(deep.div(under.max(.01))).toVar()
    If(stair.lessThan(5),()=>{tile.mulAssign(near(hit.x.sub(22.96).div(.36).fract().sub(.5).abs().sub(.5),.06,.03).mul(-.75).add(1))})
    // The same waves as lenses: where their curves gather the light it is bright
    const xx=float(0).toVar(), xy=float(0).toVar(), yy=float(0).toVar()
    Loop(WAVES,({i})=>{
      const w=wave.element(i).toVar(), k=w.xy.length().toVar()
      const c=w.w.mul(sin(hit.xy.dot(w.xy).add(t.mul(w.z),float(i).mul(2.4)))).div(k).mul(exp(k.mul(span.length()).pow2().mul(-.18))).toVar()
      xx.addAssign(c.mul(w.x,w.x))
      xy.addAssign(c.mul(w.x,w.y))
      yy.addAssign(c.mul(w.y,w.y))
    })
    const lens=deep.mul(.25).add(.12).mul(form.w,calm,1.25).toVar()
    const det=xx.mul(lens).add(1).mul(yy.mul(lens).add(1)).sub(xy.mul(lens).pow2()).toVar()
    const net=det.mul(det).add(.035).inverseSqrt().min(4.2).toVar()
    tile.mulAssign(mix(1,net.mul(.82),select(onWall,.35,.62)))
    // What the water takes, down from the surface and back to the eye, and its own blue
    const gone=exp(way.add(deep.mul(1.1)).mul(vec3(-.46,-.118,-.045))).toVar()
    color.assign(tile.mul(gone).add(vec3(.008,.105,.215).mul(exp(way.add(deep).mul(-.16)).oneMinus())))
  }
}

// The tiles around: wet where swimmers climb out, drier further away, here and
// there a puddle. Water fills the joints, darkens the tile and mirrors the hall.
export function wetNodes() {
  const edge=uniformArray(edges,'vec4')
  return function wet(at,color,rise,rough,gloss,f0) {
    const p=at.xy.toVar(), off=float(99).toVar()
    Loop(PARTS,({i:k})=>{
      const d=float(-99).toVar()
      Loop(EDGES,({i})=>{
        const e=edge.element(k.mul(EDGES).add(i)).toVar()
        d.assign(d.max(select(e.w.greaterThan(.5),e.xy.dot(p).sub(e.z),-99)))
      })
      off.assign(off.min(d))
    })
    const n=noise(p.mul(1.15)).mul(.6).add(noise(p.mul(3.7)).mul(.3),noise(p.mul(11.3)).mul(.14)).toVar()
    const inHall=p.x.greaterThan(19.3).and(p.y.greaterThan(6.6))
    const film=select(inHall,smoothstep(-.06,.10,n.add(mix(.20,-.50,smoothstep(.2,2.1,off)))),0).toVar()
    const damp=select(inHall,smoothstep(-.35,.25,n.add(mix(.28,-.45,smoothstep(.2,2.8,off)))),0).toVar()
    color.mulAssign(damp.mul(-.13).sub(film.mul(.14)).add(1))
    rough.assign(mix(rough,.09,film).sub(damp.mul(.04)).max(.08))
    rise.mulAssign(film.mul(-.8).add(1))
    gloss.assign(mix(gloss,1,film))
    f0.assign(mix(f0,vec3(.022),film))
  }
}
