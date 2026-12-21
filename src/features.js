import { mobile } from './device.js'

// These options change which resources and shaders exist. The renderer
// reads them only after the menu has committed the selection at launch.
export const features={
  facades:true, fittings:true, paverEdges:true, textures:true,
  plants:true, grass:true, groundLight:true, atlas:true,
  shadows:true, glass:true, water:true, post:true,
}
const names=Object.keys(features).filter(key=>!mobile || key!=='post')
const preference='ubc-walk.details.v1'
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
  let value=params.get('off')
  if (value===null) {
    try { value=localStorage.getItem(preference) } catch {}
  }
  const off=new Set(value?.split(','))
  return Object.fromEntries(names.map(name=>[name,!off.has(name)]))
}

export function disabled(settings) {
  return names.filter(name=>settings[name]===false)
}

export function saveFeatures(settings) {
  try {localStorage.setItem(preference,disabled(settings).join(','))} catch {}
}
