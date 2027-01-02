import * as T from 'three'
import { CELL, LEVELS, traceRoom } from './room-trace.js'
import { restoreMesh } from './room-mesh.js'
import { roomGeometry } from './beaty.js'

// The meshes of a ground floor and the traces of use on it (room-trace.js), worked out beside the page.
// For a room that arrives in the walk both took the page a tenth of a second and more, in slices that
// every picture of that time had to wait for.
let worker, count=0
const jobs=new Map()
function beside() {
  if (worker!==undefined) return worker
  try {
    worker=new Worker(new URL('./room-worker.js',import.meta.url),{type:'module'})
    worker.onmessage=({data:{id,error,...answer}})=>{
      const job=jobs.get(id)
      jobs.delete(id)
      if (error) job?.[1](Error(error)); else job?.[0](answer)
    }
    // Then the page does it by itself, as before.
    worker.onerror=e=>{
      e.preventDefault?.()
      worker=null
      for (const [,no] of jobs.values()) no(Error(e.message || 'The worker of the rooms stopped'))
      jobs.clear()
    }
  } catch {worker=null}
  return worker
}
const ask=(message,transfer)=>new Promise((yes,no)=>{const id=++count;jobs.set(id,[yes,no]);worker.postMessage({id,...message},transfer)})

export function roomTraces(index,floor) {
  const trace=traceRoom(index,floor), {u0,v0,m,n,levels}=trace, room=beside() ? ++count : 0
  if (room) worker.postMessage({room,open:{origin:index.origin,walk:index.walk}})
  const map=new T.DataArrayTexture(new Uint8Array(2*m*n*Math.max(1,levels.length)),m,n,Math.max(1,levels.length))
  map.format=T.RGFormat
  map.unpackAlignment=1
  map.magFilter=map.minFilter=T.LinearFilter
  const uniforms={roomUse:{value:map},roomPaths:{value:new T.Vector4(u0,v0,1/(m*CELL),1/(n*CELL))},
    roomLevels:{value:new T.Vector4(...Array.from({length:LEVELS},(_,i)=>levels[i] ?? 1e3))}}
  return {uniforms,
    // A mesh of the room with its traces. The bytes of the file are gone afterwards.
    async geometry(record,packet,units,side) {
      if (room && worker) return roomGeometry(record,(await ask({room,mesh:{record,packet,units,side}},[packet])).made)
      const made=restoreMesh(record,packet,units,side)
      await trace.mark(made)
      return roomGeometry(record,made)
    },
    async finish() {
      map.image.data=room && worker ? (await ask({room,finish:true})).data : await trace.finish()
      map.needsUpdate=true
    },
    close() {if (room) worker?.postMessage({room,close:true})}}
}
