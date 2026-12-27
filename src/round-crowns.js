import {BufferAttribute,Vector3} from 'three'
import {hedgeSwatches} from './hedge-swatches.js'

// Mixed palettes with both ordinary leaves and entire rounded plants.
const mixed=new Set([0x607e3200,0x81261608,0x9b373008,0xa5412f08,0x71654500])

// Maquette.Form.crown emits the same 20 triangles in every subdivision-1
// shrub. The flat normals split the twelve corners into sixty vertices.
// Match all sixty positions and colours, never just the shape's first face.
const topology=[
  0,1,2, 1,0,3, 0,2,4, 0,4,5, 0,5,3,
  1,3,6, 2,1,7, 4,2,8, 5,4,9, 3,5,10,
  1,6,7, 2,7,8, 4,8,9, 5,9,10, 3,10,6,
  7,6,11, 8,7,11, 9,8,11, 10,9,11, 6,10,11
]
const first=Array.from({length:12},(_,j)=>topology.indexOf(j))
const midpoint=[],triangles=[]
function half(a,b) {
  const edge=Math.min(a,b)*12+Math.max(a,b)
  if (!midpoint.includes(edge)) midpoint.push(edge)
  return 12+midpoint.indexOf(edge)
}
for(let i=0;i<60;i+=3) {
  const a=topology[i],b=topology[i+1],c=topology[i+2]
  const ab=half(a,b),bc=half(b,c),ca=half(c,a)
  triangles.push(a,ab,ca,b,bc,ab,c,ca,bc,ab,bc,ca)
}

// The distances that a tile brings along follow their corners.
function moveJoints(g,map) {
  const joints=g.userData.joints
  if (!joints?.edges.length) return
  const {first,edges}=joints, m=edges.length/4, kept=map.subarray(first,first+m).filter(i=>i>=0)
  const moved=new Uint16Array(4*kept.length)
  for (let i=0,j=0;i<m;i++) if (map[first+i]>=0) moved.set(edges.subarray(4*i,4*i+4),4*j++)
  g.userData.joints={...joints,first:kept[0] ?? 0,edges:moved}
}

export function roundCrowns(g, remap, compact=false) {
  const {position,normal,finish}=g.attributes
  const p=position.array,idx=g.index.array
  const f=new DataView(finish.array.buffer,finish.array.byteOffset,finish.array.byteLength)
  const groups=[]
  function matches(i,key) {
    for(let t=3;t<60;t++) {
      const vertex=idx[i+t],a=vertex*3,b=3*idx[i+first[topology[t]]]
      if(p[a]!==p[b] || p[a+1]!==p[b+1] || p[a+2]!==p[b+2] || f.getUint32(4*vertex)!==key) return false
    }
    return f.getUint32(4*idx[i+1])===key && f.getUint32(4*idx[i+2])===key
  }
  for(let i=0;i+60<=idx.length;i+=3) {
    const key=f.getUint32(4*idx[i])
    if(key===0x425e280a || (!hedgeSwatches.has(key) && !mixed.has(key))) continue
    if(!matches(i,key)) continue
    groups.push(i)
    i+=57
  }
  if(!groups.length && !compact) return 0

  // This also compacts tiles where a moving fabric replaces static faces.
  // Reuse all non-crown vertices in their original order. Subdivision
  // needs just 42 shared vertices per crown vs 60 flat-shaded corners.
  const map=new Int32Array(position.count).fill(-1)
  let prev=0
  for (const start of groups) {
    for(let i=prev;i<start;i++) map[idx[i]]=0
    prev=start+60
  }
  for(let i=prev;i<idx.length;i++) map[idx[i]]=0
  let cursor=0
  for(let i=0;i<map.length;i++) if(map[i]===0) map[i]=cursor++
  remap?.(map)
  moveJoints(g,map)
  g.userData.crownStart=cursor
  const count=cursor+42*groups.length
  const pos=new BufferAttribute(new Float32Array(3*count),3)
  const ns=new BufferAttribute(new Int8Array(3*count),3,true)
  const ink=new BufferAttribute(new Uint8Array(4*count),4,true)
  const Index=count<65536 ? Uint16Array : Uint32Array
  const out=new Index(idx.length+180*groups.length)
  for(let i=0;i<map.length;i++) if(map[i]>=0) {
    pos.copyAt(map[i],position,i)
    ns.copyAt(map[i],normal,i)
    ink.copyAt(map[i],finish,i)
  }
  const v=Array.from({length:12},()=>new Vector3())
  const mid=new Vector3(),center=new Vector3(),variance=new Vector3()
  const offset=new Vector3(),n=new Vector3()
  let tail=0
  prev=0
  for(const start of groups) {
    for(let i=prev;i<start;i++) out[tail++]=map[idx[i]]
    prev=start+60
    center.setScalar(0)
    for(let j=0;j<12;j++) center.add(v[j].fromBufferAttribute(position,idx[start+first[j]]))
    center.multiplyScalar(1/12)
    variance.setScalar(0)
    for(const a of v) {
      a.sub(center)
      variance.add(offset.copy(a).multiply(a))
    }
    variance.multiplyScalar(.25).max(n.setScalar(.00001))
    const base=cursor
    function point(a) {
      // Keep some of the original pruning variation. Project midpoints
      // farther out to soften the angular profile viewed against the sky.
      n.copy(a).divide(variance)
      const scale=1/Math.sqrt(Math.max(.01,a.dot(n)))
      offset.copy(a).multiplyScalar(.18+.82*scale).add(center)
      n.normalize()
      pos.setXYZ(cursor,offset.x,offset.y,offset.z)
      ns.setXYZ(cursor,n.x,n.y,n.z)
      ink.copyAt(cursor,finish,idx[start])
      return cursor++
    }
    for(const a of v) point(a)
    for(const edge of midpoint) point(mid.addVectors(v[Math.floor(edge/12)],v[edge%12]).multiplyScalar(.5))
    for(const index of triangles) out[tail++]=base+index
  }
  for(let i=prev;i<idx.length;i++) out[tail++]=map[idx[i]]
  g.setAttribute('position',pos)
  g.setAttribute('normal',ns)
  g.setAttribute('finish',ink)
  g.setIndex(new BufferAttribute(out,1))
  return groups.length
}
