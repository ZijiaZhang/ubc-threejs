// The new films: the camera on the poses of public/film/<name>.json, 30 a second, with its music. ?demo=morning is the
// film to the opening of Morning Mood (trial name morning), ?demo=new the cut before it (trial). Nothing is made ready beforehand, so a new place may still be loading for a moment after a cut.
// The walk's own loop goes on; the film only takes the place of the visitor's input (stage.take in main.js).
import {filmMusic} from './film-music.js'
import {features} from './features.js'
import {recorder} from './film-stats.js'
import {work} from './film-ready.js'
import {resultPanel} from './film-result.js'
import {graphicsCard,browser} from './film.js'
import {filmClock} from './film-clock.js'
import {share} from './arrival.js'

const EYE=1.66, BLEND=.22           // the walker's eyes; seconds in which one place passes into the next
const css=`#trial{position:fixed;inset:0;z-index:40;color:#fff;font:500 16px/1.4 "Segoe UI",system-ui,sans-serif}
#trial canvas{position:absolute;inset:0;width:100%;height:100%;opacity:0;pointer-events:none}
#trial .dark{position:absolute;inset:0;background:#000;opacity:0;pointer-events:none}
#trial .bar{position:absolute;left:0;right:0;bottom:0;display:flex;gap:10px;align-items:center;padding:14px 18px;opacity:0;transition:opacity .25s}
#trial.aim .bar,#trial .bar:focus-within{opacity:1}#trial.over :is(.bar,.name,.rate){display:none}
#trial button{min-height:44px;padding:0 18px;border:0;border-radius:6px;background:#000a;color:#fff;font:inherit;cursor:pointer}
#trial button:hover{background:#000d}#trial button:focus-visible{outline:2px solid #fff;outline-offset:2px}
#trial input{flex:1;min-height:44px;accent-color:#fff}
#trial .name{position:absolute;left:22px;top:18px;text-shadow:0 1px 6px #000a;opacity:0;transition:opacity .25s}#trial.aim .name{opacity:1}
#trial .rate{position:absolute;right:22px;top:20px;margin:0;font:11px/1.2 ui-monospace,Menlo,monospace;letter-spacing:.08em;color:#d6ebe7;opacity:.85;white-space:nowrap;pointer-events:none;text-shadow:0 1px 3px #000c}`

// What the report at the end says of the film, see film-result.js.
const words={kicker:'film: morning mood',first:'The first picture was made ready behind the black; the rest was fetched while the shot before it played.',
  pass:{title:'The film',curve:'The film',what:(ran,first)=>'Across the campus at sunset: '+ran+'. '+first+' Every frame is counted.'}}

export async function play(stage,home,name='trial',{clicked=0,describe=()=>({}),choice}={}) {
  const film=await (await fetch(`./film/${name}.json`,{cache:'no-cache'})).json()
  let look=null                    // a fixed pose instead of the film's own, to try pictures (globalThis.trial)
  const {camera,view,renderer,input,map,light,state}=stage, P=film.poses, N=P.length, END=film.end
  const root=document.createElement('div'), hud=document.getElementById('hud')
  root.id='trial'
  root.innerHTML=`<style>${css}</style><canvas></canvas><div class="dark"></div><div class="name"></div><p class="rate" aria-hidden="true"></p>
    <div class="bar"><button class="go">暂停</button><button class="snd">有声</button><button class="air"></button><input type="range" min="0" max="${END}" step=".1" value="0" aria-label="影片时间"><span class="time"></span><button class="out">回到校园</button></div>`
  document.body.append(root)
  const el=name=>root.querySelector(name), still=el('canvas'), pen=still.getContext('2d'), dark=el('.dark'), slide=el('input')
  const music=filmMusic(`./film/${name}.mp3`,()=>{el('.snd').textContent=music?.sounds ? '有声' : '点这里开声音'})
  // What lies along the next twenty seconds is fetched before the camera is there: ground floors, detailed houses, street, ground.
  const AHEAD=20
  let asked=-9, held='', held2=null, waits=true
  const planted=new Set()
  async function fetchAhead(s) {
    asked=s
    const way=[]
    if (look) way.push({x:look[0],y:look[1],z:look[2]}); else for (let u=Math.max(0,s-1);u<=Math.min(END,s+AHEAD);u+=.5) {const [x,y,z]=P[Math.min(N-1,Math.round(u*film.rate))];way.push({x,y,z})}
    const low=way.filter(p=>p.y<140)
    // The beginning, middle and end of every shot that begins in this time, for what stands far from
    // the way but in the picture.
    const next=[]
    if (!look) film.shots.forEach((shot,i)=>{
      if (shot.from<=s+.05 || shot.from>s+AHEAD) return
      const end=Math.min(END,film.shots[i+1]?.from ?? END), first=Math.ceil(shot.from*film.rate)+1, last=Math.floor(end*film.rate)-2
      for (const k of [first,(first+last)>>1,last]) {
        const [x,y,z,yaw,,fov]=P[Math.min(N-1,k)]
        next.push({shot:i,seconds:k/film.rate-s,position:{x,y,z},rotation:{y:yaw},projectionMatrix:{elements:[9/16/Math.tan(fov*Math.PI/360)]}})
      }
    })
    const seen=stage.lookAhead(next)
    stage.aimGround(low,60)
    stage.keepStreet(stage.streetAlong(low),true,null,seen)
    stage.aimHouses(way)
    for (const {shot,position} of next) if (!planted.has(shot)) {
      planted.add(shot)
      stage.plantsAhead(position).catch(()=>planted.delete(shot))
    }
    const codes=await stage.housesAlong(way)
    if (left || asked!==s) return
    held=codes.join()
    stage.houses(codes)
    return codes
  }
  let left=false
  let t=0, last=null, paused=false, cut=-9, aimed=0
  // Between two poses on a smooth curve, never across a cut.
  const at=s=>{
    const f=Math.min(N-1.001,Math.max(0,s*film.rate)), i=Math.floor(f), u=f-i, own=j=>{const q=P[Math.min(N-1,Math.max(0,j))];return q?.[6]===P[i][6] ? q : null}
    const b=P[i], c=own(i+1) ?? b, a=own(i-1) ?? b, d=own(i+2) ?? c
    return b.map((v,k)=>k>5 ? v : v+.5*u*(c[k]-a[k]+u*(2*a[k]-5*v+4*c[k]-d[k]+u*(3*(v-c[k])+d[k]-a[k]))))
  }
  // The picture that is on the page, kept over the next place. Only right after the drawing of a frame is it there to take.
  function keep() {
    const from=renderer.domElement
    still.width=from.width;still.height=from.height
    try {pen.drawImage(from,0,0)} catch {}
  }
  // In a long blend the kept picture goes on moving as its camera would have, taken as one sheet at the distance of
  // what it shows: a picture that stands still there is seen at once. Its borders are soft where it leaves the page.
  let was=null, blend=BLEND
  const shotAt=k=>film.shots[k] ?? {}
  function drift(since) {
    if (!was || blend<.5) {still.style.transform=still.style.maskImage='';return}
    const {p,v,deep}=was, W=innerWidth, H=innerHeight, f=H/2/Math.tan(p[5]*Math.PI/360), s=since, c=Math.cos(p[3]), n=Math.sin(p[3]), q=Math.cos(p[4]), m=Math.sin(p[4])
    const flat=-n*v[0]-c*v[2], ahead=flat*q+v[1]*m, right=c*v[0]-n*v[2], up=v[1]*q-flat*m
    const x=(v[3]-right/deep)*f*s, y=(v[4]+up/deep)*f*s, z=Math.min(1.5,1/Math.max(.5,1-ahead*s/deep))
    still.style.transform=`translate(${x.toFixed(2)}px,${y.toFixed(2)}px) scale(${z.toFixed(5)})`
    const a=Math.max(0,Math.abs(x)-W/2*(z-1)), b=Math.max(0,Math.abs(y)-H/2*(z-1)), side=(to,w)=>`linear-gradient(to ${to},transparent,#000 ${w.toFixed(1)}px)`
    still.style.maskImage=a<.5&&b<.5 ? '' : a>=b ? side(x>0 ? 'right' : 'left',a*3) : side(y>0 ? 'bottom' : 'top',b*3)
  }
  function pose(p) {
    const [x,y,z,yaw,pitch,fov]=p
    view.free=true
    view.position.set(x,y-EYE,z);view.yaw=yaw;view.pitch=pitch;view.speed=0
    const house=film.inside.find(([from,to])=>t>=from && t<to)
    view.indoors=!!house;view.museum=house?.[2]==='BETY'
    camera.position.set(x,y,z);camera.rotation.set(pitch,yaw,0,'YXZ')
    // Wider windows than 16:9 keep the width of the picture, narrower ones its height.
    const lens=camera.aspect>16/9 ? 360/Math.PI*Math.atan(Math.tan(fov*Math.PI/360)*16/9/camera.aspect) : fov
    if (Math.abs(camera.fov-lens)>1e-3) {camera.fov=lens;camera.updateProjectionMatrix()}
  }
  // Every picture of the film is counted, with what was done in it, for the report at the end.
  const doing=work(stage), start={total:0,scene:0,first:0,link:!clicked,replay:false}, arrived=performance.now()
  // The debug overlay has the card's clock for itself.
  const clock=globalThis.filmClock=filmClock(renderer,{card:!state.debug})
  let rec=recorder(), run=1, breaks=0, skipped=false, told=null, panel=null, seen=-1, counts=false
  const metres=P.reduce((sum,p,i)=>i && P[i-1][6]===p[6] ? sum+Math.hypot(p[0]-P[i-1][0],p[1]-P[i-1][1],p[2]-P[i-1][2]) : sum,0)
  function record(now,gap) {
    const did=doing.read(), on=!paused && !waits && t<END && last!=null
    // The first picture after a pause has the pause in its time.
    if (on && counts) {rec.frame('film',gap,did);clock.row(gap,at(t)[6],t)}
    if (on && !counts) clock.watch()
    counts=on
    if (!on) return
    if (!start.total) {start.total=(now-clicked)/1000;start.scene=(arrived-clicked)/1000;start.first=(now-arrived)/1000}
    const shot=at(t)[6]
    if (shot!==seen) {seen=shot;rec.mark('film',film.shots[shot]?.name ?? '')}
  }
  function report() {
    const {width,height,aa,shadow}=light.display(), {quality,lod,period,fast}=describe(state), two=n=>String(n).padStart(2,'0'), date=new Date()
    const settings=[quality,lod && 'LOD '+lod,(state.range==='endless' ? 'unlimited' : state.distant ? 'long' : 'standard')+' view distance',state.baked ? 'baked light on' : 'baked light off',fast ? 'Fast' : null].filter(Boolean).join(' · ')
    const pass=rec.summary('film')
    return {run,where:clock.summary(),complete:true,endedAt:END,length:END,period:period ?? '',pass:{...pass,rail:{metres,top:0}},flight:null,start,breaks,
      clock:{quick:0,music:true},doors:null,words:skipped ? {...words,first:'Parts of it were skipped or seen twice. '+words.first} : words,
      facts:{renderer:'WebGPU',size:width+' × '+height,aa:aa ? String(aa).toUpperCase() : '',shadow:features.shadows===false ? null : shadow,quality,settings,period,
        gpu:graphicsCard(renderer),browser:browser(),window:innerWidth+' × '+innerHeight+' at '+(+(devicePixelRatio || 1).toFixed(2))+'×',
        when:date.getFullYear()+'-'+two(date.getMonth()+1)+'-'+two(date.getDate())+' '+two(date.getHours())+':'+two(date.getMinutes())}}
  }
  function tell() {
    told=document.createElement('div')
    told.id='film';told.className='result';told.style.zIndex=41
    told.innerHTML='<section class="film-result" role="dialog" aria-labelledby="film-result-title"></section>'
    document.body.append(told)
    panel=resultPanel(told.firstChild,{again,walk:()=>leave(),menu:()=>leave(true)})
    const r=report()
    panel.show(r)
    clock.send({...r.facts,shots:film.shots.map(s=>[s.from,s.name]),average:r.pass.average,low:r.pass.low,quiet:r.pass.quiet.average,where:r.where})
  }
  function untell() {panel?.close();told?.remove();panel=told=null}
  function again() {
    untell()
    rec=recorder();clock.clear();run++;breaks=0;skipped=false;seen=-1;counts=false
    Object.assign(start,{total:0,replay:true});clicked=performance.now()
    t=0;paused=false
  }
  // The rate in the corner, as in the former film: the pictures of the last second.
  let counted=0, since1=null
  function rate(now) {
    if (since1==null || now-since1>3000) {since1=now;counted=0;return}      // the page was in the background
    counted++
    if (now-since1<1000) return
    el('.rate').textContent='FILM · '+Math.round(1000*counted/(now-since1))+' fps'
    since1=now;counted=0
  }
  function step(dt,now) {
    rate(now)
    share(waits ? 12 : 2.5)
    record(now,now-last)
    const gap=last==null ? 0 : Math.min(1.5,(now-last)/1000), before=at(t)[6]
    last=now
    if (look ? look!==held2 : held2 || Math.abs(t-asked)>1.5) {held2=look;fetchAhead(t).catch(()=>{})}
    if (!paused && !waits && t<END) {
      const ear=music.heard, off=ear==null ? 0 : ear-(t+gap)      // the picture keeps to the music: no jump in the sound after a slow frame
      t=Math.min(END,Math.max(t,t+gap+(Math.abs(off)>4 ? 0 : Math.abs(off)>.5 ? off : off*Math.min(1,gap*2))))
    }
    const p=look ?? at(t)
    if (p[6]!==before) {cut=now;still.style.opacity=1;blend=look ? BLEND : shotAt(p[6]).blend ?? BLEND
      const k=Math.round(t*film.rate), q=P[Math.max(0,k-3)], o=q[6]===before ? q : P.findLast((v,i)=>i<=k && v[6]===before), j=P.lastIndexOf(o), r=P[j-3]
      was=r?.[6]===before ? {p:o,v:o.slice(0,5).map((v,i)=>(v-r[i])*film.rate/3),deep:shotAt(before).deep ?? 40} : null}
    if (cut>0) {const u=(now-cut)/1000/blend;drift((now-cut)/1000);still.style.opacity=u>=1 ? 0 : 1-u*u*(3-2*u);if(u>=1)cut=-9}
    pose(p)
    stage.hurryEyes(now-cut<400 && cut>0 ? 8 : film.inside.some(d=>d.some(s=>s>=0 && t>=s && t<s+2)) ? 1.2 : 0)
    if (!paused && t<END && at(t+.07)[6]!==p[6]) queueMicrotask(keep)
    if (paused || waits) music.still(); else if (t<END) music.follow(t,true)
    dark.style.opacity=waits ? 1 : Math.max(0,1-t/.8,1-(END-t)/2.2)
    root.classList.toggle('over',t>=END)
    if (t>=END && !told && !look) tell()
    slide.value=t;el('.time').textContent=Math.floor(t)+' / '+Math.round(END)+' 秒'
    el('.name').textContent=(t>=END && film.credit) || (film.shots.findLast(s=>t>=s.from)?.name ?? '')
    el('.go').textContent=t>=END ? '再看一遍' : paused ? '播放' : '暂停'
  }
  const go=()=>{if(t>=END)again();else paused=!paused}
  const aim=()=>{root.classList.add('aim');clearTimeout(aimed);aimed=setTimeout(()=>root.classList.remove('aim'),2200)}
  const key=e=>{if(told){e.stopPropagation();if(e.code==='Escape')leave();return}if(e.target.closest?.('button,input') && e.code!=='Escape')return;e.stopPropagation();if(e.code==='Space'){e.preventDefault();go()}else if(e.code==='Escape')leave();else if(e.code==='ArrowRight'){t=Math.min(END,t+5);skipped=true;counts=false;music.still()}else if(e.code==='ArrowLeft'){t=Math.max(0,t-5);skipped=true;counts=false;music.still()}}
  const hidden=()=>{music.pause(document.hidden);last=null;counts=false;if(document.hidden && !told)breaks++}
  const redraw=map.update
  let gone=()=>{}
  async function leave(menu=false) {
    if (left) return
    untell()
    removeEventListener('keydown',key,true);document.removeEventListener('visibilitychange',hidden)
    left=true;share(0);clock.stop();globalThis.filmClock=null;music.close();stage.hurryEyes(0);stage.readyAhead?.(false);stage.lookAhead(null);stage.aimGround(null);stage.keepStreet(null);stage.aimHouses(null);stage.houses(null);stage.take(null);view.free=false
    map.update=redraw;root.remove();hud.hidden=false
    if (menu===true && choice) stage.menu(choice); else await stage.land(home)
    gone()
  }
  map.update=()=>{};hud.hidden=true;input.reset()
  addEventListener('keydown',key,true);document.addEventListener('visibilitychange',hidden)
  root.addEventListener('pointermove',aim)
  root.addEventListener('pointerdown',()=>{aim();if(!music.sounds && music.there)music.toggle()},{once:true})
  el('.go').onclick=go;el('.out').onclick=leave;el('.snd').onclick=()=>music.toggle();const air=()=>{el('.air').textContent=features.haze===false ? '雾：关' : '雾：开'};air();el('.air').onclick=()=>{features.haze=features.haze===false;air()};slide.oninput=()=>{t=+slide.value;skipped=true;counts=false;music.still()}
  stage.take(step)
  stage.readyAhead?.(true)
  // The first picture waits for what stands in it, twelve seconds at most.
  const since=performance.now();
  (async()=>{
    const codes=await fetchAhead(0).catch(()=>[]) ?? []
    while (!left && performance.now()-since<12000 && (stage.groundAwaited()>0 || codes.some(code=>!stage.houseLoaded(code)))) await new Promise(r=>setTimeout(r,200))
    waits=false
  })()
  if (stage.inspected) globalThis.trial={houses:()=>held.split(',').map(c=>[c,stage.houseLoaded(c),stage.houseReady(c)]),get waits(){return waits},get t(){return t},set t(v){t=v;music.still()},set paused(v){paused=v},set look(v){look=v},music}
  return new Promise(resolve=>{gone=resolve})
}
