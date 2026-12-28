// Bytes ahead of the demo film's camera. Film only: on a walk the list is
// empty, nothing is fetched and taken() answers "nothing" at once.
//
// A phone keeps unpacked only what the present view needs, so nothing of the
// next place can be made ready while the camera is still at the last one. The
// packed files can be had, though. While the film's camera rests at the
// fountain, one transfer of its own fetches the files the walk will ask for
// further along the rail (props.js along()), in that order, and keeps them as
// they came. When the walk asks for one (assets.js load()), it gets it from
// here without the line. No allowance of the walk is touched: at most LIMIT
// bytes wait here, a file leaves when it is asked for, and all of them leave
// when the film says so.
const LIMIT=10*1024*1024
const PATIENCE=30000               // ms for one file; a transfer that hangs must not stop the rest
const store=new Map(), flying=new Map()
let list=[], held=0, on=false, busy=0, lanes=1

// urls: what to fetch, nearest in time first. Nothing: stop and forget.
// side: how many transfers go side by side. The film through the houses, made
// for computers, has more than one.
export function fetchAhead(urls,side=1) {
  on=!!urls
  lanes=side
  list=on ? urls.filter(url=>!store.has(url) && !flying.has(url)) : []
  if (!on) {
    store.clear()
    held=0
  }
  for (let i=busy;i<lanes;i++) pump()
}
async function pump() {
  if (busy>=lanes) return
  busy++
  while (list.length && held<LIMIT) {
    const url=list.shift()
    const task=fetch(url,{priority:'low',signal:AbortSignal.timeout?.(PATIENCE)})
      .then(response=>response.ok ? response.arrayBuffer() : null).catch(()=>null)
    flying.set(url,task)
    const data=await task
    // Not ours any more when the walk asked meanwhile: taken() handed the transfer itself on.
    if (flying.get(url)!==task) continue
    flying.delete(url)
    if (data && on) {
      store.set(url,data)
      held+=data.byteLength
    }
  }
  busy--
}

// For assets.js: the file of this address as an answer, or a promise of it
// while it is on its way here, or nothing.
export function taken(url) {
  const data=store.get(url)
  if (data) {
    store.delete(url)
    held-=data.byteLength
    pump()
    return new Response(data)
  }
  const task=flying.get(url)
  if (task) {
    flying.delete(url)
    return task.then(data=>data && new Response(data))
  }
  // The walk fetches it itself now.
  const i=list.indexOf(url)
  if (i>=0) list.splice(i,1)
  return null
}
export const aheadStats=()=>({waiting:list.length,files:store.size,bytes:held})
