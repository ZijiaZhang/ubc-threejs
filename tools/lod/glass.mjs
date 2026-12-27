// Panes one sees through. src/glazing.js and src/buildings.js draw them in groups
// of their own and find them by their place in the index or by their colour.
import {readFileSync} from 'node:fs'
import {pools} from '../../src/building-water.js'
import {markWindows} from '../../src/buildings.js'

const read=name=>JSON.parse(readFileSync(new URL('../../src/'+name,import.meta.url),'utf8'))
const panels=read('open-glazing.json'), finishes=read('window-finishes.json')
const OPEN=1, FIRST=2

// For each near triangle: 0 solid, 1 a panel of open-glazing.json, 2 and more the
// groups of row.glazing in their order. far: 1 for the far version.
export function marked(row,{index,finish,count},far=0) {
  const out=new Uint8Array(count/3), groups=row.glazing ?? [], clear=panels[row.code]
  let limit=out.length-groups.reduce((t,g)=>t+g[1+far],0), at=limit
  groups.forEach((g,i)=>out.fill(FIRST+i,at,at+=g[1+far]))
  if (clear) {
    const colours=new Set(clear.colours.map(hex=>parseInt(hex,16))), ranges=clear.ranges && (far ? row.farPanes ?? clear.ranges[1] : clear.ranges[0])
    for (let t=0;t<limit;t++) {
      const v=4*index[3*t]
      if (finish[v+3]===1 && colours.has(finish[v]<<16|finish[v+1]<<8|finish[v+2])
          && (!ranges || ranges.some(([a,b])=>t>=a && t<b))) out[t]=OPEN
    }
  }
  return out
}

// Finishes that the page looks for keep their exact colour: pools and channel glass.
export function fixed(row) {
  const keys=new Set()
  if (pools[row.uid]) keys.add(pools[row.uid][0])
  if (finishes.channel[row.code]) keys.add(parseInt(finishes.channel[row.code],16))
  return keys
}

// Solid triangles first, then the open panels side by side, then the groups.
export function order(row,mesh) {
  const {index,clear}=mesh, n=clear.length, groups=row.glazing ?? [], lists=Array.from({length:FIRST+groups.length},()=>[])
  for (let t=0;t<n;t++) lists[clear[t]].push(t)
  const out=new Uint32Array(3*n)
  let at=0
  for (const list of lists) for (const t of list) for (let k=0;k<3;k++) out[at++]=index[3*t+k]
  const start=lists[0].length
  return {
    index:out,
    glazing:row.glazing && groups.map(([opacity,count],i)=>[opacity,count,lists[FIRST+i].length]),
    ranges:panels[row.code]?.ranges && [[start,start+lists[OPEN].length]],
  }
}

// The room that src/buildings.js gives to each triangle of a pane, from sill to head.
// f receives the finish with the codes of the rooms.
export function rooms({position,normal,finish,index},clear,origin,f=finish.slice()) {
  const T=index.length/3, solid=[], out=new Uint16Array(T)
  for (let t=0;t<T;t++) if (!clear[t]) solid.push(t)
  const array=new Uint32Array(3*solid.length)
  solid.forEach((t,i)=>array.set([index[3*t],index[3*t+1],index[3*t+2]],3*i))
  markWindows({index:{array,count:array.length},attributes:{position:{array:position,count:position.length/3},
    normal:{array:normal},finish:{array:f}}},origin,array.length)
  solid.forEach((t,i)=>{
    const a=f[4*array[3*i]+3], c=f[4*array[3*i+2]+3]
    if (a>15) out[t]=a*256+c
  })
  return out
}

// The room of each near pane, wherever the far version has glass before or behind it: for
// meshes that do not know which near triangle a pane comes from.
function behind({position:p,index,finish},clear,own) {
  const cells=new Map(), T=index.length/3, at=t=>[0,1,2].map(k=>{const v=3*index[3*t+k]; return [p[v],p[v+1],p[v+2]]})
  const each=(points,wide,visit)=>{
    const lo=[0,1,2].map(k=>Math.floor(Math.min(...points.map(q=>q[k]))-wide)), hi=[0,1,2].map(k=>Math.floor(Math.max(...points.map(q=>q[k]))+wide))
    for (let x=lo[0];x<=hi[0];x++) for (let y=lo[1];y<=hi[1];y++) for (let z=lo[2];z<=hi[2];z++) visit(x+','+y+','+z)
  }
  const normal=([a,b,c])=>{
    const u=[0,1,2].map(k=>b[k]-a[k]), w=[0,1,2].map(k=>c[k]-a[k]), n=[u[1]*w[2]-u[2]*w[1],u[2]*w[0]-u[0]*w[2],u[0]*w[1]-u[1]*w[0]], l=Math.hypot(...n) || 1
    return n.map(x=>x/l)
  }
  const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2], panes=new Map()
  for (let t=0;t<T;t++) if (!clear[t] && finish[4*index[3*t]+3]===1) {
    const points=at(t)
    panes.set(t,{points,n:normal(points)})
    each(points,0,key=>cells.has(key) ? cells.get(key).push(t) : cells.set(key,[t]))
  }
  // The near triangle of glass that lies closest to a point, along the normal.
  const closest=(q,n)=>{
    let best=-1, least=.36
    const seen=new Set()
    each([q],.36,key=>{
      for (const t of cells.get(key) ?? []) if (!seen.has(t)) {
        seen.add(t)
        const {points,n:m}=panes.get(t), turn=dot(n,m), far=Math.abs(dot(m,q)-dot(m,points[0]))
        if (Math.abs(turn)<.97 || far>=least) continue
        const inside=[0,1,2].every(k=>{
          const a=points[k], b=points[(k+1)%3], e=[0,1,2].map(i=>b[i]-a[i]), l=Math.hypot(...e) || 1, d=[0,1,2].map(i=>q[i]-a[i])
          return m[0]*(e[1]*d[2]-e[2]*d[1])+m[1]*(e[2]*d[0]-e[0]*d[2])+m[2]*(e[0]*d[1]-e[1]*d[0])>=-.03*l
        })
        if (inside) {best=t; least=far}
      }
    })
    return best
  }
  // points: the corners of a pane. Undefined where near by there is no glass.
  return points=>{
    const n=normal(points), mid=[0,1,2].map(k=>points.reduce((t,q)=>t+q[k],0)/points.length), votes=new Map()
    for (const q of [mid,...points.map(c=>c.map((x,k)=>.55*x+.45*mid[k])),...points.map(c=>c.map((x,k)=>.85*x+.15*mid[k]))]) {
      const t=closest(q,n)
      if (t>=0) votes.set(own[t],(votes.get(own[t]) ?? 0)+1)
    }
    if (votes.size) return [...votes].reduce((a,b)=>b[1]>a[1] ? b : a)[0]
  }
}

// The far version with every pane in the room it has near by: the light in it
// must not jump when the building changes. Where the page would find another room
// the vertices carry the code of the right one, as markWindows would have written it.
// Returns the mesh and what could not be brought together.
export function furnish(row,near,clear,keys,built,way) {
  const marks=near.finish.slice(), own=rooms(near,clear,row.origin,marks), find=built.hand && behind(near,clear,own)
  const codes=new Map(), turned=new Set(), lamp=(code,high)=>code+(high ? 16 : 0)
  let mesh, left=0, wanted
  for (let round=0;round<5;round++) {
    mesh=built.pack({keys,codes,way})
    const {index,position:p,source}=mesh, T=source.length
    if (!wanted) {
      wanted=source.map(t=>t<0 ? null : [0,1,2].map(k=>marks[4*near.index[3*t+k]+3]).map(c=>c>15 ? c : 0))
      if (find) for (let i=0;i<T;i++) {
        wanted[i]=undefined
        if (mesh.clear[i] || mesh.finish[4*index[3*i]+3]!==1) continue
        // The two halves of a pane belong together.
        const a=[...index.subarray(3*i,3*i+3)], b=i+1<T ? [...index.subarray(3*i+3,3*i+6)] : [], pane=!mesh.clear[i+1] && b.filter(v=>a.includes(v)).length===2
        const ids=pane ? [...new Set([...a,...b])] : a, points=ids.map(v=>[p[3*v],p[3*v+1],p[3*v+2]]), t=find(points)
        if (t!==undefined) {
          const code=t>>8, base=code-((code-17)%32>=16 ? 16 : 0), ys=points.map(q=>q[1]), mid=(Math.min(...ys)+Math.max(...ys))/2
          for (const [j,list] of pane ? [[i,a],[i+1,b]] : [[i,a]]) wanted[j]=t ? list.map(v=>lamp(base,p[3*v+1]>mid)) : [0,0,0]
        }
        if (pane) i++
      }
    }
    // Turned, the two halves of a pane are no pane any more, and it has no room.
    for (const i of turned) {
      const [a,b,c]=index.subarray(3*i,3*i+3)
      index.set([b,c,a],3*i)
    }
    const f=mesh.finish.slice()
    rooms(mesh,mesh.clear,row.origin,f)
    left=0
    for (let i=0;i<T;i++) if (!mesh.clear[i] && wanted[i]!==undefined) {
      const is=[0,1,2].map(k=>f[4*index[3*i+k]+3]), want=wanted[i] ?? [0,0,0]
      if (want.every((c,k)=>c ? c===is[k] : is[k]<16)) continue
      left++
      if (want[0]) codes.set(i,want)
      else if (codes.has(i)) codes.delete(i)
      else turned.add(i)
    }
    if (!left) break
  }
  return [mesh,left]
}
