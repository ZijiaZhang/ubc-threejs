// Stairs, decks, logs, stones and rails of the shore as things to walk on or
// around. The rows come from public/shore/*/walk.bin, see section 3.3 of the plan.
import { TILE } from './shore-codec.js'

const SIDE=32, CELL=TILE/SIDE
const RADIUS=.26, UP=.36, DOWN=.54, HEAD=1.72
// Loose wood up to the knee and not thicker than a thigh: a leg goes over it.
const KNEE=.62, THIGH=.26
const POST=0, LOG=1, BLOCK=2, RAMP=3
export const FLOORS=['wood','gravel','stone','sand']
const key=(i,j)=>(i+512)*1024+j+512

// sets: decoded SHW1 files, with loose=true for driftwood. Each tile gets its own fine grid at the first step
// into it, so a file of thousands of stones costs nothing before.
export function shoreWalk(sets=[]) {
  const tiles=new Map()
  function add(set) {
    for (const tile of set.tiles) {
      const id=key(tile.i,tile.j)
      if (!tiles.has(id)) tiles.set(id,[])
      tiles.get(id).push({set,tile,cells:null})
    }
  }
  sets.forEach(add)

  function grid(entry) {
    const {set,tile}=entry, lists=new Map()
    for (let row=tile.first;row<tile.first+tile.count;row++) {
      const l=6*row, r=set.r[row]+RADIUS+.02, post=set.type[row]===POST
      const xa=set.line[l]-tile.i*TILE, za=set.line[l+1]-tile.j*TILE
      const xb=post ? xa : set.line[l+3]-tile.i*TILE, zb=post ? za : set.line[l+4]-tile.j*TILE
      const dx=xb-xa, dz=zb-za, length=Math.hypot(dx,dz)
      const u1=Math.min(SIDE-1,Math.floor((Math.max(xa,xb)+r)/CELL)), v1=Math.min(SIDE-1,Math.floor((Math.max(za,zb)+r)/CELL))
      for (let u=Math.max(0,Math.floor((Math.min(xa,xb)-r)/CELL));u<=u1;u++)
        for (let v=Math.max(0,Math.floor((Math.min(za,zb)-r)/CELL));v<=v1;v++) {
          // A long slanted log crosses few cells of its bounding box.
          if (length>CELL && Math.abs(((u+.5)*CELL-xa)*dz-((v+.5)*CELL-za)*dx)/length>r+CELL*.71) continue
          const cell=u+SIDE*v
          if (!lists.has(cell)) lists.set(cell,[])
          lists.get(cell).push(row)
        }
    }
    entry.cells=new Map([...lists].map(([cell,rows])=>[cell,Uint32Array.from(rows)]))
  }
  // All rows that may touch a walker at x, z.
  function each(x,z,visit) {
    const i=Math.floor(x/TILE), j=Math.floor(z/TILE), entries=tiles.get(key(i,j))
    if (!entries) return
    const cell=Math.floor((x-i*TILE)/CELL)+SIDE*Math.floor((z-j*TILE)/CELL)
    for (const entry of entries) {
      if (!entry.cells) grid(entry)
      const rows=entry.cells.get(cell)
      if (rows) for (const row of rows) if (visit(entry.set,row)===true) return true
    }
    return false
  }

  // Place along the line (0 to 1, not clamped), distance to the side and height.
  const at={t:0,off:0,past:0,y:0}
  function along(set,row,x,z) {
    const l=6*row, a=set.line
    const dx=a[l+3]-a[l], dz=a[l+4]-a[l+1], size=dx*dx+dz*dz
    const px=x-a[l], pz=z-a[l+1]
    const t=size>1e-6 ? (px*dx+pz*dz)/size : 0
    const length=Math.sqrt(size)
    at.t=Math.min(1,Math.max(0,t))
    at.past=size>1e-6 ? Math.max(0,-t,t-1)*length : Math.hypot(px,pz)
    at.off=size>1e-6 ? Math.abs(px*dz-pz*dx)/length : 0
    at.y=a[l+2]+at.t*(a[l+5]-a[l+2])
    return at
  }
  // Height of the walkable top of a row over x, z, or nothing.
  function top(set,row,x,z) {
    const type=set.type[row]
    if (type===POST) return
    const {off,past,y}=along(set,row,x,z), r=set.r[row]
    if (type===RAMP) return off<=r && past<=.06 ? y : undefined
    if (type===BLOCK) return off<=r && past<=.02 ? y+set.h[row] : undefined
    // A shoe is wider than a point: it touches a round log a little earlier.
    const d=Math.max(0,off-.08)
    return d<r && past<=.05 ? y+Math.sqrt(r*r-d*d) : undefined
  }

  // The highest ramp, deck or low log that one step reaches. Without a previous
  // step (a jump on the map) the highest one within three metres of the ground.
  function floor(x,z,base,previous) {
    const start=previous==null, foot=start ? base ?? undefined : previous
    let best
    each(x,z,(set,row)=>{
      const y=top(set,row,x,z)
      if (y===undefined || base!=null && y<base) return
      if (start ? foot!==undefined && y>foot+(set.type[row]===RAMP ? 3 : UP) : y>foot+UP || y<foot-DOWN) return
      if (best===undefined || y>best) best=y
    })
    return best
  }

  // Is this row in the way of a walker whose feet are at y?
  function stops(set,row,x,z,y) {
    const type=set.type[row], r=set.r[row], l=6*row
    if (type===POST) {
      return set.line[l+5]>y+UP && set.line[l+2]<y+HEAD
        && Math.hypot(x-set.line[l],z-set.line[l+1])<r+RADIUS
    }
    const {off,past,y:h}=along(set,row,x,z)
    // Under a deck too low to stand up. Joints between two ramps are free.
    if (type===RAMP) return off<r-.05 && past===0 && h>y+UP && h<y+HEAD
    if (type===BLOCK) {
      if (h+set.h[row]<=y+UP || h>=y+HEAD) return false
      return Math.hypot(Math.max(0,off-r),past)<RADIUS
    }
    if (h+r<=y+(set.loose && r<=THIGH ? KNEE : UP) || h-r>=y+HEAD) return false
    const rise=Math.max(0,y-h), wide=rise<r ? Math.sqrt(r*r-rise*rise) : 0
    return Math.hypot(Math.max(0,off-wide),past)<RADIUS
  }
  // Everything that reaches higher than a step and lower than a head. Whoever
  // touches a thing already, stepping down from it, may move away from it.
  function blocked(x,z,y,from) {
    return each(x,z,(set,row)=>{
      if (!stops(set,row,x,z,y)) return false
      if (!from || !stops(set,row,from.x,from.z,y)) return true
      const now=along(set,row,x,z), there=Math.hypot(now.off,now.past), before=along(set,row,from.x,from.z)
      return there<=Math.hypot(before.off,before.past)+1e-5
    }) ?? false
  }

  // What the foot stands on, if it is one of these things.
  function surface(x,z,y) {
    let found
    each(x,z,(set,row)=>{
      const h=top(set,row,x,z)
      if (h===undefined || Math.abs(h-y)>.04) return
      found=FLOORS[set.floor[row]] ?? 'wood'
      return true
    })
    return found
  }

  // On top of a log or a stone, from which one may jump down.
  function perch(x,z,y) {
    return each(x,z,(set,row)=>set.type[row]!==RAMP && Math.abs((top(set,row,x,z) ?? Infinity)-y)<.04)
  }

  return {add,floor,blocked,surface,perch,tiles}
}
