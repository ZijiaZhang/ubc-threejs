// The music of a film: one file, played on the film's clock. The film goes on
// without it when the file is missing or broken, or when the browser lets no
// page sound that nobody clicked on; the button in the corner says so then, and
// a press starts the music at the place where the film is.
//
// follow() is told the second of the film once a frame. A small difference is
// made up by playing two per cent faster or slower; a large one (a tool moved
// the clock, a house was late) by going over to the right place in a short fade.
const VOLUME=.7, KEY='ubc-walk.film-sound'
const NEAR=.05, FAR=.15, AWAY=.9   // seconds: level again, make it up, go over
const BEND=.02, CROSS=.12, OUT=1.5

export function filmMusic(url,changed=()=>{}) {
  let on=true
  try { on=localStorage.getItem(KEY)!=='0' } catch {}
  let context=null, out=null, file=null, broken=!url, voice=null, last=0, gone=false
  const Context=globalThis.AudioContext ?? globalThis.webkitAudioContext
  try {
    if (url && Context) {
      context=new Context()
      out=context.createGain()
      out.gain.value=on ? VOLUME : 0
      out.connect(context.destination)
      context.onstatechange=()=>changed()
      context.resume().catch(()=>{})
    } else broken=true
  } catch { broken=true }
  const ready=broken ? Promise.resolve() : fetch(url).then(answer=>{
    if (!answer.ok) throw Error('HTTP '+answer.status)
    return answer.arrayBuffer()
  }).then(data=>context.decodeAudioData(data)).then(data=>{file=data}).catch(error=>{
    broken=true
    if (!gone) console.info('The film plays without music.',error.message)
  }).finally(()=>changed())

  const running=()=>context?.state==='running'
  // Where the music is, by the clock of the sound card.
  const place=()=>voice.from+(context.currentTime-voice.at)*voice.rate
  function drop(fade) {
    if (!voice) return
    const {source,gain}=voice, now=context.currentTime
    voice=null
    gain.gain.cancelScheduledValues(now)
    gain.gain.setValueAtTime(gain.gain.value,now)
    gain.gain.linearRampToValueAtTime(0,now+fade)
    try { source.stop(now+fade+.02) } catch {}
  }
  function start(second) {
    drop(CROSS)
    if (second>=file.duration) return
    const source=context.createBufferSource(), gain=context.createGain(), now=context.currentTime
    source.buffer=file
    source.connect(gain).connect(out)
    gain.gain.setValueAtTime(second<.3 ? 1 : 0,now)
    if (second>=.3) gain.gain.linearRampToValueAtTime(1,now+CROSS)
    source.start(now,second)
    voice={source,gain,from:second,at:now,rate:1}
    source.onended=()=>{ if (voice?.source===source) voice=null }
  }
  function bend(rate) {
    if (voice.rate===rate) return
    voice.from=place()
    voice.at=context.currentTime
    voice.rate=rate
    voice.source.playbackRate.setValueAtTime(rate,context.currentTime)
  }
  return {
    ready,
    get there() { return !broken },
    // Can it be heard?
    get sounds() { return on && !broken && running() },
    // For the test tools: where the music is.
    get at() { return voice ? place() : null },
    // The second that reaches the ear now.
    get heard() { return voice && running() ? place()-Math.min(.35,context.outputLatency || 0) : null },
    follow(second,loose=false) {
      last=second
      if (gone || !file || !running()) return
      if (!voice) { start(second); return }
      const off=place()-Math.min(.35,context.outputLatency || 0)-second            // what is heard now, not what the card was given
      if (loose) { if (Math.abs(off)>4) start(second); return }      // the film keeps to the music, see heard
      if (Math.abs(off)>AWAY) start(second)
      else if (Math.abs(off)>FAR) bend(off>0 ? 1-BEND : 1+BEND)
      else if (Math.abs(off)<NEAR) bend(1)
    },
    // The film stands still for a tool: no music.
    still:()=>drop(CROSS),
    // The last picture: the music goes on by itself to its end.
    ring() { if (voice) bend(1) },
    fade:(seconds=OUT)=>drop(seconds),
    toggle() {
      if (broken) return
      if (on && running()) on=false
      else {
        on=true
        context.resume().then(()=>{ if (file && !voice && !gone && last>0) start(last) }).catch(()=>{}).finally(()=>changed())
      }
      try { localStorage.setItem(KEY,on ? '1' : '0') } catch {}
      out.gain.setTargetAtTime(on ? VOLUME : 0,context.currentTime,.05)
      changed()
    },
    // The page goes to the background and comes back.
    pause(stop) {
      if (broken || gone) return
      if (stop) context.suspend().catch(()=>{})
      else context.resume().catch(()=>{})
    },
    close() {
      if (gone) return
      const wait=voice ? OUT*1000+100 : 0
      drop(OUT)
      gone=true
      setTimeout(()=>context?.close().catch(()=>{}),wait)
    },
  }
}
