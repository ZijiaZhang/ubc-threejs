import { gpuMode } from './gpu-mode.js'

const $=id=>document.getElementById(id)
// Count the work the walk actually awaits. Streaming after the first frame
// has no fixed end, so bytes and file counts are reported independently.
const phases={
  code:['Loading the renderer'],
  renderer:['Starting the graphics device'],
  map:['Reading the campus map'],
  base:['Preparing campus assets','Terrain','Paths','Buildings','Trees','Gardens','Lighting'],
  settings:['Applying graphics settings'],
  wait:['Finishing active requests'],
  sky:['Updating the sky and lighting'],
  nearby:['Loading the area','Terrain','Buildings','Paths','Trees','Lighting','Gardens','Museum','Interiors','Beaches','Neighbourhood'],
  view:['Setting up the view'],
  compile:['Compiling shaders'],
  draw:['Drawing the first frame']
}
const plans={
  start:['code','renderer','map','base','nearby','view'],
  restart:['settings','nearby','view'],
  move:['wait','nearby','view'],
  graphics:['settings','nearby','view'],
  time:['sky','view']
}
let current
function amount(key) {return Math.max(1,phases[key].length-1)}

function render(done) {
  const track=$('track'), total=current.total
  const percent=Math.round(100*done/total)
  const label=done+' / '+total+' tasks complete'
  track.setAttribute('aria-valuenow',String(percent))
  track.setAttribute('aria-valuetext',label)
  track.firstElementChild.style.width=percent+'%'
  $('load-percent').textContent=percent+'%'
  $('load-count').textContent=done+' / '+total+' tasks'
}
function measure(run) {
  const start=performance.now()
  let bytes=0,count=0,observer
  function read(entries) {
    for (const r of entries) {
      if (r.startTime<start || !r.name.startsWith(location.origin+'/')) continue
      bytes+=r.encodedBodySize||0
      count++
    }
  }
  function paint() {
    const stats=[]
    if (bytes) stats.push((bytes/1048576).toFixed(1)+' MiB read')
    if (count) stats.push(count+(count===1?' resource':' resources'))
    stats.push(((performance.now()-start)/1000).toFixed(1)+' s')
    $('transfer').textContent=stats.join(' · ')
    if (run.compiling) $('load-detail').textContent=run.compiling
  }
  if (globalThis.PerformanceObserver) {
    observer=new PerformanceObserver(list=>read(list.getEntries()))
    observer.observe({entryTypes:['resource']})
  }
  const timer=setInterval(paint,150)
  paint()
  return ()=>{
    clearInterval(timer)
    if (observer) {
      read(observer.takeRecords())
      observer.disconnect()
    }
    paint()
  }
}

export function startLoad(kind,title) {
  current?.stop()
  const plan=[...plans[kind],...(gpuMode?['compile']:[]),'draw']
  const total=plan.reduce((n,key)=>n+amount(key),0)
  current={plan,total}
  const panel=$('loading')
  panel.hidden=false
  panel.classList.remove('fade','load-error')
  $('load-title').textContent=title
  current.stop=measure(current)
  loadStage(plan[0])
}

export function loadStage(key) {
  if (!current) return
  const {plan}=current
  const index=plan.indexOf(key)
  if (index<0 || index<=current.index) return
  current.index=index
  current.done=plan.slice(0,index).reduce((n,id)=>n+amount(id),0)
  current.compiling=''
  $('status').textContent=phases[key][0]
  $('load-detail').textContent=''
  render(current.done)
}

export function loadGroup(key,tasks) {
  const run=current
  if (!run || run.plan.indexOf(key)<=run.index) return Promise.all(tasks)
  loadStage(key)
  const remaining=new Set(phases[key].slice(1))
  const detail=()=>{
    const names=[...remaining]
    $('load-detail').textContent=names.slice(0,2).join(', ')+(names.length>2?' +'+(names.length-2):'')
  }
  detail()
  return Promise.all(tasks.map((task,i)=>Promise.resolve(task).then(value=>{
    if (run===current && run.plan[run.index]===key) {
      remaining.delete(phases[key][i+1])
      detail()
      render(++run.done)
    }
    return value
  })))
}

export function compileProgress({loaded,total}) {
  if (current && current.plan[current.index]==='compile' && total)
    current.compiling=loaded+' / '+total+' compiled'
}
export function stopLoad(error) {
  current?.stop()
  if (error) {
    $('loading').classList.add('load-error')
    $('status').textContent=error
  } else if (current) {
    render(current.total)
    $('status').textContent='Ready'
  }
  $('load-detail').textContent=''
  current=null
}
