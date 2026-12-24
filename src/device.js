// iPadOS can request desktop pages and identify itself as a Mac. Android does
// the same as a Linux PC, but its first pointer is still a finger, which no
// touchscreen PC has. A Chromebook runs Android apps yet browses like a PC.
const device = globalThis.navigator, agent = device?.userAgent ?? ''
const touch = (device?.maxTouchPoints ?? 0) > 1
export const android = /Android/.test(agent) || touch && /Linux/.test(device.platform) &&
  !/CrOS/.test(agent) && matchMedia('(pointer:coarse)').matches
// Everything with the memory and the graphics chip of a phone or a tablet
export const mobile = android || /iPhone|iPad|iPod/.test(agent) || touch && /Mac/.test(device.platform)

// Keep a single checkpoint only when the user asks to retry a lost context.
// A fresh page can discard the old scene without changing saved preferences.
const key='ubc-walk.retry.v1'
export function retryAt(place,light,view,baked) {
  const pose=view && {x:view.position.x,z:view.position.z,yaw:view.yaw,pitch:view.pitch,
    landing:view.indoors ? view.position.y : undefined}
  try { sessionStorage.setItem(key,JSON.stringify({place,light,pose,baked})) } catch {}
  location.reload()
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
    if (!['sun','gold','night'].includes(light)) return
    if (pose && ![pose.x,pose.z,pose.yaw,pose.pitch].every(Number.isFinite)) return
    if (pose?.landing!==undefined && !Number.isFinite(pose.landing)) return
    return {place,light,pose,baked,high:false,aa:'off',scale:'auto',shadow:'auto',range:'standard'}
  } catch {}
}
