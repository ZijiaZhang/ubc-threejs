// The film's director (src/film.js) played through without a browser, against
// a page and a walk that are only as real as the director needs: elements that
// remember what was written to them, a clock that the test turns, and a loader
// that answers after a set time. It shows that the phases follow each other,
// that the camera never jumps except at the three cuts, that a cut stays black
// until the place behind it is complete, what is counted, and what the result
// says. It cannot show a single picture.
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
Object.defineProperty(globalThis,'performance',{value:{now:()=>clock},configurable:true})
Object.defineProperty(globalThis,'navigator',{configurable:true,value:{
  userAgent:'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36',
  clipboard:{writeText:async words=>{copied=words}},
}})

const {play,opening,title}=await import('../src/film.js')
const {shots}=await import('../src/film-shots.js')
const {pose}=await import('../src/film-rail.js')

// A walk as the film sees it. The loader: whenever the visitor is 8 m from the
// last request, the area takes `area` ms, and then `files` files take `file` ms.
// A phone forgets a place when the camera jumps to another: its light pages
// then take `pages` ms and spread outward, `walls` glass walls go up one every
// 95 ms after them and fade in, and the reflection map of the place the film
// holds takes `map` ms and fades in. `redraw`: shadows that never come to rest.
function walk({area=120,file=200,files=5,phone=false,pages=0,walls=0,map=0,redraw=false}={}) {
  const vector=()=>({x:0,y:0,z:0,set(x,y,z) { Object.assign(this,{x,y,z}) }})
  const count={invalidate:0,resize:0,lens:0,reset:0,listen:0,stream:[],held:[]}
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
    // Ground that differs a little from what the shots have written down, and
    // only where the walk has loaded it.
    ground:{sample:(x,z)=>Math.hypot(x-view.position.x,z-view.position.z)<150 ? {y:z<-250 ? 82.63 : 89.54} : null},
    renderer:{getContext:()=>null},
    traffic:()=>({active:[loading,0,0],waiting:[0,0,0],decoded}),
    atlasTraffic:()=>({active:0,waiting:0}),
    walkingStream(on) { count.stream.push(on) },
    get pending() { return pending },
    take(step) { stage.steps=step },
    land(spot) { stage.landed=spot },
    menu(choice) { stage.menued=choice },
    // Something that arrives on its own, in the middle of a shot.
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
    holdPanorama(point) {
      count.held.push(point)
      // The camera chooses again in the flight; here it then keeps what it has.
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
  assert.equal(opening.place,0)
  assert.equal(opening.light,'gold')
  assert.ok(Math.abs(opening.pose.yaw+.9438)<.01 && opening.pose.pitch===0)
  assert.equal(title,'Demo film')
})

await test('a whole film: prepared, played without a jump, held, and summed up',async()=>{
  const stage=walk(), choice={place:7,light:'sun'}
  const film=play(stage,{clicked:clock-9000,choice,describe:()=>({period:'Sunset',quality:'High',lod:'High',phone:false})})
  assert.equal(play(stage),film,'one film at a time')
  assert.equal(root().className,'card')
  assert.equal(ids.hud.hidden,true)
  assert.equal(typeof stage.steps,'function')
  const prepared=await run(stage,()=>root().className==='playing')
  const seconds=prepared.frames/60
  assert.ok(seconds>3 && seconds<12,'prepared in '+seconds.toFixed(1)+' s')
  assert.equal(stage.count.invalidate,9,'both ends of the four shots and the first once more, each with new shadows')
  assert.deepEqual(stage.count.stream,[false,true],'full speed behind the card, the walk’s pace in the film')
  assert.equal(stage.count.listen,1)
  // 16:9 gets bars, and the lens is wider by what they cover.
  const bars=(1-16/9/2.2)/2, first=pose(shots[0],0,89.54,{still:true})
  assert.ok(Math.abs(stage.camera.fov-360/Math.PI*Math.atan(Math.tan(first.fov*Math.PI/360)/(1-2*bars)))<.01,'lens '+stage.camera.fov)
  let dark=0, wasDark=false
  const lifted=[], names=[]
  const played=await run(stage,()=>root().className==='result',{each() {
    const now=root().classList.contains('dark')
    if (now && !wasDark) dark++
    if (!now && wasDark) {
      lifted.push(stage.complete())
      names.push(root().querySelector('.film-caption').classList.contains('show'))
    }
    wasDark=now
  }})
  const jumps=played.jumps.filter(d=>d>.75)
  assert.equal(jumps.length,3,'the camera jumps at the three cuts only: '+jumps.map(d=>d.toFixed(1)))
  assert.equal(dark,3,'and each of them dips to black')
  assert.deepEqual(lifted,[true,true,true],'the black lifts when the area and its files are there')
  assert.deepEqual(names,[true,true,true],'with the name of the place on it')
  assert.deepEqual(stage.count.stream,[false,true,false,true,false,true,false,true],'and the place behind it is loaded at full speed')
  assert.ok(played.eye<1e-9,'the walk’s visitor stands under the camera')
  const length=played.frames/60
  assert.ok(length>65 && length<69,'62 s of film, three short waits and 3 s of the last picture: '+length.toFixed(1))
  const text=await words()
  for (const line of ['Campus Walk · demo film · result','Sunset · WebGL (original) · 1920 × 1080 · High','PICTURE · 60 fps on average','TRAVEL · 60 fps on average',
    'Frames over 50 ms  0 of','Click to first film frame','scene 9.0 s','Held at the 60 Hz of this screen',
    'The cuts stayed black for 0.7 s, 0.7 s and 0.7 s, each until its place was complete. That time is not in these figures.',
    'Loaded on the way','Loading caught up','Areas requested','Chrome 143 · Windows','High · LOD High · long view distance · baked light on'])
    assert.ok(text.includes(line),'the result lacks “'+line+'”:\n'+text)
  assert.ok(!text.includes('incomplete') && !text.includes('NaN') && !text.includes('undefined'),text)
  assert.match(text,/Loading caught up\s+(before the camera arrived|\d[\d.]* s after arrival)/)
  assert.match(text,/Longest queue\s+5 files · \d at arrival/)
  assert.match(text,/Areas requested\s+\d+ · slowest 0\.1 s · camera up to \d+ m further on/)
  // This loader fetches five files for every 8 m of the way, also in the middle of a shot.
  assert.match(text,/Arrived during a shot\s+1\.\d s left out · scene files 1\.\d s · in Ladner Clock Tower, Koerner Library and Main Mall/)
  assert.match(text,/While a shot was on screen, scene files still came in\. The figures above leave those 1\.\d s of 31 s out/)
  const end=shots.at(-1).keys.at(-1)
  assert.ok(Math.hypot(stage.camera.position.x-end[0],stage.camera.position.z-end[1])<.01,'the last picture is the end of the rail')
  // The result stays while the scene goes on behind it.
  await run(stage,()=>true)
  assert.equal(key('m').stopped,true,'the walk gets no keys under the result')
  assert.equal(key('Enter').prevented,false,'and the buttons keep theirs')
  button('Walk from here').onclick()
  await film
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
  assert.match(text,/Ended by a key at 0:(09|10) of 1:02, in “Buck Fountain”/)
  assert.match(text,/TRAVEL · – not reached/)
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
  // Into the flight, before the arrival.
  await run(stage,()=>false,{most:45}).catch(()=>{})
  root().send('click')
  const text=await words()
  assert.match(text,/in “Main Mall to the Rose Garden”/)
  assert.match(text,/Loading caught up\s+the film ended before the arrival/)
  assert.match(text,/run 2 of this visit/)
  assert.match(text,/Play again to first film frame/)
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
  assert.ok(moved<.26*2.1,'moved '+moved.toFixed(2)+' m in a frame of 400 ms')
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
  assert.match(text,/Longest frame\s+400 ms · Ladner Clock Tower at 0:03/)
  assert.match(text,/Frames over 50 ms\s+1 of/)
  assert.match(text,/the page was in the background 1 time/)
  button('Back to the menu').onclick()
  await film
})

await test('Esc on the card goes back to the menu, a slow loader is not waited for for ever',async()=>{
  const stage=walk()
  const film=play(stage,{clicked:clock,choice:{place:3,light:'night'}})
  await run(stage,()=>false,{most:1}).catch(()=>{})
  root().send('click')
  assert.equal(root().className,'card','a tap on the card does nothing')
  key('Escape')
  await film
  assert.deepEqual(stage.menued,{place:3,light:'night'})
  // An area that takes five seconds every time: the card gives up after 40 s.
  const slow=walk({area:5000})
  const second=play(slow,{clicked:clock})
  const prepared=await run(slow,()=>root().className==='playing')
  assert.ok(Math.abs(prepared.frames/60-40)<1,'began after '+(prepared.frames/60).toFixed(1)+' s')
  await run(slow,()=>false,{most:2}).catch(()=>{})
  key(' ')
  assert.match(await words(),/Preparing was stopped after 40 s/)
  button('Back to the menu').onclick()
  await second
  // An area that never finishes: a stop gives up when nothing has got anywhere
  // for 6 s, a cut after 4 s.
  const never=walk({area:1e9})
  const third=play(never,{clicked:clock})
  const hung=await run(never,()=>root().className==='playing')
  assert.ok(Math.abs(hung.frames/60-40)<1,'began after '+(hung.frames/60).toFixed(1)+' s')
  await run(never,()=>root().className==='result',{most:120})
  const text=await words()
  assert.match(text,/Preparing was stopped after 40 s/)
  assert.match(text,/The cuts stayed black for 4\.0 s, 4\.0 s and 4\.0 s\. That time/)
  assert.match(text,/The cut to Buck Fountain was shown after 4\.0 s because the area did not get anywhere for 4 s\./)
  assert.match(text,/Loading caught up\s+not yet, \d/)
  await run(never,()=>false,{most:62}).catch(()=>{})
  assert.match(await words(),/Loading caught up\s+not within 60 s of arrival/)
  button('Back to the menu').onclick()
  await third
})

await test('a phone: every cut is a new place, and stays black until all of it is there',async()=>{
  const stage=walk({phone:true,files:3,pages:900,walls:12,map:300})
  const film=play(stage,{clicked:clock,describe:()=>({period:'Sunset',quality:'Custom',phone:true})})
  await run(stage,()=>root().className==='playing')
  assert.equal(stage.count.invalidate,5,'a phone visits the four beginnings and the first once more')
  assert.ok(stage.complete(),'the film begins on a complete first picture')
  const picture=shots.filter(shot=>shot.part==='picture')
  assert.deepEqual(stage.count.held,[...picture,picture[0],picture[0]].map(shot=>shot.datum),'each stop holds the reflection map of its own place')
  let wasDark=false, since=0, waiting=''
  const lifted=[], blacks=[], said=new Set()
  await run(stage,()=>root().className==='result',{each() {
    const now=root().classList.contains('dark'), live=root().querySelector('.film-live').textContent
    // The dip begins 0.3 s before the cut: the wait is counted from the jump.
    if (now && /^(LOADING|SETTLING)/.test(live)) {
      since||=clock
      said.add(live)
    }
    if (!now && wasDark) {
      lifted.push(stage.complete())
      blacks.push((clock-since)/1000)
      since=0
    }
    wasDark=now
  }})
  assert.deepEqual(lifted,[true,true,true],'light pages in and spread, glass walls up and faded in, the reflection map on the glass')
  for (const seconds of blacks) assert.ok(seconds>2.2 && seconds<3.6,'black for '+seconds.toFixed(2)+' s')
  assert.ok(said.has('LOADING · LIGHT PAGES') && said.has('LOADING · GLASS WALLS'),'the corner says what is waited for: '+[...said])
  assert.deepEqual(stage.count.held.slice(6),[picture[1].datum,picture[2].datum,picture[3].datum,null],'one map for each shot, the camera’s own choice in the flight')
  const text=await words()
  assert.match(text,/The cuts stayed black for [23]\.\d s, [23]\.\d s and [23]\.\d s, each until its place was complete\. That time is not in these figures\./)
  assert.ok(!/was shown after|began after/.test(text),'no cut gave up:\n'+text)
  assert.ok(!text.includes('NaN') && !text.includes('undefined'),text)
  button('Back to the menu').onclick()
  await film
  assert.equal(stage.count.held.at(-1),null,'the camera chooses its reflection map again')
})

await test('what arrives in the middle of a shot is left out of the picture figures and named',async()=>{
  // Nothing comes with an area here: whatever is left out was sent by the test.
  const stage=walk({files:0})
  const film=play(stage,{clicked:clock})
  await run(stage,()=>root().className==='playing')
  await run(stage,()=>false,{most:2}).catch(()=>{})
  stage.fetch(500)
  await run(stage,()=>false,{most:.2}).catch(()=>{})
  // A long frame while it arrives is the arrival's, not the drawing's.
  clock+=300
  stage.steps(.085,clock)
  stage.after(clock)
  await run(stage,()=>false,{most:2}).catch(()=>{})
  clock+=90
  stage.steps(.085,clock)
  stage.after(clock)
  await run(stage,()=>root().className==='result')
  const text=await words()
  assert.match(text,/Arrived during a shot\s+0\.[78] s left out · scene files 0\.[78] s · in Ladner Clock Tower$/m)
  assert.match(text,/Longest frame\s+90 ms · Ladner Clock Tower at 0:04/,'the frame of 300 ms is not a frame of drawing:\n'+text)
  assert.match(text,/Frames over 50 ms\s+1 of/)
  assert.match(text,/PICTURE · 60 fps on average/)
  button('Back to the menu').onclick()
  await film
  // And a film in which nothing arrives says so.
  const clean=walk({files:0})
  const second=play(clean,{clicked:clock})
  await run(clean,()=>root().className==='result')
  assert.match(await words(),/Arrived during a shot\s+nothing: every frame is counted/)
  button('Back to the menu').onclick()
  await second
})

await test('a place that never gets complete is shown all the same, and the result says why',async()=>{
  // Glass walls that never go up: nothing gets anywhere.
  const stuck=walk({phone:true,pages:200,walls:Infinity})
  stuck.walls=()=>({active:0,loading:0,pages:0,missing:5,fading:0})
  let film=play(stuck,{clicked:clock})
  await run(stuck,()=>root().className==='result',{most:160})
  let text=await words()
  assert.match(text,/preparing the shots (2[6-9]|30) s/,'a stop on the way gives what hangs six seconds:\n'+text)
  assert.match(text,/The first picture, Ladner Clock Tower, began after 4\.\d s because glass walls did not get anywhere for 4 s\./)
  assert.match(text,/The cut to Koerner Library was shown after 4\.\d s because glass walls did not get anywhere for 4 s\./)
  assert.match(text,/PICTURE · 60 fps on average/,'and what hangs does not take the frames out of the figures')
  button('Back to the menu').onclick()
  await film
  // Shadows that are drawn again in every frame: loaded, never at rest.
  const restless=walk({redraw:true})
  film=play(restless,{clicked:clock})
  await run(restless,()=>root().className==='result',{most:160})
  text=await words()
  assert.match(text,/The first picture, Ladner Clock Tower, began after 3\.\d s while the picture was still changing \(shadows being drawn again\)\./)
  assert.match(text,/The cut to Main Mall was shown after 3\.\d s while the picture was still changing \(shadows being drawn again\)\./)
  button('Back to the menu').onclick()
  await film
  // Files that keep coming: twelve seconds of black at most.
  const endless=walk()
  film=play(endless,{clicked:clock})
  await run(endless,()=>root().className==='playing')
  const feed=()=>endless.fetch(100,1+Math.round(clock/100)%3)
  await run(endless,()=>root().className==='result',{most:160,each:feed})
  text=await words()
  assert.match(text,/The cuts stayed black for 12 s, 12 s and 12 s\. That time/)
  assert.match(text,/The cut to Buck Fountain was shown after 12 s although scene files had not finished\./)
  assert.match(text,/PICTURE · – no frame without an arrival/)
  assert.match(text,/Arrived during a shot\s+31 s left out · scene files 31 s/,'none of its frames is a frame of drawing:\n'+text)
  button('Back to the menu').onclick()
  await film
})

console.log(passed+' checks passed')
