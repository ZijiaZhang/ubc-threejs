import { isEndless, spanOf, setFar, wide } from './far-view.js'
import { mobile } from './device.js'
import { strong } from './power.js'
import { chosen, setChoices } from './choices.js'
import { rough } from './tier.js'

export const lodNames={low:'Low',balanced:'Balanced',high:'High',ultra:'Ultra'}
export const lodParam=value=>typeof value==='string'?value:JSON.stringify(value)
export const lodLabel=value=>typeof value==='string'?lodNames[value]:'Custom'
// "Model distance". Each tier has a near and a far distance for every model.
export const reaches=['auto','near','far']
export const nearby=({reach='auto'})=>reach==='auto' ? mobile : reach==='near'

// Targets are in metres. The last column uses the previous sliders' upper
// bounds. The view distance still limits which cells and mesh tiers exist.
function profile(settings) {
  const {features={},lod}=settings
  const far=wide(settings), endless=isEndless(), near=nearby(settings)
  const legacy=typeof lod==='object' && lod
  const tier=typeof lod==='string' && Object.hasOwn(lodNames,lod)
    ? Object.keys(lodNames).indexOf(lod) : far?2:0
  const rows=[], values={}
  let group
  function level(key,label,min,max,targets,disabled=false,step=1) {
    const raw=Number.isFinite(legacy?.[key])?legacy[key]:targets[tier]??max
    const value=Number((Math.round(Math.max(min,Math.min(max,raw))/step)*step).toFixed(1))
    values[key]=value
    rows.push({group,key,label,value,disabled})
    return value
  }
  const plants=features.plants!==false
  const horizon=spanOf(far,780,580)
  group='Buildings and grounds'
  level('facade','Buildings',34,near?300:far?600:550,near?[44,64,90]:strong?[155,225,300]:[120,150,170],features.facades===false)
  level('museum','Beaty gallery',60,300,[96,128,160])
  const structure=level('structure','Structures',64,510,[226,296,366],false,2)
  const lean=lod==='low' && rough()
  const fittings=level('fittings','Fixtures',36,Math.min(360,structure),[lean?64:120,166,212],false,2)
  level('bevel','Fine details',20,Math.min(240,fittings),[lean?30:64,90,118],features.fittings===false,2)
  values.steps=lean ? 120 : fittings          // fittings of the new steps and rails, see rangeFor in props.js
  values.things=lean ? 64 : values.bevel      // small-things.js scales all its distances with this

  group='Main Mall red oaks'
  const oak=level('oak','Full crown',5,200,near?[11,18,25]:[75,108,142],!plants)
  const mid=level('oakMid','Mid crown',oak+5,400,
    near?[oak*26/9,42,oak*48/21]:[oak*156/75,216,oak*282/142])
  // Computers have no picture of a crown and keep its last mesh to the horizon.
  if (mobile) level('oakFar','Far crown',mid+12,540,near?[oak*68/9,100,oak*100/21]:[540,540,540])
  const wood=level('wood','Branches',0,Math.min(oak-3,near?20:90),near?[0,0,0]:[0,24,58],!plants)
  const distance=mobile?[0,wood,oak,mid,values.oakFar,horizon]:[0,wood,oak,mid,horizon]
  const widths=near?[0,1,2,4,...(mobile?[9]:[]),22]:[0,5,10,18,22,22]
  const fade=distance.map((d,i)=>i===0?0:Math.min(widths[i],(d-distance[i-1])*.45,
    i===distance.length-1?Infinity:(distance[i+1]-distance[i])*.45))
  values.oakProfile={distance,fade}

  group='Other plants and rocks'
  level('tree','Trees',1,far?156:88,near?[38,50,61]:[32,42,52],!plants)
  level('shrub','Shrubs',1,far?56:34,near?[14,19,24]:[12,16,20],!plants)
  level('herb','Herbs',1,far?44:27,near?[9,12,15]:[8,10,13],!plants)
  level('stone','Rocks',1,far?150:95,near?[27,36,45]:[23,30,38])
  level('bed','Flower beds',2,64,near?[14,16,18]:[18,22,26],!plants)
  level('grass','Dense grass',.5,far?20:16,[4.6,5.1,5.6],features.grass===false,.1)
  // Unlimited: what the distance takes away goes on about half as far again, up to what a tile can say (props.js).
  if (endless) {
    values.facade*=1.6
    for (const key of ['structure','fittings','bevel','steps','things']) values[key]=Math.min(500,Math.round(values[key]*(key==='structure' ? 1.5 : 1.7)))
  }
  values.grassScale=values.grass/(far?5.6:4.6)
  return {rows,values}
}

export const lodRows=settings=>profile(settings).rows
export let levels=null
export let lod
export function setLod(settings) {
  setFar(settings.range)
  lod=settings.lod
  levels=profile(settings).values
  setChoices(settings)
  levels.turfDensity=Number(chosen('turf'))
  levels.turfReach=Number(chosen('lawn'))
}

export function readLod(params,saved,settings) {
  const fallback=settings.high?'high':'low'
  let input
  if (params.has('lod')) {
    const raw=params.get('lod')
    if (Object.hasOwn(lodNames,raw)) return raw
    try { input=JSON.parse(raw) } catch {return fallback}
  } else if (!params.has('triangles') && saved?.lod) input=saved.lod
  else {
    // Older saved triangle targets approximate several independent ranges.
    const n=Number(params.get('triangles')??saved?.triangleTarget)
    if (!Number.isFinite(n)||n<=0) return fallback
    const delta=n-(mobile?4:14)
    const detail=Math.max(-1,Math.min(1,delta/(mobile?(delta<0?2:6):10)))
    const far=wide(settings)
    const base=mobile?(far?21:9):(far?142:75)
    const ratio=1+detail*(detail<0 ? .48 : mobile ? .62 : .34)
    const close=1+.55*detail
    input={oak:Math.round(base*ratio),tree:(far?52:32)*close,shrub:(far?20:12)*close,
      herb:(far?13:8)*close,stone:(far?38:23)*close,
      bed:(mobile?(settings.high?16:12):(settings.high?26:18))*(1+.45*detail),
      grass:far?5.6:4.6}
  }
  if (typeof input==='string' && Object.hasOwn(lodNames,input)) return input
  if (!input || typeof input!=='object') return fallback
  // Keep old hand-tuned walks intact until the user selects a named preset.
  const clean={}
  for (const {key,value} of lodRows({...settings,lod:input})) {
    if (Number.isFinite(input[key])) clean[key]=value
  }
  return Object.keys(clean).length?clean:fallback
}
