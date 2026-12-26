// Measure foreground callbacks only. A fence samples whether the submitted
// work is still outstanding. If the early check misses, check again after
// another 20 ms and at the next animation callback. Timers can run late,
// so report their observed delay. Never flush or gate rendering on a result.
import { frameHistory } from './frame-history.js'
import { notes, noted, kinds, clearNotes, stay } from './frame-notes.js'

// One line for a slow picture: when in the stay, how long, and what of it was the
// page's own script, by kind. "wait" is the rest: the page did nothing that it
// counts, it waited for the graphics side or the browser. After the dot what was
// made in that picture.
const whole=value=>Math.round(value)
const mib=bytes=>(bytes/1048576).toFixed(1)+' MiB'
function tell(r) {
  const s=Math.floor(r.at/1000), parts=[]
  let page=0
  for (const kind of ['update','submit',...kinds]) {
    page+=r[kind]
    if (r[kind]>=1) parts.push(kind+' '+whole(r[kind]))
  }
  parts.push('wait '+whole(Math.max(0,r.interval-page)))
  const made=[]
  if (r.shaders) made.push(r.shaders+(r.shaders>1 ? ' shaders ' : ' shader ')+whole(r.chars/1000)+' K')
  if (r.made) made.push(r.made+(r.made>1 ? ' pipelines' : ' pipeline')+' in the frame')
  if (r.beside) made.push(r.beside+' beside')
  if (r.last && (r.made || r.beside)) made.push(r.last)
  if (r.call>=1) made.push('calls '+whole(r.call))
  if (r.buffers>=5e4) made.push(mib(r.buffers)+' buffers')
  if (r.textures>=5e4) made.push(mib(r.textures)+' textures')
  if (r.bytes>=5e4) made.push(mib(r.bytes)+' files')
  if (r.shadow) made.push('shadow map')
  if (r.held>=30) made.push('held '+whole(r.held))
  if (r.card?.ms!=null) made.push('card '+whole(r.card.ms))
  return Math.floor(s/60)+':'+String(s%60).padStart(2,'0')+' · '+whole(r.interval)+' ms = '+parts.join(' + ')+
    (made.length ? ' · '+made.join(' · ') : '')
}

// graphics: for the lines about slow pictures. memory() gives the counters of the
// node renderers (shaders, buffers and textures that exist), done() a promise for
// the moment the graphics card has finished what was sent to it. Both may be absent.
export function frameTiming(gl,gpu,graphics={}) {
  // Kept over a pause, a hidden tab and settings changed during the walk without a
  // loading screen; the time in between is no frame and is left out. It begins again
  // with every loading screen and when the overlay is switched on.
  const history=frameHistory()
  let supported=!!(gl.fenceSync && gl.clientWaitSync && gl.deleteSync)
  let fence=null, next=0, last=0, start=0, drawing=0
  let submitted=0, timer=0, delay=0
  let first=0, second=0, late=0, retries=0, retryDelay=0, crossed=0
  let intervals=0, elapsed=0, frames=0, update=0, draw=0, shadows=0, busy=0, checks=0
  let lines=[], initial=null, measured=null
  const stalls=[]
  let peak=0
  // The slowest pictures of the stay, and what was made in the walk.
  let worst=[], made=0, beside=0, shaders=0, again=0, twice=0
  let programs=-1, chars=0, buffers=0, textures=0
  let lastUpdate=0, lastSubmit=0, lastShadow=false, inUpdate=0, card=null, walked=false
  // How long after a picture the page could not start anything else.
  let ended=0, held=-1, ping=0
  const channel=typeof MessageChannel==='function' ? new MessageChannel() : null
  if (channel) channel.port1.onmessage=({data})=>{
    if (data===ping && held<0) held=performance.now()-ended
  }

  function discard() {
    clearTimeout(timer)
    if (fence) gl.deleteSync(fence)
    fence=null
  }
  function clear() {
    intervals=elapsed=frames=update=draw=shadows=busy=checks=delay=0
    late=retries=retryDelay=crossed=0
  }
  function reset() {
    discard()
    clear()
    next=last=0
    gpu.reset()
    lines=[]
    initial=measured=null
    stalls.length=peak=0
    programs=-1
  }
  // A new stay: after a loading screen, or when the overlay is switched on.
  function fresh() {
    worst=[]
    made=beside=shaders=again=twice=0
    clearNotes()
    walked=false
  }
  // What exists on the graphics card now, against the picture before.
  function counted() {
    const m=graphics.memory?.()
    const now=[m?.programs || 0,m?.programsSize || 0,(m?.attributesSize || 0)+(m?.indexAttributesSize || 0),m?.texturesSize || 0]
    const grown=programs<0 ? [0,0,0,0] : [now[0]-programs,now[1]-chars,now[2]-buffers,now[3]-textures].map(n=>Math.max(0,n))
    ;[programs,chars,buffers,textures]=now
    return grown
  }
  function begin() {
    start=performance.now()
    const grown=counted()
    // Not the pictures behind a loading screen, nor the first one after it.
    const walk=stay.walking && walked
    walked=stay.walking
    if (last) {
      const interval=start-last
      elapsed+=interval
      if (walk) {
        made+=notes.made
        beside+=notes.beside
        shaders+=grown[0]
        again+=notes.again
        twice+=notes.twice
      }
      if (interval>1000/30) {
        // The picture that began this interval, and all that came before the next one.
        const slow={time:start,interval,walk,at:history.elapsed,update:lastUpdate,submit:lastSubmit,shadow:lastShadow,
          tile:notes.tile,ground:notes.ground,house:notes.house,light:notes.light,lawn:notes.lawn,
          bytes:notes.bytes,made:notes.made,beside:notes.beside,call:notes.call,last:notes.last,
          shaders:grown[0],chars:grown[1],buffers:grown[2],textures:grown[3],
          held:held<0 ? start-ended : held,card}
        stalls.push(slow)
        if (walk && interval>=50 && (worst.length<3 || interval>worst[2].interval)) {
          worst.push(slow)
          worst.sort((a,b)=>b.interval-a.interval)
          worst.length=Math.min(3,worst.length)
        }
      }
      history.add(interval)
      intervals++
    }
    clearNotes()
    last=start
    if (fence) probe(true)
  }
  function probe(nextFrame=false) {
    const age=performance.now()-submitted
    const status=gl.clientWaitSync(fence,0,0)
    if (status===gl.WAIT_FAILED) {
      supported=false
      discard()
      return
    }
    const pending=status===gl.TIMEOUT_EXPIRED
    if (!nextFrame && pending) {
      if (!first) {
        first=age
        timer=setTimeout(probe,20)
      } else second=age
      return
    }
    // Count all results for this fence in one reporting window, even
    // if a statistics refresh occurred between two timer callbacks.
    if (first || pending) busy++
    if (pending) crossed++
    if (second || (first && !nextFrame)) {
      retries++
      retryDelay+=second || age
      if (second) late++
    }
    delay+=first || age
    checks++
    discard()
  }
  function beforeDraw() {
    gpu.begin()
    drawing=performance.now()
    inUpdate=noted()
  }
  function end(shadow) {
    const now=performance.now()
    gpu.end()
    update+=drawing-start
    draw+=now-drawing
    frames++
    if (shadow) shadows++
    // Arrivals that worked inside the picture are counted under their own kind.
    lastUpdate=Math.max(0,drawing-start-inUpdate)
    lastSubmit=Math.max(0,now-drawing-(noted()-inUpdate))
    lastShadow=!!shadow
    ended=now
    held=-1
    channel?.port2.postMessage(++ping)
    // Only a picture that asked for a pipeline asks the card when it was done.
    card=null
    if (notes.made+notes.beside) {
      const asked=card={ms:null}, since=start
      graphics.done?.()?.then(()=>{asked.ms=performance.now()-since},()=>{})
    }
    if (supported && now>=next) {
      fence=gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE,0)
      if (!fence) supported=false
      else {
        submitted=now
        first=second=0
        timer=setTimeout(probe,16)
      }
      next=now+140
    }
  }
  // Without a timer in the browser, what is left of the frame after the CPU's
  // part. Too much while the frame waits for the screen, and too little while the
  // card works at the same time as the CPU.
  function gpuLine(rest) {
    measured=gpu.take() ?? measured     // a slow card may not answer in every window
    const limit=gpu.limit ? '≤ ' : ''
    if (gpu.supported && measured) return 'GPU '+limit+measured.mean.toFixed(1)+' ms · Peak '+limit+measured.peak.toFixed(1)+' ms'
    if (gpu.supported) return 'GPU –'
    return 'GPU ≈ '+Math.max(0,rest).toFixed(1)+' ms (Frame − CPU, rough guess)'
  }
  // scene: what the caller wants kept beside the first reading, to tell later whether
  // the picture became heavier or the device slower.
  function report(scene='') {
    while (stalls.length && start-stalls[0].time>5000) stalls.shift()
    peak=0
    for (const event of stalls) peak=Math.max(peak,event.interval)
    if (frames && intervals) {
      const pending=checks?busy+'/'+checks+' @'+Math.round(delay/checks)+' ms':'–'
      const interval=elapsed/intervals
      const cpu=(update+draw)/frames
      const costs=' · Update '+(update/frames).toFixed(1)+' · Submit '+(draw/frames).toFixed(1)+' ms'
      // Compare with one full early window from this visit, never with a
      // partial window after enabling the overlay or returning from a menu.
      if (!initial && elapsed>=600) initial={interval, costs, scene, gpu:null, age:0}
      const card=gpuLine(interval-cpu)
      // The card's first answer can come a few windows late
      if (initial && initial.gpu==null && gpu.supported && measured && initial.age++<8) initial.gpu=measured.mean
      lines=[
        'Frame '+interval.toFixed(1)+costs,
        card,
        supported||checks?'GPU pending '+pending+(retries?' · '+late+'/'+retries+' @'+Math.round(retryDelay/retries)+' ms':''):'GPU timing unavailable',
        'Pending at next frame '+(checks?crossed+'/'+checks:'–')+' · Shadow updates '+shadows,
      ]
      if (initial && interval>initial.interval*1.35)
        lines.push('Start '+Math.round(1000/initial.interval)+' fps'+
          (initial.gpu==null ? '' : ' · GPU '+initial.gpu.toFixed(1)+' ms')+initial.scene+initial.costs)
    }
    clear()
  }
  return {begin,beforeDraw,end,report,reset,fresh,history,get lines(){return lines},
    get slow(){return peak ? 'Last 5 s · '+stalls.length+' over 33 ms · Peak '+Math.round(peak)+' ms' : ''},
    // The three slowest pictures of the stay and of the last five seconds, from
    // 50 ms on, and what the walk has made since the loading screen.
    get slowest() {
      const recent=stalls.filter(slow=>slow.walk && slow.interval>=50 && !worst.includes(slow)).sort((a,b)=>b.interval-a.interval).slice(0,3)
      const list=[]
      if (worst.length) list.push('Slowest of the stay',...worst.map(tell))
      if (recent.length) list.push('Slowest of the last 5 s',...recent.map(tell))
      if (made || beside || shaders || again) list.push('In the walk · '+made+' pipelines in a frame · '+beside+' beside · '+shaders+' shaders'+
        (again ? ' · '+again+' loads again' : ''))
      const {ready}=notes, s=ms=>(ms/1000).toFixed(ms<9950 ? 1 : 0)+' s'
      // With ?fast=1, see gpu-prepare.js: the kinds of content that were drawn once
      // behind the loading screen, and what the walk made all the same.
      if (ready) list.push('Shaders · ready '+ready.kinds+' of '+ready.total+' in '+s(ready.ms)+' behind the loading screen · in the walk '+
        (made+beside)+' made, '+twice+' made again')
      if (ready?.pipelines) list.push('Pipelines · '+ready.pipelines+' made there, '+(ready.waited/ready.pipelines/1000).toFixed(2)+' s each · slowest '+
        s(ready.slowest.ms)+' '+ready.slowest.name.slice(0,40)+' · writing them '+s(ready.text))
      return list
    }}
}
