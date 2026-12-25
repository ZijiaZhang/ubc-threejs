// Only with ?fast=1, see fast.js. Content that arrives during a walk is prepared
// by script: a street tile in about ten passes over its corners, a ground cell in
// four. Run in one piece in the gap between two pictures, that work made the gap
// long, and more than one arrival could fall into the same gap. Here it is paced:
//
// - a few milliseconds of such work between two pictures, the rest after the
//   next one. A build rests between its passes, never inside one;
// - one new mesh a picture: its buffers are made in the picture that first draws
//   it, and after it joins nothing else is prepared before that picture;
// - a mesh whose shader has not been made yet waits for it, see the gate below.
//
// Behind a loading screen nothing waits: no picture is drawn there, and the
// content is wanted at once. The same holds while the walk stands still for
// another reason (menu, hidden tab): after a short while without a picture the
// work goes on by a timer.
import { fast } from './fast.js'
import { notes } from './frame-notes.js'

// Milliseconds of arriving content's work between two pictures.
const SLICE=4, LAPSE=120
let strolling=false, spent=0, joined=false, timer=0, drawn=false
const waiting=[]
const channel=fast && typeof MessageChannel==='function' ? new MessageChannel() : null
if (channel) channel.port1.onmessage=next

const free=()=>!strolling || spent<SLICE && !joined
function next() {
  if (waiting.length && free()) waiting.shift()()
}
function lapse() {
  timer=0
  if (!waiting.length) return
  // No picture since the timer was set: the walk stands still.
  if (!drawn) {
    spent=0
    joined=false
    next()
  }
  drawn=false
  if (waiting.length) timer=setTimeout(lapse,LAPSE)
}
function queue() {
  timer ||= setTimeout(lapse,LAPSE)
  return new Promise(resolve=>waiting.push(resolve))
}

// The renderer calls this at the start of every picture.
export function pictured() {
  spent=0
  joined=false
  drawn=true
  // After this picture is on its way, not in front of it.
  if (!waiting.length) return
  if (channel) channel.port2.postMessage(0)
  else setTimeout(next,0)
}
// The walk goes on (true) or a loading screen covers it (false).
export function stroll(on) {
  if (!fast) return
  strolling=on
  if (on) return
  while (waiting.length) waiting.shift()()
  leave?.()
}
// Whether work that can wait may run now. Lanes with a pace of their own ask this.
export const spare=()=>free() && !waiting.length
// Such a lane tells what it used.
export function used(kind,since) {
  const ms=performance.now()-since
  notes[kind]+=ms
  spent+=ms
}

// The work on one arrival. kind: where its time is noted for the debug overlay.
// Every function that can wait returns nothing when there is no need to.
export function pace(kind) {
  let since=performance.now()
  function settle() {
    const now=performance.now()
    notes[kind]+=now-since
    spent+=now-since
    since=now
  }
  const resume=()=>{since=performance.now()}
  function turn() {
    settle()
    if (!strolling) return
    if (spent<SLICE && !joined) {
      if (!waiting.length) return
      // Others were here first.
      const mine=queue()
      waiting.shift()()
      return mine.then(resume)
    }
    return queue().then(resume)
  }
  return {
    // Before each pass of a build.
    turn,
    // Something else has to finish first: the time of waiting is not work.
    async hold(promise) {
      settle()
      next()
      try {return await promise} finally {resume()}
    },
    // Before the mesh is added to the scene.
    async join() {
      await turn()
      if (strolling) joined=true
    },
    end() {
      settle()
      next()
    },
  }
}

// The gate. A mesh that would be the first of its kind, a material with a vertex
// layout that no shader was made for yet, makes the picture stand still while
// three.js writes that shader and the card compiles it. The renderer can have
// both made beside the walk from a sample of three corners (gpu-gate.js). Asked
// before a mesh joins the scene, it returns nothing if all is there, or a
// promise that ends when it is. Until then the mesh stays out, and what it
// replaces stays in. Without ?fast=1, or with a renderer that has no gate, it
// always returns nothing.
// about: {casts, lit}, whether the mesh will cast a shadow, if it does not say
// so yet, and whether it is on the list for a light map.
let ask=null, leave=null
export function setGate(open,release) {
  ask=open
  leave=release
}
export const gate=(mesh,about)=>ask && strolling ? ask(mesh,about) : null
