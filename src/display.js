import { mobile } from './device.js'
import { features } from './features.js'

// Shared by the lightweight start menu and the in-world graphics controls.
const modes = {
  auto:'自动', off:'关闭', fxaa:'FXAA',
  ...(mobile ? {taa:'TAA'} : {smaa:'SMAA', taa:'TAA', 'taa-smaa':'TAA + SMAA'}),
}
const scales = ['auto','50','75','100','125','150','175','200']
const key='ubc-walk.display.v1'

export const periods = {
  sun:   {icon:'sun',     label:'日间', time:'',      next:'gold'},
  gold:  {icon:'evening', label:'傍晚', time:'20:15', next:'night'},
  night: {icon:'night',   label:'夜晚', time:'22:30', next:'sun'},
}

export function preferences(params) {
  let saved
  try {saved=JSON.parse(localStorage.getItem(key))} catch {}
  const light=params.get('light')
  const option=name=>params.get(name)??saved?.[name]
  const aa=option('aa'), scale=option('scale'), range=option('range'), quality=option('quality')
  return {
    high:['high','low'].includes(quality) ? quality==='high' : !matchMedia('(pointer:coarse)').matches,
    range:['standard','long'].includes(range) ? range : 'auto',
    aa:mobile && ['smaa','taa-smaa'].includes(aa) ? 'fxaa' : Object.hasOwn(modes,aa) ? aa : 'auto',
    scale:scales.includes(scale) ? scale : 'auto',
    light:Object.hasOwn(periods,light) ? light : 'sun',
    place:Number(params.get('place')??2),
  }
}
export function savePreferences({high,range,aa,scale}) {
  try {localStorage.setItem(key,JSON.stringify({quality:high?'high':'low',range,aa,scale}))} catch {}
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

export function sizeFor(high,scale,limit=Infinity) {
  const w=Math.max(1,innerWidth), h=Math.max(1,innerHeight)
  const area=w*h, automatic=scale==='auto'
  const normal=high ? Math.min(2.5,Math.max(devicePixelRatio,area>5000000 ? 1 : 1.25)) : 1
  const requested=automatic ? normal : devicePixelRatio*Number(scale)/100
  // Apply the same cap to saved overrides and the preview. Rotating the
  // screen or switching presets must not allocate a native 3x canvas.
  const budget=mobile ? 655360 : automatic && !high ? 2457600 : 8294400
  const ratio=Math.min(requested,Math.sqrt(budget/area),limit/Math.max(w,h))
  return {width:Math.max(2,Math.floor(w*ratio)),height:Math.max(2,Math.floor(h*ratio)),
    limited:!automatic && ratio<requested-1e-6}
}

export function displayInputs(aa,scale,size,onChange) {
  for (const [value,label] of Object.entries(modes)) aa.add(new Option(label,value))
  for (const value of scales)
    scale.add(new Option(value==='auto'?'自动':value==='100'?'100% · 原生':value+'%',value))
  aa.onchange=scale.onchange=()=>onChange(aa.value,scale.value)
  return (settings,actual)=>{
    const {width,height,limited}=actual??sizeFor(settings.high,settings.scale)
    const active=actual?.aa??displayMode(settings.aa,settings.high,true,settings.features?.post)
    aa.value=settings.aa
    scale.value=settings.scale
    const text=active==='off'?'无抗锯齿':modes[active]
    size.textContent=width+' × '+height+(limited?'（已达上限）':'')+'  ·  '+text
    size.title=limited?'已达到像素预算或显卡尺寸上限':'实际渲染分辨率与抗锯齿模式'
    const hint=aa.closest('.display').querySelector('.fallback')
    hint.hidden=settings.aa==='auto'||settings.aa===active
    hint.textContent=hint.hidden?'':(!settings.high && settings.aa.startsWith('taa') ?
      'TAA 需精细画质，当前使用 '+text : settings.features?.post===false && settings.aa.startsWith('taa') ?
      'TAA 需开启高级后期，当前使用 '+text : '当前设备使用 '+text)
  }
}
