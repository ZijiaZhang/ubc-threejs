// Where the time of each picture of the film goes: the page's own script, the
// sending of the picture, the graphics card (every eighth of a second, see
// gpu-time.js). On the local server also which functions the script is in.
import {gpuTime} from './gpu-time.js'

export function filmClock(renderer,{card=true}={}) {
  const gpu=card ? gpuTime(renderer) : null, rows=[], answers=[]
  let start=0, drawing=0, ran=0, sent=0, samples=null, calls=0, faces=0, steady=0, full=0
  const local=/^(localhost|127\.0\.0\.1)$/.test(location.hostname)
  return {
    begin() {start=performance.now()},
    drawn() {gpu?.begin();drawing=performance.now()},
    end() {
      ran=drawing-start;sent=performance.now()-drawing;gpu?.end()
      const {drawCalls,triangles}=renderer.info.render, c=globalThis.drawCounts
      calls=drawCalls;faces=triangles
      if (c) {steady=c.steady;full=c.full;c.steady=c.full=0}
    },
    rows,
    // One picture that counts: how long, in which shot, at which second.
    row(gap,shot,t) {
      const now=gpu?.take() ?? null
      if (now) answers.push([t,now.mean])
      rows.push([+t.toFixed(3),shot,+gap.toFixed(2),+ran.toFixed(2),+sent.toFixed(2),now ? +now.mean.toFixed(2) : null,calls,Math.round(faces),steady,full])
    },
    // Chrome's own sampling of the script, only where the server allows it.
    watch() {
      if (!local || samples || typeof Profiler!=='function') return
      try {samples=new Profiler({sampleInterval:10,maxBufferSize:60000})} catch {}
    },
    clear() {rows.length=answers.length=0;gpu?.reset()},
    summary() {
      if (!rows.length) return null
      const mean=k=>rows.reduce((sum,row)=>sum+row[k],0)/rows.length
      return {frame:mean(2),script:mean(3),sending:mean(4),card:answers.length ? answers.reduce((sum,[,ms])=>sum+ms,0)/answers.length : null,
        calls:mean(6),triangles:mean(7)}
    },
    async send(facts) {
      if (!local) return
      const own=samples
      samples=null
      const trace=await own?.stop().catch(()=>null)
      await fetch('/film-log',{method:'POST',body:JSON.stringify({facts,rows,trace})}).catch(()=>{})
    },
    stop() {gpu?.reset();samples?.stop().catch(()=>{});samples=null},
  }
}
