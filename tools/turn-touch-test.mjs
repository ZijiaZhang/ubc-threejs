// Run with node tools/turn-touch-test.mjs. Drive the real handlers without
// a GPU or clock so a stalled frame and missed capture are reproducible.
import assert from 'node:assert/strict'
import { walkPointers } from '../src/controls.js'

globalThis.window=new EventTarget()
globalThis.document={pointerLockElement:null}
globalThis.innerWidth=390
let heightReads=0, writes=0, failCapture=false, enabled=true
Object.defineProperty(globalThis,'innerHeight',{get(){heightReads++;return 780}})
const canvas=new EventTarget(), captured=new Set()
canvas.setPointerCapture=id=>{
  if (failCapture) throw new DOMException('Late contact','NotFoundError')
  captured.add(id)
}
canvas.hasPointerCapture=id=>captured.has(id)
canvas.releasePointerCapture=id=>captured.delete(id)
const stick={hidden:true,style:{},firstElementChild:{style:{set transform(v){writes++}}}}
const hud={hidden:true}, view={yaw:0,pitch:0}
const input=walkPointers(canvas,stick,hud,view,()=>enabled,()=>{})
const step=()=>input.step(1/60)
const gain=2.7/780
const close=(actual,expected)=>assert(Math.abs(actual-expected)<1e-8,actual+' != '+expected)
function dispatch(type,id,x,y,primary=false,kind='touch') {
  const target=type==='pointerdown'||type==='lostpointercapture'?canvas:window
  const event=Object.assign(new Event(type),{pointerId:id,pointerType:kind,clientX:x,clientY:y,isPrimary:primary})
  target.dispatchEvent(event)
  if (type==='pointerup'||type==='pointercancel'||type==='lostpointercapture') captured.delete(id)
}

// Two independent contacts, no per-event layout reads or joystick paints.
dispatch('pointerdown',1,90,600,true)
dispatch('pointerdown',2,330,400)
const reads=heightReads, paints=writes
for(let i=1;i<=40;i++){
  dispatch('pointermove',1,90,600-i)
  dispatch('pointermove',2,330-i,400+i/2)
}
assert.equal(heightReads,reads)
assert.equal(writes,paints)
assert.equal(step().dy,-1)
assert.equal(writes,paints+1)
step()
assert.equal(writes,paints+1)
close(view.yaw,40*gain)
close(view.pitch,-20*gain)

// Cancel one thumb, keep walking and immediately turn with a replacement.
dispatch('pointercancel',2,0,0)
dispatch('lostpointercapture',2,0,0)
assert.equal(step().dy,-1)
dispatch('pointerdown',3,310,380)
dispatch('pointermove',3,280,380)
dispatch('lostpointercapture',1,0,0)
assert.equal(step(),null)
assert(stick.hidden)
close(view.yaw,70*gain)
dispatch('lostpointercapture',3,0,0)
assert(hud.hidden)

// A blocked main thread can receive a complete swipe before another frame.
// Its last position may only be present in pointerup. No capture is required.
failCapture=true
dispatch('pointerdown',4,355,410,true)
dispatch('pointermove',4,200,410)
dispatch('pointerup',4,35,410)
for(let i=0;i<8;i++){
  const before=view.yaw
  step()
  assert(Math.abs(view.yaw-before)<=.261)
}
close(view.yaw,390*gain)
dispatch('pointerdown',5,330,420,true)
dispatch('pointermove',5,25,420)
step()
const beforeReverse=view.yaw
dispatch('pointermove',5,45,420)
step()
close(view.yaw,beforeReverse-20*gain)

// Missing end, reset with two captures, and a fresh turn after resume.
failCapture=false
dispatch('pointerdown',6,350,400,true)
dispatch('pointerdown',7,80,500)
dispatch('pointermove',6,50,400)
const beforeReset=view.yaw
input.reset()
assert.equal(captured.size,0)
assert.equal(step(),null)
close(view.yaw,beforeReset)
enabled=false
dispatch('pointerdown',8,330,400,true)
dispatch('pointermove',8,310,400)
enabled=true
dispatch('pointerdown',9,330,400,true)
dispatch('pointerup',9,330,400)
assert(!hud.hidden)
step()
close(view.yaw,beforeReset)
dispatch('pointerdown',10,320,300,true,'mouse')
dispatch('pointermove',10,340,300,true,'mouse')
close(view.yaw,beforeReset-20*2.2/780)
dispatch('pointerup',10,340,300,true,'mouse')
console.log('Turn input passed: dual touch, stalled frames, capture loss, reset, mouse.')
