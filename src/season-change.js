// How one season becomes another. Time, place and front stand in a few uniforms; every shader works out for itself how far the change has come where it
// is. Nothing here knows of trees or ground, so season.js, season-fx.js and wind.js may all read it.
//   season.set(1.6)                 at once
//   season.set(2,10)                in ten seconds, every tree in its own time
//   season.sweep(2,{x,z,speed})     as a wave from a place, metres a second
//   season.play(0,1,{x,z,speed,each,wind,loose})   the same for a film, returns a promise
//   season.gust({x,z})              only the wind front, and what it takes along
import { Vector2, Vector4 } from 'three/webgpu'
import { Fn, If, float, int, mix, select, smoothstep, vec2, vec3 } from 'three/tsl'
import { uniform, uniformArray } from './gpu-uniform.js'
import { setWind, wind as weather } from './wind.js'
import { mobile } from './device.js'

const query=new URLSearchParams(globalThis.location?.search ?? ''), clamp=v=>Math.min(2,Math.max(0,Number.isFinite(+v)&&v!==''?+v:1)), start=clamp(query.get('season') ?? 1)
// On computers the year is always on the page, or the first move of the slider would load it all again (the user's remark). Not in the film, which needs every
// millisecond, and on phones only when asked for, for the sake of their memory. ?season=off: without.
export const seasons=query.get('season')!=='off' && (query.has('season') || !mobile && !query.has('demo'))
const LONG=-1e5, born=globalThis.performance?.now() ?? 0
export const now=()=>100+(performance.now()-born)/1000
export const clock=uniform(100).onRenderUpdate(()=>now())
// before, after, when it began, seconds that one tree takes
const turn=uniform(new Vector4(start,start,LONG,4))
// from where, seconds the front needs for a metre, seconds by which places differ
const front=uniform(new Vector4(0,0,0,0))
// strength of its wind, how much it takes along, 1: leaves go and buds come (from autumn backwards), number of the change
const way=uniform(new Vector4(0,0,0,0))
export const change={turn,front,way}
// Most of the time nothing changes. 1: one season everywhere, 2: and it is summer, the season in which everything was made: the shaders leave out their sums.
export const calm=uniform(0).onRenderUpdate(()=>{const t=turn.value, f=front.value;if (season.calm_!=null) return season.calm_;return hand.value.w>.5 || t.x!==t.y && now()<t.z+t.w+f.w+3000*f.z ? 0 : t.y===1 ? 2 : 1})
// While a hand holds the slider every place has the season that the hand had a moment ago, the later the farther it is from the visitor. So each move runs
// outwards as a ring: quick moves make narrow rings close together, slow ones wide and gentle ones. hand: from where, and 1 while it is so; rings: the
// season at RINGS distances, up to FAR metres.
const RINGS=48, FAR=300, PACE=48
const hand=uniform(new Vector4(0,0,0,0)), trail=Array.from({length:RINGS},()=>new Vector4(start,0,0,0)), rings=uniformArray(trail,'vec4')
const ringAt=(x,z)=>Math.min(RINGS-1.001,Math.max(0,(Math.hypot(x-hand.value.x,z-hand.value.y)+(ruffle_(x,z)-.5)*7)/FAR*(RINGS-1)))
const held=xz=>{
  const at=xz.sub(hand.xy).length().add(ruffle(xz).sub(.5).mul(7)).div(FAR/(RINGS-1)).clamp(0,RINGS-1.001).toVar(), i=int(at).toVar()
  return mix(rings.element(i).x,rings.element(i.add(1)).x,at.fract())
}
// How fast it changes there, 0 to 1: the wind goes with the ring.
const stir=xz=>{const at=xz.sub(hand.xy).length().div(FAR/(RINGS-1)).clamp(0,RINGS-2.001).toVar(), i=int(at).toVar();return rings.element(i).y}
// What lies in a branch is worked out nowhere else: so the place is taken first, outside of it.
const either=(xz_,own,other,still=turn.y)=>seasons ? Fn(()=>{
  const xz=xz_.toVar(), out=float(still).toVar()
  If(hand.w.greaterThan(.5),()=>{out.assign(other(xz))}).ElseIf(calm.lessThan(.5),()=>{out.assign(own(xz))})
  return out
})() : own(xz_)

// The front is no circle: it comes earlier here and later there, over some twenty metres.
const ruffle=p=>p.x.mul(.113).add(p.y.mul(.071).sin().mul(1.7)).sin().mul(p.y.mul(.127).add(p.x.mul(.059).sin().mul(1.9)).sin()).mul(.5).add(.5)
const ruffle_=(x,z)=>Math.sin(x*.113+Math.sin(z*.071)*1.7)*Math.sin(z*.127+Math.sin(x*.059)*1.9)*.5+.5
export const arrival=xz=>turn.z.add(xz.sub(front.xy).length().mul(front.z)).add(ruffle(xz).mul(front.w))
const come=xz=>clock.sub(arrival(xz)).div(turn.w).clamp(0,1)
const soft=p=>p.mul(p).mul(p.mul(-2).add(3))
export const seasonAt=xz=>either(xz,xz=>mix(turn.x,turn.y,soft(come(xz))),held)
// Trees on the way back from autumn stand bare for a moment: until then they have the old season, from then on the new one.
export const treeSeasonAt=xz=>either(xz,xz=>{const p=come(xz).toVar();return select(way.z.greaterThan(.5),select(p.lessThan(.5),turn.x,turn.y),mix(turn.x,turn.y,soft(p)))},held)
// 1: a leaf or flower is there, 0: gone. grain: its own number.
export const leafedAt=(xz,grain_)=>either(vec3(xz,grain_),v=>{const p=come(v.xy).toVar(), g=v.z.mul(.26);return select(way.z.greaterThan(.5),smoothstep(g.add(.02),g.add(.17),p).oneMinus().add(smoothstep(g.add(.56),g.add(.72),p)),1)},()=>float(1),1)
// The same for script.
export function seasonNear(x,z) {
  if (hand.value.w>.5) {const a=ringAt(x,z), i=Math.floor(a);return {season:trail[i].x+(trail[i+1].x-trail[i].x)*(a-i),bare:false}}
  const t=turn.value, f=front.value, p=Math.min(1,Math.max(0,(now()-t.z-Math.hypot(x-f.x,z-f.y)*f.z-ruffle_(x,z)*f.w)/t.w)), back=way.value.z>.5
  return {season:back?p<.5?t.x:t.y:t.x+(t.y-t.x)*p*p*(3-2*p),bare:back&&p>0&&p<1}
}
// The wind that runs LEAD seconds ahead of a change and blows for BLOW seconds: 0 to about 1. wind.js adds it to its own gusts, so crowns, grass,
// petals and leaves all feel it pass.
export const LEAD=.5, BLOW=3.2
const gusty=(xz_,own,other)=>seasons ? Fn(()=>{const xz=xz_.toVar(), out=float(0).toVar();If(hand.w.greaterThan(.5),()=>{out.assign(other(xz))}).ElseIf(way.x.greaterThan(0),()=>{out.assign(own(xz))});return out})() : own(xz_)
export const frontAt=xz=>gusty(xz,xz=>{const t=clock.sub(arrival(xz)).add(LEAD).toVar();return smoothstep(0,.6,t).mul(smoothstep(1.4,BLOW+1,t).oneMinus()).mul(way.x)},stir)
// Which way it blows: outwards from where the change began.
export const frontWay=xz=>{const to=xz.sub(select(hand.w.greaterThan(.5),hand.xy,front.xy)).toVar();return select(front.z.greaterThan(0).or(hand.w.greaterThan(.5)),to.div(to.length().max(.5)),vec2(.86,.51))}

let job=0, show=null, glide=0
const heard=new Set()
export const onChange=f=>heard.add(f), tell=what=>{for (const f of heard) f(what)}
let past=null
function settle(v) {
  hand.value.w=0;past=null
  turn.value.set(v,v,LONG,4);front.value.set(0,0,0,0);way.value.set(0,0,0,way.value.w)
  show?.(v)
  tell({from:v,to:v})
}
function begin(from,to,{x=null,z=null,speed=14,each=null,seconds=null,wind=1,loose=1,ruffled=null,reach=260,extra=.6}={}) {
  cancelAnimationFrame(job);cancelAnimationFrame(glide)
  if (past) from=past[0].v
  hand.value.w=0;past=null
  from=clamp(from);to=clamp(to)
  const back=from>1.15&&to<=1.05, wave=x!==null&&speed>0, all=seconds ?? 9, own=each ?? (wave?8:all*.6), rough=ruffled ?? (wave?1.6:Math.max(0,all-own))
  turn.value.set(from,to,now()+(wave?LEAD:.01),own)
  front.value.set(x ?? 0,z ?? 0,wave?1/speed:0,rough)
  way.value.set(wind,loose,back?1:0,way.value.w%500+1)
  const began=turn.value.z, last=began+(wave?reach/speed:0)+rough+own
  tell({from,to,until:last+2})
  // The whole wind rises with it, and falls again by itself.
  weather.extra=Math.max(weather.extra,extra*wind)
  return new Promise(done=>{
    const step=()=>{
      const t=now()
      show?.(from+(to-from)*Math.min(1,Math.max(0,(t-began)/(last-began))))
      if (t<began+own) weather.extra=Math.max(weather.extra,extra*wind*.8)
      if (t<last+2) return void (job=requestAnimationFrame(step))
      settle(to);done()
    }
    step()
  })
}
export const season={
  get now() {return past?.to ?? turn.value.y},
  set(v,seconds=0) {
    cancelAnimationFrame(job);cancelAnimationFrame(glide)
    if (seconds>0) return begin(turn.value.y,v,{seconds,wind:.5,loose:.7,extra:.5})
    settle(clamp(v))
  },
  sweep(to,{x=0,z=0,speed=14,soft=null,...more}={}) {return begin(turn.value.y,to,{x,z,speed,each:soft?Math.max(2,soft/speed):null,...more})},
  play(from,to,how) {return begin(from,to,how)},
  gust({x=null,z=null,speed=9,wind=1,loose=.6,extra=.5}={}) {const s=turn.value.y;return begin(s,s,{x,z,speed,wind,loose,extra,each:3})},
  // The wind for a film or a picture, without keeping it: season.wind('breezy').
  wind(name) {setWind(name,false)},
  // The slider in the menu: rings round x,z, see above.
  pull(v,{x=0,z=0}={}) {
    const to=clamp(v)
    if (past) {past.to=to;if (now()>past.told+1) {past.told=now();tell({from:past[0].v,to,until:now()+FAR/PACE+2})};return}
    cancelAnimationFrame(job);cancelAnimationFrame(glide)
    // What lies round the visitor now, perhaps a change half way, is the past of the hand.
    const first=Array.from({length:RINGS},(_,k)=>seasonNear(x+k*FAR/(RINGS-1),z).season), t0=now()
    past=first.map((v,k)=>({t:t0-k*FAR/(RINGS-1)/PACE,v}));past.to=to;past.told=t0
    trail.forEach((r,k)=>r.set(first[k],0,0,0))
    hand.value.set(x,z,0,1);turn.value.set(to,to,LONG,4);front.value.set(0,0,0,0);way.value.set(0,0,0,way.value.w)
    let then=t0
    const step=()=>{
      const t=now(), dt=Math.min(.1,t-then), last=past[0].v, d=past.to-last
      then=t
      const v=Math.abs(d)<.002 ? past.to : last+Math.sign(d)*Math.min(Math.abs(d),Math.abs(d)*(1-Math.exp(-dt/.09))+.0005,dt*5)
      past.unshift({t,v})
      let i=0, still=true
      for (let k=0;k<RINGS;k++) {
        const at=t-k*FAR/(RINGS-1)/PACE
        while (i<past.length-2&&past[i+1].t>at) i++
        const a=past[i], b=past[Math.min(i+1,past.length-1)], share=a.t>b.t ? Math.min(1,Math.max(0,(a.t-at)/(a.t-b.t))) : 0, now_=a.v+(b.v-a.v)*share
        const speed=a.t>b.t ? Math.abs(a.v-b.v)/(a.t-b.t) : 0
        trail[k].set(now_,trail[k].y+(Math.min(1,speed*1.3)-trail[k].y)*Math.min(1,dt*7),0,0)
        if (now_!==past.to) still=false
      }
      past.length=Math.min(past.length,i+3)
      if (trail[0].y>.05) weather.extra=Math.max(weather.extra,.45*trail[0].y)
      // For whoever asks which seasons are on show at all.
      turn.value.x=Math.min(past.to,...trail.map(r=>r.x));turn.value.y=Math.max(past.to,...trail.map(r=>r.x))
      if (still&&past.length>2&&trail.every(r=>r.y<.02)) return settle(past.to)
      glide=requestAnimationFrame(step)
    }
    tell({from:first[0],to,until:t0+FAR/PACE+2})
    step()
  },
  // A season dragged on the slider: the trees follow at their own pace, not at that of the hand.
  drift(v,rate=.20) {
    cancelAnimationFrame(job);cancelAnimationFrame(glide)
    hand.value.w=0;past=null
    const to=clamp(v);let at=seasonNear(0,0).season, then=performance.now()
    way.value.set(0,0,0,way.value.w)
    const step=()=>{
      const t=performance.now(), d=to-at, most=rate*Math.min(.1,(t-then)/1000)*Math.min(1,.25+Math.abs(d)*3);then=t
      at=Math.abs(d)<=most?to:at+Math.sign(d)*most
      turn.value.set(at,at,LONG,4)
      if (at!==to) glide=requestAnimationFrame(step);else tell({from:to,to})
    }
    tell({from:at,to})
    step()
  },
}
// A trial: the place for it in the menu comes when the user wants it.
export function slider() {
  globalThis.season=season
  const box=document.createElement('label'), bar=document.createElement('input'), text=document.createElement('span')
  Object.assign(bar,{type:'range',min:0,max:2,step:.01,value:start})
  box.style.cssText='position:fixed;left:50%;bottom:14px;transform:translateX(-50%);z-index:50;display:flex;gap:10px;align-items:center;padding:7px 14px;border-radius:18px;background:#0008;color:#fff;font:13px system-ui'
  bar.style.width='220px'
  const say=v=>{text.textContent='季节 '+(+v).toFixed(2)}
  show=v=>{bar.value=v;say(v)}
  bar.oninput=()=>{say(bar.value);season.drift(bar.value)}
  for (const e of ['pointerdown','mousedown','touchstart','keydown','wheel']) box.addEventListener(e,q=>q.stopPropagation())
  box.append('春',bar,'秋',text)
  show(start)
  if (query.has('slider')) document.body.append(box)
}
