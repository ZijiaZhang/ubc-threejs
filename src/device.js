// iPadOS can request desktop pages and identify itself as a Mac. Android does
// the same as a Linux PC, but its first pointer is still a finger, which no
// touchscreen PC has. A Chromebook runs Android apps yet browses like a PC.
const device = globalThis.navigator, agent = device?.userAgent ?? ''
const touch = (device?.maxTouchPoints ?? 0) > 1
export const android = /Android/.test(agent) || touch && /Linux/.test(device.platform) &&
  !/CrOS/.test(agent) && matchMedia('(pointer:coarse)').matches
// Everything with the memory and the graphics chip of a phone or a tablet
export const mobile = android || /iPhone|iPad|iPod/.test(agent) || touch && /Mac/.test(device.platform) ||
  new URLSearchParams(globalThis.location?.search).get('phone')==='1'      // for tests on a computer

// Keep a single checkpoint only when the user asks to retry a lost context.
// A fresh page can discard the old scene without changing saved preferences.
const key='ubc-walk.retry.v1'
export function retryAt(place,light,view,baked) {
  const pose=view && {x:view.position.x,z:view.position.z,yaw:view.yaw,pitch:view.pitch,
    landing:view.indoors ? view.position.y : undefined}
  try { sessionStorage.setItem(key,JSON.stringify({place,light,pose,baked})) } catch {}
  // The size of the textures is read before anything else.
  const url=new URL(location)
  url.searchParams.set('textures','auto')
  location.replace(url)
}

export function recovery() {
  if (!mobile) return
  try {
    const value=sessionStorage.getItem(key)
    if (!value) return
    sessionStorage.removeItem(key)
    // A tab opened before the night preset stored the evening as a boolean.
    const {place,gold,light=gold?'gold':'sun',pose,baked}=JSON.parse(value)
    if (baked!==undefined && typeof baked!=='boolean') return
    if (!['sun','gold','night','dawn'].includes(light)) return
    if (pose && ![pose.x,pose.z,pose.yaw,pose.pitch].every(Number.isFinite)) return
    if (pose?.landing!==undefined && !Number.isFinite(pose.landing)) return
    return {place,light,pose,baked,high:false,aa:'off',scale:'auto',pixels:'auto',shadow:'auto',range:'standard',
      lod:'low',reach:'auto',reflection:'baked'}
  } catch {}
}

// iOS closes a page that takes too much memory and loads it again, without any
// event. While a walk in front of the visitor asks for more than we suggest, a
// mark says so. Only a page that was closed like that leaves the mark behind.
const mark='ubc-walk.demanding.v1'
let marked=false
export function markWalk(on=marked) {
  if (!mobile) return
  marked=on
  try {
    if (marked && !document.hidden) localStorage.setItem(mark,'1')
    else localStorage.removeItem(mark)
  } catch {}
}
export function closedWalk() {
  try {return mobile && localStorage.getItem(mark)!==null} catch {return false}
}
export function watchWalk() {
  if (!mobile) return
  document.addEventListener('visibilitychange',()=>markWalk())
  window.addEventListener('pageshow',()=>markWalk())
  window.addEventListener('pagehide',()=>{
    try {localStorage.removeItem(mark)} catch {}
  })
}
