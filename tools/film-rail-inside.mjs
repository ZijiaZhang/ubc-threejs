// A film that goes into houses, checked without a browser. Run by
//   node tools/film-rail-test.mjs --film inside [--public <folder>] [--poses]
// The word after --film is the word after ?demo=: src/film-<word>.js.
//
// Checks what every such film must keep: a rail without jumps or haste, houses
// that are asked for in time and let go, no more than three at once, names that
// do not lie over each other. With --public it walks the floors of the houses
// under the camera and says from which second to which it is in each of them:
// `in` and `out` of a stop must say the same. Prints a table of the take.
import fs from 'node:fs'
import {pose,speedAt,railLength,measure,standing} from '../src/film-rail.js'
import {housesAt} from '../src/film-stops.js'

const word=name=>process.argv.includes(name) ? process.argv[process.argv.indexOf(name)+1] : null
const film=await import(`../src/film-${word('--film')}.js`)
const {take,hold,opening,words}=film, deg=180/Math.PI
const at=t=>({...pose(take,t,0,{still:true}),floor:standing(take,t)})

if (process.argv.includes('--poses')) {
  const poses=[]
  for (let t=0;t<=take.seconds+1e-9;t+=.05) poses.push({t:+t.toFixed(2),...at(t)})
  fs.writeSync(1,JSON.stringify({take:{seconds:take.seconds,datum:take.datums[0],stops:take.stops,poses}}))
  process.exit(0)
}

let failed=0
const wrong=text=>{failed++;console.log('WRONG ',text)}
const check=(ok,text)=>ok || wrong(text)
const s=v=>v.toFixed(2)+' s'

// ---- the rail
const m=measure(take)
console.log(`${take.seconds} s, ${railLength(take).toFixed(1)} m · fastest ${m.speed.toFixed(1)} m/s · turns ${m.yawRate.toFixed(1)}, tilts ${m.pitchRate.toFixed(1)}, zooms ${m.fovRate.toFixed(1)} degrees a second at most`)
check(m.jump<=m.speed/120*1.2,'the camera jumps')
check(m.speed<=36,`${m.speed.toFixed(1)} m/s is faster than the loading keeps up with`)
check(Math.abs(take.rail.pace.scale-1)<1e-3,'the speeds as written do not cover the rail: '+take.rail.pace.scale)
for (let t=0;t<=take.seconds;t+=.25) {
  const p=at(t)
  if (![p.x,p.y,p.z,p.yaw,p.pitch,p.fov,p.floor].every(Number.isFinite)) wrong('no number at '+s(t))
  if (speedAt(take,t)<0) wrong('runs back at '+s(t))
}
const quick=[]
for (let t=0,p=at(0);t<take.seconds;t+=.1) {
  const q=at(t+.1), turn=Math.abs(Math.atan2(Math.sin(q.yaw-p.yaw),Math.cos(q.yaw-p.yaw)))*deg/.1
  if (turn>60) quick.push([t,turn])
  p=q
}
if (quick.length) wrong(`turns ${Math.max(...quick.map(q=>q[1])).toFixed(0)} degrees a second between ${s(quick[0][0])} and ${s(quick.at(-1)[0])}: more than 60 is a swing, not a look`)
const start=at(0), pivot=opening.pose
check(Math.hypot(start.x-pivot.x,start.z-pivot.z)<12,'the walk is started '+Math.hypot(start.x-pivot.x,start.z-pivot.z).toFixed(0)+' m from the first picture')
check(hold>=1 && hold<=5,'hold')
check(take.captions.every((c,i)=>!i || c.at>=take.captions[i-1].at+take.captions[i-1].seconds),'one name lies over another')
check(words.title && words.card && words.sub && words.result.doors,'words')

// ---- the houses
take.stops.forEach((stop,i)=>{
  const {name,fetch,in:from,out,drop}=stop, before=take.stops[i-1]
  check(fetch<from && from<out && out<=drop,`${name}: fetch, in, out and drop are not in that order`)
  check(fetch<=0 || from-fetch>=8,`${name} is fetched ${(from-fetch).toFixed(1)} s before its door, 8 at least`)
  check(!before || from>=before.out,`${name} begins before ${before?.name} ends`)
})
for (let t=0;t<=take.seconds;t+=.5) if (housesAt(take,t).length>(take.whole ? 4 : 3)) { wrong(`${housesAt(take,t).join(', ')} at once at ${s(t)}: that many are too much`); break }

const folder=word('--public')
if (folder) {
  const {decks}=await import('../src/room-walk.js')
  for (const stop of take.stops) {
    if (!stop.house) continue
    let floor
    if (stop.house==='BETY') {
      const {beatyFloor}=await import('../src/beaty-walk.js')
      floor=(x,z,y)=>beatyFloor(x,z,y,.05)
    } else floor=decks(JSON.parse(fs.readFileSync(`${folder}/rooms/${stop.house.toLowerCase()}/index.json`)))
    // Undefined outside, null at an obstacle, or the height of the floor.
    const spans=[], high=[]
    for (let t=0;t<=take.seconds;t+=.05) {
      const p=at(t), y=floor(p.x,p.z,p.floor,.05)
      if (y===undefined || p.y-p.floor>6) continue
      if (!spans.length || t>spans.at(-1)[1]+.3) spans.push([t,t])
      spans.at(-1)[1]=t
      if (typeof y==='number' && Math.abs(y-p.floor)>.06 && t>=stop.in && t<=stop.out) high.push([t,p.floor-y])
    }
    console.log(`${stop.name}: inside ${spans.map(([a,b])=>a.toFixed(2)+' to '+b.toFixed(2)).join(', ') || 'never'} · written ${stop.in} to ${stop.out}`)
    const hit=spans.find(([a,b])=>a<stop.out && b>stop.in)
    check(hit && (!stop.in || Math.abs(hit[0]-stop.in)<=.5) && (Math.abs(hit[1]-stop.out)<=.5 || stop.out>=take.seconds && hit[1]>=take.seconds-.1),`${stop.name}: in and out are not where the floor begins and ends`)
    if (high.length) wrong(`${stop.name}: the level of the keys is up to ${Math.max(...high.map(h=>Math.abs(h[1]))).toFixed(2)} m off its floor, first at ${s(high[0][0])}: the mirror and the walk need it exact`)
  }
} else console.log('without --public <folder>: the doors are not compared with the floors')

// ---- a table
console.log('   t      x       z      y   over the floor   m/s   yaw  pitch  lens  there')
for (let t=0;t<=take.seconds;t+=Math.max(1,take.seconds/25)) {
  const p=at(t), n=(v,w,d=1)=>v.toFixed(d).padStart(w), stop=take.stops.find(({in:a,out})=>t>=a && t<out)
  console.log(`${n(t,5)} ${n(p.x,7)} ${n(p.z,7)} ${n(p.y,6)} ${n(p.y-p.floor,10,2)} ${n(speedAt(take,t),12)} ${n(p.yaw*deg,6,0)} ${n(p.pitch*deg,5,0)} ${n(p.fov,6,0)}  ${stop?.name ?? 'outdoors'} · ${housesAt(take,t).join(' ')}`)
}
console.log(failed ? failed+' wrong' : 'the rail is sound')
process.exitCode=failed ? 1 : 0
