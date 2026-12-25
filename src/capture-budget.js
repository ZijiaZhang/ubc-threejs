import { mobile } from './device.js'
import { engine } from './gpu-mode.js'
import { note } from './frame-notes.js'

// The iOS tick calls advanceAtlas once per frame. Pace atlas work separately.
// On WebGL, decode and UV writes wait for a steady view. Network transfers
// continue in the background and the last complete maps stay visible.
const waiting=[]
// Leave several frames between steps. WebGPU spends less of them on uploads.
const rest=engine==='webgpu'?25:85
let busy=false, reserved=false, phase='', pages=0, lastFrame='', water=0, glass=0, overlap=0
// For the demo film (film-ready.js work): steps of light pages and glass walls that were run. On a phone
// every unpack, decode, UV write and upload; elsewhere, where the others are not paced, the uploads.
let steps=0
let next=0, checkpoint
let glassMap=false, waterMap=false

export function setReflectionMaps(glazing,basin) {
  glassMap=glazing
  waterMap=basin
}

export function onAtlasStep(callback) {
  checkpoint=callback
}

export function atlasStep(label,run) {
  if (!mobile) {
    const since=performance.now()
    try {return run()} finally {note('light',since)}
  }
  return new Promise((resolve,reject)=>waiting.push({label,run,resolve,reject}))
}
export function reserveAtlas(label) {
  steps++
  if (!mobile) return
  reserved=true
  lastFrame=label
  next=performance.now()+rest
  checkpoint?.()
}
export function advanceAtlas(turning) {
  reserved=false
  if (!mobile || turning || busy || !waiting.length || performance.now()<next) return
  const {label,run,resolve,reject}=waiting.shift()
  reserveAtlas(label)
  busy=true
  async function execute() {
    // For the debug overlay: the part of the step that runs at once.
    const since=performance.now()
    try {
      const result=run()
      note('light',since)
      resolve(await result)
    }
    catch (error) {reject(error)}
    finally {
      busy=false
      reserved=true
      next=performance.now()+rest
    }
  }
  execute()
}
export function holdCapture() {
  return mobile && (busy || reserved || performance.now()<next)
}
export function setAtlasState(label,count) {
  phase=label
  pages=count
}
export function captured(kind) {
  if (holdCapture()) overlap++
  if (kind==='glass') glass++
  else water++
  lastFrame=kind==='glass'?'Glass reflection':'Water reflection'
}
export function renderStats() {
  return {water,glass,glassMap,waterMap,overlap,pages,phase,lastFrame,steps}
}
