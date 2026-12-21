// iPadOS can request desktop pages and identify itself as a Mac. Touch
// support alone would also select Android and convertible PCs.
const device = globalThis.navigator
export const mobile = !!device && (/iPhone|iPad|iPod/.test(device.userAgent) ||
  (device.maxTouchPoints > 1 && /Mac/.test(device.platform)))

// Keep a single checkpoint only when the user asks to retry a lost context.
// A fresh page can discard the old scene without changing saved preferences.
const key='ubc-walk.retry.v1'
export function retryAt(place,light,view,fullBake,baked) {
  const pose=view && {x:view.position.x,z:view.position.z,yaw:view.yaw,pitch:view.pitch,
    landing:view.museum ? view.position.y : undefined}
  try { sessionStorage.setItem(key,JSON.stringify({place,light,pose,fullBake,baked})) } catch {}
  location.reload()
}

export function recovery() {
  if (!mobile) return
  try {
    const value=sessionStorage.getItem(key)
    if (!value) return
    sessionStorage.removeItem(key)
    // A tab opened before the night preset stored the evening as a boolean.
    const {place,gold,light=gold?'gold':'sun',pose,fullBake=false,baked}=JSON.parse(value)
    if (typeof fullBake!=='boolean' || (baked!==undefined && typeof baked!=='boolean')) return
    if (!['sun','gold','night'].includes(light)) return
    if (pose && ![pose.x,pose.z,pose.yaw,pose.pitch].every(Number.isFinite)) return
    if (pose?.landing!==undefined && !Number.isFinite(pose.landing)) return
    return {place,light,pose,fullBake,baked,high:false,aa:'off',scale:'auto',range:'standard'}
  } catch {}
}
