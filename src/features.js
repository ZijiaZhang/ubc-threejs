import { mobile } from './device.js'

// World details are fixed at launch. Optional mobile post effects can also
// be changed while walking, without rebuilding the world or reloading it.
export const featureDefaults={
  facades:true, fittings:true, paverEdges:true, textures:true,
  plants:true, grass:true, groundLight:true, atlas:true,
  shadows:true, glass:true, water:true, post:true,
  ...(mobile && {fog:false, bloom:false, ao:false, exposure:false}),
}
export const features={...featureDefaults}
const names=Object.keys(featureDefaults).filter(key=>!mobile || key!=='post')
const details=names.filter(name=>featureDefaults[name])
export const effects=names.filter(name=>!featureDefaults[name])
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
  return Object.fromEntries(names.map(name=>[name,featureDefaults[name] ? !disabledNames.has(name) : enabledNames.has(name)]))
}

export function disabled(settings) {
  return details.filter(name=>settings[name]===false)
}

export function enabledEffects(settings) {
  return effects.filter(name=>settings[name]===true)
}

export function saveEffects(settings) {
  if (mobile) try {localStorage.setItem(effectsKey,enabledEffects(settings).join(','))} catch {}
}

export function saveFeatures(settings) {
  try {localStorage.setItem(preference,disabled(settings).join(','))} catch {}
  saveEffects(settings)
}
