// What the film measured, as a page of figures and as plain text for the
// clipboard. Both are made from the same rows (report), so they cannot differ.
// There is no score: the two parts of the take measure different things and
// are kept apart. Every frame is counted in both.
import {markAt} from './film-stats.js'
import {listed,WORK} from './film-ready.js'

const rate=v=>v==null ? '–' : v<10 ? v.toFixed(1) : String(Math.round(v))
const millis=v=>v<10 ? v.toFixed(1) : String(Math.round(v))
const secs=v=>v<10 ? v.toFixed(1) : String(Math.round(v))
// A frame of a second and more is not read in thousands.
const span=ms=>ms>=1000 ? secs(ms/1000)+' s' : millis(ms)+' ms'
const mib=bytes=>(bytes/1048576).toFixed(1)
const clock=s=>Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0')
const count=n=>n.toLocaleString('en-US').replaceAll(',',' ')
const times=n=>n===1 ? 'once' : n===2 ? 'twice' : count(n)+' times'

const each=list=>list.length>1 ? list.slice(0,-1).join(', ')+' and '+list.at(-1) : list[0] ?? ''
// Fewer seconds of frames in which nothing arrived than this, and their rate is not shown.
const QUIET=5
// What was done in frames, in the result's words: [{name,frames}] → ' · new shaders 14 · uploads 371'
const kinds=(why,word='')=>why.filter(({name})=>name in WORK).map(({name,frames})=>' · '+WORK[name]+word+' '+count(frames)).join('')

// Where the time of a picture goes, from film-clock.js. The card works beside the script, so these do not add up.
const ms=n=>n.toFixed(1)+' ms'
function spent(where) {
  if (!where) return []
  const own=where.script+where.sending
  return [['A picture takes',ms(where.frame)+' · page script '+ms(where.script)+' · sending '+ms(where.sending)+(where.card==null ? '' : ' · graphics card '+ms(where.card))],
    ...(where.card==null ? [] : [['Waits mostly for',own>where.card*1.15 ? 'the processor' : where.card>own*1.15 ? 'the graphics card' : 'both alike']])]
}
function frames(part,offset,where) {
  if (!part.frames) return {rows:[],notes:[]}
  const {longest,freezes,quiet,work}=part, doing=longest.did.filter(name=>name in WORK).map(name=>WORK[name])
  const rows=[
    ['Slowest 1 %',part.low==null ? '–' : rate(part.low)+' fps'],
    ['Longest frame',span(longest.ms)+' · '+where(longest.t)+' at '+clock(offset+longest.t)+(doing.length ? ' · with '+each(doing) : '')],
    ['Freezes',!freezes.count ? 'none: no frame of ¼ s or more' :
      count(freezes.count)+' of ¼ s or more · '+secs(freezes.seconds)+' s of '+secs(part.seconds)+' s'+kinds(freezes.why,' in')],
    ['Quiet frames',quiet.seconds>=QUIET ? rate(quiet.average)+' fps · the '+secs(quiet.seconds)+' s in which nothing was unpacked, uploaded or compiled' :
      'under '+QUIET+' s in which nothing was unpacked, uploaded or compiled'],
    ['Arrived on the way',!work.frames ? 'nothing: every frame only drew' : 'in '+count(work.frames)+' of '+count(part.frames)+' frames'+kinds(work.why)],
  ]
  const notes=[]
  if (part.refresh && part.average>=part.refresh*.97)
    notes.push('Held at the '+part.refresh+' Hz of this screen: the device has room to spare.')
  return {rows,notes}
}

// In place of a flight, for a film without one.
const NONE={frames:0,seconds:0,average:null,curve:[],marks:[],freezes:{count:0,seconds:0,list:[],why:[]},rail:{top:0}}

function loading(load) {
  if (!load) return []
  // The walk's own count first: every browser has it.
  const rows=[['Unpacked on the way',mib(load.unpacked)+' MiB of scene files']]
  const speed=load.seconds>.2 && load.bytes ? ' · '+(load.bytes/1048576/load.seconds).toFixed(1)+' MiB/s over '+secs(load.seconds)+' s' : ''
  rows.push(['Fetched',!load.files ? 'no file listed by the browser' :
    count(load.files)+(load.files===1 ? ' file' : ' files')+(load.bytes ? ' · '+mib(load.bytes)+' MiB packed'+speed : '')+
    (!load.unsized ? '' : load.unsized===load.files ? ' · the browser gave no sizes' : ' · '+count(load.unsized)+' without a size from the browser')])
  if (load.bytes) rows.push(['Of that',mib(load.network)+' MiB from the network, '+mib(load.cache)+' MiB from the browser’s cache'])
  // Nothing asked for and nothing on its way for a full second. It says nothing about the picture.
  rows.push(['Queue empty',
    load.state==='done' ? load.after<=.05 ? 'before the camera arrived' : secs(load.after)+' s after arrival' :
    load.state==='waiting' ? 'not yet, '+secs(load.waited)+' s after arrival' :
    load.state==='gaveup' ? 'not within 60 s of arrival' : 'the film ended before the arrival'])
  const {areas}=load
  if (areas.count) rows.push(['Areas requested',count(areas.count)+
    (areas.slowest!=null ? ' · slowest '+secs(areas.slowest)+' s · camera up to '+Math.round(areas.ahead)+' m further on when its area was ready' : '')+
    (areas.open ? ' · '+areas.open+' unfinished' : '')])
  rows.push(['Longest queue',count(load.peak)+(load.peak===1 ? ' file' : ' files')+(load.atArrival!=null ? ' · '+count(load.atArrival)+' at arrival' : '')])
  return rows
}

// The houses of a film that goes into some: how long before the camera each was there.
const doors=list=>list.map(({name,door,reached,ready,waited,missing})=>[name,
  ready!=null && ready<door-.05 ? 'ready '+secs(door-ready)+' s before the camera was at its door' :
  !reached ? 'the film ended before its door' :
  ready!=null ? 'came in as the camera was at its door' : 'not complete'+(missing?.length ? ': '+each(missing) : '')].map((words,i)=>
  i && waited>=.1 ? words+' · the camera eased off for '+secs(waited)+' s' : words))

// Sections of [label, value] rows. words: what the film calls its parts
// (film-shots.js, film-inside.js). A film may be one part without a flight.
export function report(data) {
  const {pass,start,facts,words}=data, flight=data.flight ?? NONE
  // Where the camera was at that second of the pass: the last place it named.
  const place=t=>(markAt(pass.marks,t) ?? pass.marks.find(mark=>mark.kind==='shot'))?.label ?? 'the start'
  const leg=t=>markAt(flight.marks,t,'arrival') ? 'after arrival' : 'in flight'
  const a=frames(pass,0,place), b=frames(flight,pass.seconds,leg)
  // Was the first picture complete when the film began (film.js verdict)? If not, the line of the pass says so
  // in the place of "only the first picture was ready".
  const {seconds:waited,gave,what=[]}=start.opened ?? {}
  const first=!start.opened ? words.first :
    'The first picture was shown after '+secs(waited)+' s '+
    (gave==='cap' ? 'although '+listed(what)+' had not finished' :
     gave==='stuck' ? 'because '+listed(what)+' did not get anywhere for 4 s' : 'while it was still changing ('+listed(what)+')')+'; that and the rest arrived on the way.'
  // How far, and in how long on this device when the part was run to its end.
  const ran=(part,whole)=>Math.round(part.rail.metres)+' m'+(whole ? ' in '+secs(part.seconds)+' s' : '')
  const sections=[
    {id:'pass',title:words.pass.title,what:words.pass.what(ran(pass,data.flight ? flight.frames>0 : data.complete),first),
      big:pass.frames ? [rate(pass.average),'fps on average'] : ['–','not reached'],rows:[...a.rows,...spent(data.where)],notes:a.notes},
  ]
  if (data.flight) sections.push({id:'flight',title:words.flight.title,what:words.flight.what(ran(flight,data.complete),Math.round(flight.rail.top)),
    big:flight.frames ? [rate(flight.average),'fps on average'] : ['–','not reached'],
    rows:flight.frames ? [...b.rows,...loading(flight.loading)] : [],notes:b.notes})
  if (data.doors) sections.push({id:'doors',title:words.doors.title,what:words.doors.what,rows:doors(data.doors),notes:[]})
  const begin=start.replay ? 'Play again to first film frame' : start.link ? 'Opening the link to first film frame' : 'Click to first film frame'
  const split=start.replay ? 'the scene was there · first picture '+secs(start.first)+' s' :
    'scene '+secs(start.scene)+' s · first picture '+secs(start.first)+' s'
  const system=[
    [begin,secs(start.total)+' s ('+split+')'],
    ['Renderer',facts.renderer],
    ['Picture',facts.size+' px'+(facts.aa ? ' · '+facts.aa : '')+(facts.shadow ? ' · shadow map '+facts.shadow : '')],
    ['Settings',facts.settings],
    ['Graphics card',facts.gpu || 'not given by the browser'],
    ['Browser',facts.browser],
    ['Window',facts.window],
    ['Date',facts.when],
  ]
  if (data.breaks) system.splice(1,0,['Interruptions','the page was in the background '+data.breaks+(data.breaks===1 ? ' time' : ' times')+'; that time is not counted'])
  sections.push({id:'system',title:'Start and system',rows:system,notes:[]})
  const title=data.complete ? 'Result' : 'Result so far · incomplete'
  const ended=data.complete ? '' : 'Ended by '+(data.reason==='tap' ? 'a tap' : 'a key')+' at '+clock(data.endedAt)+' of '+clock(data.length)+
    (data.endedIn ? ', at “'+data.endedIn+'”' : '')+'. The figures cover the film up to there.'
  // A picture that stood still, and what the film's clock did about it (film.js advance).
  const stood=pass.freezes.count+flight.freezes.count, took=pass.seconds+flight.seconds, quick=data.clock?.quick ?? 0
  const long=data.complete && took-data.length>=1 ? ' took '+clock(took)+' instead of '+clock(data.length) : ''
  const held=!stood ? '' : 'The picture stood still '+times(stood)+', '+secs(pass.freezes.seconds+flight.freezes.seconds)+' s in all. '+
    (quick>=1 ? 'The film ran up to a quarter faster for '+secs(quick)+' s to make up for it'+(long ? ' and still'+long : '')+'.' :
     data.clock?.music ? 'The film goes on with its music meanwhile.' :
     long ? 'The film does not jump over that and so'+long+'.' : 'The film does not jump over that.')
  const line=[data.period,facts.renderer,facts.size,facts.quality].filter(Boolean).join(' · ')+(data.run>1 ? ' · run '+data.run+' of this visit' : '')
  return {title,ended,held,line,sections}
}

export function text(data) {
  const {title,ended,held,line,sections}=report(data)
  const out=['Campus Walk · '+data.words.kicker+' · '+title.toLowerCase(),line]
  if (ended) out.push(ended)
  if (held) out.push(held)
  for (const section of sections) {
    out.push('',section.title.toUpperCase()+(section.big ? ' · '+section.big.join(' ') : ''))
    if (section.what) out.push(section.what)
    const width=Math.max(0,...section.rows.map(([label])=>label.length))
    for (const [label,value] of section.rows) out.push('  '+label.padEnd(width+2)+value)
    for (const note of section.notes) out.push('  '+note)
  }
  return out.join('\n')
}

const GUIDES=[30,60,90,120,144,165,240,360]
// The rate of every second of the film, the shade reaching down to that
// second's slowest frame, as in the debug overlay. Lines where the camera
// reaches a place, where the flight begins and where it arrives; red where the
// picture stood still. Returns the places that had room for a number only:
// [[1,'Buck Fountain'],…], for a line of words under the curve.
function drawCurve(canvas,data) {
  const key=[]
  const {width,height}=canvas.getBoundingClientRect()
  if (!width || !height) return key
  const scale=Math.min(3,devicePixelRatio || 1), w=Math.round(width*scale), h=Math.round(height*scale)
  if (canvas.width!==w || canvas.height!==h) Object.assign(canvas,{width:w,height:h})
  const pen=canvas.getContext('2d'), {pass:picture}=data, travel=data.flight ?? NONE
  pen.setTransform(scale,0,0,scale,0,0)
  pen.clearRect(0,0,width,height)
  pen.font='11px ui-monospace,Menlo,monospace'
  const total=Math.max(1,picture.seconds+travel.seconds)
  const later=travel.curve.map(p=>({...p,t:p.t+picture.seconds}))
  const points=[...picture.curve,...later]
  const best=points.reduce((top,point)=>Math.max(top,point.fps),0)
  const top=GUIDES.find(guide=>best<=guide*1.04) ?? Math.ceil(best/60)*60
  const left=30, right=width-6, upper=20, lower=height-18
  const x=t=>left+(right-left)*t/total, y=fps=>lower-(lower-upper)*Math.min(1,fps/top)
  // The flight stands on its own ground.
  if (travel.seconds) {
    pen.fillStyle='#ffdc9f14'
    pen.fillRect(x(picture.seconds),upper,right-x(picture.seconds),lower-upper)
  }
  // Where the picture stood still, as wide as it stood.
  pen.fillStyle='#ff6f5e80'
  for (const [part,offset] of [[picture,0],[travel,picture.seconds]])
    for (const {t,ms} of part.freezes.list) pen.fillRect(x(offset+t-ms/1000),upper,Math.max(1.5,x(offset+t)-x(offset+t-ms/1000)),lower-upper)
  pen.strokeStyle='#d0f6ef2e'
  pen.fillStyle='#a9c9c6'
  pen.lineWidth=1
  pen.textAlign='right'
  pen.textBaseline='middle'
  for (const guide of [0,top/2,top]) {
    const line=Math.round(y(guide))+.5
    pen.beginPath()
    pen.moveTo(left,line)
    pen.lineTo(right,line)
    pen.stroke()
    pen.fillText(String(Math.round(guide)),left-6,line)
  }
  // Where each place is reached, with its name when there is room for it.
  const marks=[...picture.marks.filter(mark=>mark.kind==='shot').map(mark=>({...mark})),
    ...travel.marks.filter(mark=>mark.kind!=='shot').map(mark=>({...mark,t:mark.t+picture.seconds,travel:true}))]
  pen.textBaseline='top'
  pen.textAlign='left'
  marks.forEach((mark,i)=>{
    const at=Math.round(x(mark.t))+.5, room=(marks[i+1] ? x(marks[i+1].t) : right)-at-8
    pen.strokeStyle=mark.kind==='arrival' ? '#ffdc9fb0' : mark.travel ? '#ffdc9f' : '#d0f6ef70'
    pen.setLineDash(mark.kind==='arrival' ? [3,3] : [])
    pen.beginPath()
    pen.moveTo(at,upper-14)
    pen.lineTo(at,lower)
    pen.stroke()
    pen.setLineDash([])
    const label=mark.kind==='arrival' ? 'Arrival' : mark.travel ? 'Flight' : mark.label
    const short=pen.measureText(label).width<=room ? label : pen.measureText(String(i+1)).width<=room ? String(i+1) : ''
    if (short && short!==label) key.push([i+1,label])
    pen.fillStyle=mark.travel ? '#ffdc9f' : '#cfe6e2'
    if (short) pen.fillText(short,at+4,upper-16)
  })
  pen.fillStyle='#a9c9c6'
  pen.textBaseline='bottom'
  pen.fillText('0:00',left,height)
  pen.textAlign='right'
  pen.fillText(clock(total),right,height)
  pen.textAlign='center'
  // As many of the words as there is room for between the two times.
  const red=picture.freezes.count+travel.freezes.count ? ' · red: the picture stood still' : ''
  const words=['fps each second · shade: slowest frame'+red,'fps each second'+red,'fps'+red,'fps each second'].find(line=>pen.measureText(line).width<=right-left-90)
  if (words) pen.fillText(words,(left+right)/2,height)
  // Each part is its own line: another kind of work begins between them.
  for (const part of [picture.curve,later]) {
    if (!part.length) continue
    pen.fillStyle='#1baf7a66'
    pen.beginPath()
    part.forEach((point,i)=>pen[i ? 'lineTo' : 'moveTo'](x(point.t),y(point.fps)))
    for (const point of [...part].reverse()) pen.lineTo(x(point.t),y(point.worst))
    pen.fill()
    pen.strokeStyle='#5fe3b3'
    pen.lineWidth=2
    pen.lineJoin=pen.lineCap='round'
    pen.beginPath()
    part.forEach((point,i)=>pen[i ? 'lineTo' : 'moveTo'](x(point.t),y(point.fps)))
    if (part.length===1) pen.lineTo(x(part[0].t)+.01,y(part[0].fps))
    pen.stroke()
    pen.lineWidth=1
  }
  return key
}

function make(tag,name,content) {
  const el=document.createElement(tag)
  if (name) el.className=name
  if (content!=null) el.textContent=content
  return el
}

// host: an empty element of the film's overlay. actions: {again, walk, menu}.
export function resultPanel(host,actions) {
  let data, curve, key, resize, shown=0
  const copy=make('button','film-copy','Copy as text')
  copy.type='button'
  copy.onclick=async()=>{
    const words=text(data)
    let done=false
    try {
      await navigator.clipboard.writeText(words)
      done=true
    } catch {
      // No clipboard without a secure page or a permission: the old way.
      const area=make('textarea')
      area.value=words
      area.setAttribute('readonly','')
      area.style.cssText='position:fixed;opacity:0;pointer-events:none'
      host.append(area)
      area.select()
      try { done=document.execCommand('copy') } catch {}
      area.remove()
    }
    copy.textContent=done ? 'Copied' : 'Select the text to copy it'
    setTimeout(()=>{copy.textContent='Copy as text'},2600)
  }
  const buttons=[['Play again','again'],['Walk from here','walk'],['Back to the menu','menu']].map(([label,key],i)=>{
    const button=make('button',i ? '' : 'film-main',label)
    button.type='button'
    // The second tap of two that ended the film is not meant for a button.
    button.onclick=()=>{if (performance.now()-shown>=400) actions[key]()}
    return button
  })
  // The curve, and under it the names of the places that had room for a number only.
  function paint() {
    if (!curve) return
    const numbered=drawCurve(curve,data)
    key.textContent=numbered.map(([n,label])=>n+' '+label).join(' · ')
    key.hidden=!numbered.length
  }
  function fill() {
    const {title,ended,held,line,sections}=report(data)
    // Not a <header>: the walk's stylesheet pins every header to the top of the
    // window as one row, and this one then lay under the buttons.
    const head=make('div','film-head')
    head.append(make('p','film-kicker','Campus Walk · '+data.words.kicker),Object.assign(make('h2','',title),{id:'film-result-title'}),make('p','film-line',line))
    if (ended) head.append(make('p','film-ended',ended))
    if (held) head.append(make('p','film-ended',held))
    curve=make('canvas','film-curve')
    key=make('p','film-key')
    curve.setAttribute('role','img')
    curve.setAttribute('aria-label','Frame rate of each second of the film. '+data.words.pass.curve+' '+rate(data.pass.average)+
      ' fps on average'+(data.flight ? ', '+data.words.flight.curve+' '+rate(data.flight.average)+' fps.' : '.'))
    const parts=make('div','film-parts'), system=make('div','film-system')
    for (const section of sections) {
      const box=make(section.big ? 'article' : 'section','film-part film-'+section.id)
      box.append(make('h3','',section.title))
      if (section.big) {
        const big=make('p','film-big')
        big.append(make('b','',section.big[0]),make('span','',section.big[1]))
        box.append(big)
      }
      if (section.what) box.append(make('p','film-what',section.what))
      if (section.rows.length) {
        const list=make('dl')
        for (const [label,value] of section.rows) list.append(make('dt','',label),make('dd','',value))
        box.append(list)
      }
      for (const note of section.notes) box.append(make('p','film-note',note))
      ;(section.big ? parts : system).append(box)
    }
    const row=make('div','film-actions')
    row.append(...buttons,copy)
    // Keep the place in a long list while a number is still coming in.
    const scroll=host.scrollTop, active=document.activeElement
    host.replaceChildren(head,row,curve,key,parts,system)
    host.scrollTop=scroll
    if (host.contains(active)) active.focus({preventScroll:true})
    paint()
  }
  return {
    show(next) {
      data=next
      host.hidden=false
      fill()
      resize=paint
      addEventListener('resize',resize)
      shown=performance.now()
      // Not on a button: the key that ended the film is still held.
      host.setAttribute('tabindex','-1')
      host.focus({preventScroll:true})
    },
    // A number that came in later: loading went on behind the result.
    update(next) {
      data=next
      fill()
    },
    close() {
      removeEventListener('resize',resize)
      host.replaceChildren()
      host.hidden=true
    },
  }
}
