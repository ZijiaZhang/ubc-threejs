// The frames of the film, kept whole (a minute is a few thousand numbers) and
// summed up when it is over. No page: tools/film-rail-test.mjs runs this in node.
//
// Every frame is counted. A frame also says what was done in it besides
// drawing (film-ready.js work(): files unpacked, uploads to the graphics card,
// new shaders), so that the result can say two things: how the part ran, with
// everything that arrived in it, and how fast the device draws when nothing
// arrives. The second is the rate of the frames in which nothing was done,
// and in whose frame before nothing was done either: the card finishes an
// upload or a shader after the frame that asked for it.
//
// The words mean what they mean in the debug overlay (frame-history.js): a
// frame's time is the gap to the frame before it, the average is frames by
// elapsed time, and "slowest 1 %" is the average rate of the slowest hundredth
// of all frames.
const RATES=[24,30,48,50,60,72,75,90,100,120,144,165,240,360]
export const FREEZE=250            // ms: a frame this long is a picture that stood still (and all the film moves in one frame, film.js)

export function recorder() {
  const parts=new Map()
  const part=id=>parts.get(id) ?? parts.set(id,{gaps:[],did:[],marks:[],elapsed:0}).get(id)
  return {
    // One frame of that part took ms. did: the names of what was done in it
    // besides drawing, none for a frame that only drew.
    frame(id,ms,did=[]) {
      if (!(ms>0)) return
      const p=part(id)
      p.gaps.push(ms)
      p.did.push(did.length ? did : null)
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

const tally=()=>{
  const seen=new Map()
  return {add(names,ms) { for (const name of names) { const row=seen.get(name) ?? seen.set(name,{name,frames:0,seconds:0}).get(name); row.frames++; row.seconds+=ms/1000 } },
    list:()=>[...seen.values()].sort((a,b)=>b.frames-a.frames)}
}

function summary({gaps,did,marks,elapsed}) {
  const frames=gaps.length
  const out={frames,seconds:elapsed/1000,average:null,low:null,longest:null,over50:0,curve:[],marks,refresh:null,
    // frames of a quarter second and more: how many, how long together, each with its end (s) and what was done in it
    freezes:{count:0,seconds:0,list:[],why:[]},
    // frames in which something was done besides drawing, by what
    work:{frames:0,seconds:0,why:[]},
    // frames in which nothing was done, nor in the frame before
    quiet:{frames:0,seconds:0,average:null}}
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
  let at=0, open=null, worst=-1, quiet=0
  const work=tally(), frozen=tally()
  gaps.forEach((ms,i)=>{
    open??={from:at,frames:0,ms:0,worst:0}
    open.frames++
    open.ms+=ms
    open.worst=Math.max(open.worst,ms)
    at+=ms
    if (worst<0 || ms>gaps[worst]) { worst=i; out.longest={ms,t:at/1000,did:did[i] ?? []} }
    if (ms>50) out.over50++
    if (ms>=FREEZE) {
      out.freezes.count++
      out.freezes.seconds+=ms/1000
      out.freezes.list.push({t:at/1000,ms,did:did[i] ?? []})
      frozen.add(did[i] ?? [],ms)
    }
    if (did[i]) {
      out.work.frames++
      out.work.seconds+=ms/1000
      work.add(did[i],ms)
    } else if (!did[i-1]) {
      out.quiet.frames++
      quiet+=ms
    }
    if (open.ms>=1000) { out.curve.push(open); open=null }
  })
  // The rest of a second counts when it is long enough to say something.
  if (open && (open.ms>=250 || !out.curve.length)) out.curve.push(open)
  out.curve=out.curve.map(({from,frames,ms,worst})=>({t:(from+ms/2)/1000,fps:1000*frames/ms,worst:1000/worst}))
  out.work.why=work.list()
  out.freezes.why=frozen.list()
  out.quiet.seconds=quiet/1000
  if (out.quiet.frames) out.quiet.average=1000*out.quiet.frames/quiet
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
// own list (Resource Timing). Sizes are those of the packed files. A browser
// does not always give them: another server must allow it, and Safari gives
// none for a file it took from its cache or only asked the server about. Those
// files are counted (unsized; hidden: of another server), their bytes are not.
export function transfers(from,origin) {
  const seen={files:0,bytes:0,network:0,cache:0,hidden:0,unsized:0,last:from}
  return {
    seen,
    read(entries) {
      for (const r of entries) {
        if (r.startTime<from) continue
        const size=r.encodedBodySize || 0
        seen.files++
        if (!size) {
          seen.unsized++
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
