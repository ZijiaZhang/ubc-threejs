// The film's camera rails, checked without a browser: node tools/film-rail-test.mjs
// With --poses it prints every camera position of the film as JSON instead, for
// tools/film-clearance.py.
import assert from 'node:assert/strict'
import {shots,settle,length,hold} from '../src/film-shots.js'
import {pose,travel,track,speedAt,railLength,measure,uprightFov,filmClock} from '../src/film-rail.js'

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

test('the clock of the film never jumps and does not count a pause',()=>{
  const clock=filmClock()
  assert.equal(clock.tick(1/60),true)
  assert.ok(Math.abs(clock.time-1/60)<1e-12)
  assert.equal(clock.tick(1.6),true)                    // a long frame is a frame, the film moves a quarter second
  assert.ok(Math.abs(clock.time-1/60-.25)<1e-12)
  assert.ok(Math.abs(clock.late-1.35)<1e-12)
  assert.equal(clock.tick(30),false)                    // the device stood still: no frame
  assert.equal(clock.breaks,1)
  assert.equal(clock.tick(0),false)
  clock.reset()
  assert.equal(clock.time,0)
})

console.log(`${passed} checks passed`)
for (const shot of shots) {
  const m=measure(shot)
  console.log(`${shot.id.padEnd(9)} ${String(shot.seconds).padStart(2)} s  ${m.length.toFixed(1).padStart(6)} m  fastest ${m.speed.toFixed(1).padStart(5)} m/s  turn ${m.yawRate.toFixed(1)} deg/s  tilt ${m.pitchRate.toFixed(1)} deg/s`)
}
