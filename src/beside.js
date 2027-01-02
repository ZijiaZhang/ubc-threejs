// Computers: work that would stop the picture goes to two workers, see beside-worker.js.
// beside(kind,what,give) resolves with the result, or is null where there is no worker: then
// the caller does it itself, as on phones. What is in `give` belongs to the worker for good.
import { mobile } from './device.js'
import { fast } from './fast.js'

let works=fast && !mobile && typeof Worker==='function' && !!globalThis.OffscreenCanvas && new URLSearchParams(location.search).get('beside')!=='0'
let next=0
const lanes=[], jobs=new Map()
function lane() {
  const idle=lanes.find(l=>!l.load)
  if (idle) return idle
  if (lanes.length>1) return lanes[0].load<=lanes[1].load ? lanes[0] : lanes[1]
  const made={load:0,worker:new Worker(new URL('./beside-worker.js',import.meta.url),{type:'module'})}
  made.worker.onmessage=({data:{id,done,error}})=>{
    const job=jobs.get(id)
    jobs.delete(id)
    made.load--
    if (error) job.no(Error(error))
    else job.yes(done)
  }
  made.worker.onerror=event=>{
    event.preventDefault?.()
    works=false
    for (const {no} of jobs.values()) no(Error('No worker'))
    jobs.clear()
  }
  lanes.push(made)
  return made
}
export const hasBeside=()=>works
export function beside(kind,what,give=[]) {
  if (!works) return null
  let to
  try {to=lane()} catch {works=false; return null}
  return new Promise((yes,no)=>{
    const id=next++
    jobs.set(id,{yes,no})
    to.load++
    to.worker.postMessage({id,kind,what},give)
  })
}
