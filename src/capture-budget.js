import { mobile } from './device.js'

// The iOS tick calls advanceAtlas after the previous GPU fence signals.
// Network requests never take a frame slot. Decode, mesh replacement and
// texture upload each get a turn before another reflection can start.
const waiting=[]
let busy=false, reserved=false, phase='', pages=0, lastFrame='', water=0, glass=0, overlap=0
let next=0, checkpoint

export function onAtlasStep(callback) {
  checkpoint=callback
}

export function atlasStep(label,run) {
  if (!mobile) return run()
  return new Promise((resolve,reject)=>waiting.push({label,run,resolve,reject}))
}
export function reserveAtlas(label) {
  if (!mobile) return
  reserved=true
  lastFrame=label
  next=performance.now()+85
  checkpoint?.()
}
export function advanceAtlas() {
  reserved=false
  if (!mobile || busy || !waiting.length || performance.now()<next) return
  const {label,run,resolve,reject}=waiting.shift()
  reserveAtlas(label)
  busy=true
  async function execute() {
    try {resolve(await run())}
    catch (error) {reject(error)}
    finally {
      busy=false
      reserved=true
      next=performance.now()+85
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
  lastFrame=kind==='glass'?'玻璃反射':'水面倒影'
}
export function renderStats() {
  return {water,glass,overlap,pages,phase,lastFrame}
}
