// Frame rates of the last five minutes for the debug overlay. The curve shows the
// average of each second, the shade below it reaches down to that second's slowest
// frame. Lengths are counted in steps of a quarter millisecond, so that the slowest
// frames are found without sorting thousands of them on a phone.
const SPAN=300000, FIRST=60000, SECOND=1000, STEP=.25, BINS=4000
const GUIDES=[30,60,90,120,144,165,240,360]

export function frameHistory() {
  const counts=new Uint32Array(BINS+1), sums=new Float64Array(BINS+1)
  let seconds=[], open=null, frames=0, elapsed=0, quiet=0

  const bin=ms=>Math.min(BINS,Math.floor(ms/STEP))
  // The first frames after a loading screen still prepare what has just arrived.
  // They can take seconds and say nothing about the walk, so that much time of
  // frames is left out.
  function reset(settle=0) {
    counts.fill(0)
    sums.fill(0)
    seconds=[]
    open=null
    frames=elapsed=0
    quiet=settle
  }
  function add(ms) {
    if (!(ms>0)) return
    if (quiet>0) {
      quiet-=ms
      return
    }
    open??={frames:[],ms:0,worst:0}
    open.frames.push(ms)
    open.ms+=ms
    open.worst=Math.max(open.worst,ms)
    counts[bin(ms)]++
    sums[bin(ms)]+=ms
    frames++
    elapsed+=ms
    if (open.ms<SECOND) return
    seconds.push(open)
    open=null
    // Never more than five minutes, also when the oldest second is one very long frame
    while (seconds.length>1 && elapsed>SPAN) {
      const old=seconds.shift()
      for (const ms of old.frames) {
        const i=bin(ms)
        sums[i]=--counts[i] ? sums[i]-ms : 0
      }
      frames-=old.frames.length
      elapsed-=old.ms
    }
  }
  // Average rate over the slowest share of all frames, once there is at least one.
  function low(share) {
    const wanted=Math.floor(frames*share+1e-6)
    if (!wanted) return null
    let left=wanted, ms=0
    for (let i=BINS;left && i>=0;i--) {
      if (!counts[i]) continue
      const taken=Math.min(left,counts[i])
      ms+=sums[i]*taken/counts[i]
      left-=taken
    }
    return 1000*wanted/ms
  }
  return {
    add,reset,
    get average() { return frames ? 1000*frames/elapsed : null },
    get elapsed() { return elapsed },
    low,
    get line() {
      if (!frames) return ''
      const whole=value=>value==null ? '–' : Math.round(value), s=Math.floor(elapsed/1000)
      return 'Avg '+whole(1000*frames/elapsed)+' fps · 1% low '+whole(low(.01))+' · 0.1% low '+whole(low(.001))+
        ' · '+Math.floor(s/60)+':'+String(s%60).padStart(2,'0')
    },
    // One point for each full second: its age, average and slowest rate
    points() {
      let age=open?.ms ?? 0
      const list=[]
      for (let i=seconds.length-1;i>=0;i--) {
        const {ms,frames,worst}=seconds[i]
        list.push({age:age+ms/2,fps:1000*frames.length/ms,worst:1000/worst})
        age+=ms
      }
      return list.reverse()
    },
  }
}

export function drawHistory(canvas,history) {
  // The box can be a fraction of a pixel wide
  const {width,height}=canvas.getBoundingClientRect(), points=history.points()
  if (!width || !height) return
  const scale=Math.min(3,devicePixelRatio || 1), w=Math.round(width*scale), h=Math.round(height*scale)
  if (canvas.width!==w || canvas.height!==h) Object.assign(canvas,{width:w,height:h})
  const pen=canvas.getContext('2d')
  pen.setTransform(scale,0,0,scale,0,0)
  pen.clearRect(0,0,width,height)
  pen.font='10px ui-monospace,Menlo,monospace'
  const best=points.reduce((top,point)=>Math.max(top,point.fps),0)
  // A rate of 60.4 belongs to a screen with 60
  const top=GUIDES.find(rate=>best<=rate*1.04) ?? Math.ceil(best/60)*60
  const left=24, right=width-1, upper=6, lower=height-14
  const span=Math.min(SPAN,Math.max(FIRST,history.elapsed))
  const x=age=>right-(right-left)*age/span
  const y=fps=>lower-(lower-upper)*Math.min(1,fps/top)
  pen.strokeStyle='#d0f6ef2e'
  pen.fillStyle='#a9c9c6'
  pen.lineWidth=1
  pen.textAlign='right'
  pen.textBaseline='middle'
  for (const rate of [0,top/2,top]) {
    const line=Math.round(y(rate))+.5
    pen.beginPath()
    pen.moveTo(left,line)
    pen.lineTo(right,line)
    pen.stroke()
    pen.fillText(Math.round(rate),left-5,line)
  }
  pen.textBaseline='bottom'
  pen.fillText('now',right,height)
  pen.textAlign='left'
  const s=Math.round(span/1000)
  pen.fillText('−'+(s%60 ? Math.floor(s/60)+':'+String(s%60).padStart(2,'0') : s/60)+' min',left,height)
  pen.textAlign='center'
  if (right-left>=250) pen.fillText('shade: slowest frame',(left+right)/2,height)
  if (!points.length) return
  pen.fillStyle='#1baf7a66'
  pen.beginPath()
  points.forEach((point,i)=>pen[i ? 'lineTo' : 'moveTo'](x(point.age),y(point.fps)))
  for (const point of [...points].reverse()) pen.lineTo(x(point.age),y(point.worst))
  pen.fill()
  pen.strokeStyle='#5fe3b3'
  pen.lineWidth=2
  pen.lineJoin=pen.lineCap='round'
  pen.beginPath()
  points.forEach((point,i)=>pen[i ? 'lineTo' : 'moveTo'](x(point.age),y(point.fps)))
  if (points.length===1) pen.lineTo(x(points[0].age)+.01,y(points[0].fps))
  pen.stroke()
}
