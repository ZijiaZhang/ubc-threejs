// Measure foreground callbacks only. A fence samples whether the submitted
// work is still outstanding. Check once at the next callback or after 16 ms,
// whichever comes first. A slow compositor can delay both, so show the real
// sampling delay. Never flush or use a result to decide whether to render.
export function frameTiming(gl) {
  let supported=!!(gl.fenceSync && gl.clientWaitSync && gl.deleteSync)
  let fence=null, next=0, last=0, start=0, drawing=0
  let submitted=0, timer=0, delay=0
  let intervals=0, elapsed=0, frames=0, update=0, draw=0, shadows=0, busy=0, checks=0
  let lines=[], initial=null

  function discard() {
    clearTimeout(timer)
    if (fence) gl.deleteSync(fence)
    fence=null
  }
  function clear() {
    intervals=elapsed=frames=update=draw=shadows=busy=checks=delay=0
  }
  function reset() {
    discard()
    clear()
    next=last=0
    lines=[]
    initial=null
  }
  function begin() {
    start=performance.now()
    if (last) {
      elapsed+=start-last
      intervals++
    }
    last=start
    if (fence) probe()
  }
  function probe() {
    const age=performance.now()-submitted
    const status=gl.clientWaitSync(fence,0,0)
    discard()
    if (status===gl.WAIT_FAILED) supported=false
    else {
      checks++
      delay+=age
      if (status===gl.TIMEOUT_EXPIRED) busy++
    }
  }
  function beforeDraw() {
    drawing=performance.now()
  }
  function end(shadow) {
    const now=performance.now()
    update+=drawing-start
    draw+=now-drawing
    frames++
    if (shadow) shadows++
    if (supported && now>=next) {
      fence=gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE,0)
      if (!fence) supported=false
      else {
        submitted=now
        timer=setTimeout(probe,16)
      }
      next=now+140
    }
  }
  function report() {
    if (frames && intervals) {
      const gpu=checks?busy+'/'+checks+' @'+Math.round(delay/checks)+'ms':supported?'–':'不支持'
      const interval=elapsed/intervals
      const costs=' · 更新 '+(update/frames).toFixed(1)+' · 提交 '+(draw/frames).toFixed(1)+' ms'
      // Compare with one full early window from this visit, never with a
      // partial window after enabling the overlay or returning from a menu.
      if (!initial && elapsed>=600) initial={interval, costs}
      lines=[
        '帧间 '+interval.toFixed(1)+costs,
        'GPU 未完 '+gpu+' · 阴影重绘 '+shadows+' 次',
      ]
      if (initial && interval>initial.interval*1.35)
        lines.push('起步 '+Math.round(1000/initial.interval)+' fps'+initial.costs)
    }
    clear()
  }
  return {begin,beforeDraw,end,report,reset,get lines(){return lines}}
}
