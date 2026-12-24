// How long the graphics card works on a frame. Two frames about every eighth of
// a second are measured, only while the debug overlay is open, so that all other
// frames cost nothing. Results arrive some frames later and are never waited for.
const PERIOD=120
// Render passes of two frames: shadows, scene, mirrors and effects stay well
// below, and so do the six faces of a reflection probe.
const PASSES=256
// A timer that has not answered after so long and so many frames never will.
// One long halt of the page is no reason to give it up.
const PATIENCE=10000, WAIT=120

// Passes may overlap on phones, where one can shade while the next one sorts its
// triangles. Count the time in which at least one of them was at work, after the
// moment until.
export function busyTime(spans,until=-Infinity) {
  let total=0
  for (const [from,to] of [...spans].sort((a,b)=>a[0]-b[0])) {
    if (to>until) {
      total+=to-Math.max(from,until)
      until=to
    }
  }
  return total
}

// WebGPU: the card notes the time at both ends of each pass. Three can do this
// for every frame, with its own pool. This one stands in for that pool and is
// connected for the measured frames only. The first pass of a frame can begin
// while the card still works on the frame before, so two frames are timed in a
// row, and only what the second one adds is counted.
function passClock(backend) {
  const {device}=backend
  if (!device?.features.has('timestamp-query')) return null
  const count=PASSES*2, size=count*8
  const querySet=device.createQuerySet({label:'debug frame times',type:'timestamp',count})
  const resolved=device.createBuffer({label:'debug frame times',size,usage:GPUBufferUsage.QUERY_RESOLVE|GPUBufferUsage.COPY_SRC})
  const readable=device.createBuffer({label:'debug frame times to read',size,usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.MAP_READ})
  const idle=backend.timestampQueryPool
  let used=0, before=0, crowded=false
  const pool={querySet,allocateQueriesForContext() {
    if (used===count) {
      crowded=true
      return count-2
    }
    used+=2
    return used-2
  }}
  function disconnect() {
    backend.trackTimestamp=false
    backend.timestampQueryPool=idle
  }
  function restart() {
    used=before=0
    crowded=false
  }
  return {
    begin() {
      backend.timestampQueryPool={render:pool,compute:pool}
      backend.trackTimestamp=true
    },
    // Returns true to ask for one more frame.
    end(done) {
      disconnect()
      const first=before, all=used, full=crowded
      if (!first && all && !full) {
        before=all
        return true
      }
      restart()
      if (all===first || full) return done(null)
      const bytes=all*8, encoder=device.createCommandEncoder({label:'debug frame times'})
      encoder.resolveQuerySet(querySet,0,all,resolved,0)
      encoder.copyBufferToBuffer(resolved,0,readable,0,bytes)
      device.queue.submit([encoder.finish()])
      readable.mapAsync(GPUMapMode.READ,0,bytes).then(()=>{
        const times=new BigUint64Array(readable.getMappedRange(0,bytes)), zero=times[0], spans=[]
        for (let i=0;i<all;i+=2) spans.push([Number(times[i]-zero)/1e6,Number(times[i+1]-zero)/1e6])
        readable.unmap()
        // The card may restart its clock between two passes.
        if (spans.some(([from,to])=>from>to)) return done(null)
        const previous=spans.splice(0,first/2)
        done(busyTime(spans,Math.max(...previous.map(span=>span[1]))))
      }).catch(()=>done(null,true))
    },
    cancel() {
      disconnect()
      restart()
    },
    poll() {},
  }
}

// WebGL: one query around all draw calls of the frame. It cannot tell when the
// card waits for the next call, so the result is an upper limit.
function drawClock(gl) {
  const timer=gl?.beginQuery && gl.getExtension('EXT_disjoint_timer_query_webgl2')
  if (!timer) return null
  const query=gl.createQuery()
  let waiting=null
  return {
    limit:true,
    begin() {
      gl.getParameter(timer.GPU_DISJOINT_EXT)     // reading it clears an interruption from before
      gl.beginQuery(timer.TIME_ELAPSED_EXT,query)
    },
    end(done) {
      gl.endQuery(timer.TIME_ELAPSED_EXT)
      waiting=done
    },
    cancel() {
      gl.endQuery(timer.TIME_ELAPSED_EXT)
    },
    poll() {
      if (!waiting || !gl.getQueryParameter(query,gl.QUERY_RESULT_AVAILABLE)) return
      const done=waiting
      waiting=null
      done(gl.getParameter(timer.GPU_DISJOINT_EXT) ? null : gl.getQueryParameter(query,gl.QUERY_RESULT)/1e6)
    },
  }
}

export function gpuTime(renderer) {
  const {backend}=renderer
  let clock, next=0, visit=0, misses=0, asked=0, frames=0
  // idle, open between begin and end of a frame, half before the second frame,
  // waiting for the card's answer
  let state='idle'
  let total=0, peak=0, count=0
  function clear() {
    total=peak=count=0
  }
  function breakOff() {
    if (state!=='open' && state!=='half') return
    clock.cancel()
    state='idle'
  }
  return {
    // False where the browser offers no timer, or where its timer never answers
    // with a usable time.
    get supported() { return clock!==null },
    get limit() { return !!clock?.limit },
    begin() {
      if (clock===undefined) clock=(backend?.isWebGPUBackend ? passClock(backend) : drawClock(backend ? backend.gl : renderer.getContext())) ?? null
      clock?.poll()
      if (!clock) return
      if (state==='open') breakOff()     // the last frame was never finished
      const now=performance.now()
      if (state==='waiting') {
        if (++frames>WAIT && now-asked>PATIENCE) clock=null
        return
      }
      if (state==='idle') {
        if (now<next) return
        next=now+PERIOD
      }
      state='open'
      clock.begin()
    },
    end() {
      if (state!=='open') return
      const mine=visit
      state='waiting'
      asked=performance.now()
      frames=0
      const more=clock.end((time,failed)=>{
        state='idle'
        // No frame takes ten seconds, and none takes no time at all.
        const usable=time>0 && time<10000
        if (failed || !usable && ++misses>20) clock=null
        if (!usable) return
        misses=0
        if (mine!==visit) return
        total+=time
        peak=Math.max(peak,time)
        count++
      })
      if (more===true) state='half'
    },
    take() {
      const result=count ? {mean:total/count,peak} : null
      clear()
      return result
    },
    // Results that are still on their way belong to the visit before.
    reset() {
      visit++
      clear()
      breakOff()
    },
  }
}
