// The frames of the film, kept whole (a minute is a few thousand numbers) and
// summed up when it is over. No page: tools/film-rail-test.mjs runs this in node.
//
// A frame in which something was still arriving is not a frame of drawing: the
// slow pass leaves it out (skip) and says how much it left out. `all` is the
// rate of that part with those frames in it.
//
// The words mean what they mean in the debug overlay (frame-history.js): a
// frame's time is the gap to the frame before it, the average is frames by
// elapsed time, and "slowest 1 %" is the average rate of the slowest hundredth
// of all frames.
const RATES=[24,30,48,50,60,72,75,90,100,120,144,165,240,360]

export function recorder() {
  const parts=new Map()
  const part=id=>parts.get(id) ?? parts.set(id,{gaps:[],marks:[],left:[],elapsed:0}).get(id)
  return {
    // One frame of that part took ms.
    frame(id,ms) {
      if (!(ms>0)) return
      const p=part(id)
      p.gaps.push(ms)
      p.elapsed+=ms
    },
    // A frame of that part that is not counted, because something (why: a list
    // of names) was still arriving in it. The part's clock goes on, so marks
    // and the curve keep their places in the film.
    skip(id,ms,why=[]) {
      if (!(ms>0)) return
      const p=part(id), span=p.gaps.at(-1)<0 ? p.left.at(-1) : null
      if (span) {
        span.ms+=ms
        span.frames++
        p.gaps[p.gaps.length-1]-=ms
      } else {
        p.left.push({from:p.elapsed,ms,frames:1,why:new Map()})
        p.gaps.push(-ms)
      }
      const {why:seen}=p.left.at(-1)
      for (const name of why) seen.set(name,(seen.get(name) ?? 0)+ms)
      p.elapsed+=ms
    },
    // Something begins at this moment of the part: the part itself ('part'), a
    // place that is named ('shot'), the arrival.
    mark(id,label,kind='shot') {
      const p=part(id)
      p.marks.push({t:p.elapsed/1000,label,kind})
    },
    elapsed:id=>part(id).elapsed/1000,
    summary:id=>summary(part(id)),
  }
}

// gaps: the time of each counted frame, and as a negative number each stretch
// that was left out.
function summary({gaps,marks,left,elapsed}) {
  const counted=gaps.filter(ms=>ms>0), frames=counted.length
  const spans=left.map(({from,ms,frames,why})=>({from:from/1000,to:(from+ms)/1000,frames,why:[...why.keys()]}))
  const why=new Map()
  for (const span of left) for (const [name,ms] of span.why) why.set(name,(why.get(name) ?? 0)+ms)
  const out={frames,seconds:elapsed/1000,counted:0,average:null,low:null,longest:null,over50:0,curve:[],marks,refresh:null,all:null,
    left:{seconds:left.reduce((total,span)=>total+span.ms,0)/1000,frames:left.reduce((total,span)=>total+span.frames,0),spans,
      why:[...why].map(([name,ms])=>({name,seconds:ms/1000})).sort((a,b)=>b.seconds-a.seconds)}}
  const drawn=frames+out.left.frames
  if (drawn && elapsed>0) out.all={frames:drawn,average:1000*drawn/elapsed}
  if (!frames) return out
  const time=counted.reduce((total,ms)=>total+ms,0)
  out.counted=time/1000
  out.average=1000*frames/time
  const sorted=Float64Array.from(counted).sort()
  const wanted=Math.floor(frames*.01+1e-6)
  if (wanted) {
    let ms=0
    for (let i=frames-wanted;i<frames;i++) ms+=sorted[i]
    out.low=1000*wanted/ms
  }
  // One point for each second, as the curve of the debug overlay has them: its
  // average rate, and the rate of its slowest frame. A stretch that was left
  // out ends the line (run): the next point begins another.
  let at=0, open=null, worst=0, when=0, run=0
  const close=last=>{
    // The rest of a second counts when it is long enough to say something.
    if (open && (open.ms>=250 || last && !out.curve.length)) out.curve.push(open)
    open=null
  }
  for (const ms of gaps) {
    if (ms<0) {
      close()
      at-=ms
      run++
      continue
    }
    open??={from:at,frames:0,ms:0,worst:0,run}
    open.frames++
    open.ms+=ms
    open.worst=Math.max(open.worst,ms)
    at+=ms
    if (ms>worst) { worst=ms; when=at }
    if (ms>50) out.over50++
    if (open.ms>=1000) { out.curve.push(open); open=null }
  }
  close(true)
  out.curve=out.curve.map(({from,frames,ms,worst,run})=>({t:(from+ms/2)/1000,fps:1000*frames/ms,worst:1000/worst,run}))
  out.longest={ms:worst,t:when/1000}
  // What the screen can show: the usual gap of the fast frames. A film that
  // runs at this rate was held back by the screen, not by the device.
  if (frames>=120) {
    const usual=1000/sorted[Math.floor(frames*.1)]
    out.refresh=RATES.find(rate=>Math.abs(usual-rate)<=rate*.04) ?? null
  }
  return out
}

// The mark that a moment of the part belongs to: the last one before it.
export function markAt(marks,t,kind='shot') {
  let found=null
  for (const mark of marks) if (mark.kind===kind && mark.t<=t+1e-6) found=mark
  return found
}

// Resources the browser fetched since `from` (ms on the page's clock), from its
// own list (Resource Timing). Sizes are those of the packed files as they came
// over the wire or out of the cache. Another server gives no sizes unless it
// allows it: those files are counted, their bytes are not.
export function transfers(from,origin) {
  const seen={files:0,bytes:0,network:0,cache:0,hidden:0,last:from}
  return {
    seen,
    read(entries) {
      for (const r of entries) {
        if (r.startTime<from) continue
        const size=r.encodedBodySize || 0
        seen.files++
        if (!size) {
          // A file of our own without a body is a redirect or an empty answer.
          if (!r.name.startsWith(origin)) seen.hidden++
        } else {
          seen.bytes+=size
          // Nothing went over the wire for a file out of the cache.
          if (r.transferSize>0) seen.network+=size
          else seen.cache+=size
        }
        seen.last=Math.max(seen.last,r.responseEnd || 0)
      }
    },
  }
}
