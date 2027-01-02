// The wind of the whole campus. One rough strength is chosen (Walk settings, ?wind=still|light|breezy|strong); how hard it blows at a
// place, and from where, comes from a noise picture that drifts downwind, so no two trees and no two metres of lawn move alike.
// air: x how far leaves move (1 = light), y how far a crown of 10 m sways (m), z the clock of the wind (s), w its speed (m/s).
// The clock runs faster in a stronger wind and never jumps when the strength changes.
import * as T from 'three/webgpu'
import { Fn, If, cameraPosition, float, renderGroup, smoothstep, texture, vec2, vec3, vec4 } from 'three/tsl'
import { uniform } from './gpu-uniform.js'
import { rough } from './tier.js'
import { frontAt, seasons } from './season-change.js'

export const forces={still:'Still',light:'Light',breezy:'Breezy',strong:'Strong'}
const LEVELS=[[0,0,.5,.3],[1,.012,1,2.5],[2.6,.07,1.35,6],[5,.22,1.8,11]], names=Object.keys(forces), key='ubc-walk.wind.v1'
const AREA=210                    // metres the noise picture covers before it repeats
const saved=()=>{try {return localStorage.getItem(key)} catch {return null}}
const asked=new URLSearchParams(globalThis.location?.search ?? '').get('wind')??saved()
// extra: more strength for a moment (the front of a season on its way, a scene of a film); it falls back by itself.
export const wind={force:names.includes(asked)?asked:'light',extra:0,now:0}
wind.now=names.indexOf(wind.force)

const state=new T.Vector4(0,0,0,0), moved=new T.Vector2()
export const air=uniform(state).setGroup(renderGroup)
const drift=uniform(moved).setGroup(renderGroup), swept=uniform(0).setGroup(renderGroup)
function level(at) {
  const k=Math.min(names.length-1.001,Math.max(0,at)), i=Math.floor(k), t=k-i
  return LEVELS[i].map((a,j)=>a+(LEVELS[i+1][j]-a)*t)
}
function settle() {
  const [leaf,sway,,speed]=level(wind.now)
  state.x=leaf;state.y=sway;state.w=speed
}
settle()
export function setWind(force,keep=true) {
  if (!names.includes(force)) return
  wind.force=force
  if (keep) try {localStorage.setItem(key,force)} catch {}
}
export function blow(dt) {
  dt=Math.min(.1,Math.max(0,dt))
  wind.extra*=Math.exp(-dt/4)
  if (wind.extra<.01) wind.extra=0
  const goal=names.indexOf(wind.force)+wind.extra
  // A wind takes a few seconds to rise or to fall.
  wind.now+=(goal-wind.now)*(1-Math.exp(-dt/1.6))
  if (Math.abs(goal-wind.now)<.002) wind.now=goal
  settle()
  const rate=level(wind.now)[2]
  state.z+=dt*rate
  swept.value=(swept.value+dt*state.w*.8)%40000
  moved.x=(moved.x-dt*state.w*.86/AREA)%1
  moved.y=(moved.y-dt*state.w*.51/AREA)%1
}
// For the flag and the sound: 1 in the wind that was there before the choice.
export const strength=()=>({leaf:state.x,speed:state.w,level:wind.now})

// r how hard, g how far it turns, b a shift in time; joins at its edges.
let picture=null
function noisePicture() {
  const n=64, data=new Uint8Array(4*n*n), die=(x,y,k)=>{let h=Math.imul(x+1,374761393)^Math.imul(y+1,668265263)^Math.imul(k+1,2147483647);h=Math.imul(h^h>>>13,1274126177);return ((h^h>>>16)>>>0)/4294967296}
  const layer=(x,y,cells,k)=>{
    const u=x/n*cells, v=y/n*cells, i=Math.floor(u), j=Math.floor(v), s=t=>t*t*(3-2*t), a=s(u-i), b=s(v-j), q=(p,r)=>die(p%cells,r%cells,k)
    return (q(i,j)*(1-a)+q(i+1,j)*a)*(1-b)+(q(i,j+1)*(1-a)+q(i+1,j+1)*a)*b
  }
  for (let c=0;c<3;c++) {
    const values=new Float32Array(n*n)
    let low=1e9, high=-1e9
    for (let y=0;y<n;y++) for (let x=0;x<n;x++) {
      const v=layer(x,y,5,10*c)+.55*layer(x,y,11,10*c+1)+.3*layer(x,y,23,10*c+2)
      values[y*n+x]=v;low=Math.min(low,v);high=Math.max(high,v)
    }
    values.forEach((v,i)=>{data[4*i+c]=255*(v-low)/(high-low)})
  }
  for (let i=0;i<n*n;i++) data[4*i+3]=255
  const t=new T.DataTexture(data,n,n)
  t.wrapS=t.wrapT=T.RepeatWrapping
  t.magFilter=t.minFilter=T.LinearFilter
  t.needsUpdate=true
  return t
}
// At a place: the way it blows (x,z), how hard (about .3 to 1.9, 1 on the whole) and a shift in time for what flutters there.
// One reading of the picture; for a whole plant ask at its root. Phones at Low have one even wind.
export function windAt(xz) {
  if (rough()) return vec4(.86,.51,1,xz.dot(vec2(.05,.03)))
  const n=texture(picture??=noisePicture(),xz.div(AREA).add(drift)).level(0).toVar()
  const turn=n.y.sub(.5).mul(1.1)
  return vec4(vec2(.86,.51).add(vec2(-.51,.86).mul(turn)).normalize(),seasons ? n.x.mul(1.6).add(.3).add(frontAt(xz).mul(1.6)) : n.x.mul(1.6).add(.3),n.z.mul(9)).toVar()
}
// A point of a tree or shrub, moved with its crown: trunk, limbs and leaves ask the same and stay together. The trunk leans with the
// gust and swings back, each tree in its own time; the boughs work a little against it. Far off it fades before the pictures of trees begin.
export function swayed(at,root,here=windAt(root.xz),from=cameraPosition) {
  if (rough()) return at
  const near=smoothstep(65,120,from.xz.sub(root.xz).length()).oneMinus(), far=crownShift(at,at.y.sub(root.y),here).mul(near)
  return at.add(vec3(far.x,float(0),far.y))
}
// How far (x,z) a twig hangs from its place, `up` metres over the foot of its tree. The shade on the ground asks as well (tree-shade.js).
export function crownShift(at,up,here) {
  const high=up.max(0).div(10).min(2.4), lift=high.mul(high.sqrt())
  const swing=air.z.mul(1.7).add(here.w).sin().mul(.42), bough=at.xz.dot(vec2(1.05,.83)).add(at.y.mul(.55)).add(air.z.mul(2.9)).sin().mul(.24)
  return here.xy.mul(here.z.mul(swing.add(bough).add(.62)).mul(lift,air.y))
}
// Gusts that run over a lawn as waves, after Ghost of Tsushima (GDC 2021): bands some metres wide, bent and broken, with still grass
// between them. 0 upright, 1 laid over. First it also made laid grass lighter, near and far; the user saw colour change instead of
// grass move, strongest in the shade, and wants no change of colour. noise: the computed one, for no picture is free in these shaders.
export const wavy=air.x.div(4).min(1)
export const waveOver=(xz,noise)=>Fn(()=>{
  const out=float(0).toVar()
  If(wavy.greaterThan(.01),()=>{
    const u=xz.dot(vec2(.86,.51)).sub(swept).toVar(), v=xz.dot(vec2(-.51,.86)).toVar()
    const wide=noise(vec2(u.add(swept.mul(.4)).div(41),v.div(57).add(11))), band=noise(vec2(u.div(5.5),v.div(15).add(wide.mul(2)))), small=noise(vec2(u.add(swept.mul(.12)).div(2.7),v.div(5.2).add(37)))
    out.assign(smoothstep(.38,.68,band.mul(.7).add(small.mul(.3))).mul(smoothstep(.15,.50,wide).mul(.6).add(.4)).mul(wavy))
  })
  return out
})().toVar()
