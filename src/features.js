import { mobile } from './device.js'

// The post effects are opt-in on iOS and opt-out on desktop. Exposure costs a
// single pixel per frame, and shade at sunset is almost black without it.
export const featureDefaults={
  facades:true, fittings:true, paverEdges:true, textures:true,
  plants:true, grass:true, groundLight:true, atlas:true,
  shadows:true, glass:true, water:true, post:true,
  farShadows:true, volume:true, prewarm:true, haze:true,
  fog:!mobile, bloom:!mobile, ao:!mobile, exposure:true,
}
const postEffects=['fog','bloom','ao','exposure']
export const standard=name=>featureDefaults[name]
export function featureVisible(name) {
  return name!=='post' || !mobile
}
export const features={...featureDefaults}
const names=Object.keys(featureDefaults).filter(key=>!mobile || key!=='post')
const details=names.filter(name=>featureDefaults[name])
export const effects=[...postEffects,'farShadows','volume','haze'].filter(name=>featureVisible(name))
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
  return settings
}

export function disabled(settings) {
  return names.filter(name=>standard(name) && settings[name]===false)
}

export function enabledEffects(settings) {
  return mobile ? postEffects.filter(name=>settings[name]===true) : []
}
// The on= list holds the effects that iOS leaves off by default. Every
// default-on feature travels through off=, even when it can change live.
export function optedIn(settings) {
  return enabledEffects(settings).filter(name=>!standard(name))
}

// The same lists as text, for links and storage.
export function featureLists(settings) {
  return {off:disabled(settings).join(','),on:optedIn(settings).join(',')}
}

function saveMobileEffects(settings) {
  try {localStorage.setItem(effectsKey,featureLists(settings).on)} catch {}
}

export function saveFeatures(settings) {
  try {localStorage.setItem(preference,featureLists(settings).off)} catch {}
  if (mobile) saveMobileEffects(settings)
}
