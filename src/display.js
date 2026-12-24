import { android, mobile } from './device.js'
import { features } from './features.js'
import { engine, gpuMode } from './gpu-mode.js'
import { readLod, reaches } from './lod.js'
import { textureSizes } from './detail-size.js'

// Shared by the lightweight start menu and the in-world graphics controls.
// Phones and computers offer the same choices. Only "auto" differs.
const modes = {auto:'Auto', off:'Off', fxaa:'FXAA', smaa:'SMAA', taa:'TAA', 'taa-smaa':'TAA + SMAA'}
const scales = ['auto','25','33','40','50','60','75','100','125','150','175','200']
const shadows = ['auto','512','768','1024','1536','2048','4096']
// The most pixels to draw, by their number in millions
const limits = new Map([['0.7',655360],['1',983040],['1.3',1310720],['2.5',2457600],['4',4147200],['8.3',8294400]])
const key='ubc-walk.display.v1'
const iphone=mobile && /iPhone/.test(navigator.userAgent)

export const periods = {
  sun:   {icon:'sun',     label:'Day', time:'',      next:'gold'},
  gold:  {icon:'evening', label:'Sunset', time:'20:15', next:'night'},
  night: {icon:'night',   label:'Night', time:'22:30', next:'sun'},
}

function savedPreferences() {
  let saved
  try {saved=JSON.parse(localStorage.getItem(key))} catch {}
  // Settings without a pixel limit are from the time when phones had neither
  // SMAA nor shadows of 4096 px. They keep what they became there.
  if (mobile && saved && !saved.pixels) {
    if (['smaa','taa-smaa'].includes(saved.aa)) saved.aa='fxaa'
    if (saved.shadow==='4096') saved.shadow='auto'
  }
  return saved
}
export function preferences(params,saved=savedPreferences()) {
  const light=params.get('light'), quality=params.get('quality')??saved?.quality
  const option=(name,list)=>{
    const value=params.get(name)??saved?.[name]
    return list.includes(value) ? value : 'auto'
  }
  const result={
    high:['high','low'].includes(quality) ? quality==='high' : !matchMedia('(pointer:coarse)').matches,
    range:option('range',['standard','long']),
    aa:option('aa',Object.keys(modes)),
    scale:option('scale',scales),
    pixels:option('pixels',[...limits.keys()]),
    shadow:option('shadow',shadows),
    reach:option('reach',reaches),
    textures:option('textures',textureSizes),
    light:Object.hasOwn(periods,light) ? light : 'sun',
    place:Number(params.get('place')??2),
  }
  result.lod=readLod(params,saved,result)
  if (gpuMode) resolveRange(result)
  return result
}
// Resolve old "follow quality" choices once. On the comparison renderers
// the old quality bit only selects shadow resolution during the walk.
export function resolveRange(settings) {
  if (settings.range==='auto') settings.range=settings.high?'long':'standard'
}
export function savePreferences({high,range,aa,scale,pixels,shadow,lod,reach,textures}) {
  try {localStorage.setItem(key,JSON.stringify({quality:high?'high':'low',range,aa,scale,pixels,shadow,lod,reach,textures}))} catch {}
}

// The side of each of the two shadow maps, in texels
export function shadowSize({shadow='auto',high,distant=false},renderer=engine) {
  if (shadow!=='auto') return Number(shadow)
  if (renderer==='original') return mobile ? 1024 : high ? distant ? 5120 : 4096 : 2048
  return high ? mobile ? 1536 : 4096 : mobile ? 768 : 2048
}

export function displayMode(aa,high,floating=true,post=features.post,renderer=engine) {
  if (mobile) {
    if (!floating || aa==='off' || (aa==='auto' && !high)) return 'off'
    if (aa==='auto') return 'fxaa'
    // The original renderer has no SMAA on a phone.
    return renderer!=='original' ? aa : high && aa==='taa' ? 'taa' : 'fxaa'
  }
  if (high && !post && (aa==='auto'||aa==='taa'||aa==='taa-smaa'))
    return aa==='taa-smaa' && floating ? 'smaa' : 'fxaa'
  if (aa==='auto') return high && floating ? 'taa' : 'off'
  if (!floating) return aa==='off'?'off':'fxaa'
  if (!high && aa==='taa') return 'fxaa'
  if (!high && aa==='taa-smaa') return 'smaa'
  return aa
}

// The most pixels to draw without a choice of the visitor
function automaticLimit(high,scale,renderer) {
  // Only explicit supersampling in the iPhone comparison modes opts in to
  // a larger drawing buffer. The preview uses the pending renderer choice.
  if (iphone && renderer!=='original' && Number(scale)>=125) return limits.get(Number(scale)>=150 ? '1.3' : '1')
  // Android closes no page for its memory, so it draws as many pixels as a PC
  // and leaves the choice of fewer to the visitor.
  return limits.get(mobile && !android ? '0.7' : scale==='auto' && !high ? '2.5' : '8.3')
}

export function sizeFor(high,scale,pixels='auto',limit=Infinity,renderer=engine) {
  const w=Math.max(1,innerWidth), h=Math.max(1,innerHeight)
  const area=w*h, automatic=scale==='auto'
  const normal=high ? Math.min(2.5,Math.max(devicePixelRatio,area>5000000 ? 1 : 1.25)) : 1
  const requested=automatic ? normal : devicePixelRatio*Number(scale)/100
  const budget=limits.get(pixels) ?? automaticLimit(high,scale,renderer)
  const ratio=Math.min(requested,Math.sqrt(budget/area),limit/Math.max(w,h))
  return {width:Math.max(2,Math.floor(w*ratio)),height:Math.max(2,Math.floor(h*ratio)),
    limited:!(automatic && pixels==='auto') && ratio<requested-1e-6}
}

// Does a choice ask more of a phone than the automatic one would? The finest
// screens draw a little more at 75%, the scale of the Low preset. That is fine.
export function demanding(settings,actual) {
  if (!mobile) return false
  const {high,aa,scale,pixels,shadow,reach,textures,reflection,features:{shadows}}=settings
  const renderer=settings.renderer??engine, gpu=renderer!=='original', rich=gpu || high
  const area=({width,height})=>width*height
  return area(actual??sizeFor(rich,scale,pixels,Infinity,renderer))>1.45*area(sizeFor(rich,'auto','auto',Infinity,renderer)) ||
    shadows && shadowSize({shadow,high},renderer)>shadowSize({high},renderer) ||
    displayMode(aa,rich,true,true,renderer)==='taa-smaa' ||
    gpu && reach==='far' || rich && reflection==='live' || textures==='full'
}

export function displayInputs({aa,scale,pixels,shadow},size,onChange) {
  for (const [value,label] of Object.entries(modes)) aa.add(new Option(label,value))
  for (const value of scales)
    scale.add(new Option(value==='auto'?'Auto':value==='100'?'100% · Native':value+'%',value))
  pixels.add(new Option('Auto','auto'))
  for (const value of limits.keys()) pixels.add(new Option(value+' million',value))
  for (const value of shadows) shadow.add(new Option(value==='auto' ? 'Auto' : value+' px',value))
  aa.onchange=scale.onchange=pixels.onchange=shadow.onchange=
    ()=>onChange({aa:aa.value,scale:scale.value,pixels:pixels.value,shadow:shadow.value})
  return (settings,actual)=>{
    const rich=(settings.renderer??engine)!=='original' || settings.high
    const {width,height,limited}=actual??sizeFor(rich,settings.scale,settings.pixels,Infinity,settings.renderer)
    const active=actual?.aa??displayMode(settings.aa,rich,true,settings.features?.post,settings.renderer)
    aa.value=settings.aa
    scale.value=settings.scale
    const most=automaticLimit(rich,settings.scale,settings.renderer??engine)
    pixels.options[0].textContent='Auto · '+Number((most/1e6).toFixed(1))+' million'
    pixels.value=settings.pixels
    const distant=settings.range==='auto' ? settings.high : settings.range==='long'
    shadow.options[0].textContent='Auto · '+shadowSize({high:settings.high,distant},settings.renderer)+' px'
    shadow.value=settings.shadow
    shadow.closest('.row').hidden=!settings.features.shadows
    const text=active==='off'?'AA off':modes[active]
    const changing=actual?.changing
    size.textContent=width+' × '+height+(limited?' (capped)':'')+'  ·  '+
      (changing && changing!==active ? 'Changing to '+(changing==='off'?'AA off':modes[changing])+'…' : text)
    size.title=limited?'Pixel budget or GPU size limit reached':'Actual resolution and anti-aliasing mode'
    aa.closest('.display').querySelector('.demanding').hidden=!demanding(settings,actual)
    const hint=aa.closest('.display').querySelector('.fallback')
    hint.hidden=settings.aa==='auto'||settings.aa===(changing??active)
    hint.textContent=hint.hidden?'':(!rich && settings.aa.startsWith('taa') ?
      'TAA requires Quality mode. Active setting · '+text : settings.features?.post===false && settings.aa.startsWith('taa') ?
      'TAA requires advanced post-processing. Active setting · '+text : 'Active setting · '+text)
  }
}
