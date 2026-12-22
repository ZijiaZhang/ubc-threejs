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

export function decks({origin,walk}) {
  const {turn,solids,decks:floors,zones,doors}=walk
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
    const door=doors.find(d=>within(d,u,v,0))
    if (!door && !zones.some(zone=>within(zone,u,v,-.35))) return
    if (door ? !(within([door[0]-9,door[1],door[2]+9,door[3]],u,v,radius) || within([door[0],door[1]-9,door[2],door[3]+9],u,v,radius))
      : !zones.some(zone=>within(zone,u,v,radius))) return null
    const cell=cells.get(key(u,v))
    const from=previous==null ? 0 : previous-origin[1]
    let y=door ? 0 : -Infinity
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
