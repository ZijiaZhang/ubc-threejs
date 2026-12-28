import places from './starts.json'
import { suggested } from './destinations.js'
import { mobile, recovery, watchWalk, markWalk, closedWalk } from './device.js'
import { engine, gpuMode, autoRenderer, WebGPUUnavailable } from './gpu-mode.js'
import { demanding, displayInputs, periods, preferences, resolveRange, savePreferences } from './display.js'
import { loadedTextures } from './detail-size.js'
import { lodParam, lodLabel } from './lod.js'
import { lodMenu } from './lod-menu.js'
import { presetMenu, currentPreset } from './graphics-presets.js'
import { locationLabel } from './location-label.js'
import { startLoad, stopLoad } from './loading.js'
import { features, featureSettings, featureVisible, originalFeatures, needsFeatureReload, disabled, optedIn, featureLists, adaptFeatures, saveFeatures,
  bakedReflections, reflectionSetting, setReflection, saveReflection } from './features.js'
import { detailMenu } from './detail-menu.js'
import { debugEnabled, saveDebug, showLastSample } from './debug-settings.js'
import { menuPhotos } from './menu-photos.js'
import { menuPlaces, menuSwipe } from './menu-places.js'
import { menuGraphics, suggestedGraphics } from './menu-graphics.js'
import { fast, keepFast, forFilm } from './fast.js'
import { filmMode } from './film-mode.js'
import './menu.css'

const $=id=>document.getElementById(id)
const menu=$('menu'), spawn=$('spawn'), renderer=$('renderer')
const params=new URLSearchParams(location.search)
const calm=matchMedia('(prefers-reduced-motion:reduce)')
const initial={...preferences(params),features:featureSettings(params),reflection:reflectionSetting(params),
  baked:params.get('bake')!=='off',debug:(!autoRenderer && gpuMode && !params.has('debug')) || debugEnabled(params)}
const choices=menu.querySelectorAll('.pills:not(.lod-tiers,.lod-reach,.presets) button')
let draft, defaultDebug, session, resume, starting=false

// Only UI, location names and the selected still are needed before launch.
const stops=places.flatMap(([name],i)=>suggested(name) ? [i] : [])
for (const i of stops) spawn.add(new Option(places[i][0],String(i)))
const photos=menuPhotos($('vista')), graphics=menuGraphics()
const row=menuPlaces(places,stops,place=>{
  draft.place=place
  update()
})
const syncDisplay=displayInputs({aa:$('start-antialias'),scale:$('start-resolution'),pixels:$('start-pixels'),shadow:$('start-shadow-size')},
  $('start-render-size'),values=>{
    Object.assign(draft,values)
    syncPreset(draft)
    graphics.sync(draft,syncDisplay(draft))
  })
const syncPreset=presetMenu(menu.querySelector('.preset-row'),values=>{Object.assign(draft,values);update()})
const syncLod=lodMenu($('start-lod'),value=>{Object.assign(draft,value);update()})
const needsReload=()=>draft.renderer!==engine || draft.textures!==loadedTextures || session && ((draft.reflection==='baked')!==bakedReflections ||
  needsFeatureReload(draft.features))
renderer.onchange=()=>{
  draft.features=adaptFeatures(draft.features,draft.renderer,renderer.value)
  draft.renderer=renderer.value
  if (draft.renderer!=='original') resolveRange(draft)
  if (defaultDebug) draft.debug=(!autoRenderer && draft.renderer!=='original') || debugEnabled(params)
  update()
}
detailMenu(()=>draft,update)
$('start-debug').onchange=e=>{
  defaultDebug=false
  draft.debug=e.target.checked
}
$('last-debug').ontoggle=e=>{
  if (e.target.open) e.target.scrollIntoView({block:'nearest'})
}
function update() {
  const {light,high,range,place}=draft
  const name=places[place][0]
  renderer.value=draft.renderer
  $('comparison-note').hidden=draft.renderer==='original'
  $('reflection-row').querySelector('small').hidden=draft.renderer!=='original'
  $('reflection-row').querySelector('.pills').setAttribute('aria-label',draft.renderer==='original'?'Reflections (Quality only)':'Reflections')
  syncPreset(draft)
  syncLod(draft)
  spawn.value=String(place)
  if ($('start-name').textContent!==name) {
    $('start-name').textContent=name
    if (!calm.matches) $('start-name').animate([{opacity:.2},{opacity:1}],320)
  }
  $('start-name').classList.toggle('long-name',name.length>20)
  $('start-zh').textContent=locationLabel(name)
  $('place-count').textContent=String(stops.indexOf(place)+1).padStart(2,'0')+' / '+stops.length
  $('start-time').textContent=periods[light].time
  $('start-debug').checked=draft.debug
  const count=disabled(draft.features,draft.renderer).filter(name=>featureVisible(name,draft.renderer)).length
  const extra=optedIn(draft.features,draft.renderer).length
  $('detail-count').textContent=extra || count ? String(count+extra) : ''
  $('start-walk').querySelector('span').textContent=needsReload()?'Reload & walk':'Start walk'
  for (const button of choices) {
    const {light:time,quality,distance,reflection,textures}=button.dataset
    const selected=time===light || quality===(high?'high':'low') || distance===range || reflection===draft.reflection ||
      textures===draft.textures
    button.setAttribute('aria-pressed',String(selected))
  }
  graphics.sync(draft,syncDisplay(draft))
  row.sync(draft)
  const at=stops.indexOf(place), beside=[1,-1].map(n=>light+'-'+stops[(at+n+stops.length)%stops.length])
  photos.show(light+'-'+place,beside)
}
function changePlace(n) {
  draft.place=stops[(n+stops.length)%stops.length]
  update()
}
$('next-place').onclick=()=>changePlace(stops.indexOf(draft.place)+1)
$('prev-place').onclick=()=>changePlace(stops.indexOf(draft.place)-1)
spawn.onchange=()=>changePlace(spawn.selectedIndex)
menuSwipe(menu,n=>changePlace(stops.indexOf(draft.place)+n))
for (const button of choices) button.onclick=()=>{
  const {light,quality,distance,reflection,textures}=button.dataset
  if (light) draft.light=light
  if (quality) draft.high=quality==='high'
  if (distance) draft.range=distance
  if (reflection) draft.reflection=reflection
  if (textures) draft.textures=textures
  update()
}
function openMenu(options,back) {
  const {high,range,light,aa,scale,pixels,shadow,place,baked,lod,reach,textures}=options
  markWalk(false)
  defaultDebug=!back && !params.has('debug')
  draft={renderer:engine,high,range,light,aa,scale,pixels,shadow,baked,lod,reach,textures,place:stops.includes(place)?place:2,
    features:{...initial.features,...options.features},reflection:options.reflection,debug:options.debug}
  resume=back && (()=>{
    markWalk(demanding(options))
    back()
  })
  $('resume').hidden=!back
  $('closed-note').hidden=!closed
  closed=false
  $('hud').hidden=true
  $('world').inert=true
  $('loading').hidden=true
  menu.hidden=false
  showLastSample()
  update()
  photos.afterFirst(row.fill)
  if (back) $('resume').focus({preventScroll:true})
}
function closeMenu() {
  graphics.close()
  row.close()
  menu.hidden=true
  // Drop the decoded menu pictures before loading the first scene on iOS.
  if (mobile) {
    photos.clear()
    row.clear()
  }
  $('world').inert=false
}
$('resume').onclick=()=>{
  if (!resume || starting) return
  closeMenu()
  resume()
}
window.addEventListener('keydown',e=>{
  if (menu.hidden || $('detail-settings').open || $('lod-settings').open || e.target.tagName==='SELECT') return
  if (e.key==='Escape') {
    if (graphics.isOpen()) graphics.close()
    else if (row.open()) row.close()
    else if (resume) $('resume').click()
  }
  if (e.target.type==='range') return
  if (e.key==='ArrowLeft' || e.key==='ArrowRight') changePlace(stops.indexOf(draft.place)+(e.key==='ArrowLeft'?-1:1))
})
window.addEventListener('resize',()=>{
  if (menu.hidden) return
  graphics.sync(draft,syncDisplay(draft))
  row.resized()
})
async function launch(options,title) {
  if (starting) return
  starting=true
  if (!gpuMode) options={...options,features:originalFeatures(options.features)}
  closeMenu()
  markWalk(demanding(options))
  startLoad(session?'restart':'start',title??places[options.place]?.[0]??'UBC Vancouver')
  try {
    Object.assign(features,options.features)
    if (!session) {
      setReflection(options.reflection)
      saveDebug(options.debug)
      const {init}=await import('./main.js')
      session=await init(options,openMenu)
    } else await session(options)
    return true
  } catch(error) {
    if (autoRenderer && error instanceof WebGPUUnavailable) {
      console.warn('WebGPU unavailable, starting WebGL (original).',error)
      return retryRenderer(options,'original')
    }
    console.error(error)
    stopLoad((engine==='webgpu'?'WebGPU failed to load':'Loading failed')+' · '+error.message)
    $('retry').hidden=false
    $('retry').onclick=()=>location.reload()
  } finally {
    starting=false
    if (engine==='webgpu' && !$('retry').hidden) {
      const fallback=$('try-webgl2')
      fallback.hidden=false
      fallback.onclick=()=>retryRenderer(options,'webgl2')
    }
  }
}
function retryRenderer(options,backend) {
  // An explicit backend prevents a failed adapter request from looping.
  const query=new URLSearchParams(params)
  if (query.has('menu')) for (const key of ['menu','view','yaw','pitch','pose']) query.delete(key)
  const features=adaptFeatures(options.features,engine,backend)
  for (const [key,value] of startParams({...options,features},backend)) query.set(key,value)
  // A film that was asked for is still wanted with the other renderer.
  if (filming) query.set('demo',filming)
  location.replace('?'+query)
}
// A backend switch and a WebGPU fallback must replay the same selection,
// including any in-world changes that superseded the original deep link.
function startParams({place,light,high,range,aa,scale,pixels,shadow,debug,reflection,features,baked,lod,reach,textures},renderer) {
  const {off,on}=featureLists(features,renderer)
  const query=new URLSearchParams({renderer,place,light,quality:high?'high':'low',aa,range,scale,pixels,shadow,reflection,
    lod:lodParam(lod),reach,textures,off,bake:baked?'on':'off',debug:Number(debug)})
  if (mobile) query.set('on',on)
  return query
}
function save() {
  savePreferences(draft)
  saveFeatures(draft.features,draft.renderer)
  saveReflection(draft.reflection)
  saveDebug(draft.debug)
}
$('use-suggested').onclick=()=>{
  Object.assign(draft,suggestedGraphics(draft.renderer))
  for (const key of ['quality','range','aa','scale','pixels','shadow','lod','triangles','reach','textures','reflection','off','on'])
    params.delete(key)
  history.replaceState(history.state,'','?'+params)
  save()
  $('closed-note').hidden=true
  update()
}
// Release the old GL context and module caches before changing asset sets.
function reload(film) {
  const query=startParams(draft,draft.renderer)
  query.set('restart','1')
  if (film) query.set('demo',film)
  for (const key of ['inspect','v']) if (params.has(key)) query.set(key,params.get(key))
  location.replace('?'+keepFast(query))
}
$('launch').onsubmit=e=>{
  e.preventDefault()
  save()
  // The exact camera of a link belongs to its own place.
  if (!session && draft.place!==initial.place) {
    params.set('menu','1')
    history.replaceState(history.state,'','?'+params)
  }
  if (needsReload()) return reload()
  launch(draft)
}
// A film is the walk itself with these settings, at the film's own place and
// time of day and with its camera on rails. The player and the film are fetched
// only here. which: the word after ?demo=, 1 for the demo film. clicked: when it
// was asked for, 0 when the link itself asked.
const films={1:()=>import('./film-shots.js'),inside:()=>import('./film-inside.js')}
let filming=null
async function playFilm(which,options,clicked) {
  if (starting || filming) return
  filming=which
  // From here until the page is the walk's again, see film-mode.js.
  filmMode(true)
  try {
    const [player,film]=await Promise.all([import('./film.js'),films[which]()])
    // The settings in the words of the menu, for the film's result.
    const describe=state=>({period:periods[state.light]?.label,phone:mobile,fast,lod:gpuMode ? lodLabel(state.lod) : '',
      quality:gpuMode ? ({low:'Low',medium:'Medium',high:'High'}[currentPreset(state)] ?? 'Custom') : state.high ? 'Quality' : 'Performance'})
    if (await launch({...options,...film.opening},film.words.title))
      await session.film(stage=>player.play(stage,{film,clicked,choice:{place:options.place,light:options.light},describe}))
  } catch(error) {
    console.error(error)
    if (menu.hidden && !session) openMenu(options)
  } finally {
    filming=null
    filmMode(false)
  }
}
// The menu offers the film through the houses; the demo film is played by its link alone.
$('play-film').onclick=()=>{
  const clicked=performance.now()
  save()
  // The film through the houses has its own way of loading (fast.js). Nothing is opened yet, so it can
  // still be chosen here; a new page would have no click, and some browsers would keep its music silent.
  if (needsReload() || gpuMode && !fast) return reload('inside')
  forFilm()
  playFilm('inside',draft,clicked)
}
// The film through the houses is made for a computer: it holds two or three
// ground floors at a time. On a phone only its link plays it.
$('play-film').hidden=mobile
// Existing deep links from the lighting gallery and benchmark tools still
// enter their exact camera. A normal visit always starts with the menu.
const retry=recovery()
// Do not repeat a walk that was too much for the device.
let closed=!retry && closedWalk()
watchWalk()
// iOS can reload a tab without firing webglcontextlost or pagehide.
// A direct link may enter 3D once. Reopening the same history entry
// must leave a lightweight menu where the previous sample is readable.
const repeated=mobile && history.state?.campusDirect
const direct=!params.has('menu') && (params.has('inspect')||params.has('view')||params.has('place'))
// ?demo=1 plays the demo film without the menu, ?demo=inside the one through the houses.
const demo=!params.has('menu') && params.has('demo') && params.get('demo')!=='0' && (params.get('demo')==='inside' ? 'inside' : '1')
if (params.has('restart')) {
  const clean=new URLSearchParams({renderer:engine,menu:1,place:initial.place,light:initial.light})
  if (gpuMode && !initial.debug) clean.set('debug','0')
  for (const key of ['inspect','bake','v']) if (params.has(key)) clean.set(key,params.get(key))
  history.replaceState(null,'','?'+keepFast(clean))
} else if (mobile && (direct || demo) && !repeated) {
  history.replaceState({...history.state,campusDirect:true},'')
}
if (retry) launch({...initial,...retry})
else if (demo && !repeated && !closed) playFilm(demo,initial,0)
else if (direct && !repeated && !closed) launch(initial)
else {
  openMenu(initial)
  if (gpuMode && params.get('panel')==='lod') {
    graphics.open()
    $('start-lod').click()
  }
}
