import { mobile } from './device.js'
import { engine, gpuMode } from './gpu-mode.js'

// A draft can switch renderers without losing the other backend's choices.
// The post effects are opt-in on iOS and opt-out on desktop. Exposure costs a
// single pixel per frame, and shade at sunset is almost black without it.
export const featureDefaults={
  facades:true, fittings:true, paverEdges:true, textures:true,
  plants:true, grass:true, groundLight:true, atlas:true,
  shadows:true, glass:true, water:true, post:true,
  farShadows:true, volume:true, prewarm:true,
  fog:!mobile, bloom:!mobile, ao:!mobile, exposure:!mobile || gpuMode,
}
const postEffects=['fog','bloom','ao','exposure']
export const standard=(name,renderer)=>name==='exposure' ? !mobile || renderer!=='original' : featureDefaults[name]
// With two defaults, phones also keep two exposure settings. off= holds the one
// of the GPU renderers and on= that of the original. Settings carry the one not
// in use as otherExposure.
export function adaptFeatures(settings,from,to) {
  if (!mobile || (from==='original')===(to==='original')) return settings
  return {...settings,exposure:settings.otherExposure,otherExposure:settings.exposure}
}
export function featureVisible(name,renderer=engine) {
  if (name==='volume' || name==='prewarm') return renderer==='webgpu'
  if (name==='farShadows') return renderer!=='original'
  if (postEffects.includes(name)) return name==='exposure' || mobile || renderer!=='original'
  return name!=='post' || !mobile
}
export function originalFeatures(settings) {
  return Object.fromEntries(Object.entries(settings).filter(([name])=>featureVisible(name,'original')))
}
export const features={...featureDefaults}
const names=Object.keys(featureDefaults).filter(key=>!mobile || key!=='post')
const details=names.filter(name=>featureDefaults[name])
export const effects=[...postEffects,'farShadows','volume'].filter(name=>featureVisible(name))
export function needsFeatureReload(next) {
  return details.some(name=>featureVisible(name) && !effects.includes(name) && next[name]!==features[name])
}
const preference='ubc-walk.details.v1'
const effectsKey='ubc-walk.effects.v1'
const reflectionKey='ubc-walk.reflection.v1'

// Glass and water can be enabled independently of how their images are made.
export let bakedReflections=mobile

export function reflectionSetting(params) {
  const value=params.get('reflection')
  if (value==='baked' || value==='live') return value
  let saved
  try {saved=localStorage.getItem(reflectionKey)} catch {}
  return saved==='baked' || saved==='live' ? saved : mobile?'baked':'live'
}

export function setReflection(mode) {
  bakedReflections=mode==='baked'
}

export function saveReflection(mode) {
  try {localStorage.setItem(reflectionKey,mode)} catch {}
}

export function featureSettings(params) {
  let off=params.get('off'), on=params.get('on')
  // A legacy off= link describes the original defaults. Never inherit
  // experimental effects on top of an explicit resource budget.
  if (off===null) {
    try {
      off=localStorage.getItem(preference)
      if (mobile && on===null) on=localStorage.getItem(effectsKey)
    } catch {}
  }
  const disabledNames=new Set(off?.split(',')), enabledNames=new Set(on?.split(','))
  const settings=Object.fromEntries(names.map(name=>[name,featureDefaults[name] ? !disabledNames.has(name) : enabledNames.has(name)]))
  if (mobile) settings.otherExposure=gpuMode ? enabledNames.has('exposure') : !disabledNames.has('exposure')
  return settings
}

export function disabled(settings,renderer=engine) {
  return names.filter(name=>standard(name,renderer) && settings[name]===false)
}

export function enabledEffects(settings) {
  return mobile ? postEffects.filter(name=>settings[name]===true) : []
}
// The on= list holds the effects that iOS leaves off by default. Every
// default-on feature travels through off=, even when it can change live.
export function optedIn(settings,renderer=engine) {
  return enabledEffects(settings).filter(name=>!standard(name,renderer))
}

// The same lists as text, for links and storage, with both exposure settings.
export function featureLists(settings,renderer=engine) {
  const off=disabled(settings,renderer), on=optedIn(settings,renderer)
  if (mobile && renderer==='original' && settings.otherExposure===false) off.push('exposure')
  if (mobile && renderer!=='original' && settings.otherExposure) on.push('exposure')
  return {off:off.join(','),on:on.join(',')}
}

function saveMobileEffects(settings,renderer) {
  try {localStorage.setItem(effectsKey,featureLists(settings,renderer).on)} catch {}
}

export function saveEffects(settings) {
  if (mobile) return saveMobileEffects(settings)
  // Original only exposes a subset of the comparison renderers' settings.
  // Persist live switches without overwriting hidden preferences.
  const saved=featureSettings(new URLSearchParams())
  for (const name of effects) saved[name]=settings[name]
  saveFeatures(saved)
}

export function saveFeatures(settings,renderer) {
  try {localStorage.setItem(preference,featureLists(settings,renderer).off)} catch {}
  if (mobile) saveMobileEffects(settings,renderer)
}
