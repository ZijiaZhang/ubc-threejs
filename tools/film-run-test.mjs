// The film's director (src/film.js) played through without a browser, against
// a page and a walk that are only as real as the director needs: elements that
// remember what was written to them, a clock that the test turns, and a loader
// that answers after a set time. It shows that the phases follow each other,
// that the film begins when its first picture is complete and visits no other
// place before, that the camera never jumps and nothing is black, what is
// counted, and what the result says. It cannot show a single picture.
//   node tools/film-run-test.mjs
import assert from 'node:assert/strict'
import {registerHooks} from 'node:module'

registerHooks({
  load(url,context,next) {
    return url.endsWith('.css') ? {format:'module',source:'',shortCircuit:true} : next(url,context)
  },
})

let clock=1000
function element() {
  const classes=new Set(), found=new Map(), heard={}
  return {
    hidden:false,textContent:'',scrollTop:0,children:[],attributes:{},style:{setProperty() {}},
    get className() { return [...classes].join(' ') },
    set className(value) {
      classes.clear()
      for (const name of String(value).split(/\s+/).filter(Boolean)) classes.add(name)
    },
    classList:{add:name=>classes.add(name),remove:name=>classes.delete(name),contains:name=>classes.has(name)},
    set innerHTML(value) {},
    querySelector(selector) { return found.get(selector) ?? found.set(selector,element()).get(selector) },
    get firstElementChild() { return this.first??=element() },
    get lastElementChild() { return this.final??=element() },
    append(...nodes) { this.children.push(...nodes) },
    replaceChildren(...nodes) { this.children=nodes },
    setAttribute(name,value) { this.attributes[name]=value },
    addEventListener(type,run) { (heard[type]??=[]).push(run) },
    send(type,event={}) { for (const run of heard[type] ?? []) run(event) },
    remove() { this.removed=true },
    before(node) { this.neighbour=node },
    focus() {},contains:()=>false,select() {},getContext:()=>null,
    getBoundingClientRect:()=>({width:0,height:0}),
  }
}
const ids={}, windowHeard={}, pageHeard={}
let copied=''
const listen=heard=>({
  addEventListener(type,run) { (heard[type]??=[]).push(run) },
  removeEventListener(type,run) { heard[type]=(heard[type] ?? []).filter(one=>one!==run) },
})
Object.assign(globalThis,listen(windowHeard),{
  document:{createElement:element,getElementById:id=>ids[id]??=element(),hidden:false,activeElement:null,execCommand:()=>false,...listen(pageHeard)},
  matchMedia:()=>({matches:false}),innerWidth:1920,innerHeight:1080,devicePixelRatio:1,location:{origin:'http://localhost'},
})
// The clock on the wall, for the one check that waits in real time.
const wall=globalThis.performance
Object.defineProperty(globalThis,'performance',{value:{now:()=>clock},configurable:true})
Object.defineProperty(globalThis,'navigator',{configurable:true,value:{
  userAgent:'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36',
  clipboard:{writeText:async words=>{copied=words}},
}})

const player=await import('../src/film.js'), shots=await import('../src/film-shots.js')
const {take,opening,words:{title}}=shots, play=(stage,request)=>player.play(stage,{film:shots,...request})
const {pose}=await import('../src/film-rail.js')

// A walk as the film sees it. The loader: whenever the visitor is 8 m from the
// last request, the area takes `area` ms, and then `files` files take `file` ms.
// A phone forgets a place when the camera jumps to another, as it does to the
// beginning of the take: its light pages then take `pages` ms and spread
// outward, `walls` glass walls go up one every 95 ms after them and fade in,
// and the reflection map the film holds takes `map` ms and fades in. `redraw`:
// shadows that never come to rest. `late`: ms after the first request for it
// until the ground the film has asked for is there.
function walk({area=120,file=200,files=5,phone=false,pages=0,walls=0,map=0,redraw=false,late=0}={}) {
  const vector=()=>({x:0,y:0,z:0,set(x,y,z) { Object.assign(this,{x,y,z}) }})
  // street, ahead, aim, aloft: what the film asked of the loading, each with the time on the clock.
  const count={invalidate:0,resize:0,lens:0,reset:0,listen:0,stream:[],held:[],kept:[],street:[],ahead:[],aim:[],aloft:[]}
  let aimed=0
  const camera={position:vector(),rotation:{set(x,y,z) { Object.assign(this,{x,y,z}) }},fov:62,aspect:16/9,updateProjectionMatrix() { count.lens++ }}
  const view={position:vector(),yaw:0,pitch:0,speed:0,indoors:false,museum:false}
  let pending=null, done=null, due=0, at={x:1e9,z:1e9}, loading=0, until=0, decoded=0, before=0
  const light={phase:'Ready',due:0,pages:0,range:60}, glass={missing:0,active:0,next:0,fadeEnd:0}
  const bank={wanted:-1,current:-1,fade:0,loading:false,failed:false,due:0}, points=[]
  const stage={
    camera,view,count,steps:null,landed:null,menued:null,phone,
    state:{light:'gold',high:true,distant:true,baked:true,lod:'high',features:{}},
    light:{display:()=>({width:1920,height:1080,aa:'taa',shadow:2048,shadowUpdated:redraw}),invalidate() { count.invalidate++ },resize() { count.resize++; camera.fov=62 }},
    input:{reset() { count.reset++ },listen:async()=>{ count.listen++ }},
    map:{update() {}},
    // Ground that differs a little from what the take has written down, and
    // only where the walk has loaded it.
    ground:{sample:(x,z)=>Math.hypot(x-view.position.x,z-view.position.z)<150 ? {y:z<-250 ? 82.63 : 89.54} : null},
    aimGround(points,reach) {
      count.aim.push({points,reach,at:clock})
      aimed=points ? clock+late : 0
    },
    groundAwaited:()=>aimed && clock<aimed ? 3 : 0,
    keepStreet(names,fittings,inside) { count.street.push({names,fittings,inside,at:clock}) },
    ahead(points,names) { count.ahead.push({points,names,at:clock}) },
    aloft(on) { count.aloft.push(on) },
    renderer:{getContext:()=>null},
    traffic:()=>({active:[loading,0,0],waiting:[0,0,0],decoded}),
    atlasTraffic:()=>({active:0,waiting:0}),
    walkingStream(on) { count.stream.push(on) },
    get pending() { return pending },
    take(step) { stage.steps=step },
    land(spot) { stage.landed=spot },
    menu(choice) { stage.menued=choice },
    // Something that arrives on its own, in the middle of the film.
    fetch(ms,n=1) {
      loading=n
      until=clock+ms
    },
    // What main.js does after the film's step in every frame.
    after(now) {
      const gap=before ? now-before : 0
      before=now
      if (pending && now>=due) {
        done()
        pending=null
        loading=files
        until=now+file
      }
      if (loading && now>=until) {
        decoded+=loading*400000
        loading=0
      }
      if (!pending && Math.hypot(view.position.x-at.x,view.position.z-at.z)>8) {
        const jump=Math.hypot(view.position.x-at.x,view.position.z-at.z)>24
        at={x:view.position.x,z:view.position.z}
        pending=new Promise(resolve=>{done=resolve})
        due=now+area
        if (phone && jump) {
          Object.assign(light,{phase:'Textures',due:now+area+pages,pages:0,range:0})
          Object.assign(glass,{missing:walls,active:0,fadeEnd:0})
        }
      }
      if (!phone) return
      if (light.phase==='Textures' && now>=light.due) Object.assign(light,{phase:'Ready',pages:12})
      if (light.phase==='Ready') light.range+=(60-light.range)*(1-Math.exp(-gap/450))
      if (glass.missing && light.phase==='Ready' && now>=glass.next) {
        glass.missing--
        glass.active++
        glass.next=now+95
        glass.fadeEnd=now+300
      }
      if (bank.loading && now>=bank.due) Object.assign(bank,{loading:false,current:bank.wanted,fade:0})
      else if (bank.current===bank.wanted && bank.current>=0) bank.fade=Math.min(1,bank.fade+gap/320)
    },
    // Is everything of this place on the screen as it will stay?
    complete:()=>!pending && !loading && light.phase==='Ready' && 60-light.range<3 && !glass.missing && clock>=glass.fadeEnd &&
      bank.current===bank.wanted && (bank.current<0 || bank.fade===1),
  }
  if (phone) Object.assign(stage,{
    renderStats:()=>({phase:light.phase,pages:light.pages,glass:0}),
    lightRange:()=>light.range,
    walls:()=>({active:glass.active,loading:0,pages:1,missing:glass.missing,fading:Number(clock<glass.fadeEnd)}),
    panorama:()=>({...bank}),
    keepPanorama(on) { count.kept.push(on) },
    holdPanorama(point) {
      count.held.push(point)
      // The camera chooses again on the mall; here it then keeps what it has.
      if (!point) return
      let id=points.findIndex(one=>one.x===point.x && one.z===point.z)
      if (id<0) id=points.push(point)-1
      if (id!==bank.wanted) Object.assign(bank,{wanted:id,loading:true,due:clock+map})
    },
  })
  return stage
}
// Frames of `ms` each until `until` says so. Returns what the camera did.
async function run(stage,until,{ms=1000/60,most=90,each}={}) {
  const seen={frames:0,jumps:[],eye:0}
  let last=null
  for (const end=clock+most*1000;clock<end && !until();) {
    clock+=ms
    stage.steps?.(ms/1000,clock)
    stage.after(clock)
    await null
    each?.(seen)
    const {x,y,z}=stage.camera.position
    if (last) seen.jumps.push(Math.hypot(x-last.x,y-last.y,z-last.z))
    seen.eye=Math.max(seen.eye,Math.abs(y-1.66-stage.view.position.y))
    last={x,y,z}
    seen.frames++
  }
  assert.ok(until(),'not reached within '+most+' s')
  return seen
}
const root=()=>ids.loading.neighbour
const result=()=>root().querySelector('.film-result')
// A button of the result, half a second after it appeared: before that a tap
// is taken for the second of two that ended the film.
const button=name=>{
  clock+=500
  return result().children[1].children.find(one=>one.textContent===name)
}
async function words() {
  // Its label says "Copied" for a moment after each use.
  await result().children[1].children.find(one=>one.className==='film-copy').onclick()
  return copied
}
const key=(name,more={})=>{
  const event={key:name,stopped:false,prevented:false,stopPropagation() { this.stopped=true },preventDefault() { this.prevented=true },...more}
  for (const one of windowHeard.keydown ?? []) one(event)
  return event
}
let passed=0
async function test(name,body) {
  await body()
  passed++
  console.log('ok  ',name)
}

await test('the film asks for its own place and time, with a camera no link can change',()=>{
  assert.equal(opening.place,1)
  assert.equal(opening.light,'gold')
  assert.ok(Math.abs(opening.pose.yaw+.8769)<.01 && opening.pose.pitch===0)
  assert.equal(title,'Demo film')
})

await test('a whole film: its first picture made ready, one take without a cut or a jump, held, and summed up',async()=>{
  const stage=walk(), choice={place:7,light:'sun'}
  const film=play(stage,{clicked:clock-9000,choice,describe:()=>({period:'Sunset',quality:'High',lod:'High',phone:false,fast:false})})
  assert.equal(play(stage),film,'one film at a time')
  assert.equal(root().className,'card')
  assert.equal(ids.hud.hidden,true)
  assert.equal(typeof stage.steps,'function')
  // Behind the card the camera stands where the take begins and goes nowhere else.
  const start=pose(take,0,0,{still:true})
  let strayed=0
  const prepared=await run(stage,()=>root().className==='playing',{each() {
    if (root().className!=='card') return
    const {x,y,z}=stage.camera.position
    strayed=Math.max(strayed,Math.hypot(x-start.x,y-start.y,z-start.z))
  }})
  const seconds=prepared.frames/60
  assert.ok(seconds>.3 && seconds<2,'the first picture was ready in '+seconds.toFixed(1)+' s')
  assert.ok(strayed<1e-9,'no other place is visited behind the card')
  assert.equal(stage.count.invalidate,1,'new shadows for the first picture')
  assert.deepEqual(stage.count.stream,[false,true],'full speed behind the card, the walk’s pace in the film')
  assert.equal(stage.count.listen,1)
  // 16:9 gets bars, and the lens is wider by what they cover.
  const bars=(1-16/9/2.2)/2
  assert.ok(Math.abs(stage.camera.fov-360/Math.PI*Math.atan(Math.tan(start.fov*Math.PI/360)/(1-2*bars)))<.01,'lens '+stage.camera.fov)
  let dark=0, ahead=0, flown=0
  const names=[], began=clock
  const played=await run(stage,()=>root().className==='result',{each() {
    if (root().classList.contains('dark')) dark++
    const caption=root().querySelector('.film-caption'), name=caption.firstElementChild.textContent
    if (caption.classList.contains('show') && names.at(-1)!==name) names.push(name)
    const d=Math.hypot(stage.view.position.x-stage.camera.position.x,stage.view.position.z-stage.camera.position.z)
    ahead=Math.max(ahead,d)
    if (/^FLIGHT/.test(root().querySelector('.film-live').textContent)) flown=Math.max(flown,d)
  }})
  assert.ok(Math.max(...played.jumps)<.45,'the camera never jumps: '+Math.max(...played.jumps).toFixed(2)+' m in a frame at most')
  assert.equal(dark,0,'and nothing is black')
  assert.deepEqual(names,['Buck Fountain','Ladner Clock Tower','Koerner Library','Main Mall','To the Rose Garden','Rose Garden'],'each place is named as the camera reaches it')
  assert.deepEqual(stage.count.stream,[false,true],'the walk loads at its own pace from the first frame to the last')
  // In the pass the walk is told a point on the rail ahead; in the flight the camera's own.
  assert.ok(ahead>4.5 && ahead<=6.4,'the walk loads around a point up to '+ahead.toFixed(1)+' m ahead')
  assert.ok(flown<1e-9,'and around the camera itself in the flight')
  const end=take.keys.at(-1), {camera,view}=stage
  assert.ok(Math.hypot(camera.position.x-end[0],camera.position.z-end[1])<.01,'the last picture is the end of the rail')
  assert.ok(Math.abs(camera.position.y-1.66-view.position.y)<1e-9 && Math.hypot(view.position.x-camera.position.x,view.position.z-camera.position.z)<1e-9,
    'the walk’s visitor stands under the camera')
  // The mall's level is read from the page; ground far from the visitor is not asked for and stays as written.
  assert.deepEqual(take.levels,[86.637,89.54,82.57])
  assert.ok(Math.abs(camera.position.y-82.57-end[2])<1e-9)
  const length=played.frames/60
  assert.ok(length>70.5 && length<71.5,'68 s of film and 3 s of the last picture: '+length.toFixed(1))
  // What the film asked of the loading, and when (film-shots.js street, ground and rest).
  const {street,rest}=take, asked=stage.count, seconds0=list=>list.map(one=>Math.round((one.at-began)/100)/10)
  assert.deepEqual(asked.street.map(({names,fittings})=>[names?.length ?? null,fittings]),[[8,false],[8,true],[null,undefined]],
    'the large tiles of the court, then its small pieces too, then all of it back to the walk')
  assert.deepEqual(seconds0(asked.street),[0,street.from,street.until])
  assert.ok(asked.street.slice(0,2).every(({names,inside})=>names===street.tiles && inside===street.court))
  assert.deepEqual(seconds0(asked.ahead),[0,43],'files ahead: with the first frame along the pass, at take-off before the resting camera')
  const [rail,resting]=asked.ahead
  assert.ok(rail.points.length===87 && rail.names===street.tiles,'a point every half second of the pass')
  assert.ok(Math.hypot(rail.points[0].x-start.x,rail.points[0].z-start.z)<1e-9 && rail.points.every(({x,z})=>Number.isFinite(x+z)))
  const last=pose(take,take.seconds,0,{still:true}), far=resting.points.map(({x,z})=>Math.hypot(x-last.x,z-last.z))
  assert.ok(resting.names===undefined && Math.max(...far)<=rest.before+1e-9 && far.filter(d=>d>10).length===4,'up to 60 m before the resting camera: '+far.map(d=>d.toFixed(0)))
  const land=asked.aim[1].points.map(({x,z})=>Math.hypot(x-last.x,z-last.z))
  assert.deepEqual(land.map(d=>Math.round(d)),[0,60,120,180,240])
  const before=resting.points.at(-1), heading=Math.atan2(-(before.x-last.x),-(before.z-last.z))
  assert.ok(Math.abs(heading-last.yaw)<1e-6,'where it looks')
  assert.deepEqual(asked.aim.map(({points,reach})=>[points.length,reach]),[[87,take.ground],[5,rest.ground]],'the ground along the pass, then where the flight ends and what is seen from there')
  assert.deepEqual(seconds0(asked.aim),[0,43])
  assert.ok(Math.hypot(asked.aim[1].points[0].x-last.x,asked.aim[1].points[0].z-last.z)<1e-9)
  assert.deepEqual(asked.aloft,[true],'nobody walks under the flight')
  const text=await words()
  for (const line of ['Campus Walk · demo film · result','Sunset · WebGL (original) · 1920 × 1080 · High','SLOW PASS · 60 fps on average','FAST FLIGHT · 60 fps on average',
    'Slowest 1 %         60 fps','Click to first film frame','(scene 9.0 s · first picture 0.','Held at the 60 Hz of this screen',
    'Only the first picture was ready; the rest arrived on the way, the street and the ground along the rail ahead of the camera. Every frame is counted.',
    '130 m in 43 s','349 m in 25 s, at up to 23 m/s','Only the place where it ends is asked for ahead: this part shows how loading keeps up.',
    'Unpacked on the way','Queue empty','Areas requested','Chrome 143 · Windows','High · LOD High · long view distance · baked light on'])
    assert.ok(text.includes(line),'the result lacks “'+line+'”:\n'+text)
  assert.ok(!/incomplete|NaN|undefined|null|\bcuts?\b|\bshots?\b|black|Fast\b|stood still|left out|\bthin\b/.test(text),text)
  assert.match(text,/Queue empty\s+(before the camera arrived|\d[\d.]* s after arrival)/)
  assert.match(text,/Longest queue\s+5 files · \d at arrival/)
  assert.match(text,/Areas requested\s+\d+ · slowest 0\.1 s · camera up to \d+ m further on/)
  // This loader fetches five files for every 8 m of the way: they arrive on the way, as on a walk, and their frames are counted.
  assert.match(text,/Longest frame\s+17 ms · [A-Z][A-Za-z ]+ at 0:\d\d$/m)
  assert.match(text,/Freezes\s+none: no frame of ¼ s or more/)
  assert.match(text,/Quiet frames\s+60 fps · the 4\d s in which nothing was unpacked, uploaded or compiled/)
  assert.match(text,/Arrived on the way\s+in \d\d of 2 5\d\d frames · files unpacked \d\d$/m)
  assert.match(text,/Unpacked on the way\s+\d+\.\d MiB of scene files/)
  assert.match(text,/Fetched\s+no file listed by the browser/,'node has no list of what a page fetched')
  // The result stays while the scene goes on behind it.
  await run(stage,()=>true)
  assert.equal(key('m').stopped,true,'the walk gets no keys under the result')
  assert.equal(key('Enter').prevented,false,'and the buttons keep theirs')
  button('Walk from here').onclick()
  await film
  assert.ok(asked.street.at(-1).names===null && asked.ahead.at(-1).points===null && asked.aim.at(-1).points===null && asked.aloft.at(-1)===false,
    'the walk has its own ways with loading again')
  assert.ok(Math.hypot(stage.landed.x-end[0],stage.landed.z-end[1])<.01 && stage.landed.pitch===0)
  assert.equal(stage.steps,null)
  assert.equal(stage.count.resize,1,'the walk gets its own lens back')
  assert.equal(root().removed,true)
  assert.equal((windowHeard.keydown ?? []).length,0)
  assert.equal(stage.camera.fov,62)
})

await test('a key ends it: the result so far, marked incomplete; then back to the menu',async()=>{
  const stage=walk(), choice={place:7,light:'sun'}
  const film=play(stage,{clicked:0,choice})
  await run(stage,()=>root().className==='playing')
  assert.equal(key('Shift').prevented,false)
  assert.equal(key('r',{ctrlKey:true}).prevented,false)
  assert.equal(root().className,'playing','Shift or a shortcut of the browser ends nothing')
  await run(stage,()=>false,{most:10}).catch(()=>{})
  const pressed=key('Escape')
  assert.ok(pressed.stopped && pressed.prevented)
  assert.equal(root().className,'result')
  const text=await words()
  assert.match(text,/result so far · incomplete/)
  assert.match(text,/Ended by a key at 0:(09|10) of 1:08, at “Buck Fountain”/)
  assert.match(text,/FAST FLIGHT · – not reached/)
  assert.match(text,/Opening the link to first film frame/)
  assert.ok(!text.includes('NaN') && !text.includes('undefined'),text)
  button('Back to the menu').onclick()
  await film
  assert.equal(stage.menued,choice)
  assert.equal(stage.landed,null)
})

await test('a tap in the flight, then the film again from its card',async()=>{
  const stage=walk({area:900,file:700})
  const film=play(stage,{clicked:clock})
  await run(stage,()=>root().className==='playing')
  root().send('click')
  assert.equal(root().className,'result','a tap ends the film')
  assert.match(await words(),/Ended by a tap at 0:00/)
  result().children[1].children[0].onclick()
  assert.equal(root().className,'result','a second tap right after it starts nothing')
  button('Play again').onclick()
  assert.equal(root().className,'card')
  await run(stage,()=>root().className==='playing')
  assert.deepEqual(stage.count.stream,[false,true,false,true])
  // Into the flight, before the arrival.
  await run(stage,()=>false,{most:52}).catch(()=>{})
  root().send('click')
  const text=await words()
  assert.match(text,/at “To the Rose Garden”/)
  assert.match(text,/Queue empty\s+the film ended before the arrival/)
  assert.deepEqual(stage.count.aloft,[false,true],'the film from its card again: no flight yet, then the flight')
  assert.equal(stage.count.street.filter(({names})=>!names).length,2,'the court was given back when the first run ended and when the second left it behind')
  assert.match(text,/run 2 of this visit/)
  assert.match(text,/Play again to first film frame\s+\d\.\d s \(the scene was there · first picture \d\.\d s\)/)
  assert.match(text,/camera up to \d+ m further on/)
  const ahead=Number(/camera up to (\d+) m further on/.exec(text)[1])
  assert.ok(ahead>15,'an area that takes 0.9 s lags a fast camera by many metres: '+ahead)
  button('Back to the menu').onclick()
  await film
})

await test('a long frame moves the film a quarter second and is counted whole; a hidden page is not counted',async()=>{
  const stage=walk()
  const film=play(stage,{clicked:clock})
  await run(stage,()=>root().className==='playing')
  await run(stage,()=>false,{most:3}).catch(()=>{})
  const before={...stage.camera.position}
  clock+=400
  stage.steps(.085,clock)
  const moved=Math.hypot(stage.camera.position.x-before.x,stage.camera.position.y-before.y,stage.camera.position.z-before.z)
  assert.ok(moved>.2 && moved<.26*1.5,'moved '+moved.toFixed(2)+' m in a frame of 400 ms')
  await run(stage,()=>false,{most:1}).catch(()=>{})
  document.hidden=true
  for (const one of pageHeard.visibilitychange) one()
  document.hidden=false
  for (const one of pageHeard.visibilitychange) one()
  const held={...stage.camera.position}
  clock+=20000
  stage.steps(.085,clock)
  assert.deepEqual({...stage.camera.position},held,'the film stood still while the page was away')
  await run(stage,()=>false,{most:1}).catch(()=>{})
  key(' ')
  const text=await words()
  assert.match(text,/Longest frame\s+400 ms · Buck Fountain at 0:03/)
  assert.match(text,/Freezes\s+1 of ¼ s or more · 0\.4 s of \d\.\d s$/m)
  assert.match(text,/The picture stood still once, 0\.4 s in all\. The film ran up to a quarter faster for [01]\.\d s to make up for it\./)
  assert.match(text,/the page was in the background 1 time/)
  button('Back to the menu').onclick()
  await film
})

await test('Esc on the card goes back to the menu; a first picture that does not get ready is not waited for for ever',async()=>{
  const stage=walk()
  const film=play(stage,{clicked:clock,choice:{place:3,light:'night'}})
  await run(stage,()=>false,{most:.1}).catch(()=>{})
  root().send('click')
  assert.equal(root().className,'card','a tap on the card does nothing')
  key('Escape')
  await film
  assert.deepEqual(stage.menued,{place:3,light:'night'})
  // An area that never finishes: the card gives up when nothing has got anywhere for 4 s.
  const never=walk({area:1e9})
  const second=play(never,{clicked:clock})
  const hung=await run(never,()=>root().className==='playing')
  assert.ok(Math.abs(hung.frames/60-4)<.2,'began after '+(hung.frames/60).toFixed(1)+' s')
  await run(never,()=>root().className==='result',{most:120})
  const text=await words()
  assert.match(text,/The first picture was shown after 4\.0 s because the area did not get anywhere for 4 s; that and the rest arrived on the way\. Every frame is counted\./)
  assert.match(text,/SLOW PASS · 60 fps on average/)
  assert.match(text,/Arrived on the way\s+nothing: every frame only drew/,'an area that is asked for and never comes is waited for, not done')
  assert.match(text,/Queue empty\s+not yet, \d/)
  await run(never,()=>false,{most:62}).catch(()=>{})
  assert.match(await words(),/Queue empty\s+not within 60 s of arrival/)
  button('Back to the menu').onclick()
  await second
})

await test('a phone: the film begins when all of its first picture is there, and changes reflection maps by stretch',async()=>{
  const stage=walk({phone:true,files:3,pages:900,walls:12,map:300})
  const film=play(stage,{clicked:clock,describe:()=>({period:'Sunset',quality:'Custom',lod:'Low',phone:true,fast:true})})
  const said=new Set()
  const prepared=await run(stage,()=>root().className==='playing',{each() { said.add(root().querySelector('.film-status').textContent) }})
  assert.ok(stage.complete(),'light pages in and spread, glass walls up and faded in, the reflection map on the glass')
  const seconds=prepared.frames/60
  assert.ok(seconds>2 && seconds<5,'which took this phone '+seconds.toFixed(1)+' s')
  assert.ok(said.has('Making the first picture ready · light pages') && said.has('Making the first picture ready · glass walls'),'the card says what it waits for: '+[...said])
  assert.equal(stage.count.invalidate,1)
  assert.deepEqual(stage.count.kept,[true],'a change of map keeps the old one until the next is there')
  const live=new Set()
  await run(stage,()=>root().className==='result',{each() { live.add(root().querySelector('.film-live').textContent.replace(/\d+ fps.*/,'')) }})
  assert.deepEqual([...live].filter(Boolean),['PASS · ','FLIGHT · '])
  const [pool,koerner,nearest]=take.maps
  assert.deepEqual(stage.count.held,[pool.hold,pool.hold,koerner.hold,null],'the pool’s map, Koerner’s, then the camera’s own choice')
  assert.ok(pool.at===0 && koerner.at===20 && nearest.at===34 && nearest.hold===null)
  const text=await words()
  // Files arrive on the way and their frames are counted like every other.
  assert.match(text,/SLOW PASS · 60 fps on average/)
  assert.match(text,/Arrived on the way\s+in \d\d of 2 5\d\d frames · files unpacked \d\d$/m)
  assert.ok(!/was shown after/.test(text),'the card did not give up:\n'+text)
  assert.ok(text.includes('Custom · LOD Low · long view distance · baked light on · phone or tablet · Fast'),'the settings name the fast switch:\n'+text)
  assert.ok(!text.includes('NaN') && !text.includes('undefined'),text)
  button('Back to the menu').onclick()
  await film
  assert.equal(stage.count.held.at(-1),null,'the camera chooses its reflection map again')
  assert.deepEqual(stage.count.kept,[true,false],'and the walk fades its maps as before')
})

await test('what arrives on the way is counted with the rest and named; a picture that stood still is said to have',async()=>{
  // Nothing comes with an area here: whatever arrives was sent by the test.
  const stage=walk({files:0})
  const film=play(stage,{clicked:clock})
  await run(stage,()=>root().className==='playing')
  await run(stage,()=>false,{most:2}).catch(()=>{})
  stage.fetch(500)
  await run(stage,()=>false,{most:.2}).catch(()=>{})
  // A long frame while it arrives: the picture stood still, and the frame is counted.
  clock+=300
  stage.steps(.085,clock)
  stage.after(clock)
  await run(stage,()=>false,{most:2}).catch(()=>{})
  clock+=90
  stage.steps(.085,clock)
  stage.after(clock)
  await run(stage,()=>/^FLIGHT/.test(root().querySelector('.film-live').textContent))
  stage.fetch(500)
  clock+=120
  stage.steps(.085,clock)
  stage.after(clock)
  await run(stage,()=>root().className==='result')
  const text=await words()
  assert.match(text,/The picture stood still once, 0\.3 s in all\. The film does not jump over that\.$/m)
  assert.match(text,/Longest frame\s+300 ms · Buck Fountain at 0:02$/m,'the frame of 300 ms is a frame like any other:\n'+text)
  assert.match(text,/Freezes\s+1 of ¼ s or more · 0\.3 s of 43 s$/m)
  // The area around the visitor, as it comes in every 8 m, is one arrival; the file sent here is one more in each part.
  const arrivals=words=>[...words.matchAll(/Arrived on the way\s+in (\d+) of [\d ]+ frames · files unpacked \1$/gm)].map(found=>Number(found[1]))
  const [slowly,flying]=arrivals(text)
  assert.match(text,/Quiet frames\s+(59|60) fps · the 4[23] s in which nothing was unpacked, uploaded or compiled/)
  assert.match(text,/Longest frame\s+120 ms · in flight at 0:4\d$/m)
  assert.match(text,/SLOW PASS · (59|60) fps on average/)
  assert.match(text,/Slow pass|SLOW PASS[^]*130 m in 43 s/,'the take kept its length')
  button('Back to the menu').onclick()
  await film
  // And a film in which nothing arrives says so.
  const clean=walk({files:0})
  const second=play(clean,{clicked:clock})
  await run(clean,()=>root().className==='result')
  const plain=await words()
  // In the flight an area is on its way nearly all the time, and a file comes in with the next one.
  const [areas,more]=arrivals(plain)
  assert.ok(areas===slowly-1 && more<=flying,'only the areas arrived: '+[areas,more]+' against '+[slowly,flying])
  assert.ok(!/stood still|\bthin\b|left out/.test(plain),plain)
  button('Back to the menu').onclick()
  await second
})

await test('the last picture stays three seconds, and up to five more while its ground is on its way',async()=>{
  const lengths=[]
  for (const late of [0,29000,1e9]) {
    const stage=walk({late})
    const film=play(stage,{clicked:clock})
    await run(stage,()=>root().className==='playing')
    const played=await run(stage,()=>root().className==='result',{most:120})
    lengths.push(played.frames/60)
    assert.match(await words(),/FAST FLIGHT · 60 fps on average\nThe same take goes on to the Rose Garden: 349 m in 25 s,/,'the take has its length either way')
    button('Back to the menu').onclick()
    await film
  }
  const [there,soon,never]=lengths
  assert.ok(Math.abs(there-71)<.2,'the ground was there: '+there.toFixed(1)+' s')
  assert.ok(Math.abs(soon-72)<.2,'it came a second after the three were over: '+soon.toFixed(1)+' s')
  assert.ok(Math.abs(never-76)<.2,'it never came: '+never.toFixed(1)+' s, and no longer')
})

// The freezes of the owner's recording of 2026-12-25: [second of the film at which the picture stood, seconds it stood].
const FREEZES=[[7.3,2.1],[13.4,2.4],[18.4,1.4],[18.7,2.0],[19.0,1.05],[19.3,1.5],[21.8,2.8],[49.5,1.2],[49.8,.37]]
// The film second is not lent to a test: read it from the camera, which is a pure function of it.
function second(stage) {
  const {x,z}=stage.camera.position
  let best=0, least=Infinity
  for (let t=0;t<=take.seconds;t+=.05) {
    const p=pose(take,t,0), d=Math.hypot(p.x-x,p.z-z)
    if (d<least) { least=d; best=t }
  }
  return best
}
// One film at 18 frames a second, with freezes at these film seconds. In each freeze a shader and a mesh are new on the card.
async function slowFilm(freezes) {
  const stage=walk({phone:true,pages:200,walls:3,map:100})
  const memory={geometries:0,textures:0,attributes:0,indexAttributes:0,programs:0,texturesSize:0,attributesSize:0,indexAttributesSize:0}
  stage.renderer={getContext:()=>null,info:{memory}}
  play(stage,{clicked:clock})
  await run(stage,()=>root().className==='playing')
  const began=clock, todo=[...freezes]
  let jump=0, pass=0, flight=0, last=null
  while (root().className==='playing' && clock-began<150000) {
    let step=1000/18
    const t=second(stage)
    if (todo.length && t>=todo[0][0]) { step=todo.shift()[1]*1000; memory.programs+=2; memory.attributes+=4; memory.geometries++ }
    clock+=step
    stage.steps(step/1000,clock)
    stage.after(clock)
    await null
    const {x,y,z}=stage.camera.position
    if (last) {
      const d=Math.hypot(x-last.x,y-last.y,z-last.z)
      if (step>250) jump=Math.max(jump,d)
      else if (t<43) pass=Math.max(pass,d/(step/1000))
      else flight=Math.max(flight,d/(step/1000))
    }
    last={x,y,z}
  }
  const took=(clock-began)/1000-3                               // the last picture stays 3 s
  await run(stage,()=>root().className==='result',{most:10})
  const text=await words()
  button('Back to the menu').onclick()
  return {took,jump,pass,flight,text}
}
await test('a slow device, 18 frames a second without a freeze: the take takes its 68 s',async()=>{
  const {took,pass,flight,text}=await slowFilm([])
  assert.ok(Math.abs(took-68)<.15,'took '+took.toFixed(2)+' s')
  assert.ok(pass<4.3 && flight<23.6)
  assert.ok(!/The picture stood still/.test(text))
  assert.match(text,/Freezes\s+none: no frame of ¼ s or more/)
  assert.match(text,/SLOW PASS · 18 fps on average/)
})

await test('the freezes of the recording: no jump, up to a quarter faster after each, and the take ends on time',async()=>{
  const {took,jump,pass,flight,text}=await slowFilm(FREEZES)
  assert.ok(took>=68 && took<70,'within two seconds of its length: '+took.toFixed(2)+' s')
  assert.ok(pass<=4.25*1.25+.05 && flight<=23.3*1.25+.3,'never more than a quarter faster: '+pass.toFixed(2)+' and '+flight.toFixed(1)+' m/s')
  assert.ok(jump<=23.3*.25+.2,'a freeze moves the film a quarter second: '+jump.toFixed(2)+' m')
  assert.match(text,/The picture stood still 9 times, 15 s in all\. The film ran up to a quarter faster for \d\d s to make up for it/)
  assert.match(text,/Freezes\s+7 of ¼ s or more · 13 s of \d\d s · new shaders in 7 · uploads in 7/)
  assert.match(text,/Longest frame\s+2\.8 s · Ladner Clock Tower at 0:\d\d · with new shaders and uploads/)
  assert.ok(!/took 1:\d\d instead of/.test(text),'and so the result has no line about a longer film')
})

await test('a first picture that never gets complete is shown all the same, and the result says why',async()=>{
  // Glass walls that never go up: nothing gets anywhere.
  const stuck=walk({phone:true,pages:200,walls:Infinity})
  stuck.walls=()=>({active:0,loading:0,pages:0,missing:5,fading:0})
  let film=play(stuck,{clicked:clock})
  await run(stuck,()=>root().className==='result',{most:160})
  let text=await words()
  assert.match(text,/first picture 4\.\d s\)/)
  assert.match(text,/The first picture was shown after 4\.\d s because glass walls did not get anywhere for 4 s; that and the rest arrived on the way\./)
  assert.match(text,/SLOW PASS · 60 fps on average/)
  button('Back to the menu').onclick()
  await film
  // Shadows that are drawn again in every frame: loaded, never at rest.
  const restless=walk({redraw:true})
  film=play(restless,{clicked:clock})
  await run(restless,()=>root().className==='result',{most:160})
  text=await words()
  assert.match(text,/The first picture was shown after 3\.\d s while it was still changing \(shadows being drawn again\); that and the rest arrived on the way\./)
  button('Back to the menu').onclick()
  await film
  // Files that keep coming: twelve seconds behind the card at most, and the pass has its rate all the same.
  const endless=walk()
  film=play(endless,{clicked:clock})
  const feed=()=>endless.fetch(100,1+Math.round(clock/100)%3)
  const card=await run(endless,()=>root().className==='playing',{each:feed})
  assert.ok(Math.abs(card.frames/60-12)<.2,'began after '+(card.frames/60).toFixed(1)+' s')
  await run(endless,()=>root().className==='result',{most:160,each:feed})
  text=await words()
  assert.match(text,/The first picture was shown after 12 s although scene files had not finished; that and the rest arrived on the way\./)
  assert.match(text,/SLOW PASS · 60 fps on average/,'a number, whatever arrives:\n'+text)
  assert.match(text,/Queue empty\s+not yet, \d/,'what is always on its way never arrives')
  assert.match(text,/Quiet frames\s+60 fps · the \d\d s in which nothing was unpacked, uploaded or compiled/)
  button('Back to the menu').onclick()
  await film
})

await test('files fetched ahead of the camera: one after the other, kept packed, handed to the walk once, and forgotten at the end',async()=>{
  const asked=[], line=globalThis.fetch
  globalThis.fetch=url=>{
    asked.push(url)
    return new Promise(resolve=>setTimeout(()=>resolve({ok:url!=='missing',arrayBuffer:async()=>new ArrayBuffer(url==='big' ? 11*1024*1024 : 1000)}),20))
  }
  try {
    const {fetchAhead,taken,aheadStats}=await import('../src/ahead.js')
    const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms))
    assert.equal(taken('a'),null,'nothing on a walk')
    fetchAhead(['a','b','missing','c','d'])
    await wait(5)
    // The first is on its way: the walk gets that very transfer.
    const flying=taken('a')
    assert.ok(flying instanceof Promise)
    assert.equal((await (await flying).arrayBuffer()).byteLength,1000)
    await wait(150)
    assert.deepEqual(asked,['a','b','missing','c','d'],'in the order of the rail, each once')
    assert.deepEqual(aheadStats(),{waiting:0,files:3,bytes:3000},'a file that is not there is passed over; one that was handed on is not kept')
    const kept=taken('b')
    assert.ok(kept instanceof Response && (await kept.arrayBuffer()).byteLength===1000)
    assert.equal(taken('b'),null,'once')
    // What the walk asks for before its turn is the walk's.
    fetchAhead(['e','f','g'])
    assert.equal(taken('g'),null)
    await wait(100)
    assert.ok(!asked.includes('g') && asked.includes('f'))
    // No more than 10 MiB wait here; when the walk has taken some, it goes on.
    fetchAhead(['big','h'])
    await wait(100)
    assert.ok(asked.includes('big') && !asked.includes('h'))
    assert.ok(taken('big') instanceof Response)
    await wait(100)
    assert.ok(asked.includes('h'))
    fetchAhead(null)
    assert.deepEqual(aheadStats(),{waiting:0,files:0,bytes:0})
    assert.equal(taken('c'),null)
  } finally {
    globalThis.fetch=line
  }
})

await test('a transfer that hangs is given up; one that waits its turn behind others is left alone, for a while',async()=>{
  const line=globalThis.fetch, turned=globalThis.performance, open=new Map()
  Object.defineProperty(globalThis,'performance',{value:wall,configurable:true})
  globalThis.fetch=(url,{signal})=>new Promise((resolve,reject)=>{
    let body
    const stream=new ReadableStream({start(controller) { body=controller }})
    signal.addEventListener('abort',()=>{
      const error=new DOMException('The transfer was given up','AbortError')
      reject(error)
      try { body.error(error) } catch {}
    })
    open.set(url,{answer:()=>resolve(new Response(stream,{status:200})),piece:()=>body.enqueue(new Uint8Array(100)),end:()=>body.close()})
  })
  try {
    const {patient}=await import('../src/patient.js')
    // The real waits are 12 s, 15 s and a minute; here a hundredth of them.
    const wait={answer:120,piece:150,most:600,look:10}, rest=ms=>new Promise(resolve=>setTimeout(resolve,ms))
    const ask=url=>{
      const began=performance.now(), task=patient(url,{priority:'high'},wait).then(response=>response.arrayBuffer())
      return task.then(data=>({bytes:data.byteLength,after:performance.now()-began}),error=>({error:error.name,after:performance.now()-began}))
    }
    // No answer and nothing else on the line.
    const dead=await ask('dead')
    assert.equal(dead.error,'AbortError')
    assert.ok(dead.after>=110 && dead.after<400,'given up after its 12 s: '+dead.after)
    // A transfer that comes in piece by piece, each within the wait.
    const whole=ask('whole')
    open.get('whole').answer()
    for (let i=0;i<5;i++) {
      await rest(60)
      open.get('whole').piece()
    }
    open.get('whole').end()
    assert.equal((await whole).bytes,500,'the pieces are handed on as they came')
    // Answered, then silence on all of the line.
    await rest(200)
    const stalled=ask('stalled')
    open.get('stalled').answer()
    await rest(30)
    open.get('stalled').piece()
    const gone=await stalled
    assert.equal(gone.error,'AbortError')
    assert.ok(gone.after>=170 && gone.after<500,'given up 15 s after its last piece: '+gone.after)
    // Silent while another transfer keeps coming: it waits its turn.
    const queued=ask('queued'), busy=ask('busy')
    open.get('queued').answer()
    open.get('busy').answer()
    for (let i=0;i<8;i++) {
      await rest(40)
      open.get('busy').piece()
    }
    open.get('queued').piece()
    open.get('queued').end()
    const turn=await queued
    assert.equal(turn.bytes,100,'left alone for '+turn.after+' ms, twice its wait')
    assert.ok(turn.after>=300)
    // But not for ever: after a minute of its own silence it is asked for again.
    const starved=ask('starved')
    open.get('starved').answer()
    for (let i=0;i<20 && !(await Promise.race([starved,rest(40)]));i++) open.get('busy').piece()
    open.get('busy').end()
    const late=await starved
    assert.equal(late.error,'AbortError')
    assert.ok(late.after>=590 && late.after<900,'given up after its minute: '+late.after)
    assert.ok((await busy).bytes>=800,'and the one that kept coming came whole')
    // Anything but a plain answer with a body is handed on as it is.
    globalThis.fetch=async()=>new Response(null,{status:404})
    assert.equal((await patient('none',{},wait)).status,404)
  } finally {
    globalThis.fetch=line
    Object.defineProperty(globalThis,'performance',{value:turned,configurable:true})
  }
})

await test('every name the film and its hooks in the walk use is declared or imported where it is used',async()=>{
  // Nothing here runs main.js, entry.js or props.js, and a build passes a name
  // that nobody declared. So the files are read: all of the film's own and of
  // those that take something from it, and in every other file the film's names.
  const fs=await import('node:fs'), {freeNames}=await import('./free-names.mjs')
  const dir=new URL('../src/',import.meta.url), own=/^(film(-[a-z]+)?|ahead|patient)\.js$/
  const files=fs.readdirSync(dir).filter(name=>name.endsWith('.js')), text=name=>fs.readFileSync(new URL(name,dir),'utf8')
  const lent=new Set()
  for (const name of files.filter(name=>own.test(name)))
    for (const [,one,list] of text(name).matchAll(/^export (?:async )?(?:function\*?|const|let|class) (\w+)|^export \{([^}]*)\}/gm))
      for (const word of one ? [one] : list.split(',')) lent.add(word.trim().split(/\s+as\s+/).pop())
  assert.ok(['filmMode','mended','taken','fetchAhead','patient'].every(name=>lent.has(name)))
  const wrong=[]
  let read=0
  for (const name of files) {
    const source=text(name), close=own.test(name) || /from '\.\/(film(-[a-z]+)?|ahead|patient)\.js'/.test(source)
    if (close) read++
    for (const word of freeNames(source)) if (close || lent.has(word)) wrong.push(name+': '+word)
  }
  assert.deepEqual(wrong,[])
  assert.ok(read>=12,'the film\'s files and those of the walk that take from them: '+read)
})

console.log(passed+' checks passed')
