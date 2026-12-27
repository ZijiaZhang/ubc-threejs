// Finds triangles of a street tile again in a later state of it.
//
// The lists of what goes out of the tiles count the triangles of one commit. Since then others may have cut
// ground out of a tile: some triangles are gone and the rest has other numbers, or they are still there and
// shrunk to nothing. So a triangle is known by the places of its three corners, on the 1/8192 m grid of the tiles.
const grid=v=>Math.round(v*8192)
export const corner=(p,i)=>grid(p[3*i])+','+grid(p[3*i+1])+','+grid(p[3*i+2])
// In whatever order they are.
export const name=(p,a,b,c)=>[corner(p,a),corner(p,b),corner(p,c)].sort().join(' ')
export const area=({position:p,index:q},f)=>{
  const [a,b,c]=[3*q[3*f],3*q[3*f+1],3*q[3*f+2]], u=[0,1,2].map(k=>p[b+k]-p[a+k]), v=[0,1,2].map(k=>p[c+k]-p[a+k])
  return Math.hypot(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0])/2
}
export const named=({position,index},f)=>name(position,index[3*f],index[3*f+1],index[3*f+2])
// What tells two triangles in the same place apart: colour, finish and normal of the corners.
const look=({finish:f,normal:q,index},t)=>[0,1,2].map(k=>{
  const v=index[3*t+k]
  return f.subarray(4*v,4*v+4).join()+'/'+q.subarray(3*v,3*v+3).join()
}).sort().join(' ')
function byName(tile,skip) {
  const map=new Map()
  for (let f=0;3*f<tile.m;f++) {
    if (skip?.has(f)) continue
    const key=named(tile,f), list=map.get(key)
    if (list) list.push(f)
    else map.set(key,[f])
  }
  return map
}
const same=(a,b)=>a.length===b.length && a.every((v,i)=>v===b[i])

// was, now: tiles as pack.mjs reads them ({n,m,position,finish,normal,index}). was: null for a tile that was not there.
export function finder(was,now) {
  if (was && (was===now || was.n===now.n && was.m===now.m && same(was.index,now.index) && same(was.position,now.position))) return {at:f=>f,fate:()=>'gone',fresh:()=>new Map()}
  const there=byName(now), old=was ? byName(was) : new Map(), to=new Map(), known=new Set()
  for (const [key,list] of old) {
    const rest=[...there.get(key) ?? []]
    if (!rest.length) continue
    const pair=(f,k)=>{
      const g=rest.splice(k,1)[0]
      to.set(f,g)
      known.add(g)
    }
    if (list.length===1 && rest.length===1) {
      pair(list[0],0)
      continue
    }
    // Several in one place: first those that look the same, in their order, then what is left.
    const looks=rest.map(g=>look(now,g)), left=[]
    for (const f of list) {
      const k=looks.indexOf(look(was,f))
      if (k<0) {left.push(f);continue}
      looks.splice(k,1)
      pair(f,k)
    }
    for (const f of left) if (rest.length) pair(f,0)
  }
  let sides
  return {
    // The number it has now, or -1.
    at:f=>to.get(f) ?? -1,
    // shrunk: its number is there and has no area; changed: a triangle that was not there before has two of its corners; gone.
    fate(f) {
      if (was.m===now.m && area(now,f)<1e-9) return 'shrunk'
      if (!sides) {
        sides=new Set()
        for (let g=0;3*g<now.m;g++) if (!known.has(g) && area(now,g)>1e-9) {
          const c=[0,1,2].map(k=>corner(now.position,now.index[3*g+k])).sort()
          for (const [a,b] of [[0,1],[0,2],[1,2]]) sides.add(c[a]+' '+c[b])
        }
      }
      const c=[0,1,2].map(k=>corner(was.position,was.index[3*f+k])).sort()
      return [[0,1],[0,2],[1,2]].some(([a,b])=>sides.has(c[a]+' '+c[b])) ? 'changed' : 'gone'
    },
    // The triangles that were not there before, by name: some may have come from another tile.
    fresh:()=>byName(now,known)
  }
}
