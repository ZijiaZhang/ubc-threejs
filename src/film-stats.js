// The frames of the film, kept whole (a minute is a few thousand numbers) and
// summed up when it is over. No page: tools/film-rail-test.mjs runs this in node.
//
// The words mean what they mean in the debug overlay (frame-history.js): a
// frame's time is the gap to the frame before it, the average is frames by
// elapsed time, and "slowest 1 %" is the average rate of the slowest hundredth
// of all frames.
const RATES=[24,30,48,50,60,72,75,90,100,120,144,165,240,360]

export function recorder() {
  const parts=new Map()
  const part=id=>parts.get(id) ?? parts.set(id,{gaps:[],marks:[],elapsed:0}).get(id)
  return {
    // One frame of that part took ms.
    frame(id,ms) {
      if (!(ms>0)) return
      const p=part(id)
      p.gaps.push(ms)
      p.elapsed+=ms
    },
    // Something begins at this moment of the part: a shot, the arrival.
    mark(id,label,kind='shot') {
      const p=part(id)
      p.marks.push({t:p.elapsed/1000,label,kind})
    },
    elapsed:id=>part(id).elapsed/1000,
    summary:id=>summary(part(id)),
  }
}

function summary({gaps,marks,elapsed}) {
  const frames=gaps.length
  const out={frames,seconds:elapsed/1000,average:null,low:null,longest:null,over50:0,curve:[],marks,refresh:null}
  if (!frames) return out
  out.average=1000*frames/elapsed
  const sorted=Float64Array.from(gaps).sort()
  const wanted=Math.floor(frames*.01+1e-6)
  if (wanted) {
    let ms=0
    for (let i=frames-wanted;i<frames;i++) ms+=sorted[i]
    out.low=1000*wanted/ms
  }
  // One point for each second, as the curve of the debug overlay has them: its
  // average rate, and the rate of its slowest frame.
  let at=0, open=null, worst=0, when=0
  for (const ms of gaps) {
    open??={from:at,frames:0,ms:0,worst:0}
    open.frames++
    open.ms+=ms
    open.worst=Math.max(open.worst,ms)
    at+=ms
    if (ms>worst) { worst=ms; when=at }
    if (ms>50) out.over50++
    if (open.ms>=1000) { out.curve.push(open); open=null }
  }
  // The rest of a second at the end counts when it is long enough to say something.
  if (open && (open.ms>=250 || !out.curve.length)) out.curve.push(open)
  out.curve=out.curve.map(({from,frames,ms,worst})=>({t:(from+ms/2)/1000,fps:1000*frames/ms,worst:1000/worst}))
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
