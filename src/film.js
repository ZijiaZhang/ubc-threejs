// The demo film. One click plays a minute of prepared camera moves through the
// running walk and then says what the device did with them.
//
// This file is loaded only when the film is asked for (entry.js). While it
// plays, the walk's own frame loop goes on as it is: the film only takes the
// place of the visitor's input (stage.take), puts the camera where the rails of
// film-shots.js say, and keeps the walk's idea of where the visitor is in step
// with it, so that loading follows the camera as it follows a walker. It
// imports nothing of the walk: the walk's own code stays in one piece, and what
// the film needs of it comes with stage (main.js) and the request (entry.js).
//
//   prepare  behind the title card: visit every slow shot until nothing more
//            arrives for it. Its shaders, textures and surroundings are there
//            when the film begins.
//   play     the shots. A cut waits behind black until the next place is ready,
//            the flight at the end is not prepared at all.
//   hold     the last picture stays for a moment.
//   result   the figures (film-result.js). The scene goes on behind them, and
//            with it the count of what the flight still has to load.
import {shots,settle,opening,hold,length} from './film-shots.js'
import {pose,speedAt,railLength,uprightFov} from './film-rail.js'
import {recorder,transfers} from './film-stats.js'
import {resultPanel} from './film-result.js'
import './film.css'

export {opening}
export const title='Demo film'

const EYE=1.66                     // the walker's eyes over the ground (walk.js)
const FADE=.3                      // seconds a shot dims before a cut
const sum=list=>list.reduce((a,b)=>a+b,0)

function build() {
  const root=document.createElement('div')
  root.id='film'
  root.className='card'
  root.innerHTML=`
    <div class="film-bar"></div><div class="film-bar"></div>
    <div class="film-black"></div>
    <p class="film-live" aria-hidden="true"></p>
    <p class="film-caption" aria-hidden="true"><b></b><span></span></p>
    <p class="film-skip">Any key or a tap ends the film</p>
    <div class="film-card" role="status"><div class="film-inner">
      <div class="seal">UBC</div><div class="campus">VANCOUVER</div>
      <h2>Campus Walk · the film</h2>
      <p class="film-sub">Sunset · about a minute · rendered live on this device</p>
      <p class="film-status">Preparing the shots</p>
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
// (0: the link itself did). choice: place and time of day the menu showed.
// describe(state): the names of the settings as the menu writes them.
export function play(stage,request={}) {
  playing??=new Promise(resolve=>direct(stage,request,resolve)).finally(()=>{playing=null})
  return playing
}

function direct(stage,{clicked=0,choice={},describe=()=>({})},done) {
  const {camera,view,state,light,input,map,renderer,traffic,atlasTraffic,walkingStream}=stage
  const calm=matchMedia('(prefers-reduced-motion:reduce)'), touch=matchMedia('(pointer:coarse)')
  const root=build(), el=name=>root.querySelector('.film-'+name)
  const hud=document.getElementById('hud')
  const picture=shots.filter(shot=>shot.part==='picture'), flight=shots.find(shot=>shot.part==='travel')
  const captionLine=el('caption'), liveLine=el('live')
  // The ground under a shot, read from the walk. A shot keeps the level it
  // began with, and the flight begins with the level of the shot it continues.
  const levels=new Map()
  const level=datum=>levels.get(datum) ?? stage.ground.sample(datum.x,datum.z)?.y ?? null
  // Each slow shot is visited where it begins and where it ends, and the first once more.
  const stops=[...picture.flatMap(shot=>[[shot,0],[shot,shot.seconds]]),[picture[0],0]]
  const panel=resultPanel(el('result'),{again,walk,menu:toMenu})
  let phase='prepare', run=1, asked=clicked, ready=performance.now(), first=0, cutShort=false
  let last=null, away=false, breaks=0, counted=false, lock=null
  let stop=-1, since=0, seen=0, began=0, busy=0
  let index=0, shot=picture[0], base=0, t=0, cut=null, cuts=0, waited=0, captionEnd=0, holdUntil=0
  let rec=recorder(), travel=null, ended=null, bar=0, shown=null, liveDue=0, liveFrames=0, refreshDue=0

  // The walk's own map would be redrawn for nobody.
  const mapUpdate=map.update
  map.update=()=>{}
  hud.hidden=true
  input.reset()
  walkingStream(false)
  frame()
  addEventListener('keydown',key,true)
  addEventListener('resize',frame)
  document.addEventListener('visibilitychange',hidden)
  root.addEventListener('click',tap)
  awake()
  stage.take(step)

  async function awake() {
    // A phone would dim its screen in the middle of a minute without a touch.
    try { lock=await navigator.wakeLock?.request('screen') } catch {}
    if (phase==='result' || phase==='gone') asleep()
  }
  function asleep() {
    lock?.release().catch(()=>{})
    lock=null
  }
  function hidden() {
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
    // What the shot frames from top to bottom lies between the bars.
    return bar ? 360/Math.PI*Math.atan(Math.tan(fov*Math.PI/360)/(1-2*bar)) : fov
  }
  function apply(p) {
    camera.position.set(p.x,p.y,p.z)
    camera.rotation.set(p.pitch,p.yaw,p.roll || 0,'YXZ')
    const fov=lens(p.fov)
    // The walk sets its own lens again whenever the window changes.
    if (Math.abs(camera.fov-fov)>1e-4) {
      camera.fov=fov
      camera.updateProjectionMatrix()
    }
    view.position.set(p.x,p.y-EYE,p.z)
    view.yaw=p.yaw
    view.pitch=p.pitch
    view.speed=0
    view.indoors=view.museum=false
    shown=p
  }
  const put=(which,seconds)=>apply(pose(which,seconds,settle(which,level),{still:true}))
  function backlog() {
    const {active,waiting}=traffic(), pages=atlasTraffic()
    return sum(active)+sum(waiting)+pages.active+pages.waiting
  }

  function step(dt,now) {
    const gap=last==null ? 0 : now-last
    last=now
    if (stage.pending || backlog()) busy=now
    if (away) {
      // Back from the background: that gap was no frame.
      away=false
      breaks++
      counted=false
      if (shown) apply(shown)
      return
    }
    if (phase==='prepare') prepare(now)
    else if (phase==='play') advance(now,gap)
    else if (phase==='hold') {
      apply(shown)
      watch(now)
      if (now>=holdUntil) finish(true)
    } else if (phase==='result') {
      apply(shown)
      watch(now)
      if (travel && !travel.state && now>=refreshDue) {
        refreshDue=now+1000
        panel.update(collect())
      }
    }
  }

  function nextStop(now) {
    stop++
    if (stop>=stops.length) return begin(now)
    put(...stops[stop])
    light.invalidate(true)
    since=busy=now
    seen=0
    const [which]=stops[stop], number=picture.indexOf(which)+1
    el('status').textContent=stop===stops.length-1 ? 'Ready in a moment' : 'Preparing shot '+number+' of '+picture.length+' · '+which.name
    el('track').firstElementChild.style.width=Math.round(100*stop/stops.length)+'%'
  }
  function prepare(now) {
    if (stop<0) {
      began=now
      return nextStop(now)
    }
    put(...stops[stop])
    seen++
    const here=now-since
    if (now-began>=40000) {
      cutShort=true
      return begin(now)
    }
    // Two rounds of the walk's own search for what is in view (170 ms each)
    // without a request mean that this view has everything.
    if (seen>=3 && here>=350 && now-busy>=350 || here>=6000) nextStop(now)
  }

  function begin(now) {
    phase='play'
    index=0
    t=0
    cut=null
    cuts=waited=0
    counted=false
    rec=recorder()
    travel=ended=null
    walkingStream(true)
    // As the first step of a walk does.
    Promise.resolve(input.listen?.()).catch(()=>{})
    root.className='playing'
    levels.clear()
    first=performance.now()
    liveDue=now+1000
    liveFrames=0
    liveLine.textContent=''
    startShot(now)
    apply(pose(shot,0,base,{still:calm.matches}))
  }
  function startShot(now) {
    shot=shots[index]
    base=settle(shot,level)
    if (!shot.datum.fixed) levels.set(shot.datum,shot.levels?.[0] ?? base)
    rec.mark(shot.part,shot.name)
    caption(shot.name,shot.caption,5)
    if (shot===flight) depart()
  }
  function caption(name,words,seconds) {
    captionLine.firstElementChild.textContent=name
    captionLine.lastElementChild.textContent=words
    captionLine.classList.add('show')
    captionEnd=t+seconds
  }

  function advance(now,gap) {
    if (cut) return wait(now,gap)
    if (counted) {
      rec.frame(shot.part,gap)
      liveFrames++
    }
    counted=true
    // The film never jumps more than a quarter second, however long a frame took.
    t+=Math.min(gap,250)/1000
    const next=shots[index+1]
    if (t>=shot.seconds) {
      if (!next) {
        t=shot.seconds
        apply(pose(shot,t,base,{still:calm.matches}))
        watch(now)
        phase='hold'
        holdUntil=now+1000*hold
        return
      }
      if (next.cut) return startCut(now)
      t-=shot.seconds
      index++
      startShot(now)
    } else if (next?.cut && t>=shot.seconds-FADE) root.classList.add('dark')
    if (t>=captionEnd) captionLine.classList.remove('show')
    if (shot===flight) {
      // The far end of the flight may get its ground only on the way: lay the
      // rail out again while the camera is still over the level it left.
      if (t<12 && Math.floor(t)!==Math.floor(t-gap/1000)) base=settle(shot,level)
      if (!travel.arrived && t>=flight.arrive) arrive(now)
      watch(now)
    }
    apply(pose(shot,t,base,{still:calm.matches}))
    if (now>=liveDue) live(now)
  }
  // The corner says what a test tool would: the part and its rate.
  function live(now) {
    const seconds=(now-liveDue+1000)/1000
    let words=(shot.part==='travel' ? 'TRAVEL' : 'PICTURE')+' · '+Math.round(liveFrames/seconds)+' fps'
    if (travel) words+=' · '+(travel.net.seen.bytes/1048576).toFixed(1)+' MiB'
    liveLine.textContent=words
    liveDue=now+1000
    liveFrames=0
  }

  function startCut(now) {
    index++
    t=0
    root.classList.add('dark')
    startShot(now)
    apply(pose(shot,0,base,{still:calm.matches}))
    // The sun's shadows and the smoothing of edges begin anew at another place.
    light.invalidate(true)
    cut={since:now,frames:0}
    busy=now
  }
  function wait(now,gap) {
    cut.frames++
    waited+=gap
    apply(pose(shot,0,base,{still:calm.matches}))
    const here=now-cut.since
    if (cut.frames>=4 && here>=150 && now-busy>=200 || here>=1500) {
      cut=null
      cuts++
      counted=false
      liveDue=now+1000
      liveFrames=0
      root.classList.remove('dark')
    }
  }

  // The flight: from here on everything the browser fetches is counted.
  function depart() {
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
    rec.mark('travel','Arrival','arrival')
    caption(flight.arrival.name,flight.arrival.caption,7)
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
    const backend=renderer.backend, {quality,lod,phone,period}=describe(state)
    const settings=[quality,lod && 'LOD '+lod,(state.distant ? 'long' : 'standard')+' view distance',
      state.baked ? 'baked light on' : 'baked light off',phone ? 'phone or tablet' : null].filter(Boolean).join(' · ')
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
    let top=0
    for (let s=0;s<=flight.seconds;s+=.25) top=Math.max(top,speedAt(flight,s))
    const flown={...rec.summary('travel'),metres:railLength(flight),top,loading:null}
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
      picture:rec.summary('picture'),travel:flown,
      start:{total:(first-asked)/1000,scene:(ready-asked)/1000,prepare:(first-ready)/1000,link:asked===0,replay:run>1,cutShort},
      cuts:{count:cuts,waited:waited/1000},breaks,facts:known,
    }
  }
  function finish(complete,reason) {
    if (phase!=='play' && phase!=='hold') return
    const at=shots.slice(0,index).reduce((seconds,one)=>seconds+one.seconds,0)+t
    ended={complete,reason,at,name:shot.name}
    // Without an arrival there is nothing to wait for.
    if (travel && travel.arrived==null) closeTravel('stopped',null)
    phase='result'
    asleep()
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
    finish(phase==='hold','key')
  }
  function tap() {
    if (phase==='play' || phase==='hold') finish(phase==='hold','tap')
  }

  // The camera goes back to the walk, with the walk's own lens.
  function release() {
    phase='gone'
    stage.take(null)
    closeTravel('stopped',null)
    asleep()
    map.update=mapUpdate
    removeEventListener('keydown',key,true)
    removeEventListener('resize',frame)
    document.removeEventListener('visibilitychange',hidden)
    panel.close()
    light.resize()
    root.remove()
    done()
  }
  function again() {
    if (phase!=='result') return
    phase='prepare'
    panel.close()
    closeTravel('stopped',null)
    run++
    asked=ready=performance.now()
    cutShort=false
    breaks=0
    stop=-1
    last=null
    known=null
    walkingStream(false)
    root.className='card'
    el('track').firstElementChild.style.width='0'
    el('status').textContent='Preparing the shots'
    awake()
  }
  function walk() {
    if (phase!=='result') return
    const {x,z}=camera.position, yaw=view.yaw
    release()
    stage.land({x,z,yaw,pitch:0})
  }
  function toMenu() {
    if (phase==='gone') return
    release()
    stage.menu(choice)
  }
}
