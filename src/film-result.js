// What the film measured, as a page of figures and as plain text for the
// clipboard. Both are made from the same rows (report), so they cannot differ.
// There is no score: the two parts of the take measure different things and
// are kept apart.
import {markAt} from './film-stats.js'
import {listed} from './film-ready.js'

const rate=v=>v==null ? '–' : v<10 ? v.toFixed(1) : String(Math.round(v))
const millis=v=>v<10 ? v.toFixed(1) : String(Math.round(v))
const secs=v=>v<10 ? v.toFixed(1) : String(Math.round(v))
const mib=bytes=>(bytes/1048576).toFixed(1)
const clock=s=>Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0')
const count=n=>n.toLocaleString('en-US').replaceAll(',',' ')

const each=list=>list.length>1 ? list.slice(0,-1).join(', ')+' and '+list.at(-1) : list[0] ?? ''

function frames(part,offset,where) {
  const rows=[
    ['Slowest 1 %',part.low==null ? '–' : rate(part.low)+' fps'],
    ['Longest frame',part.longest ? millis(part.longest.ms)+' ms · '+where(part.longest.t)+' at '+clock(offset+part.longest.t) : '–'],
    ['Frames over 50 ms',count(part.over50)+' of '+count(part.frames)],
  ]
  const notes=[]
  if (part.refresh && part.average>=part.refresh*.97)
    notes.push('Held at the '+part.refresh+' Hz of this screen: the device has room to spare.')
  return {rows,notes}
}

function loading(load) {
  if (!load) return []
  const rows=[]
  const speed=load.seconds>.2 && load.bytes ? ' · '+(load.bytes/1048576/load.seconds).toFixed(1)+' MiB/s over '+secs(load.seconds)+' s' : ''
  rows.push(['Loaded on the way',mib(load.bytes)+' MiB in '+count(load.files)+(load.files===1 ? ' file' : ' files')+speed])
  if (load.bytes) rows.push(['Of that',mib(load.network)+' MiB from the network, '+mib(load.cache)+' MiB from the browser’s cache'])
  if (load.hidden) rows.push(['From another server',count(load.hidden)+(load.hidden===1 ? ' file' : ' files')+', sizes not given by the browser'])
  rows.push(['Unpacked',mib(load.unpacked)+' MiB'])
  // Caught up: nothing asked for and nothing on its way for a full second.
  rows.push(['Loading caught up',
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

// Fewer counted seconds than this and the rate of the pass is not shown as solid.
const THIN=5

// Sections of [label, value] rows.
export function report(data) {
  const {pass,flight,start,facts}=data
  // Where the camera was at that second of the pass: the last place it named.
  const place=t=>(markAt(pass.marks,t) ?? pass.marks.find(mark=>mark.kind==='shot'))?.label ?? 'the start'
  const leg=t=>{
    const arrival=markAt(flight.marks,t,'arrival')
    return arrival ? 'after arrival' : 'in flight'
  }
  const a=frames(pass,0,place), b=frames(flight,pass.seconds,leg)
  // What still came in on the way is not in the figures above it.
  const {left}=pass, thin=pass.frames>0 && pass.counted<THIN
  if (pass.frames || left.seconds) a.rows.push(['Arrived on the way',!left.seconds ? 'nothing: every frame is counted' :
    secs(left.seconds)+' s left out · '+left.why.map(({name,seconds})=>listed([name])+' '+secs(seconds)+' s').join(' · ')+
    ' · near '+each([...new Set(left.spans.map(span=>place(span.from)))])])
  if (left.seconds && pass.all) a.rows.push(['All frames',rate(pass.all.average)+' fps on average over '+secs(pass.seconds)+' s, arrivals included'])
  if (left.seconds) a.notes.push('On the way, '+listed(left.why.map(({name})=>name))+' still came in, as on a walk. The figures above leave those '+
    secs(left.seconds)+' s of '+secs(pass.seconds)+' s out; what came in may have been seen arriving.')
  if (thin) a.notes.push('Only '+secs(pass.counted)+' s were without an arrival: the rate above rests on '+count(pass.frames)+
    (pass.frames===1 ? ' frame' : ' frames')+' and is thin. The rate of all frames says more here.')
  if (start.opened) {
    const {name,seconds,gave,what}=start.opened
    a.notes.push('The first picture, '+name+', was shown after '+secs(seconds)+' s '+
      (gave==='cap' ? 'although '+listed(what)+' had not finished' :
       gave==='stuck' ? 'because '+listed(what)+' did not get anywhere for 4 s' : 'while the picture was still changing ('+listed(what)+')')+'.')
  }
  const sections=[
    {id:'pass',title:'Slow pass',thin,what:'Through the centre, no faster than a visitor who runs: '+Math.round(pass.rail.metres)+' m in '+Math.round(pass.rail.seconds)+
      ' s, from Buck Fountain past the clock tower to Koerner Library and up Main Mall. Only its first picture was made ready. Frames in which something still arrived are left out: this is how fast the device draws.',
      big:pass.frames ? [rate(pass.average),thin ? 'fps · thin, '+secs(pass.counted)+' s counted' : 'fps on average'] :
        left.seconds ? ['–','no frame without an arrival'] : ['–','not reached'],
      rows:pass.frames ? a.rows : a.rows.slice(3),notes:pass.frames || left.seconds ? a.notes : []},
    {id:'flight',title:'Fast flight',what:'The same take goes on to the Rose Garden: '+Math.round(flight.rail.metres)+' m at up to '+Math.round(flight.rail.top)+
      ' m/s. Nothing on the way was loaded ahead: this is how well loading keeps up.',
      big:flight.frames ? [rate(flight.average),'fps on average'] : ['–','not reached'],
      rows:flight.frames ? [...b.rows,...loading(flight.loading)] : [],notes:flight.frames ? b.notes : []},
  ]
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
  const line=[data.period,facts.renderer,facts.size,facts.quality].filter(Boolean).join(' · ')+(data.run>1 ? ' · run '+data.run+' of this visit' : '')
  return {title,ended,line,sections}
}

export function text(data) {
  const {title,ended,line,sections}=report(data)
  const out=['Campus Walk · demo film · '+title.toLowerCase(),line]
  if (ended) out.push(ended)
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
// reaches a place, where the flight begins and where it arrives.
function drawCurve(canvas,data) {
  const {width,height}=canvas.getBoundingClientRect()
  if (!width || !height) return
  const scale=Math.min(3,devicePixelRatio || 1), w=Math.round(width*scale), h=Math.round(height*scale)
  if (canvas.width!==w || canvas.height!==h) Object.assign(canvas,{width:w,height:h})
  const pen=canvas.getContext('2d'), {pass:picture,flight:travel}=data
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
  // Stretches of the pass that are not counted: something was still arriving.
  pen.fillStyle='#ff9d6b47'
  for (const span of picture.left.spans) pen.fillRect(x(span.from),upper,Math.max(1.5,x(span.to)-x(span.from)),lower-upper)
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
    pen.fillStyle=mark.travel ? '#ffdc9f' : '#cfe6e2'
    if (short) pen.fillText(short,at+4,upper-16)
  })
  pen.fillStyle='#a9c9c6'
  pen.textBaseline='bottom'
  pen.fillText('0:00',left,height)
  pen.textAlign='right'
  pen.fillText(clock(total),right,height)
  pen.textAlign='center'
  const words='fps each second · shade: slowest frame'+(picture.left.spans.length ? ' · red: left out' : '')
  if (right-left>=320) pen.fillText(pen.measureText(words).width<=right-left-90 ? words : 'fps each second',(left+right)/2,height)
  // Each part is its own line: another kind of work begins between them. So
  // is each stretch between two that were left out.
  const lines=list=>{
    const out=[]
    for (const point of list) {
      if (out.at(-1)?.[0].run===point.run) out.at(-1).push(point)
      else out.push([point])
    }
    return out
  }
  for (const part of [...lines(picture.curve),...lines(later)]) {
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
}

function make(tag,name,content) {
  const el=document.createElement(tag)
  if (name) el.className=name
  if (content!=null) el.textContent=content
  return el
}

// host: an empty element of the film's overlay. actions: {again, walk, menu}.
export function resultPanel(host,actions) {
  let data, curve, resize, shown=0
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
  function fill() {
    const {title,ended,line,sections}=report(data)
    // Not a <header>: the walk's stylesheet pins every header to the top of the
    // window as one row, and this one then lay under the buttons.
    const head=make('div','film-head')
    head.append(make('p','film-kicker','Campus Walk · demo film'),Object.assign(make('h2','',title),{id:'film-result-title'}),make('p','film-line',line))
    if (ended) head.append(make('p','film-ended',ended))
    curve=make('canvas','film-curve')
    curve.setAttribute('role','img')
    curve.setAttribute('aria-label','Frame rate of each second of the film. Slow pass '+rate(data.pass.average)+
      ' fps on average, fast flight '+rate(data.flight.average)+' fps.')
    const parts=make('div','film-parts'), system=make('div','film-system')
    for (const section of sections) {
      const box=make(section.big ? 'article' : 'section','film-part film-'+section.id+(section.thin ? ' thin' : ''))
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
    host.replaceChildren(head,row,curve,parts,system)
    host.scrollTop=scroll
    if (host.contains(active)) active.focus({preventScroll:true})
    drawCurve(curve,data)
  }
  return {
    show(next) {
      data=next
      host.hidden=false
      fill()
      resize=()=>curve && drawCurve(curve,data)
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
