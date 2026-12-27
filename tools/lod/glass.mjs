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
export function rooms({position,normal,finish,index},clear,origin) {
  const T=index.length/3, solid=[], f=finish.slice(), out=new Uint16Array(T)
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

// The far version with every pane in the room it has near by: the light in it
// must not jump when the building changes. Returns the mesh and what could not
// be brought together.
export function furnish(row,near,clear,keys,built) {
  if (built.hand) return [built.pack(()=>false),0]
  const own=rooms(near,clear,row.origin), exact=new Set(), {finish,index}=near
  if (keys.size) for (let t=0;t<index.length/3;t++) {
    const v=4*index[3*t]
    if (keys.has((finish[v]<<24|finish[v+1]<<16|finish[v+2]<<8|finish[v+3])>>>0)) exact.add(t)
  }
  let mesh, left=0
  for (let round=0;round<3;round++) {
    mesh=built.pack(t=>exact.has(t))
    const far=rooms(mesh,mesh.clear,row.origin)
    left=0
    mesh.source.forEach((t,i)=>{
      // Glass of another shape than near by has no room there.
      const lamp=t<0 ? 0 : own[t]
      if (far[i]===lamp) return
      left++
      exact.add(t)
      // A pane that is dark near by: turn the triangle, its pattern is then gone.
      if (!lamp && round) {
        const [a,b,c]=mesh.index.subarray(3*i,3*i+3)
        mesh.index.set([b,c,a],3*i)
        left--
      }
    })
    if (!left) break
  }
  return [mesh,left]
}
