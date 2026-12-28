// The films. One click plays one prepared camera move through the running walk
// and then says what the device did with it. This file is the player; a film is
// data: film-shots.js, the demo film through the centre, and film-inside.js, the
// one through the houses (what it adds is in film-stops.js). entry.js hands it over.
//
// This file is loaded only when the film is asked for (entry.js). While it
// plays, the walk's own frame loop goes on as it is: the film only takes the
// place of the visitor's input (stage.take), puts the camera where the rail of
// the film says, and keeps the walk's idea of where the visitor is in step
// with it, so that loading follows the camera as it follows a walker. It
// imports nothing of the walk: the walk's own code stays in one piece, and what
// the film needs of it comes with stage (main.js) and the request (entry.js).
//
//   prepare  behind the title card: the camera stands where the take begins
//            until that one picture is complete (film-ready.js). Nothing else
//            is visited.
//   play     the take, without a cut. First the slow pass through the centre,
//            at a runner's pace at most: what it shows arrives as it does on a
//            walk, the walk is told where the camera will be a second and a
//            half on, and from the first frame the street and the ground
//            further along the rail are fetched ahead (lookAhead). Then the
//            flight, which is told nothing but the place where it ends.
//   hold     the last picture stays for a moment, a little longer while its
//            ground is on its way.
//   result   the figures (film-result.js). The scene goes on behind them, and
//            with it the count of what the flight still has to load.
import {settle} from './film-take.js'
import {pose,track,standing,uprightFov} from './film-rail.js'
import {stopsOf} from './film-stops.js'
import {recorder,transfers} from './film-stats.js'
import {filmMusic} from './film-music.js'
import {watcher,work,label,LOADING} from './film-ready.js'
import {resultPanel} from './film-result.js'
import './film.css'

const EYE=1.66                     // the walker's eyes over the ground (walk.js)
// A first picture that cannot become complete is shown all the same, and the result says so:
const CAP=12000                    // ms behind the title card at most
const WAY=60000                    // ms at most for getting the way ready, on computers, see survey()
const STAND=2500                   // of these at one place of it
const APART=20, TURNED=.45         // metres and radians between two places
const SOON=4000                    // ms for the first picture after that
const STUCK=4000                   // ms in which nothing that is waited for got anywhere
const UNSETTLED=3000               // ms the picture kept changing after the last load
// The film's clock. It keeps the time on the wall and does not jump:
const STEP=250                     // ms of film that one frame moves it at most, however long the frame took
const CATCH=.25                    // while the film is behind the clock it runs this much faster,
const EASE=400                     // and comes back to its own pace over the last ms it is behind
const sum=list=>list.reduce((a,b)=>a+b,0)

function build(words) {
  const root=document.createElement('div')
  root.id='film'
  root.className='card'
  root.innerHTML=`
    <div class="film-bar"></div><div class="film-bar"></div>
    <div class="film-black"></div>
    <p class="film-live" aria-hidden="true"></p>
    <button type="button" class="film-sound" hidden><svg aria-hidden="true"><use/></svg><span></span></button>
    <p class="film-caption" aria-hidden="true"><b></b><span></span></p>
    <p class="film-skip">Any key or a tap ends the film</p>
    <div class="film-card" role="status"><div class="film-inner">
      <div class="seal">UBC</div><div class="campus">VANCOUVER</div>
      <h2>${words.card}</h2>
      <p class="film-sub">${words.sub}</p>
      <p class="film-status">Making the first picture ready</p>
      <div class="film-track"><div></div></div>
      <p class="film-hint">Esc goes back to the menu</p>
      <p class="film-turn" hidden>Turn your phone sideways for the wide picture.</p>
    </div></div>
    <section class="film-result" role="dialog" aria-labelledby="film-result-title" hidden></section>`
  document.getElementById('loading').before(root)
  return root
}

function graphicsCard(renderer) {
  const read=gl=>{
    if (!gl) return ''
    const info=gl.getExtension('WEBGL_debug_renderer_info')
    return String(info && gl.getParameter(info.UNMASKED_RENDERER_WEBGL) || gl.getParameter(gl.RENDERER) || '')
  }
  try {
    const backend=renderer.backend
    if (!backend) return read(renderer.getContext())
    if (backend.gl) return read(backend.gl)
    // WebGPU names a family at most. A WebGL context of a moment names the card.
    const info=backend.device?.adapterInfo ?? backend.adapter?.info
    const family=[info?.vendor,info?.architecture,info?.device,info?.description].filter(Boolean).join(' ')
    const canvas=document.createElement('canvas')
    const gl=canvas.getContext('webgl2') ?? canvas.getContext('webgl')
    const name=read(gl)
    gl?.getExtension('WEBGL_lose_context')?.loseContext()
    return name || family
  } catch {
    return ''
  }
}
function browser() {
  const data=navigator.userAgentData
  if (data?.brands?.length) {
    const brand=data.brands.find(b=>!/not.?a.?brand|chromium/i.test(b.brand)) ?? data.brands.find(b=>/chromium/i.test(b.brand))
    if (brand) return brand.brand+' '+brand.version+(data.platform ? ' · '+data.platform : '')
  }
  const agent=navigator.userAgent
  const names={EdgiOS:'Edge',Edg:'Edge',OPR:'Opera',CriOS:'Chrome',FxiOS:'Firefox',Firefox:'Firefox',Chrome:'Chrome',Version:'Safari'}
  const system=/Windows|Android|iPhone|iPad|Mac OS X|CrOS|Linux/.exec(agent)?.[0].replace('Mac OS X','macOS')
  for (const key of Object.keys(names)) {
    const hit=new RegExp(key+'/(\\d+)').exec(agent)
    if (hit && (key!=='Version' || /Safari/.test(agent))) return names[key]+' '+hit[1]+(system ? ' · '+system : '')
  }
  return agent
}

let playing
// stage: what main.js lends the film. clicked: when the visitor asked for it
// (0: the link itself did). film: its data. choice: place and time of day the menu showed.
// describe(state): the names of the settings as the menu writes them.
export function play(stage,request={}) {
  playing??=new Promise(resolve=>direct(stage,request,resolve)).finally(()=>{playing=null})
  return playing
}

function direct(stage,{film,clicked=0,choice={},describe=()=>({})},done) {
  const {take,measured,hold,length,words}=film
  const {camera,view,state,light,input,map,renderer,traffic,atlasTraffic,walkingStream}=stage
  const calm=matchMedia('(prefers-reduced-motion:reduce)'), touch=matchMedia('(pointer:coarse)')
  const root=build(words), el=name=>root.querySelector('.film-'+name)
  const hud=document.getElementById('hud')
  const [slow,fast]=take.parts
  const captionLine=el('caption'), liveLine=el('live')
  // The ground levels of the rail, read from the walk. Each is read anew until
  // the camera is on its way to it, and kept from then on.
  const levels=new Map()
  const level=datum=>levels.get(datum) ?? stage.ground.sample(datum.x,datum.z)?.y ?? null
  const panel=resultPanel(el('result'),{again,walk,menu:toMenu})
  const guard=watcher(stage), doing=work(stage)
  let phase='prepare', run=1, asked=clicked, ready=performance.now(), first=0
  let last=null, away=false, breaks=0, counted=false, lock=null
  let began=0, owed=0, quick=0
  let part=slow, t=0, opened=null, said=0, mapped=0, place='', captionEnd=0, holdUntil=0
  let rec=recorder(), travel=null, ended=null, bar=0, shown=null, liveDue=0, liveFrames=0, refreshDue=0
  // The seek of the test tools (?inspect=1): the clock stands at this second.
  let still=null, halt=Infinity, lately=[]
  const music=take.music ? filmMusic(take.music,sounding) : null, sound=el('sound')
  // The court of the pass: 0 nothing asked, 1 its large tiles, 2 its small pieces too, 3 given back.
  let court=0

  // The walk's own map would be redrawn for nobody.
  const mapUpdate=map.update
  map.update=()=>{}
  hud.hidden=true
  input.reset()
  walkingStream(false)
  // A change of reflection map waits for the next one instead of fading out first.
  stage.keepPanorama?.(true)
  frame()
  addEventListener('keydown',key,true)
  addEventListener('resize',frame)
  document.addEventListener('visibilitychange',hidden)
  root.addEventListener('click',tap)
  root.addEventListener('pointermove',aim)
  sound.addEventListener('click',event=>{ event.stopPropagation(); music?.toggle(); sound.blur() })
  sounding()
  awake()
  stage.take(step)
  // Only with ?inspect=1: tools/film-look.mjs sets the clock to a second, holds
  // it there, and reads what the film knows. did: what was done in the last frame.
  if (stage.inspected) globalThis.filmClock={
    get t() { return t }, get did() { return lately }, get phase() { return phase }, get still() { return still },
    seek(second) {
      if (phase==='prepare') begin(performance.now())
      if (phase!=='play') return false
      still=t=Math.min(second,take.seconds-.01)
      said=mapped=0
      captionEnd=0
      return true
    },
    // Lets it run, to that second if one is given.
    run(to=Infinity) {
      halt=to
      still=null
    },
    // What is still on its way at this second.
    open:()=>({houses:stops?.waiting(t) ?? [],files:backlog(),area:!!stage.pending,ground:stage.groundAwaited?.() ?? 0}),
    doors:()=>stops?.report(t) ?? null,
    // How the way was got ready: places, left, seconds, and the time each took.
    get way() { return way },
    // Where the music is, and whether it can be heard.
    music:()=>music && {at:music.at,sounds:music.sounds,there:music.there},
    result:()=>ended && collect(),
  }

  async function awake() {
    // A phone would dim its screen in the middle of a minute without a touch.
    try { lock=await navigator.wakeLock?.request('screen') } catch {}
    if (phase==='result' || phase==='gone') asleep()
  }
  function asleep() {
    lock?.release().catch(()=>{})
    lock=null
  }
  // The button of the music, and the hand that looks for it.
  function sounding() {
    if (!sound || !music) return
    const heard=music.sounds
    sound.hidden=!music.there
    sound.querySelector('use').setAttribute('href',heard ? '#speaker' : '#silent')
    sound.lastElementChild.textContent=heard ? 'Sound on' : 'Sound off'
    sound.setAttribute('aria-label',heard ? 'Turn the music off (M)' : 'Turn the music on (M)')
  }
  let aimed=0
  function aim() {
    root.classList.add('aim')
    clearTimeout(aimed)
    aimed=setTimeout(()=>root.classList.remove('aim'),2000)
  }
  function hidden() {
    music?.pause(document.hidden)
    if (document.hidden) away=true
    else if (phase==='prepare' || phase==='play' || phase==='hold') awake()
  }
  // Wide screens get the bars of a film, upright ones a wider lens instead.
  function frame() {
    const aspect=innerWidth/Math.max(1,innerHeight)
    bar=aspect>=1 ? Math.min(.12,Math.max(0,(1-aspect/2.2)/2)) : 0
    if (bar<.03) bar=0
    root.style.setProperty('--bar',(100*bar).toFixed(2)+'%')
    el('turn').hidden=!(aspect<1 && touch.matches)
  }
  function lens(fov) {
    if (camera.aspect<1) return uprightFov(fov,camera.aspect)
    // What the take frames from top to bottom lies between the bars.
    return bar ? 360/Math.PI*Math.atan(Math.tan(fov*Math.PI/360)/(1-2*bar)) : fov
  }
  // p: where the camera is. visitor: where the walk is told the visitor is,
  // which is what it loads around.
  function apply(p,visitor=p) {
    camera.position.set(p.x,p.y,p.z)
    camera.rotation.set(p.pitch,p.yaw,p.roll || 0,'YXZ')
    const fov=lens(p.fov)
    // The walk sets its own lens again whenever the window changes.
    if (Math.abs(camera.fov-fov)>1e-4) {
      camera.fov=fov
      camera.updateProjectionMatrix()
    }
    view.position.set(visitor.x,stops ? standing(take,t) : visitor.y-EYE,visitor.z)
    view.yaw=p.yaw
    view.pitch=p.pitch
    view.speed=0
    view.indoors=stops ? stands.indoors : false
    view.museum=stops ? stands.museum : false
    shown=p
    shown.visitor=visitor
  }
  const at=seconds=>pose(take,seconds,0,{still:calm.matches})
  // A film that goes into houses. stands: whether the walk takes its visitor to be in one.
  const stops=take.stops ? stopsOf(stage,take,at) : null
  let stands={indoors:false,museum:false}
  // Where the pass looks ahead, it tells the walk a point on the rail up to a
  // second and a half on (take.lead), so that the ring of ground, paving and
  // fittings the walk loads around a visitor is asked for before the camera
  // is there. The walk itself lives with a point up to eight metres behind
  // its visitor, and keeps ten metres in hand for that; this one lies up to
  // 6.4 m before. The streams that load what is in view read the camera and
  // are not told anything, and the flight tells nothing at all.
  // In a film with houses the visitor is where the camera is, on the floor under
  // it, and the point goes to the loading alone.
  function show() {
    const lead=track(take.lead,t)
    if (stops) {
      stands=stops.tick(t,performance.now())
      stage.loadAt(at(t+lead))
      apply(at(t))
    } else apply(at(t),lead>.01 ? at(t+lead) : undefined)
  }
  // Read the levels that are still open and lay the rail on them. Once the
  // film runs, a level that is due is kept as it was read last.
  const open=()=>take.datums.some(datum=>!datum.fixed && !levels.has(datum))
  function relevel(running=true) {
    settle(take,level)
    if (running) take.datums.forEach((datum,i)=>{
      if (!datum.fixed && t>=datum.until) levels.set(datum,take.levels[i])
    })
  }
  function backlog() {
    const {active,waiting}=traffic(), pages=atlasTraffic()
    return sum(active)+sum(waiting)+pages.active+pages.waiting
  }
  // What the film asks of the walk's loading, see take.street in film-shots.js.
  // With the first frame: the files of the street along the pass, packed, in
  // the order of the rail; the ground along it; the large tiles of the court.
  const spot=({x,z})=>({x,z})
  function lookAhead() {
    if (stops) return stops.begin(t)
    const rail=[]
    for (let s=0;s<=fast.from;s+=.5) rail.push(spot(at(s)))
    stage.keepStreet?.(take.street.tiles,false,take.street.court)
    court=1
    stage.ahead?.(rail,take.street.tiles)
    stage.aimGround?.(rail,take.ground)
  }
  // The walk has its own ways again.
  function unasked() {
    stage.keepStreet?.(null)
    stage.ahead?.(null)
    stage.aimGround?.(null)
    stage.aloft?.(false)
    court=0
    if (stops) {
      stops.release()
      stage.loadAt(null)
      stands={indoors:false,museum:false}
    }
  }

  function step(dt,now) {
    const gap=last==null ? 0 : now-last
    last=now
    // A camera that stands still: the title card.
    if (phase==='prepare') guard.read(now,{still:true,gap})
    if (away) {
      // Back from the background: that gap was no frame.
      away=false
      breaks++
      counted=false
      if (shown) apply(shown,shown.visitor)
      return
    }
    if (phase==='prepare') prepare(now)
    else if (phase==='play') advance(now,gap)
    else if (phase==='hold') {
      apply(shown)
      watch(now)
      // A little longer while the ground of the last picture is still on its way.
      if (now>=holdUntil && (!take.rest || !(stage.groundAwaited?.()>0) || now>=holdUntil+1000*take.rest.linger)) finish(true)
    } else if (phase==='result') {
      apply(shown)
      watch(now)
      if (travel && !travel.state && now>=refreshDue) {
        refreshDue=now+1000
        panel.update(collect())
      }
    }
  }

  // Behind the title card the camera stands where the take begins, until that
  // picture is complete.
  function prepare(now) {
    const start=!began
    if (start) {
      began=now
      t=0
      levels.clear()
      round=stops?.whole && !surveyed ? {way:null} : null
    }
    // The ground under a place that has only just loaded may only just be there.
    relevel(false)
    if (stops) show()
    else apply(at(0))
    if (start) {
      if (take.maps) stage.holdPanorama?.(take.maps[0].hold)
      light.invalidate(true)
      guard.reset(now)
      return
    }
    if (round && !survey(now)) return
    const here=now-began, end=verdict(now,here)
    if (!end) {
      // The card says what it is waiting for.
      if (now>=liveDue) {
        const open=guard.open(now)
        el('status').textContent='Making the first picture ready'+(open.length ? ' · '+label(open[0]) : '')
        el('track').firstElementChild.style.width=Math.round(100*Math.min(.98,stops?.whole ? .95+.03*here/cap : here/CAP))+'%'
        liveDue=now+250
      }
      return
    }
    opened=end.gave ? {name:take.captions[0].name,seconds:here/1000,...end} : null
    el('track').firstElementChild.style.width='100%'
    begin(now)
  }
  // On a computer a film through houses has all of its way made ready behind the
  // title card. The camera stands at one place of the way after the other, until all that a visitor has around him there and
  // all that is in view has come and has been drawn once. What is left behind on
  // the way is kept (film-shelf.js), so nothing of it is fetched, unpacked or sent
  // to the graphics card in the film. The houses come at the same time.
  // True when that is done or has taken as long as it may.
  // It goes from the end of the way to its beginning, and into each house as soon
  // as all are there: the mirror in their floors has shaders of its own.
  let round=null, surveyed=false, way=null
  function places() {
    const list=[]
    let before=null
    for (let s=0;s<=take.seconds;s+=.25) {
      const p=at(s)
      if (before && s-before.s<3 && Math.hypot(p.x-before.x,p.z-before.z)<APART && Math.abs(p.yaw-before.yaw)<TURNED) continue
      list.push(s)
      before={s,x:p.x,z:p.z,yaw:p.yaw}
    }
    return list
  }
  function survey(now) {
    const news=stage.met?.() ?? 0
    if (!round.way) {
      round.way=places()
      round.rooms=take.stops.filter(stop=>stop.in>0).map(stop=>(stop.in+stop.out)/2)
      round.all=round.way.length
      round.at=now
      stage.stay?.()
      stage.gather?.(true)
      stops.gather()
      way={places:round.all,left:round.all,seconds:0,at:[]}
      visit()
      return false
    }
    // The last step: nothing begins before the graphics card is through with it.
    if (round.last) {
      if (round.last==='open' && now-round.stood<WAY/4) return false
      return arrive()
    }
    round.pictures++
    progress(now,round.way.length ? 'Getting the way ready' : 'Opening the houses',.95*Math.max(1-round.way.length/round.all,Math.min(1,(now-round.at)/WAY)**1.5))
    const over=now-round.at>WAY
    if (!over) {
      const calm=round.there && !backlog() && !news && round.pictures>=3
      if (!calm && now-round.stood<round.stand) return false
      if (round.way.length || round.rooms.length && stops.loaded()) {
        visit()
        return false
      }
      if (!stops.loaded()) return false
    }
    Object.assign(way,{left:round.way.length,seconds:(now-round.at)/1000,houses:stops.loaded()})
    surveyed=!over
    const mine=round
    round.last='open'
    round.stood=now
    Promise.resolve(stage.mirrors?.()).finally(()=>{mine.last='done'})
    return false

    function arrive() {
      round=null
      stage.gather?.(false)
      t=0
      began=now
      show()
      light.invalidate(true)
      guard.reset(now)
      return false
    }

    function visit() {
      const room=round.rooms.length && stops.loaded(), here=t=(room ? round.rooms : round.way).pop(), stop=round
      // The mirror in a floor comes in over a few pictures.
      round.stand=STAND
      way.at.push([here,Math.round(now-round.at)])
      round.stood=now
      round.pictures=0
      round.there=false
      Promise.resolve(stage.area?.(at(here))).catch(error=>console.warn('Part of the way is not there yet',error)).then(()=>{
        if (stop.way && t===here) stop.there=true
      })
    }
  }
  function progress(now,text,share) {
    if (now<liveDue) return
    liveDue=now+150
    el('status').textContent=text
    el('track').firstElementChild.style.width=Math.round(100*share)+'%'
  }
  // May the first picture be shown? Nothing: not yet. {}: it is complete.
  // {gave,what}: it is shown although `what` was not done.
  const cap=stops?.whole ? SOON : CAP
  function verdict(now,here) {
    // The first house has to be there as well, as long as that takes no longer than the card may stay.
    const early=stops && !stops.first()
    if (guard.complete(now) && !early) return {}
    if (early) return here>=cap ? {gave:'cap',what:['the first house',...guard.open(now)]} : undefined
    const open=guard.open(now), loading=open.filter(reason=>reason in LOADING)
    if (here>=cap) return {gave:'cap',what:open}
    if (guard.sinceLoad(now)>=guard.quiet+UNSETTLED) return {gave:'unsettled',what:open}
    if (here>=STUCK && guard.sinceProgress(now)>=STUCK) return {gave:'stuck',what:loading.length ? loading : open}
  }

  function begin(now) {
    phase='play'
    part=slow
    t=0
    said=mapped=0
    place=''
    captionEnd=0
    owed=quick=0
    counted=false
    doing.reset()
    rec=recorder()
    travel=ended=null
    walkingStream(true)
    // As the first step of a walk does.
    Promise.resolve(input.listen?.()).catch(()=>{})
    root.className='playing'
    first=performance.now()
    liveDue=now+1000
    liveFrames=0
    liveLine.textContent=''
    rec.mark(part.id,part.name,'part')
    relevel()
    lookAhead()
    cues()
    show()
  }
  // What falls due at this second of the take: the name of a place, another
  // reflection map.
  function cues() {
    for (;said<take.captions.length && t>=take.captions[said].at;said++) {
      const {name,words,seconds,arrival}=take.captions[said]
      captionLine.firstElementChild.textContent=name
      captionLine.lastElementChild.textContent=words
      captionLine.classList.add('show')
      captionEnd=t+seconds
      place=name
      // The arrival has its own mark, where the camera is slow again.
      if (!arrival) rec.mark(part.id,name)
    }
    if (t>=captionEnd) captionLine.classList.remove('show')
    for (;mapped<(take.maps?.length ?? 0) && t>=take.maps[mapped].at;mapped++) stage.holdPanorama?.(take.maps[mapped].hold)
    if (!take.street) return
    const {tiles,from,until,court:inside}=take.street
    if (court===1 && t>=from) {
      stage.keepStreet?.(tiles,true,inside)
      court=2
    }
    if (court && court<3 && t>=until) {
      stage.keepStreet?.(null)
      court=3
    }
  }

  function advance(now,gap) {
    // Every frame is counted, with what was done in it besides drawing: a file
    // unpacked, something new on the graphics card, a shader (film-ready.js).
    const did=lately=doing.read()
    if (counted) {
      rec.frame(part.id,gap,did)
      liveFrames++
    }
    counted=true
    // The film keeps the clock on the wall but does not jump. A frame that took
    // longer than a quarter second moves it a quarter second, and what that
    // left behind is made up in the frames after it: the film runs up to a
    // quarter faster until it is level again, and the result says so.
    const before=t, real=Math.min(gap,STEP)
    owed+=gap-real
    const extra=gap>STEP ? 0 : Math.min(owed,real*CATCH*Math.min(1,owed/EASE))
    owed=owed-extra<1 ? 0 : owed-extra
    if (extra>.05*real) quick+=real
    // A camera that eases off before a house that is late is not behind its clock.
    t+=(real+extra)/1000*(stops ? stops.pace(t,real) : 1)
    if (t>=halt) {
      still=halt
      halt=Infinity
    }
    if (still!=null) {
      t=still
      owed=0
      music?.still()
    } else music?.follow(Math.min(t,take.seconds))
    if (t>=take.seconds) {
      t=take.seconds
      show()
      watch(now)
      phase='hold'
      music?.ring()
      holdUntil=now+1000*hold
      return
    }
    if (fast && part===slow && t>=fast.from) {
      part=fast
      rec.mark(part.id,part.name,'part')
      depart()
    }
    cues()
    // The level of the mall may get its ground only in the first seconds.
    if (Math.floor(t)!==Math.floor(before) && open()) relevel()
    if (travel) {
      if (!travel.arrived && t>=take.arrive) arrive(now)
      watch(now)
    }
    show()
    if (now>=liveDue) live(now)
  }
  // The corner says what a test tool would: the part and its rate.
  function live(now) {
    const seconds=(now-liveDue+1000)/1000
    let line=words.live[part.id]+' · '+Math.round(liveFrames/seconds)+' fps'
    if (travel) line+=' · '+((traffic().decoded-travel.decoded)/1048576).toFixed(1)+' MiB'
    liveLine.textContent=line
    liveDue=now+1000
    liveFrames=0
  }

  // The flight: from here on everything the browser fetches is counted.
  // Nobody walks under it, so the walk asks for no walker's rings; and the one
  // thing asked for ahead is the place where the camera comes to rest.
  function depart() {
    const end=at(take.seconds), {ground,far,before}=take.rest
    // d metres before the resting camera, where it looks.
    const seen=d=>({x:end.x-d*Math.sin(end.yaw),z:end.z-d*Math.cos(end.yaw)})
    const land=[], places=[spot(at(take.arrive))]
    for (let d=0;d<=far;d+=60) land.push(seen(d))
    for (let d=0;d<=before;d+=15) places.push(seen(d))
    stage.aloft?.(true)
    stage.aimGround?.(land,ground)
    stage.ahead?.(places)
    const from=performance.now()
    travel={from,decoded:traffic().decoded,net:transfers(from,location.origin),areas:[],peak:0,busy:from,
      arrived:null,atArrival:null,complete:null,state:null,unpacked:0,request:null,observer:null}
    if (globalThis.PerformanceObserver) {
      const {net}=travel
      travel.observer=new PerformanceObserver(list=>net.read(list.getEntries()))
      travel.observer.observe({entryTypes:['resource']})
    }
  }
  function arrive(now) {
    travel.arrived=now
    travel.atArrival=backlog()
    rec.mark(fast.id,'Arrival','arrival')
  }
  function watch(now) {
    if (!travel || travel.state) return
    const queue=backlog(), request=stage.pending
    travel.peak=Math.max(travel.peak,queue)
    if (request && request!==travel.request) {
      // The walk asks for the area around the visitor every 8 m. How long does
      // one take, and how far on is the camera when it is there?
      travel.request=request
      const {x,z}=camera.position, area={at:performance.now(),x,z}
      travel.areas.push(area)
      const end=()=>{
        area.took=performance.now()-area.at
        area.ahead=Math.hypot(camera.position.x-area.x,camera.position.z-area.z)
      }
      request.then(end,end)
    }
    if (request || queue) travel.busy=now
    if (travel.arrived==null) return
    // Caught up with the flight: a full second without a request or a file on
    // its way. What the slow last metres ask for after that is a walk's load.
    if (now-travel.busy>=1000) closeTravel('done',Math.max(travel.busy,travel.arrived))
    else if (now-travel.arrived>=60000) closeTravel('gaveup',null)
  }
  function closeTravel(how,at) {
    if (!travel || travel.state) return
    travel.state=how
    travel.complete=at
    travel.unpacked=traffic().decoded-travel.decoded
    if (travel.observer) {
      travel.net.read(travel.observer.takeRecords())
      travel.observer.disconnect()
    }
    if (phase==='result') panel.update(collect())
  }

  function facts() {
    const {width,height,aa,shadow}=light.display()
    const backend=renderer.backend, {quality,lod,phone,period,fast:quick}=describe(state)
    // Fast: the ?fast=1 switch of the walk, so that two results can be told apart.
    const settings=[quality,lod && 'LOD '+lod,(state.distant ? 'long' : 'standard')+' view distance',
      state.baked ? 'baked light on' : 'baked light off',phone ? 'phone or tablet' : null,quick ? 'Fast' : null].filter(Boolean).join(' · ')
    const date=new Date(), two=n=>String(n).padStart(2,'0')
    return {
      renderer:!backend ? 'WebGL (original)' : backend.isWebGPUBackend ? 'WebGPU' : 'WebGL 2',
      size:width+' × '+height,aa:aa ? String(aa).toUpperCase() : '',shadow:state.features?.shadows===false ? null : shadow,quality,settings,period,
      gpu:graphicsCard(renderer),browser:browser(),
      window:innerWidth+' × '+innerHeight+' at '+(+(devicePixelRatio || 1).toFixed(2))+'×',
      when:date.getFullYear()+'-'+two(date.getMonth()+1)+'-'+two(date.getDate())+' '+two(date.getHours())+':'+two(date.getMinutes()),
    }
  }
  let known
  function collect() {
    known??=facts()
    const now=performance.now()
    const flown=fast ? {...rec.summary(fast.id),rail:measured(fast),loading:null} : null
    if (travel) {
      const {seen}=travel.net, finished=travel.areas.filter(area=>area.took!=null)
      // What came in later than the end of the count belongs to the walk.
      if (!travel.state) travel.unpacked=traffic().decoded-travel.decoded
      flown.loading={...seen,seconds:Math.max(0,seen.last-travel.from)/1000,unpacked:travel.unpacked,
        state:travel.state ?? 'waiting',after:travel.complete==null ? null : (travel.complete-travel.arrived)/1000,
        waited:travel.arrived==null ? 0 : (now-travel.arrived)/1000,peak:travel.peak,atArrival:travel.atArrival,
        areas:{count:travel.areas.length,open:travel.areas.length-finished.length,
          slowest:finished.length ? Math.max(...finished.map(area=>area.took))/1000 : null,
          ahead:finished.length ? Math.max(...finished.map(area=>area.ahead)) : 0}}
    }
    return {
      run,complete:ended.complete,reason:ended.reason,endedAt:ended.at,endedIn:ended.name,length,
      period:known.period ?? '',
      pass:{...rec.summary(slow.id),rail:measured(slow)},flight:flown,
      start:{total:(first-asked)/1000,scene:(ready-asked)/1000,first:(first-ready)/1000,link:asked===0,replay:run>1,opened},
      breaks,facts:known,clock:{owed:owed/1000,quick:quick/1000},words:words.result,doors:stops?.report(ended.at) ?? null,
    }
  }
  function finish(complete,reason) {
    if (phase!=='play' && phase!=='hold') return
    ended={complete,reason,at:t,name:place || part.name}
    still=null
    halt=Infinity
    // Without an arrival there is nothing to wait for.
    if (travel && travel.arrived==null) closeTravel('stopped',null)
    phase='result'
    asleep()
    if (!complete) music?.fade()
    root.className='result'
    refreshDue=0
    panel.show(collect())
  }

  function key(event) {
    if (phase==='gone') return
    // The walk's own keys (map, places, sky) stay off while the film has the page.
    event.stopPropagation()
    if (phase==='result' || event.repeat || event.ctrlKey || event.metaKey || event.altKey) return
    if (/^(Shift|Control|Alt|AltGraph|Meta|OS|CapsLock|NumLock|ScrollLock|Fn|ContextMenu|PrintScreen|Dead|Unidentified|F\d+|Audio.+|Media.+|Brightness.+)$/.test(event.key)) return
    if (phase==='prepare') {
      if (event.key==='Escape') toMenu()
      return
    }
    event.preventDefault()
    if (music && event.key.toLowerCase()==='m') return music.toggle()
    finish(phase==='hold','key')
  }
  function tap() {
    if (phase==='play' || phase==='hold') finish(phase==='hold','tap')
  }

  // The camera goes back to the walk, with the walk's own lens and its own
  // way with reflection maps.
  function release() {
    phase='gone'
    music?.close()
    clearTimeout(aimed)
    unasked()
    stage.take(null)
    stage.holdPanorama?.(null)
    stage.keepPanorama?.(false)
    closeTravel('stopped',null)
    asleep()
    map.update=mapUpdate
    removeEventListener('keydown',key,true)
    removeEventListener('resize',frame)
    document.removeEventListener('visibilitychange',hidden)
    panel.close()
    light.resize()
    root.remove()
    if (stage.inspected) delete globalThis.filmClock
    done()
  }
  function again() {
    if (phase!=='result') return
    phase='prepare'
    music?.fade(.3)
    panel.close()
    closeTravel('stopped',null)
    run++
    asked=ready=performance.now()
    opened=null
    breaks=0
    began=0
    last=null
    known=null
    liveDue=0
    unasked()
    stops?.again()
    walkingStream(false)
    root.className='card'
    el('track').firstElementChild.style.width='0'
    el('status').textContent='Making the first picture ready'
    awake()
  }
  function walk() {
    if (phase!=='result') return
    const {x,z}=camera.position, {yaw,indoors}=view, landing=view.position.y
    release()
    stage.land(indoors ? {x,z,yaw,pitch:0,landing} : {x,z,yaw,pitch:0})
  }
  function toMenu() {
    if (phase==='gone') return
    release()
    stage.menu(choice)
  }
}
