// The film's camera rails, checked without a browser: node tools/film-rail-test.mjs
// With --poses it prints every camera position of the film as JSON instead, for
// tools/film-clearance.py.
import assert from 'node:assert/strict'
import {shots,settle,length,hold} from '../src/film-shots.js'
import {pose,travel,track,speedAt,railLength,measure,uprightFov} from '../src/film-rail.js'
import {recorder,markAt,transfers} from '../src/film-stats.js'
import {watcher,listed} from '../src/film-ready.js'

const deg=180/Math.PI
const base=shot=>settle(shot)
const at=(shot,t)=>pose(shot,t,base(shot),{still:true})

if (process.argv.includes('--poses')) {
  const out={}
  for (const shot of shots) {
    const step=shot.part==='travel' ? .02 : .1, poses=[]
    for (let t=0;t<=shot.seconds+1e-9;t+=step) poses.push({t:+t.toFixed(2),...at(shot,t)})
    out[shot.id]={part:shot.part,seconds:shot.seconds,datum:shot.datum,poses}
  }
  process.stdout.write(JSON.stringify(out))
  process.exit(0)
}

const picture=shots.filter(shot=>shot.part==='picture'), flight=shots.find(shot=>shot.part==='travel')
let passed=0
function test(name,run) {
  run()
  passed++
  console.log('ok  ',name)
}

test('easing runs from 0 to 1 and never backward',()=>{
  for (const [a,b] of [[.3,.3],[.35,0],[0,.4],[.1,.35],[0,0]]) {
    assert.equal(travel(0,a,b),0)
    assert.ok(Math.abs(travel(1,a,b)-1)<1e-12)
    let last=0
    for (let u=0;u<=1;u+=.001) {
      const s=travel(u,a,b)
      assert.ok(s>=last-1e-12,`backward at ${u} with ${a}, ${b}`)
      last=s
    }
  }
})

test('a value by the second rests on its keys',()=>{
  const keys=[[0,2],[4,6],[10,6],[12,0]]
  assert.equal(track(keys,-1),2)
  assert.equal(track(keys,4),6)
  assert.equal(track(keys,7),6)
  assert.equal(track(keys,2),4)
  assert.equal(track(keys,99),0)
})

test('the film is 31 s of pictures and 31 s of travel',()=>{
  assert.equal(picture.reduce((sum,shot)=>sum+shot.seconds,0),31)
  assert.equal(flight.seconds,31)
  assert.equal(length,62)
  assert.ok(hold>=1 && hold<=5)
  assert.equal(shots.at(-1),flight)
  assert.ok(picture.every(shot=>shot.cut),'every picture shot begins with a cut')
  assert.ok(!flight.cut,'the flight goes on without one')
})

test('the slow shots stay slow',()=>{
  for (const shot of picture) {
    const m=measure(shot)
    assert.ok(m.speed<=4.5,`${shot.id} moves at ${m.speed.toFixed(2)} m/s`)
    assert.ok(m.yawRate<=8,`${shot.id} turns ${m.yawRate.toFixed(1)} degrees a second`)
    assert.ok(m.pitchRate<=4,`${shot.id} tilts ${m.pitchRate.toFixed(1)} degrees a second`)
    assert.ok(m.fovRate<=2,`${shot.id} zooms ${m.fovRate.toFixed(2)} degrees a second`)
    for (let t=0;t<=shot.seconds;t+=.5) {
      const p=at(shot,t)
      assert.ok(p.fov>=40 && p.fov<=62,`${shot.id} lens ${p.fov}`)
      assert.ok([p.x,p.y,p.z,p.yaw,p.pitch].every(Number.isFinite))
    }
  }
})

test('the flight takes the last picture over as it is',()=>{
  const before=picture.at(-1), a=at(before,before.seconds), b=at(flight,0)
  assert.ok(Math.hypot(a.x-b.x,a.y-b.y,a.z-b.z)<1e-6,'same place')
  assert.ok(Math.abs(a.yaw-b.yaw)*deg<1e-6 && Math.abs(a.pitch-b.pitch)*deg<1e-6,'same direction')
  assert.equal(a.fov,b.fov)
  assert.ok(Math.abs(speedAt(before,before.seconds)-speedAt(flight,0))<1e-6,'same speed')
  const e=.05, a0=at(before,before.seconds-e), b1=at(flight,e)
  const heading=(p,q)=>Math.atan2(-(q.x-p.x),-(q.z-p.z))*deg, climb=(p,q)=>Math.atan2(q.y-p.y,Math.hypot(q.x-p.x,q.z-p.z))*deg
  assert.ok(Math.abs(heading(a0,a)-heading(b,b1))<.5,'same heading')
  assert.ok(Math.abs(climb(a0,a)-climb(b,b1))<.5,'same climb')
  assert.ok(!before.drift && !flight.drift,'no drift across the join')
})

test('the flight is fast, steady and ends at rest in the garden',()=>{
  const m=measure(flight)
  assert.ok(m.speed>=20 && m.speed<=40,`fastest ${m.speed.toFixed(1)} m/s`)
  assert.ok(m.yawRate<=10,`turns ${m.yawRate.toFixed(1)} degrees a second`)
  assert.ok(m.pitchRate<=6,`tilts ${m.pitchRate.toFixed(1)} degrees a second`)
  assert.ok(m.fovRate<=2,`zooms ${m.fovRate.toFixed(2)} degrees a second`)
  assert.ok(m.jump<=m.speed/120*1.2,'no jump between two pictures')
  assert.ok(Math.abs(flight.rail.pace.scale-1)<1e-3,'the speeds as written cover the path')
  assert.ok(speedAt(flight,flight.seconds)<.01)
  const end=at(flight,flight.seconds), key=flight.keys.at(-1)
  assert.ok(Math.hypot(end.x-key[0],end.z-key[1])<.01,'ends on the last key')
  assert.ok(Math.abs(end.y-(flight.datumTo.y+key[2]))<.01)
  assert.ok(railLength(flight)>300,'far enough to need new data')
  // Fast until the arrival, never faster than a visitor who runs after it.
  assert.ok(Math.abs(speedAt(flight,flight.arrive)-4.25)<.01)
  for (let t=flight.arrive;t<=flight.seconds;t+=.1) assert.ok(speedAt(flight,t)<=4.26,`${speedAt(flight,t)} m/s at ${t} s`)
  for (let t=6;t<flight.arrive-.2;t+=.1) assert.ok(speedAt(flight,t)>4.25)
})

test('the flight follows the ground levels the page reads',()=>{
  const still=at(flight,0), stillEnd=at(flight,flight.seconds)
  const lifted=datum=>datum.y+(datum===flight.datumTo ? -2 : 1)
  const before=picture.at(-1)
  const a=pose(before,before.seconds,settle(before,lifted),{still:true}), b=pose(flight,0,settle(flight,lifted),{still:true})
  assert.ok(Math.abs(a.y-b.y)<1e-6,'still joined after the mall level changed')
  assert.ok(Math.abs(b.y-still.y-1)<1e-6)
  const end=pose(flight,flight.seconds,settle(flight,lifted),{still:true})
  assert.ok(Math.abs(end.y-stillEnd.y+2)<1e-6,'the end follows the terrace')
  const again=at(flight,0)
  assert.ok(Math.abs(again.y-still.y)<1e-9,'and back')
  const fixed=shots.find(shot=>shot.datum.fixed)
  assert.equal(settle(fixed,()=>0),fixed.datum.y,'a built level is not read from the ground')
})

test('an upright screen gets a wider lens, a wide one the lens as written',()=>{
  assert.equal(uprightFov(50,16/9),50)
  assert.equal(uprightFov(50,1),50)
  const tall=uprightFov(50,9/19.5)
  assert.ok(tall>50 && tall<=78)
  assert.ok(uprightFov(58,.46)<=78)
  assert.ok(uprightFov(50,.8)>=50)
})

test('the figures of a part: average, slowest hundredth, longest frame, a point a second',()=>{
  const rec=recorder()
  rec.mark('picture','One')
  for (let i=0;i<300;i++) rec.frame('picture',10)             // 3 s at 100 fps
  rec.mark('picture','Two')
  rec.frame('picture',120)
  for (let i=0;i<99;i++) rec.frame('picture',20)              // then 2.1 s with one long frame
  const sum=rec.summary('picture')
  assert.equal(sum.frames,400)
  assert.ok(Math.abs(sum.seconds-5.1)<1e-9)
  assert.ok(Math.abs(sum.average-400/5.1)<1e-9)
  // The slowest four frames: 120 ms and three of 20 ms.
  assert.ok(Math.abs(sum.low-4000/180)<1e-9,'slowest 1 % '+sum.low)
  assert.equal(sum.longest.ms,120)
  assert.ok(Math.abs(sum.longest.t-3.12)<1e-9)
  assert.equal(markAt(sum.marks,sum.longest.t).label,'Two')
  assert.equal(markAt(sum.marks,2.9).label,'One')
  assert.equal(sum.over50,1)
  assert.equal(sum.curve.length,5)
  assert.ok(Math.abs(sum.curve[0].fps-100)<1e-9 && Math.abs(sum.curve[0].worst-100)<1e-9)
  assert.ok(Math.abs(sum.curve[3].worst-1000/120)<1e-9,'the shade reaches down to the long frame')
  assert.equal(sum.refresh,100,'the screen shows 100 a second')
  const empty=rec.summary('travel')
  assert.equal(empty.frames,0)
  assert.equal(empty.average,null)
  assert.equal(empty.longest,null)
  const few=recorder()
  for (let i=0;i<50;i++) few.frame('travel',16.7)
  assert.equal(few.summary('travel').low,null,'no slowest hundredth of fifty frames')
  assert.equal(few.summary('travel').refresh,null)
})

test('frames in which something arrived are left out of the figures and keep their place in time',()=>{
  const rec=recorder()
  rec.mark('picture','One')
  for (let i=0;i<200;i++) rec.frame('picture',10)             // 2 s at 100 fps
  rec.skip('picture',300,['light'])                           // a stall while light pages arrive
  for (let i=0;i<20;i++) rec.skip('picture',10,['light','walls'])
  for (let i=0;i<150;i++) rec.frame('picture',10)             // 1.5 s more
  rec.mark('picture','Two')
  rec.skip('picture',100,['files'])
  for (let i=0;i<100;i++) rec.frame('picture',10)
  rec.frame('picture',40)
  const sum=rec.summary('picture')
  assert.equal(sum.frames,451)
  assert.ok(Math.abs(sum.seconds-5.14)<1e-9,'the part lasted as long as it lasted')
  assert.ok(Math.abs(sum.counted-4.54)<1e-9)
  assert.ok(Math.abs(sum.average-451/4.54)<1e-9,'the average is of the counted frames in their own time')
  assert.equal(sum.longest.ms,40,'the stall of 300 ms is not a frame of drawing')
  assert.ok(Math.abs(sum.longest.t-5.14)<1e-9)
  assert.equal(sum.over50,0)
  assert.ok(Math.abs(sum.left.seconds-.6)<1e-9)
  assert.equal(sum.left.frames,22)
  assert.deepEqual(sum.left.spans.map(span=>[+span.from.toFixed(2),+span.to.toFixed(2),span.why.join()]),[[2,2.5,'light,walls'],[4,4.1,'files']])
  assert.deepEqual(sum.left.why.map(({name,seconds})=>[name,+seconds.toFixed(2)]),[['light',.5],['walls',.2],['files',.1]])
  assert.equal(markAt(sum.marks,4.05).label,'Two','a mark stands where the film was')
  // Three lines: a stretch that was left out ends one.
  assert.deepEqual([...new Set(sum.curve.map(point=>point.run))],[0,1,2])
  assert.ok(sum.curve.every(point=>Math.abs(point.fps-100)<4),'no point of the curve takes a left-out stretch for a slow second')
  assert.ok(sum.curve.every(point=>point.t<2 || point.t>2.5 && point.t<4 || point.t>4.1))
  const none=recorder()
  none.skip('picture',500,['files'])
  const all=none.summary('picture')
  assert.equal(all.frames,0)
  assert.equal(all.average,null)
  assert.ok(Math.abs(all.left.seconds-.5)<1e-9 && Math.abs(all.seconds-.5)<1e-9)
})

test('a place is complete when nothing is on its way and nothing changes any more',()=>{
  const queue={active:[0,0,0],waiting:[0,0,0],decoded:0}, pages={active:0,waiting:0}
  const stats={phase:'Ready',pages:0,glass:0}, walls={active:0,loading:0,pages:0,missing:0,fading:0}
  const map={wanted:4,current:-1,fade:0,loading:true,failed:false}, display={shadowUpdated:false}
  let range=0
  const stage={phone:true,pending:null,traffic:()=>queue,atlasTraffic:()=>pages,renderStats:()=>stats,walls:()=>walls,panorama:()=>map,
    lightRange:()=>range,light:{display:()=>display}}
  const guard=watcher(stage)
  let now=1000
  const frame=(change,options={still:true})=>{
    change?.()
    now+=20
    return guard.read(now,{gap:20,...options})
  }
  const frames=(n,change)=>{ for (let i=0;i<n;i++) frame(change) }
  guard.reset(now)
  assert.equal(guard.quiet,600,'a phone asks for a facade only when it has seen it for a while')
  stage.pending={}
  assert.deepEqual(frame().loading,['area','maps'])
  stage.pending=null
  queue.active[1]=3
  stats.phase='Textures'
  walls.missing=6
  assert.deepEqual(frame().loading,['files','light','walls','maps'])
  frames(40)
  assert.ok(!guard.complete(now) && !guard.loaded(now))
  assert.deepEqual(guard.open(now),['area','files','light','walls','maps'].slice(1),'the area has been quiet for long enough')
  // The files, the light pages and the map arrive; the page light spreads; the walls go up and fade in.
  queue.active[1]=0
  queue.decoded=5e6
  stats.phase='Ready'
  stats.pages=14
  Object.assign(map,{current:4,loading:false})
  walls.missing=0
  walls.active=6
  walls.fading=1
  assert.deepEqual(frame(),{loading:[],settling:['fade','wallfade','pages']})
  frames(60,()=>{
    range+=(60-range)*.1
    map.fade=Math.min(1,map.fade+.1)
    if (now>1900+300) walls.fading=0
  })
  assert.ok(guard.loaded(now),'everything is there')
  assert.ok(60-range<1 && guard.complete(now),'and at rest')
  // A shadow drawn again, a long frame: something still arrived. Only a camera at rest can tell.
  display.shadowUpdated=true
  assert.deepEqual(frame().settling,['shadow'])
  display.shadowUpdated=false
  assert.ok(!guard.complete(now))
  frames(6)
  assert.ok(guard.complete(now))
  now+=180
  assert.deepEqual(guard.read(now,{still:true,gap:200}).settling,['stall'])
  display.shadowUpdated=true
  assert.deepEqual(frame(null,{still:false}).settling,[],'a moving camera draws its shadows again as it goes')
  display.shadowUpdated=false
  // A sheet of walls that failed and a map that could not be fetched are not waited for.
  Object.assign(map,{wanted:7,current:4,failed:true})
  assert.deepEqual(frame().loading,[])
  // Progress: as long as bytes, pages or walls come in, the loading gets somewhere.
  guard.reset(now)
  walls.missing=5
  frames(100)
  assert.ok(guard.sinceProgress(now)>=1900,'five walls that never go up')
  frames(100,()=>{ if (now%400===0) walls.missing=Math.max(1,walls.missing-1) })
  assert.ok(guard.sinceProgress(now)<1900)
  assert.ok(guard.sinceLoad(now)<=20 && !guard.loaded(now))
  // A walk that lends none of the new readings (an older page) still gets an answer.
  const plain=watcher({pending:null,traffic:()=>queue,atlasTraffic:()=>pages})
  plain.reset(0)
  for (let t=20;t<=400;t+=20) plain.read(t,{still:true,gap:20})
  assert.ok(plain.complete(400) && plain.quiet===350)
  assert.equal(listed(['light','walls','range','pages']),'light pages, glass walls and page light spreading')
})

test('fetched files are counted from the start of the flight, by where they came from',()=>{
  const net=transfers(1000,'https://example.org/')
  net.read([
    {name:'https://example.org/a.bin',startTime:900,encodedBodySize:5000,transferSize:5300,responseEnd:1100},   // asked for before the flight
    {name:'https://example.org/b.bin',startTime:1200,encodedBodySize:3000,transferSize:3300,responseEnd:1900},
    {name:'https://example.org/c.bin',startTime:1300,encodedBodySize:2000,transferSize:0,responseEnd:1400},     // out of the cache
    {name:'https://other.example/d.webp',startTime:1500,encodedBodySize:0,transferSize:0,responseEnd:2600},     // sizes withheld
  ])
  assert.deepEqual(net.seen,{files:3,bytes:5000,network:3000,cache:2000,hidden:1,last:2600})
})

console.log(`${passed} checks passed`)
for (const shot of shots) {
  const m=measure(shot)
  console.log(`${shot.id.padEnd(9)} ${String(shot.seconds).padStart(2)} s  ${m.length.toFixed(1).padStart(6)} m  fastest ${m.speed.toFixed(1).padStart(5)} m/s  turn ${m.yawRate.toFixed(1)} deg/s  tilt ${m.pitchRate.toFixed(1)} deg/s`)
}
