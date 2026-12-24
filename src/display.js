import { android, mobile } from './device.js'
import { features } from './features.js'
import { engine, gpuMode } from './gpu-mode.js'
import { readLod } from './lod.js'

// Shared by the lightweight start menu and the in-world graphics controls.
const modes = {
  auto:'Auto', off:'Off', fxaa:'FXAA',
  ...(mobile ? {taa:'TAA'} : {smaa:'SMAA', taa:'TAA', 'taa-smaa':'TAA + SMAA'}),
}
// The screens of phones are so fine that even half their pixels are many.
const scales = ['auto',...(mobile ? ['25','33','40','50','60'] : ['50']),'75','100','125','150','175','200']
const shadows = ['auto','512','768','1024','1536','2048',...(mobile ? [] : ['4096'])]
const key='ubc-walk.display.v1'
const iphone=mobile && /iPhone/.test(navigator.userAgent)

export const periods = {
  sun:   {icon:'sun',     label:'Day', time:'',      next:'gold'},
  gold:  {icon:'evening', label:'Sunset', time:'20:15', next:'night'},
  night: {icon:'night',   label:'Night', time:'22:30', next:'sun'},
}

export function preferences(params) {
  let saved
  try {saved=JSON.parse(localStorage.getItem(key))} catch {}
  const light=params.get('light')
  const option=name=>params.get(name)??saved?.[name]
  const aa=option('aa'), scale=option('scale'), shadow=option('shadow'), range=option('range'), quality=option('quality')
  const result={
    high:['high','low'].includes(quality) ? quality==='high' : !matchMedia('(pointer:coarse)').matches,
    range:['standard','long'].includes(range) ? range : 'auto',
    aa:mobile && ['smaa','taa-smaa'].includes(aa) ? 'fxaa' : Object.hasOwn(modes,aa) ? aa : 'auto',
    scale:scales.includes(scale) ? scale : 'auto',
    shadow:shadows.includes(shadow) ? shadow : 'auto',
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
export function savePreferences({high,range,aa,scale,shadow,lod}) {
  try {localStorage.setItem(key,JSON.stringify({quality:high?'high':'low',range,aa,scale,shadow,lod}))} catch {}
}

// The side of each of the two shadow maps, in texels
export function shadowSize({shadow='auto',high,distant=false},renderer=engine) {
  if (shadow!=='auto') return Number(shadow)
  if (renderer==='original') return mobile ? 1024 : high ? distant ? 5120 : 4096 : 2048
  return high ? mobile ? 1536 : 4096 : mobile ? 768 : 2048
}

export function displayMode(aa,high,floating=true,post=features.post) {
  if (mobile) {
    if (!floating || aa==='off' || (aa==='auto' && !high)) return 'off'
    return high && aa==='taa' ? 'taa' : 'fxaa'
  }
  if (high && !post && (aa==='auto'||aa==='taa'||aa==='taa-smaa'))
    return aa==='taa-smaa' && floating ? 'smaa' : 'fxaa'
  if (aa==='auto') return high && floating ? 'taa' : 'off'
  if (!floating) return aa==='off'?'off':'fxaa'
  if (!high && aa==='taa') return 'fxaa'
  if (!high && aa==='taa-smaa') return 'smaa'
  return aa
}

export function sizeFor(high,scale,limit=Infinity,renderer=engine) {
  const w=Math.max(1,innerWidth), h=Math.max(1,innerHeight)
  const area=w*h, automatic=scale==='auto'
  const normal=high ? Math.min(2.5,Math.max(devicePixelRatio,area>5000000 ? 1 : 1.25)) : 1
  const requested=automatic ? normal : devicePixelRatio*Number(scale)/100
  // Only explicit supersampling in the iPhone comparison modes opts in to
  // a larger drawing buffer. The preview uses the pending renderer choice.
  const supersample=iphone && (renderer==='webgpu' || renderer==='webgl2') && Number(scale)>=125
  // Android closes no page for its memory, so it draws as many pixels as a PC
  // and leaves the choice of fewer to the visitor.
  const budget=supersample ? (Number(scale)>=150 ? 1310720 : 983040) :
    mobile && !android ? 655360 : automatic && !high ? 2457600 : 8294400
  const ratio=Math.min(requested,Math.sqrt(budget/area),limit/Math.max(w,h))
  return {width:Math.max(2,Math.floor(w*ratio)),height:Math.max(2,Math.floor(h*ratio)),
    limited:!automatic && ratio<requested-1e-6}
}

export function displayInputs(aa,scale,shadow,size,onChange) {
  for (const [value,label] of Object.entries(modes)) aa.add(new Option(label,value))
  for (const value of scales)
    scale.add(new Option(value==='auto'?'Auto':value==='100'?'100% · Native':value+'%',value))
  for (const value of shadows) shadow.add(new Option(value==='auto' ? 'Auto' : value+' px',value))
  aa.onchange=scale.onchange=shadow.onchange=()=>onChange(aa.value,scale.value,shadow.value)
  return (settings,actual)=>{
    const rich=(settings.renderer??engine)!=='original' || settings.high
    const {width,height,limited}=actual??sizeFor(rich,settings.scale,Infinity,settings.renderer)
    const active=actual?.aa??displayMode(settings.aa,rich,true,settings.features?.post)
    aa.value=settings.aa
    scale.value=settings.scale
    const distant=settings.range==='auto' ? settings.high : settings.range==='long'
    shadow.options[0].textContent='Auto · '+shadowSize({high:settings.high,distant},settings.renderer)+' px'
    shadow.value=settings.shadow
    shadow.closest('.row').hidden=!settings.features.shadows
    const text=active==='off'?'AA off':modes[active]
    size.textContent=width+' × '+height+(limited?' (capped)':'')+'  ·  '+text
    size.title=limited?'Pixel budget or GPU size limit reached':'Actual resolution and anti-aliasing mode'
    const hint=aa.closest('.display').querySelector('.fallback')
    hint.hidden=settings.aa==='auto'||settings.aa===active
    hint.textContent=hint.hidden?'':(!rich && settings.aa.startsWith('taa') ?
      'TAA requires Quality mode. Active setting · '+text : settings.features?.post===false && settings.aa.startsWith('taa') ?
      'TAA requires advanced post-processing. Active setting · '+text : 'Active setting · '+text)
  }
}
