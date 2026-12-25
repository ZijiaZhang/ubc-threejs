// The film's director (src/film.js) played through without a browser, against
// a page and a walk that are only as real as the director needs: elements that
// remember what was written to them, a clock that the test turns, and a loader
// that answers after a set time. It shows that the phases follow each other,
// that the camera never jumps except at the three cuts, what is counted, and
// what the result says. It cannot show a single picture.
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
function walk({area=120,file=200,files=5}={}) {
  const vector=()=>({x:0,y:0,z:0,set(x,y,z) { Object.assign(this,{x,y,z}) }})
  const count={invalidate:0,resize:0,lens:0,reset:0,listen:0,stream:[]}
  const camera={position:vector(),rotation:{set(x,y,z) { Object.assign(this,{x,y,z}) }},fov:62,aspect:16/9,updateProjectionMatrix() { count.lens++ }}
  const view={position:vector(),yaw:0,pitch:0,speed:0,indoors:false,museum:false}
  let pending=null, done=null, due=0, at={x:1e9,z:1e9}, loading=0, until=0, decoded=0
  const stage={
    camera,view,count,steps:null,landed:null,menued:null,
    state:{light:'gold',high:true,distant:true,baked:true,lod:'high',features:{}},
    light:{display:()=>({width:1920,height:1080,aa:'taa',shadow:2048}),invalidate() { count.invalidate++ },resize() { count.resize++; camera.fov=62 }},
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
    // What main.js does after the film's step in every frame.
    after(now) {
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
        at={x:view.position.x,z:view.position.z}
        pending=new Promise(resolve=>{done=resolve})
        due=now+area
      }
    },
  }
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
  assert.ok(stage.count.invalidate>=9,'every stop asks for new shadows')
  assert.deepEqual(stage.count.stream,[false,true],'full speed behind the card, the walk’s pace in the film')
  assert.equal(stage.count.listen,1)
  // 16:9 gets bars, and the lens is wider by what they cover.
  const bars=(1-16/9/2.2)/2, first=pose(shots[0],0,89.54,{still:true})
  assert.ok(Math.abs(stage.camera.fov-360/Math.PI*Math.atan(Math.tan(first.fov*Math.PI/360)/(1-2*bars)))<.01,'lens '+stage.camera.fov)
  let dark=0, wasDark=false
  const played=await run(stage,()=>root().className==='result',{each() {
    const now=root().classList.contains('dark')
    if (now && !wasDark) dark++
    wasDark=now
  }})
  const jumps=played.jumps.filter(d=>d>.75)
  assert.equal(jumps.length,3,'the camera jumps at the three cuts only: '+jumps.map(d=>d.toFixed(1)))
  assert.equal(dark,3,'and each of them dips to black')
  assert.ok(played.eye<1e-9,'the walk’s visitor stands under the camera')
  const length=played.frames/60
  assert.ok(length>65 && length<69,'62 s of film, three short waits and 3 s of the last picture: '+length.toFixed(1))
  const text=await words()
  for (const line of ['Campus Walk · demo film · result','Sunset · WebGL (original) · 1920 × 1080 · High','PICTURE · 60 fps on average','TRAVEL · 60 fps on average',
    'Frames over 50 ms  0 of','Click to first film frame','scene 9.0 s','Held at the 60 Hz of this screen','in 3 cuts, not in these figures',
    'Loaded on the way','Loading caught up','Areas requested','Chrome 143 · Windows','High · LOD High · long view distance · baked light on'])
    assert.ok(text.includes(line),'the result lacks “'+line+'”:\n'+text)
  assert.ok(!text.includes('incomplete') && !text.includes('NaN') && !text.includes('undefined'),text)
  assert.match(text,/Loading caught up\s+(before the camera arrived|\d[\d.]* s after arrival)/)
  assert.match(text,/Longest queue\s+5 files · \d at arrival/)
  assert.match(text,/Areas requested\s+\d+ · slowest 0\.1 s · camera up to \d+ m further on/)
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
  // An area that never finishes: every stop gives up after 6 s, the whole after 40.
  const slow=walk({area:1e9})
  const second=play(slow,{clicked:clock})
  const prepared=await run(slow,()=>root().className==='playing')
  assert.ok(Math.abs(prepared.frames/60-40)<1,'began after '+(prepared.frames/60).toFixed(1)+' s')
  await run(slow,()=>root().className==='result',{most:120})
  const text=await words()
  assert.match(text,/Preparing was stopped after 40 s/)
  assert.match(text,/Loading caught up\s+not yet, \d/)
  await run(slow,()=>false,{most:62}).catch(()=>{})
  assert.match(await words(),/Loading caught up\s+not within 60 s of arrival/)
  button('Back to the menu').onclick()
  await second
})

console.log(passed+' checks passed')
