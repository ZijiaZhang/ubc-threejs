import places from './starts.json'
import { suggested } from './destinations.js'
import { mobile, recovery } from './device.js'
import { engine, gpuMode } from './gpu-mode.js'
import { displayInputs, periods, preferences, savePreferences } from './display.js'
import { features, featureDefaults, featureSettings, disabled, enabledEffects, saveFeatures,
  bakedReflections, reflectionSetting, setReflection, saveReflection } from './features.js'
import { detailMenu } from './detail-menu.js'
import { debugEnabled, saveDebug, showLastSample } from './debug-settings.js'
import './menu.css'

const $=id=>document.getElementById(id)
const menu=$('menu'), spawn=$('spawn'), vista=$('vista'), renderer=$('renderer')
const params=new URLSearchParams(location.search)
const settings=p=>({...preferences(p),features:featureSettings(p),
  reflection:reflectionSetting(p),debug:debugEnabled(p)})
const initial=settings(params)
if (gpuMode) initial.debug=params.get('debug')!=='0'
// Both comparison backends draw the same scene. Apply this after URL and
// recovery settings so a deep link cannot re-enable original-only passes.
function comparison(options) {
  return {...options,aa:'off',baked:false,reflection:'baked',
    features:{...featureDefaults,atlas:false,groundLight:false,post:false,glass:false,water:false}}
}
const choices=menu.querySelectorAll('.pills button')
let draft, alternate, session, picture, resume, starting=false

// Only UI, location names and the selected still are needed before launch.
const stops=places.flatMap(([name],i)=>suggested(name) ? [i] : [])
for (const i of stops) spawn.add(new Option(places[i][1],String(i)))
const syncDisplay=displayInputs($('start-antialias'),$('start-resolution'),$('start-render-size'),(aa,scale)=>{
  Object.assign(draft,{aa,scale})
  syncDisplay(draft)
})
const needsReload=()=>draft.renderer!==engine || session && ((draft.reflection==='baked')!==bakedReflections ||
  disabled(draft.features).join(',')!==disabled(features).join(','))
renderer.onchange=()=>{
  const next=renderer.value
  if ((next==='original')!==(draft.renderer==='original')) {
    // Keep the original controls and the comparison presets independent.
    // Switching back during menu editing restores the unsubmitted choices.
    const {place,light}=draft
    const other=alternate ?? (next==='original' ? settings(new URLSearchParams()) :
      comparison({...draft,debug:true}))
    alternate=draft
    draft={...other,place,light}
  }
  draft.renderer=next
  update()
}
detailMenu(()=>draft,update)
$('start-debug').onchange=e=>{draft.debug=e.target.checked}
$('last-debug').ontoggle=e=>{
  if (e.target.open) e.target.scrollIntoView({block:'nearest'})
}
function update() {
  const {light,high,range,place}=draft
  const name=places[place][0]
  const compare=draft.renderer!=='original'
  renderer.value=draft.renderer
  $('comparison-note').hidden=!compare
  $('reflection-row').hidden=compare
  $('start-antialias').closest('.row').hidden=compare
  $('advanced').hidden=compare
  spawn.value=String(place)
  $('start-name').textContent=name
  $('start-name').classList.toggle('long-name',name.length>20)
  $('start-zh').textContent=places[place][1]
  $('place-count').textContent=String(stops.indexOf(place)+1).padStart(2,'0')+' / '+stops.length
  $('start-time').textContent=periods[light].time
  $('start-debug').checked=draft.debug
  const count=disabled(draft.features).length, extra=enabledEffects(draft.features).length
  $('detail-count').textContent=extra ? '已改 '+(count+extra) : count ? '关 '+count : ''
  $('start-walk').querySelector('span').textContent=needsReload()?'重新载入并漫步':'开始漫步'
  for (const button of choices) {
    const {light:time,quality,distance,reflection}=button.dataset
    const selected=time===light || quality===(high?'high':'low') || distance===range || reflection===draft.reflection
    button.setAttribute('aria-pressed',String(selected))
  }
  syncDisplay(draft)
  const file='./menu/'+light+'-'+place+'.webp'
  if (picture?.getAttribute('src')===file) return
  const img=picture=new Image()
  img.alt=''
  img.onload=()=>{
    if (picture!==img) return
    const previous=vista.lastElementChild
    vista.append(img)
    if (previous) setTimeout(()=>previous.remove(),500)
  }
  img.src=file
}
function changePlace(n) {
  draft.place=stops[(n+stops.length)%stops.length]
  update()
}
$('next-place').onclick=()=>changePlace(stops.indexOf(draft.place)+1)
$('prev-place').onclick=()=>changePlace(stops.indexOf(draft.place)-1)
spawn.onchange=()=>changePlace(spawn.selectedIndex)
for (const button of choices) button.onclick=()=>{
  const {light,quality,distance,reflection}=button.dataset
  if (light) draft.light=light
  if (quality) draft.high=quality==='high'
  if (distance) draft.range=distance
  if (reflection) draft.reflection=reflection
  update()
}
function openMenu(options,back) {
  const {high,range,light,aa,scale,place}=options
  alternate=null
  draft={renderer:engine,high,range,light,aa,scale,place:stops.includes(place)?place:2,
    features:{...options.features},reflection:options.reflection,debug:options.debug}
  if (gpuMode) draft=comparison(draft)
  resume=back
  $('resume').hidden=!back
  $('hud').hidden=true
  $('world').inert=true
  $('loading').hidden=true
  menu.hidden=false
  showLastSample()
  update()
  if (back) $('resume').focus({preventScroll:true})
}
function closeMenu() {
  menu.hidden=true
  // Drop the decoded menu panorama before loading the first scene on iOS.
  if (mobile) {
    picture=null
    vista.replaceChildren()
  }
  $('world').inert=false
}
$('resume').onclick=()=>{
  if (!resume || starting) return
  closeMenu()
  resume()
}
window.addEventListener('keydown',e=>{
  if (menu.hidden || $('detail-settings').open || e.target.tagName==='SELECT') return
  if (e.key==='Escape' && resume) $('resume').click()
  if (e.key==='ArrowLeft' || e.key==='ArrowRight') changePlace(stops.indexOf(draft.place)+(e.key==='ArrowLeft'?-1:1))
})
window.addEventListener('resize',()=>{if (!menu.hidden) syncDisplay(draft)})
async function launch(options) {
  if (starting) return
  starting=true
  if (gpuMode) options=comparison(options)
  closeMenu()
  $('loading').hidden=false
  $('loading').classList.remove('fade')
  try {
    Object.assign(features,options.features)
    if (!session) {
      setReflection(options.reflection)
      if (!gpuMode) saveDebug(options.debug)
      const {init}=await import('./main.js')
      session=await init(options,openMenu)
    } else await session(options)
  } catch(error) {
    console.error(error)
    $('status').textContent=(engine==='webgpu'?'WebGPU 载入失败':'载入失败')+' · '+error.message
    $('retry').hidden=false
    $('retry').onclick=()=>location.reload()
  } finally {
    starting=false
    if (engine==='webgpu' && !$('retry').hidden) {
      const fallback=$('try-webgl2')
      fallback.hidden=false
      fallback.onclick=()=>{
        // Keep an explicit benchmark's camera, orientation and inspect flag.
        const query=new URLSearchParams(params)
        if (query.has('menu')) for (const key of ['menu','view','yaw','pitch']) query.delete(key)
        for (const [key,value] of startParams(options,'webgl2')) query.set(key,value)
        location.replace('?'+query)
      }
    }
  }
}
function startParams({place,light,high,range,scale,debug},renderer) {
  return new URLSearchParams({renderer,place,light,quality:high?'high':'low',range,scale,debug:Number(debug)})
}
$('launch').onsubmit=e=>{
  e.preventDefault()
  if (draft.renderer==='original') {
    savePreferences(draft)
    saveFeatures(draft.features)
    saveReflection(draft.reflection)
    saveDebug(draft.debug)
  }
  // Release the old GL context and module caches before changing asset sets.
  if (needsReload()) {
    const query=startParams(draft,draft.renderer)
    query.set('restart','1')
    query.set('aa',draft.aa)
    query.set('reflection',draft.reflection)
    query.set('off',disabled(draft.features).join(','))
    if (mobile) query.set('on',enabledEffects(draft.features).join(','))
    for (const key of ['inspect','bake','v']) if (params.has(key)) query.set(key,params.get(key))
    location.replace('?'+query)
    return
  }
  launch(draft)
}
// Existing deep links from the lighting gallery and benchmark tools still
// enter their exact camera. A normal visit always starts with the menu.
const retry=recovery()
// iOS can reload a tab without firing webglcontextlost or pagehide.
// A direct link may enter 3D once. Reopening the same history entry
// must leave a lightweight menu where the previous sample is readable.
const repeated=mobile && history.state?.campusDirect
const direct=!params.has('menu') && (params.has('inspect')||params.has('view')||params.has('place'))
if (params.has('restart')) {
  // Only the original saves graphics preferences to local storage.
  const clean=gpuMode ? startParams(initial,engine) :
    new URLSearchParams({renderer:engine,place:initial.place,light:initial.light})
  clean.set('menu','1')
  for (const key of ['inspect','bake','v']) if (params.has(key)) clean.set(key,params.get(key))
  history.replaceState(null,'','?'+clean)
} else if (mobile && direct && !repeated) {
  history.replaceState({...history.state,campusDirect:true},'')
}
if (retry) launch({...initial,...retry})
else if (direct && !repeated) launch(initial)
else openMenu(initial)
