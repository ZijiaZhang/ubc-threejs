// Measure foreground callbacks only. A fence samples whether the submitted
// work is still outstanding. If the early check misses, check again after
// another 20 ms and at the next animation callback. Timers can run late,
// so report their observed delay. Never flush or gate rendering on a result.
import { frameHistory } from './frame-history.js'

export function frameTiming(gl,gpu) {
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
  }
  function begin() {
    start=performance.now()
    if (last) {
      const interval=start-last
      elapsed+=interval
      if (interval>1000/30) stalls.push({time:start,interval})
      history.add(interval)
      intervals++
    }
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
  }
  function end(shadow) {
    const now=performance.now()
    gpu.end()
    update+=drawing-start
    draw+=now-drawing
    frames++
    if (shadow) shadows++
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
  return {begin,beforeDraw,end,report,reset,history,get lines(){return lines},
    get slow(){return peak ? 'Last 5 s · '+stalls.length+' over 33 ms · Peak '+Math.round(peak)+' ms' : ''}}
}
