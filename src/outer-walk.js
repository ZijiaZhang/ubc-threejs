// What stops a visitor on the outer map: outlines of houses, and hedges,
// walls and porches as rows of public/outer/walk.bin.
import { outerOn, outerIndex, outerLoad } from './outer-files.js'
import { outlineRings } from './outer-codec.js'
import { decodeWalk } from './shore-codec.js'
import { shoreWalk } from './shore-walk.js'

const PATIENCE=8000
const later=time=>new Promise(resolve=>setTimeout(resolve,time))

// Asked for together with places.json, because the first landing needs it.
// Gives a list that is empty at first when the file is late or lost, and
// calls listen() once the houses are known after all.
export async function outerSolid() {
  const solid={outlines:[],listen(){}}
  async function read() {
    const index=await outerIndex()
    if (!index) return
    solid.outlines=outlineRings(index).map(ring=>({polygons:[ring]}))
  }
  function again(error) {
    console.warn('The houses of the outer map stop nobody yet',error)
    setTimeout(()=>read().then(()=>solid.listen(solid.outlines)).catch(again),10000)
  }
  let late=true
  const job=read().then(()=>{if (!late) solid.listen(solid.outlines)}).catch(again)
  await Promise.race([job,later(PATIENCE)])
  late=false
  return solid
}

// An old link may end inside a house that was not there before, deeper than
// the walker looks for a free spot. Move it to the nearest path or road.
export function besideHouses(place,{paths,roads},walls,outlines) {
  const {x,z}=place
  if (!walls(x,z) || !outlines.some(({polygons:[ring]})=>within(ring,x,z))) return place
  let best=Infinity, spot
  for (const line of [...paths,...roads]) for (let k=1;k<line.length;k++) {
    const [a,b]=line[k-1], u=line[k][0]-a, v=line[k][1]-b
    const t=Math.min(1,Math.max(0,((x-a)*u+(z-b)*v)/(u*u+v*v || 1)))
    const p=a+t*u, q=b+t*v, d=Math.hypot(x-p,z-q)
    if (d<best && !walls(p,q,1)) {
      best=d
      spot={x:p,z:q}
    }
  }
  return spot ? {...place,...spot,landing:undefined} : place
}
function within(ring,x,z) {
  let hit=false, [a,b]=ring.at(-1)
  for (const [c,d] of ring) {
    if ((b>z)!==(d>z) && x<a+(z-b)*(c-a)/(d-b)) hit=!hit
    a=c
    b=d
  }
  return hit
}

// An own set of rows, so that ?shore=off does not open the hedges.
export function outerWalk() {
  const walk=shoreWalk()
  let asked=false
  return {
    ...walk,
    async load(files) {
      if (asked || !files['walk.bin']) return
      asked=true
      try {walk.add(decodeWalk(await outerLoad('walk.bin',0)))}
      catch (error) {
        asked=false
        throw error
      }
    },
  }
}
