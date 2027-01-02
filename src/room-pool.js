import { Vector4 } from 'three'

// The pools of the Aquatic Centre (AQUA) in metres of its plan: outlines
// counterclockwise, as in GroundPlans/AQUA.py. Depths after the signs on the
// deck where there are any, 1.07 m and 2.4 m. Under the diving boards it is an estimate.
const round=Array.from({length:6},(_,i)=>[42.1+3.2*Math.sin(Math.PI*i/10),12.7-3.2*Math.cos(Math.PI*i/10)])
const box=(u0,v0,u1,v1)=>[[u0,v0],[u1,v0],[u1,v1],[u0,v1]]
const outlines=[
  [[22.96,9.5],...round,[45.3,14.6],[36.6,31.7],[22.96,31.7]],
  [[40.4,26.9],[44.3,22.1],[45.3,22.7],[45.3,31.7],[40.4,31.7]],
  box(22.95,36.05,45.3,61.1),
  box(51.96,9.74,77.1,59.75),
]
export const PARTS=outlines.length, EDGES=10
// Outward normal, its distance, and whether there is an edge
export const edges=outlines.flatMap(list=>Array.from({length:EDGES},(_,i)=>{
  if (i>=list.length) return new Vector4()
  const a=list[i], b=list[(i+1)%list.length], n=Math.hypot(b[0]-a[0],b[1]-a[1]), x=(b[1]-a[1])/n, y=(a[0]-b[0])/n
  return new Vector4(x,y,x*a[0]+y*a[1],1)
}))
// Depth, how much deeper a metre further north, from where; how lively the water is
export const floors=[new Vector4(1.07,0,0,1.15),new Vector4(1,0,0,1.5),new Vector4(2.1,.076,36.05,.9),new Vector4(2.4,-.006,9.74,1)]

// Wave vector, speed of the phase as gravity makes it, slope
export const WAVES=18
export const waves=Array.from({length:WAVES},(_,i)=>{
  const long=2.9*(.23/2.9)**((i+.35*Math.sin(5.1*i))/(WAVES-1)), k=2*Math.PI/long, a=2.399963*i+.4*Math.sin(3*i)
  return new Vector4(k*Math.cos(a),k*Math.sin(a),.8*Math.sqrt(9.81*k),.016+.012*Math.sin(Math.PI*i/(WAVES-1)))
})

// Water, tiles around it, and what the model draws on the water by hand: lines,
// steps and puddles, which the shader has of its own now.
const hex=(...list)=>new Set(list.map(c=>parseInt(c,16)))
const sheets=hex('4fb0c2','66bfca','2f94b8','2581ab'), deck=hex('dcd8cd','e6e7e4','dfe1dd','26282b')
const drawn=hex('1b4765','1f5068','2f7d92','3f8ea0','a9d8db','90cdd3','78c1cb','63b8c6','b3afa4')

// Sorts the triangles of the first group into what stays and, as groups of their
// own, water and deck. slots: their materials.
export function splitPools(g,record,slots) {
  const ids=g.index.array, {position:{array:p},normal:{array:n},finish:{array:f}}=g.attributes, parts=new Map([['water',[]],['deck',[]]])
  let to=0
  const groups=[]
  for (const group of g.groups) {
    const start=to, surface=record.groups[group.materialIndex][0]==='Surface'
    for (let i=group.start;i<group.start+group.count;i+=3) {
      const a=ids[i], b=ids[i+1], c=ids[i+2]
      const flat=surface && n[3*a+1]>120 && Math.abs(p[3*a+1])<.02 && Math.abs(p[3*b+1])<.02 && Math.abs(p[3*c+1])<.02
      const ink=flat && (f[4*a]<<16 | f[4*a+1]<<8 | f[4*a+2])
      if (flat && drawn.has(ink)) continue
      const part=flat && record.paged && (sheets.has(ink) ? 'water' : deck.has(ink) ? 'deck' : null)
      if (part) parts.get(part).push(a,b,c)
      else {ids[to]=a; ids[to+1]=b; ids[to+2]=c; to+=3}
    }
    groups.push([start,to-start,group.materialIndex])
  }
  for (const [name,list] of parts) if (list.length) {
    ids.set(list,to)
    groups.push([to,list.length,slots(name)])
    to+=list.length
  }
  g.clearGroups()
  for (const [start,size,slot] of groups) g.addGroup(start,size,slot)
  g.setDrawRange(0,to)
  ids.fill(ids[0],to)
}
