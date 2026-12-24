// Plants the campus had on the shore and on the outer map before those were
// made. The woods replace some and the others stand on the new ground (woods/old.bin).
import { outerIndex, outerLoad, outerOn } from './outer-files.js'
import { shoreIndex, shoreLoad, shoreOn } from './shore-files.js'

const OLD=0x314f4853, AWAY=1e6
// The campus trees wait for this list. A lost answer must not hold up the start.
const PATIENCE=30000

// A function (ids, roots, first) to call after restoreRows. ids are the row
// numbers it returned, first the row where a compact table begins.
export async function oldPlants() {
  const none=()=>{}
  if (!shoreOn && !outerOn) return none
  try {
    const list=async(index,load)=>Promise.all(((await index())?.woods?.old ?? []).map(f=>load(f,0)))
    const lists=(await Promise.race([Promise.all([list(shoreIndex,shoreLoad),list(outerIndex,outerLoad)]),new Promise((_,no)=>setTimeout(()=>no(Error('No answer in time')),PATIENCE))])).flat()
    if (!lists.length) return none
    const change=new Map()
    for (const buffer of lists) {
      const view=new DataView(buffer), n=view.getUint32(4,true), b=new Uint8Array(buffer,16)
      if (view.getUint32(0,true)!==OLD) throw Error('Not a list of old plants')
      for (let i=0,id=0;i<n;i++) {
        id=id+(b[i]|b[n+i]<<8|b[2*n+i]<<16|b[3*n+i]<<24)>>>0
        change.set(id,(b[4*n+i]|b[5*n+i]<<8)<<16>>16)
      }
    }
    return (ids,roots,first)=>{
      for (let i=0;i<ids.length;i++) {
        const to=change.get(ids[i])
        if (to===undefined) continue
        const at=3*(first==null ? ids[i] : first+i)
        // Far outside every cell, so it is neither drawn nor in the way.
        if (to===-32768) roots[at]=roots[at+2]=AWAY
        else roots[at+1]=to*.005
      }
    }
  } catch (error) {
    console.warn('The old plants stay where they were',error)
    return none
  }
}
