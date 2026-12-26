// Walking inside the ground floors of rooms.js. The data comes from
// GroundRooms.py in the building's own frame: u along the front, v to the
// north, heights above the finished floor.
const step=.36, stature=1.75

function crosses(points,u,v,r) {
  // Is a disk clear of a convex or concave outline?
  let hit=false
  let [a,b]=points.at(-1)
  for (const [c,d] of points) {
    if ((b>v)!==(d>v) && u<a+(v-b)*(c-a)/(d-b)) hit=!hit
    const x=c-a, y=d-b, t=Math.max(0,Math.min(1,((u-a)*x+(v-b)*y)/(x*x+y*y || 1)))
    if ((u-a-x*t)**2+(v-b-y*t)**2<r*r) return true
    a=c; b=d
  }
  return hit
}
const within=([u0,v0,u1,v1],u,v,r)=>u>u0+r && u<u1-r && v>v0+r && v<v1-r
// How far a point lies inside an outline, negative outside
function depth(points,u,v) {
  let near=Infinity, hit=false
  let [a,b]=points.at(-1)
  for (const [c,d] of points) {
    if ((b>v)!==(d>v) && u<a+(v-b)*(c-a)/(d-b)) hit=!hit
    const x=c-a, y=d-b, t=Math.max(0,Math.min(1,((u-a)*x+(v-b)*y)/(x*x+y*y || 1)))
    near=Math.min(near,Math.hypot(u-a-x*t,v-b-y*t))
    a=c; b=d
  }
  return hit ? near : -near
}
// A zone is a rectangle along the axes or an outline.
const holds=(zone,u,v,r)=>Array.isArray(zone[0]) ? depth(zone,u,v)>r : within(zone,u,v,r)

// A passage through the shell: four numbers on the ground floor, or an object
// with a turned rectangle that one walks along its x, on any level.
function passage(door) {
  if (Array.isArray(door)) return {at:(u,v)=>within(door,u,v,0),z:0,
    free:(u,v,r)=>within([door[0]-9,door[1],door[2]+9,door[3]],u,v,r) || within([door[0],door[1]-9,door[2],door[3]+9],u,v,r)}
  const {at:[p,q]=[0,0],turn=0,box:[x0,y0,x1,y1],z=0}=door
  const c=Math.cos(turn*Math.PI/180), s=Math.sin(turn*Math.PI/180)
  const x=(u,v)=>c*(u-p)+s*(v-q), y=(u,v)=>-s*(u-p)+c*(v-q)
  return {z,at:(u,v)=>within([x0,y0,x1,y1],x(u,v),y(u,v),0),free:(u,v,r)=>y(u,v)>y0+r && y(u,v)<y1-r}
}

// The leaves of a double door are passages side by side. They are one way in:
// kept clear of each, a visitor would run into a post that nobody sees. Where
// there is one, it is among the solids.
function wide(doors) {
  const ways=[]
  for (const door of doors) {
    const [x0,y0,x1,y1]=door.box ?? [], place=d=>JSON.stringify([d.at,d.turn,d.z])
    const beside=door.box && ways.find(way=>way.box && place(way)===place(door) && way.box[0]===x0 && way.box[2]===x1 &&
      (Math.abs(way.box[3]-y0)<.15 || Math.abs(y1-way.box[1])<.15))
    if (beside) beside.box=[x0,Math.min(y0,beside.box[1]),x1,Math.max(y1,beside.box[3])]
    else ways.push(Array.isArray(door) ? door : {...door})
  }
  return ways
}

export function decks({origin,walk}) {
  const {turn,solids,decks:floors,zones,top=Infinity}=walk, doors=wide(walk.doors).map(passage)
  const c=Math.cos(turn*Math.PI/180), s=Math.sin(turn*Math.PI/180)
  const cells=new Map(), key=(u,v)=>Math.floor(u)*4096+Math.floor(v)
  const file=(points,row,kind)=>{
    const us=points.map(p=>p[0]), vs=points.map(p=>p[1])
    for (let i=Math.floor(Math.min(...us)-.5);i<=Math.max(...us)+.5;i++)
      for (let j=Math.floor(Math.min(...vs)-.5);j<=Math.max(...vs)+.5;j++) {
        const k=key(i,j)
        if (!cells.has(k)) cells.set(k,{solids:[],floors:[]})
        cells.get(k)[kind].push(row)
      }
  }
  for (const row of solids) file(row[0],row,'solids')
  for (const row of floors) file(row[0],row,'floors')

  // Undefined outside the building, null at an obstacle, or a height.
  return function floor(x,z,previous,radius) {
    const dx=x-origin[0], dz=z-origin[2]
    const u=c*dx-s*dz, v=-s*dx-c*dz
    const from=previous==null ? 0 : previous-origin[1]
    // Someone on a terrace above the room is not in it.
    if (from>top) return
    // Where two passages of one level overlap, as at the open corner of a porch,
    // the side of one is not a wall for who walks through the other.
    let door, free=false
    for (const d of doors) if (d.at(u,v)) {
      const gain=door ? Math.abs(door.z-from)-Math.abs(d.z-from) : 1
      if (gain>.05) { door=d; free=d.free(u,v,radius) }
      else if (gain>-.05) free||=d.free(u,v,radius)
    }
    if (!door && !zones.some(zone=>holds(zone,u,v,-.35))) return
    if (door ? !free : !zones.some(zone=>holds(zone,u,v,radius))) return null
    const cell=cells.get(key(u,v))
    let y=door ? door.z : -Infinity
    for (const [points,h,[a,b]] of cell?.floors ?? []) {
      const top=h+(u-points[0][0])*a+(v-points[0][1])*b
      if (top>y && top<=from+step && crosses(points,u,v,0)) y=top
    }
    if (from-y>step+.2) return null
    // No room to stand under the lower end of a stair.
    for (const [points,h,[a,b]] of cell?.floors ?? []) {
      const top=h+(u-points[0][0])*a+(v-points[0][1])*b
      if (top>y+step && top<y+stature+.3 && crosses(points,u,v,0)) return null
    }
    for (const [points,low,high] of cell?.solids ?? [])
      if (high>y+step && low<y+stature && crosses(points,u,v,radius)) return null
    return origin[1]+y
  }
}
