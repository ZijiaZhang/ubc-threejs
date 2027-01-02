// Beside the page: the meshes of a ground floor from their files, and the traces of use on it. See room-traces.js.
import { decks } from './room-walk.js'
import { restoreMesh } from './room-mesh.js'
import { traceRoom } from './room-trace.js'

const rooms=new Map()
let last=Promise.resolve()
self.onmessage=({data})=>{last=last.then(()=>work(data))}      // one after another: the doors that a mesh has belong to its room
async function work({id,room,open,mesh,finish,close}) {
  if (open) rooms.set(room,traceRoom(open,decks(open)))
  else if (close) rooms.delete(room)
  else try {
    const trace=rooms.get(room)
    if (mesh) {
      const made=restoreMesh(mesh.record,mesh.packet,mesh.units,mesh.side)
      await trace.mark(made)
      self.postMessage({id,made},Object.values(made).map(a=>a?.buffer).filter(Boolean))
    } else if (finish) {
      const data=await trace.finish()
      self.postMessage({id,data},[data.buffer])
    }
  } catch (error) {self.postMessage({id,error:String(error?.message ?? error)})}
}
