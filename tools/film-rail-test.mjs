// The film's camera rail, checked without a browser: node tools/film-rail-test.mjs
// With --poses it prints every camera position of the take as JSON instead, for
// tools/film-clearance.py.
//
// --film inside: the film through the houses (src/film-inside.js) in place of the
// demo film, by tools/film-rail-inside.mjs. With --public <folder>, the site's
// data, it also checks the seconds of the doors against the floors themselves.
if (process.argv.includes('--film') && process.argv[process.argv.indexOf('--film')+1]!=='1') {
  await import('./film-rail-inside.mjs')
  process.exit(process.exitCode ?? 0)
}
import assert from 'node:assert/strict'
import {take,settle,measured,length,hold,opening} from '../src/film-shots.js'
import {pose,travel,track,speedAt,railLength,measure,uprightFov} from '../src/film-rail.js'
import {recorder,markAt,transfers,FREEZE} from '../src/film-stats.js'
import {watcher,listed,work,WORK} from '../src/film-ready.js'

const deg=180/Math.PI
const at=t=>pose(take,t,settle(take),{still:true})
const [slow,fast]=take.parts
const wrap=a=>Math.atan2(Math.sin(a),Math.cos(a))
// Fastest turn, tilt and change of lens between two seconds of the take, by the second.
function rates(from,to,dt=1/60) {
  const out={yaw:0,pitch:0,fov:0}
  let p=at(from)
  for (let t=from+dt;t<=to+1e-9;t+=dt) {
    const q=at(t)
    out.yaw=Math.max(out.yaw,Math.abs(wrap(q.yaw-p.yaw))*deg/dt)
    out.pitch=Math.max(out.pitch,Math.abs(q.pitch-p.pitch)*deg/dt)
    out.fov=Math.max(out.fov,Math.abs(q.fov-p.fov)/dt)
    p=q
  }
  return out
}
// How far off the middle of the picture a point is, in degrees.
const off=(p,[x,y,z])=>Math.hypot(wrap(Math.atan2(-(x-p.x),-(z-p.z))-p.yaw),Math.atan2(y-p.y,Math.hypot(x-p.x,z-p.z))-p.pitch)*deg

if (process.argv.includes('--poses')) {
  const poses=[]
  for (let t=0;t<=take.seconds+1e-9;t+=.05) poses.push({t:+t.toFixed(2),...at(t)})
  process.stdout.write(JSON.stringify({take:{seconds:take.seconds,datum:take.datums[1],poses}}))
  process.exit(0)
}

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

test('a look by the second rests on a repeated target and turns one way to the next',()=>{
  // A camera that hardly moves, and targets east, then north-east, north, west of it.
  const shot={seconds:9,path:[[0,0,0],[0,0,-.01]],
    gaze:[[0,[10,0,0]],[2,[10,0,0]],[4,[10,0,-10]],[6,[0,0,-10]],[9,[-10,0,0]]]}
  const yaw=t=>pose(shot,t,0).yaw*deg
  assert.ok(Math.abs(yaw(0)+90)<.1 && Math.abs(yaw(1)-yaw(0))<.02 && Math.abs(yaw(2)-yaw(0))<.02,'east, at rest')
  assert.ok(Math.abs(yaw(4)+45)<.2 && Math.abs(yaw(6))<.2,'through the targets on their seconds')
  assert.ok(Math.abs(yaw(9)-90)<.1)
  let last=yaw(2), fastest=0
  for (let t=2.02;t<=9;t+=.02) {
    const now=yaw(t)
    assert.ok(now>=last-1e-9,`turns back at ${t.toFixed(2)} s`)
    fastest=Math.max(fastest,(now-last)/.02)
    last=now
  }
  assert.ok(fastest<60,'and without a jerk: '+fastest.toFixed(0)+' degrees a second at most')
  // The share: 1 looks at the target, 0 where the way leads (north here), half of it halfway.
  const part={...shot,rail:undefined,gazeShare:[[0,1],[1,0]]}
  assert.ok(Math.abs(pose(part,0,0).yaw*deg+90)<.1 && Math.abs(pose(part,1,0).yaw*deg)<.1)
  assert.ok(Math.abs(pose(part,.5,0).yaw*deg+45)<.1)
})

test('the film is one take: 43 s of slow pass and 25 s of flight, without a cut',()=>{
  assert.equal(take.seconds,68)
  assert.equal(length,68)
  assert.deepEqual(take.parts.map(part=>[part.id,part.from]),[['pass',0],['flight',43]])
  assert.ok(length>=65 && length<=75)
  assert.ok(fast.from>=35 && fast.from<=45,'the slow part is 35 to 45 s')
  assert.ok(hold>=1 && hold<=5)
  // The names of the places come in their order, four in the pass, each for a few seconds.
  const captions=take.captions
  assert.ok(captions.every((caption,i)=>!i || caption.at>=captions[i-1].at+captions[i-1].seconds),'no name over another')
  assert.deepEqual(captions.filter(caption=>caption.at<fast.from).map(caption=>caption.name),['Buck Fountain','Ladner Clock Tower','Koerner Library','Main Mall'])
  assert.ok(captions.at(-1).arrival && captions.at(-1).at+captions.at(-1).seconds<=take.seconds)
  assert.equal(take.maps[0].at,0)
  assert.ok(take.maps.every((map,i)=>!i || map.at>take.maps[i-1].at))
  assert.equal(take.maps.at(-1).hold,null,'the flight takes the nearest map, as a walk does')
  assert.ok(take.maps.at(-1).at<=fast.from)
  // The walk is started where the take begins: within the ring it loads around a visitor.
  const start=at(0)
  assert.ok(Math.hypot(start.x-opening.pose.x,start.z-opening.pose.z)<12,'the first picture is where the walk has loaded')
})

test('the pass is no faster than a visitor who runs, and turns from one thing to the next without haste',()=>{
  for (let t=0;t<=fast.from;t+=.05) assert.ok(speedAt(take,t)<=4.2501,`${speedAt(take,t).toFixed(2)} m/s at ${t.toFixed(2)} s`)
  const all=rates(0,fast.from)
  assert.ok(all.yaw<=24,`turns ${all.yaw.toFixed(1)} degrees a second`)
  assert.ok(all.pitch<=6,`tilts ${all.pitch.toFixed(1)} degrees a second`)
  assert.ok(all.fov<=2,`zooms ${all.fov.toFixed(2)} degrees a second`)
  // Slow at the fountain and in front of the glass: the two things it is close to.
  assert.ok(rates(0,7).yaw<=2 && speedAt(take,5)<=2)
  assert.ok(rates(28,30).yaw<=2 && speedAt(take,29)<=2.5)
  for (let t=0;t<=fast.from;t+=.5) {
    const p=at(t)
    assert.ok(p.fov>=40 && p.fov<=62,`lens ${p.fov}`)
    assert.ok([p.x,p.y,p.z,p.yaw,p.pitch].every(Number.isFinite))
  }
  assert.ok(Math.abs(measured(slow).metres-railLength(take)+measured(fast).metres)<.5,'the two parts are the whole rail')
  // The point the walk loads around runs ahead only where the camera looks
  // ahead, never further than a phone keeps hold of what it loaded there
  // (4 m of margin around the camera and 0.6 s of patience: 6.4 m at a
  // runner's pace), and not at all in the flight.
  let furthest=0
  for (let t=0;t<=take.seconds;t+=.1) {
    const lead=track(take.lead,t)
    assert.ok(lead>=0 && lead<=1.5)
    if (lead<=.01) continue
    const p=at(t), q=at(t+lead), dx=q.x-p.x, dz=q.z-p.z, far=Math.hypot(dx,dz)
    furthest=Math.max(furthest,far)
    if (lead>=1) {
      const off=Math.abs(wrap(Math.atan2(-dx,-dz)-p.yaw))*deg
      assert.ok(off<75,`looks ${off.toFixed(0)} degrees off its way at ${t.toFixed(1)} s`)
    }
  }
  assert.ok(furthest>4.5 && furthest<=6.4,`the point is ${furthest.toFixed(1)} m ahead at most`)
  assert.equal(track(take.lead,7),0)
  for (let t=fast.from;t<=take.seconds;t+=.5) assert.equal(track(take.lead,t),0)
  assert.ok(measured(slow).metres>100 && measured(slow).metres<180)
})

test('it looks at what it names: the Learning Centre over the water, the clock tower, the glass of Koerner, the mall',()=>{
  const portal=[50,93,-57], water=[29.63,86.64,-45.4], dial=[10.45,118,-55.55], shaft=[10.45,100,-55.55], glass=[-80,97.5,11.6]
  for (const t of [0,3,6]) {
    const p=at(t)
    assert.ok(off(p,portal)<3,`the portal is ${off(p,portal).toFixed(1)} degrees off at ${t} s`)
    // The pool lies under it in the picture, within the lower half of a 50 degree lens.
    assert.ok(off(p,water)<25,`the water is ${off(p,water).toFixed(1)} degrees off at ${t} s`)
    assert.ok(p.y-86.637>.5 && p.y-86.637<1.2,'low over the water')
  }
  const tower=at(15.5)
  assert.ok(off(tower,shaft)<3 && off(tower,dial)<27,'the whole tower, its dial inside a 54 degree lens')
  assert.ok(Math.hypot(tower.x-10.45,tower.z+55.55)>30,'from far enough to see all of it')
  for (const t of [28,29,30]) assert.ok(off(at(t),glass)<2,`the glass is ${off(at(t),glass).toFixed(1)} degrees off at ${t} s`)
  assert.ok(at(29).y-89.46<2.5,'low before the glass')
  // From 38 s it looks where it goes: north along the mall, a little up into the crowns.
  const north=Math.atan2(.472,.882)*deg
  for (const t of [39,41,43]) {
    const p=at(t)
    assert.ok(Math.abs(p.yaw*deg-north)<4,`heading ${(p.yaw*deg).toFixed(1)} at ${t} s`)
    assert.ok(p.pitch*deg>3 && p.pitch*deg<6)
  }
})

test('the take has no joint where the flight begins',()=>{
  const m=measure(take)
  assert.ok(m.jump<=m.speed/120*1.2,'no jump between two pictures')
  const e=.05, a=at(fast.from-e), b=at(fast.from), c=at(fast.from+e)
  const heading=(p,q)=>Math.atan2(-(q.x-p.x),-(q.z-p.z))*deg, climb=(p,q)=>Math.atan2(q.y-p.y,Math.hypot(q.x-p.x,q.z-p.z))*deg
  assert.ok(Math.abs(heading(a,b)-heading(b,c))<.5,'same heading')
  assert.ok(Math.abs(climb(a,b)-climb(b,c))<.5,'same climb')
  assert.ok(Math.abs(wrap(a.yaw-c.yaw))*deg<.2 && Math.abs(a.pitch-c.pitch)*deg<.2 && Math.abs(a.fov-c.fov)<.2,'same look and lens')
  assert.ok(Math.abs(speedAt(take,fast.from-e)-speedAt(take,fast.from+e))<.2,'same speed')
  assert.ok(Math.abs(speedAt(take,fast.from)-4.25)<.01,'at a runner\'s pace')
})

test('the flight is fast, steady and ends at rest beyond the garden',()=>{
  const flown=measured(fast), turn=rates(fast.from,take.seconds)
  assert.ok(flown.top>=20 && flown.top<=40,`fastest ${flown.top.toFixed(1)} m/s`)
  assert.ok(turn.yaw<=10,`turns ${turn.yaw.toFixed(1)} degrees a second`)
  assert.ok(turn.pitch<=6,`tilts ${turn.pitch.toFixed(1)} degrees a second`)
  assert.ok(turn.fov<=2,`zooms ${turn.fov.toFixed(2)} degrees a second`)
  assert.ok(Math.abs(take.rail.pace.scale-1)<1e-3,'the speeds as written cover the rail')
  assert.ok(speedAt(take,take.seconds)<.01)
  const end=at(take.seconds), key=take.keys.at(-1)
  assert.ok(Math.hypot(end.x-key[0],end.z-key[1])<.01,'ends on the last key')
  assert.ok(Math.abs(end.y-(take.datums[2].y+key[2]))<.01)
  assert.ok(flown.metres>300,'far enough to need new data')
  // Fast until the arrival, never faster than a visitor who runs after it.
  assert.ok(Math.abs(speedAt(take,take.arrive)-4.25)<.01)
  for (let t=take.arrive;t<=take.seconds;t+=.1) assert.ok(speedAt(take,t)<=4.26,`${speedAt(take,t)} m/s at ${t} s`)
  for (let t=fast.from+.5;t<take.arrive-.2;t+=.1) assert.ok(speedAt(take,t)>4.25)
})

test('it crosses the terrace and the parkade roof high up, out of the reach of page light, and rests over the lawn',()=>{
  // Metres down the garden's axis from the place called Rose Garden: the terrace
  // lies from −24 to 9, the wall and the roof of the parkade from 9 to 16.
  const [px,pz]=[-197.35,-287.86], down=p=>(p.x-px)*-.47+(p.z-pz)*-.883, level=take.datums[2].y
  let crossed=0
  for (let t=fast.from;t<=take.seconds;t+=.05) {
    const p=at(t), d=down(p)
    if (d<-24 || d>16) continue
    crossed++
    assert.ok(p.y-level>=25,`${(p.y-level).toFixed(1)} m over the terrace at ${t.toFixed(2)} s`)
    assert.ok(speedAt(take,t)>=9,'and quickly')
  }
  assert.ok(crossed>20)
  // A phone that arrives fast has the slabs of terrace and roof before their
  // paving, and page light makes such a slab black. Its lists are complete to
  // 40 m at most (public/finishes/atlas-views), so it reaches no further from
  // the camera. Whatever of the two is in the picture must be further away:
  // on an upright phone, whose lens is the widest, and on wide screens.
  const slab=[]
  for (let d=-24;d<=16;d+=2) for (let across=-30;across<=30;across+=5) slab.push([px-.47*d+.883*across,level+.6,pz-.883*d-.47*across])
  let nearest=Infinity
  for (const aspect of [9/19.5,9/16,16/9,2.4]) for (let t=fast.from;t<=take.seconds;t+=.05) {
    const p=at(t), up=Math.tan(uprightFov(p.fov,aspect)*Math.PI/360), side=up*aspect
    const sy=Math.sin(p.yaw), cy=Math.cos(p.yaw), sp=Math.sin(p.pitch), cp=Math.cos(p.pitch)
    for (const [x,y,z] of slab) {
      const dx=x-p.x, dy=y-p.y, dz=z-p.z
      const ahead=-sy*cp*dx+sp*dy-cy*cp*dz
      if (ahead<=0) continue
      const right=cy*dx-sy*dz, above=sy*sp*dx+cp*dy+cy*sp*dz
      if (Math.abs(right)>side*ahead || Math.abs(above)>up*ahead) continue
      const far=Math.hypot(dx,dy,dz)
      nearest=Math.min(nearest,far)
      assert.ok(far>40,`the slab is ${far.toFixed(1)} m away in the picture at ${t.toFixed(2)} s, ${aspect<1 ? 'upright' : 'wide'}`)
    }
  }
  assert.ok(nearest<80,'and it does come into the picture, from afar: '+nearest.toFixed(1)+' m')
  const end=at(take.seconds)
  assert.ok(down(end)>=40,'the last picture is from beyond the wall')
  assert.ok(end.y-level>=7 && end.y-level<=14)
  assert.ok(Math.abs(end.pitch*deg+3.6)<.01,'looking a little down at the far shore')
})

test('the rail follows the ground levels the page reads',()=>{
  const first=at(0), middle=at(30), last=at(take.seconds), [water,mall,terrace]=take.datums
  const lifted=datum=>datum.y+(datum===terrace ? -2 : 1)
  settle(take,lifted)
  const a=pose(take,0,0,{still:true}), b=pose(take,30,0,{still:true}), c=pose(take,take.seconds,0,{still:true})
  assert.ok(Math.abs(a.y-first.y)<1e-6,'the water of the fountain is a built level and is not read')
  // The rail is a little longer now, so the same second is a few centimetres further along it.
  assert.ok(Math.abs(b.y-middle.y-1)<.03,'the mall carries the camera')
  assert.ok(Math.abs(c.y-last.y+2)<1e-6,'the end follows the terrace')
  assert.ok(Math.abs(take.rail.pace.scale-1)<2e-3,'and the speeds still cover it')
  assert.ok(Math.abs(at(30).y-middle.y)<1e-9 && Math.abs(at(take.seconds).y-last.y)<1e-9,'and back')
  // The mall's level is read on while the camera is over the water: the stretch
  // of the rail from the third key on is the first that it carries.
  const {way,path}=take.rail
  assert.ok(water.fixed && mall.until>0 && way(mall.until)<path.mark(2),'no level changes under the camera')
  assert.equal(terrace.until,0,'ground far from the visitor is not asked for while the film runs')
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
  rec.mark('pass','Through the centre','part')
  rec.mark('pass','One')
  for (let i=0;i<300;i++) rec.frame('pass',10)                // 3 s at 100 fps
  rec.mark('pass','Two')
  rec.frame('pass',120)
  for (let i=0;i<99;i++) rec.frame('pass',20)                 // then 2.1 s with one long frame
  const sum=rec.summary('pass')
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
  assert.equal(markAt(sum.marks,0,'part').label,'Through the centre')
  assert.deepEqual(sum.longest.did,[],'a frame that only drew')
  assert.equal(sum.freezes.count,0,'120 ms is a long frame, not a picture that stood still')
  assert.ok(sum.quiet.frames===400 && Math.abs(sum.quiet.average-sum.average)<1e-9,'nothing arrived: every frame is a quiet one')
  const empty=rec.summary('flight')
  assert.equal(empty.frames,0)
  assert.equal(empty.average,null)
  assert.equal(empty.longest,null)
  const few=recorder()
  for (let i=0;i<50;i++) few.frame('flight',16.7)
  assert.equal(few.summary('flight').low,null,'no slowest hundredth of fifty frames')
  assert.equal(few.summary('flight').refresh,null)
})

test('every frame is counted; a freeze is a frame of a quarter second; quiet frames are those in and after which nothing was done',()=>{
  const rec=recorder()
  rec.mark('pass','One')
  for (let i=0;i<300;i++) rec.frame('pass',10)                       // 3 s at 100 fps, nothing arrives
  rec.frame('pass',300,['shaders','uploaded'])                        // a freeze with a shader in it
  rec.frame('pass',40)                                                // the frame after it: not quiet
  for (let i=0;i<20;i++) rec.frame('pass',20,i%2 ? ['uploaded'] : []) // uploads in every other frame: only the first of these is quiet
  for (let i=0;i<200;i++) rec.frame('pass',10)                       // the first of these follows an upload
  const sum=rec.summary('pass')
  assert.equal(sum.frames,522)
  assert.ok(Math.abs(sum.seconds-5.74)<1e-9,'the part lasted as long as it lasted')
  assert.ok(Math.abs(sum.average-522/5.74)<1e-9,'the average is of all frames')
  assert.deepEqual(sum.longest,{ms:300,t:3.3,did:['shaders','uploaded']})
  assert.equal(FREEZE,250)
  assert.equal(sum.freezes.count,1)
  assert.ok(Math.abs(sum.freezes.seconds-.3)<1e-9)
  assert.deepEqual(sum.freezes.list,[{t:3.3,ms:300,did:['shaders','uploaded']}])
  assert.deepEqual(sum.freezes.why.map(({name,frames})=>[name,frames]),[['shaders',1],['uploaded',1]])
  assert.equal(sum.work.frames,11)
  assert.deepEqual(sum.work.why.map(({name,frames})=>[name,frames]),[['uploaded',11],['shaders',1]])
  assert.equal(sum.quiet.frames,300+1+199,'not the frame after work')
  assert.ok(Math.abs(sum.quiet.seconds-5.01)<1e-9 && Math.abs(sum.quiet.average-500/5.01)<1e-9)
  assert.ok(sum.curve.length>=5 && sum.curve.some(point=>point.worst<4),'the shade reaches down to the freeze')
  assert.equal(markAt(sum.marks,3.2).label,'One','a mark stands where the film was')
  const empty=rec.summary('flight')
  assert.ok(empty.frames===0 && empty.average===null && empty.longest===null && empty.quiet.average===null && empty.freezes.count===0)
})

test('what was done in a frame is read from the counters of the walk and of the renderer, once a frame',()=>{
  const memory={geometries:10,textures:5,attributes:40,indexAttributes:10,programs:8}
  const stage={renderer:{info:{memory},_pipelines:{caches:new Map()}},traffic:()=>({decoded}),renderStats:()=>stats,walls:()=>walls,pending:null}
  let decoded=0, stats={steps:0,pages:0}, walls={active:0}
  const doing=work(stage)
  assert.deepEqual(doing.read(),[],'the first reading has nothing to compare with')
  assert.deepEqual(doing.read(),[])
  memory.attributes+=4; memory.geometries++
  assert.deepEqual(doing.read(),['uploaded'])
  assert.deepEqual(doing.read(),[],'once')
  memory.programs+=2; stage.renderer._pipelines.caches.set('a',1)
  assert.deepEqual(doing.read(),['shaders'])
  stage.renderer._pipelines.caches.set('b',1)
  assert.deepEqual(doing.read(),['shaders'],'a pipeline of shaders that were there')
  decoded+=1e6
  assert.deepEqual(doing.read(),['unpacked'])
  stage.pending=Promise.resolve()
  assert.deepEqual(doing.read(),[],'an area that is asked for is waited for, not done')
  stage.pending=null
  assert.deepEqual(doing.read(),['unpacked'],'an area that came in')
  stats={steps:1,pages:0}
  assert.deepEqual(doing.read(),['uploaded'],'a step of the light pages')
  walls={active:1}
  assert.deepEqual(doing.read(),['uploaded'],'a glass wall')
  memory.geometries-=2; memory.attributes-=8
  assert.deepEqual(doing.read(),['released'])
  memory.geometries-=2; memory.textures++
  assert.deepEqual(doing.read(),['uploaded'],'something came and something went')
  memory.texturesSize=(memory.texturesSize ?? 0)+4e6
  assert.deepEqual(doing.read(),['uploaded'],'a full texture in the place of its small first version: the same number, more bytes')
  // The original WebGL renderer, and the stand-in of tools/film-run-test.mjs, which has neither.
  const old=work({renderer:{info:{memory:{geometries:1,textures:1},programs:[1,2]}},traffic:()=>({decoded:0})})
  old.read()
  assert.deepEqual(old.read(),[])
  const bare=work({renderer:{getContext:()=>null},traffic:()=>({decoded:0})})
  bare.read()
  assert.deepEqual(bare.read(),[])
  assert.deepEqual(Object.keys(WORK),['shaders','uploaded','unpacked'])
})

test('what the film asks of the loading: the court by name and by place, the ground along the rail, the end of the flight',()=>{
  const {street,rest,ground}=take
  assert.equal(street.tiles.length,8)
  assert.equal(street.tiles.filter(name=>/^props\/0_-?\d+_-?\d+$/.test(name)).length,2,'two large tiles')
  assert.equal(street.tiles.filter(name=>/^props\/cells\/1_-?\d+_-?\d+_\d+$/.test(name)).length,6,'six packets of small pieces')
  // The court lies between 58.6 and 93.9 m along Main Mall, from 5.45 m west to 13.35 m east of its middle, at 89.15 to 89.75 m.
  const along=(s,off)=>[-87.5+.46947156*s+.88294759*off,-70+.88294759*s-.46947156*off]
  const inside=(s,off,y)=>{ const [x,z]=along(s,off); return street.court(x,y,z) }
  assert.ok(inside(76,4,89.45) && inside(58.7,-5.4,89.2) && inside(93.8,13.3,89.7))
  assert.ok(!inside(76,4,89.1) && !inside(76,4,89.8),'not the bed of the garden below, not a bench above')
  assert.ok(!inside(58.5,4,89.45) && !inside(94,4,89.45) && !inside(76,-5.5,89.45) && !inside(76,13.4,89.45))
  // The small pieces are asked for when the fountain is behind the camera and the court not yet before it,
  // and given back when the court is behind: where is the court in the picture at those seconds?
  const centre=[...along(76,4)], angle=t=>{ const p=at(t); return Math.abs(wrap(Math.atan2(-(centre[0]-p.x),-(centre[1]-p.z))-p.yaw))*deg }
  assert.ok(street.from<street.until && street.until<=fast.from)
  assert.ok(angle(street.from)>100,'behind the camera when its pieces are asked for: '+angle(street.from).toFixed(0))
  assert.ok(angle(street.until)>100,'and behind it again when they are given back: '+angle(street.until).toFixed(0))
  let first=null, last=null
  for (let t=0;t<=fast.from;t+=.25) if (angle(t)<45) { first??=t; last=t }
  assert.ok(first>=street.from+4 && last<=street.until-1,'in the picture from '+first+' to '+last+' s')
  // The camera is over the court itself for some of that time.
  const on=[]
  for (let t=0;t<=fast.from;t+=.5) { const p=at(t); if (street.court(p.x,89.45,p.z)) on.push(t) }
  assert.ok(on[0]>street.from && on.at(-1)<street.until && on.length>=20,'over the court from '+on[0]+' to '+on.at(-1)+' s')
  assert.ok(ground>=37 && ground<=60,'the ground along the rail: no less than a walker gets, no more than a phone keeps anyway')
  assert.ok(rest.ground>=60 && rest.ground<=165 && rest.far>=rest.ground && rest.before>=30 && rest.linger>0 && rest.linger<=5)
  // The flight says what it does.
  const flown=take.captions.find(caption=>caption.at>=fast.from)
  assert.equal(flown.words,'Only its end is loaded ahead')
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
  assert.deepEqual(net.seen,{files:3,bytes:5000,network:3000,cache:2000,hidden:1,unsized:1,last:2600})
  // A browser that gives no size for a file of the page's own server: counted, its bytes are not.
  const shy=transfers(1000,'https://example.org')
  shy.read([{name:'https://example.org/a.bin',startTime:1100,encodedBodySize:0,transferSize:0,responseEnd:1200},
    {name:'https://example.org/b.bin',startTime:1100,encodedBodySize:3000,transferSize:3300,responseEnd:1300}])
  assert.deepEqual(shy.seen,{files:2,bytes:3000,network:3000,cache:0,hidden:0,unsized:1,last:1300})
})

console.log(`${passed} checks passed`)
for (const part of take.parts) {
  const m=measured(part), turn=rates(part.from,part.from+m.seconds)
  console.log(`${part.id.padEnd(7)} ${String(m.seconds).padStart(2)} s  ${m.metres.toFixed(1).padStart(6)} m  fastest ${m.top.toFixed(1).padStart(5)} m/s  turn ${turn.yaw.toFixed(1)} deg/s  tilt ${turn.pitch.toFixed(1)} deg/s`)
}
