// node tools/glass-walls.mjs
// One set of world-space reflection origins for both building LODs.
import assert from 'node:assert/strict'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { gunzipSync } from 'node:zlib'
import { Vector3 } from 'three'
import { geometry } from '../src/assets.js'
import { markChannelGlass } from '../src/buildings.js'

const source='public/buildings/', output='test-results/walls'
const buildings=JSON.parse(readFileSync(source+'index.json'))
const parallel=Math.cos(1.5*Math.PI/180), recess=.38, maxGap=8, maxWidth=26

function glazing(row) {
  const bytes=gunzipSync(readFileSync(source+row.uid+'.bin'))
  const mesh=geometry(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength))
  // Before markWindows adds room codes, 1 covers both clear panels and
  // opaque window simulations. The three channel glass finishes use 8/10.
  markChannelGlass(mesh,row.code)
  const idx=mesh.index.array, {finish,position}=mesh.attributes
  const vertex=i=>new Vector3().fromBufferAttribute(position,idx[i])
  const faces=[]
  for (let i=0;i<idx.length;i+=3) {
    const tag=finish.array[idx[i]*4+3]
    if (tag!==1 && tag!==8 && tag!==10) continue
    const a=vertex(i), b=vertex(i+1), c=vertex(i+2)
    const ab=b.clone().sub(a), ac=c.clone().sub(a)
    const longest=Math.sqrt(Math.max(ab.lengthSq(),ac.lengthSq(),b.distanceToSquared(c)))
    const n=ab.cross(ac), area=n.length()*.5
    if (area<1.e-8) continue
    const centre=a.clone().add(b).add(c).multiplyScalar(1/3)
    faces.push({points:[a,b,c],centre,n:n.normalize(),area,breadth:2*area/longest})
  }
  return faces.sort((a,b)=>b.area-a.area)
}

// Compare actual planes, without a position grid that could cut a facade
// in half. Large panes seed each plane. Opposite windings and the back of
// thick glazing use the same probe, as each probe sees the full sphere.
function planesOf(faces,minor,filterEdges=true) {
  const planes=[]
  for (const face of faces) {
    if (filterEdges && (face.breadth<.15 || face.area<.015)) {
      minor.push(face)
      continue
    }
    let plane, best=Infinity
    for (const p of planes) {
      const cos=Math.abs(p.n.dot(face.n))
      if (cos<parallel) continue
      const distance=Math.abs(p.n.dot(face.centre)-p.offset)
      const score=distance+200*(1-cos)
      if (distance<=recess && score<best) {plane=p;best=score}
    }
    if (!plane) {
      plane={n:face.n,offset:face.n.dot(face.centre),faces:[]}
      planes.push(plane)
    }
    plane.faces.push(face)
  }
  if (!planes.length && filterEdges) {
    // Some buildings contain only narrow strips. Group those together
    // before choosing their representative, rather than using one corner.
    minor.length=0
    return planesOf(faces,minor,false)
  }
  return planes
}

// Clip a triangle at a segment boundary. Splitting by centroid alone
// loses sections of large curtain walls authored as just two triangles.
function clip(points,u,edge,side) {
  const kept=[]
  let a=points.at(-1), da=(a.dot(u)-edge)*side
  for (const b of points) {
    const db=(b.dot(u)-edge)*side
    if (da*db<0) kept.push(a.clone().lerp(b,da/(da-db)))
    if (db>=0) kept.push(b)
    a=b
    da=db
  }
  return kept
}

function segment(run,n,u,v,left,right) {
  let x0=Infinity,x1=-Infinity,y0=Infinity,y1=-Infinity,v0=Infinity,v1=-Infinity
  let area=0,offset=0
  for (const face of run) {
    if (face.right<=left || face.left>=right) continue
    let points=face.points
    if (face.left<left) points=clip(points,u,left,1)
    if (face.right>right) points=clip(points,u,right,-1)
    if (points.length<3) continue
    let part=face.area
    if (points!==face.points) {
      part=0
      for (let i=2;i<points.length;i++) {
        const a=points[i-1].clone().sub(points[0]), b=points[i].clone().sub(points[0])
        part+=a.cross(b).length()*.5
      }
    }
    area+=part
    offset+=part*n.dot(face.centre)
    for (const p of points) {
      const x=p.dot(u), t=p.dot(v)
      x0=Math.min(x0,x);x1=Math.max(x1,x)
      y0=Math.min(y0,p.y);y1=Math.max(y1,p.y)
      v0=Math.min(v0,t);v1=Math.max(v1,t)
    }
  }
  if (area===0) return
  const centre=n.clone().multiplyScalar(offset/area)
    .addScaledVector(u,(x0+x1)/2).addScaledVector(v,(v0+v1)/2)
  return {centre,n,u,v,width:x1-x0,height:y1-y0,span:v1-v0,area}
}

function segmentsOf(plane,planeId) {
  const n=new Vector3()
  for (const f of plane.faces) n.addScaledVector(f.n,f.n.dot(plane.n)<0 ? -f.area : f.area)
  n.normalize()
  const u=new Vector3(-n.z,0,n.x)
  if (u.lengthSq()===0) u.set(1,0,0)
  u.normalize()
  const v=u.clone().cross(n)
  for (const f of plane.faces) {
    const [a,b,c]=f.points.map(p=>p.dot(u))
    f.left=Math.min(a,b,c)
    f.right=Math.max(a,b,c)
  }
  const sorted=plane.faces.sort((a,b)=>a.left-b.left), walls=[]
  for (let i=0;i<sorted.length;) {
    const start=i, left=sorted[i].left
    let right=sorted[i].right
    while (i<sorted.length && sorted[i].left<=right+maxGap) right=Math.max(right,sorted[i++].right)
    const run=sorted.slice(start,i), count=Math.ceil((right-left)/maxWidth)
    for (let j=0;j<count;j++) {
      const wall=segment(run,n,u,v,left+j*(right-left)/count,left+(j+1)*(right-left)/count)
      if (wall) walls.push({...wall,planeId})
    }
  }
  return walls
}

// Return strips and tiny panels contribute their area to a nearby wall.
// Prefer aligned surfaces, measuring distance to the rectangle rather
// than its centre. A narrow bevel must not move the main capture origin.
function attach(part,walls) {
  const d=new Vector3()
  let nearest,best=Infinity
  for (const wall of walls) {
    d.subVectors(part.centre,wall.centre)
    const x=Math.max(0,Math.abs(d.dot(wall.u))-wall.width/2)
    const y=Math.max(0,Math.abs(d.dot(wall.v))-wall.span/2)
    const gap=d.dot(wall.n), cos=part.n.dot(wall.n)
    const score=x*x+y*y+4*gap*gap+64*(1-cos*cos)
    if (score<best) {best=score;nearest=wall}
  }
  nearest.area+=part.area
}

const round=x=>Math.round(x*1000)/1000
function encode(wall,origin) {
  const c=wall.centre, n=wall.n.clone()
  if ((Math.abs(n.y)>.85 ? n.y : c.dot(n))<0) n.negate()
  return [
    ...c.toArray().map((x,i)=>round(x+origin[i])),
    ...n.toArray().map(x=>Math.round(x*1.e7)/1.e7),
    round(wall.width),round(wall.height),round(wall.area),round(wall.span),wall.planeId,
  ]
}

const results={}
let total=0,vertical=0,largest=0
for (const row of buildings) {
  const faces=glazing(row)
  if (!faces.length) continue
  const minor=[]
  const sections=planesOf(faces,minor).flatMap(segmentsOf).sort((a,b)=>b.area-a.area)
  // Include door-sized upright windows but exclude deep, narrow reveals.
  const walls=sections.filter(w=>w.width>=.30 && w.span>=.30 && w.area>=(Math.abs(w.n.y)<.2 ? 1.5 : 4))
  if (!walls.length) walls.push(sections[0])
  const main=new Set(walls)
  for (const s of sections) if (!main.has(s)) attach(s,walls)
  for (const f of minor) attach(f,walls)
  const area=parts=>parts.reduce((sum,p)=>sum+p.area,0)
  assert(Math.abs(area(walls)-area(faces))<1.e-5,row.code+' lost glass area')
  walls.sort((a,b)=>b.area-a.area)
  const entries=results[row.uid]=walls.map(w=>encode(w,row.origin))
  for (const entry of entries) {
    assert(entry.length===11 && entry.every(Number.isFinite),row.code)
    assert(Math.abs(Math.hypot(...entry.slice(3,6))-1)<1.e-6 && entry[6]<=maxWidth,row.code)
    if (Math.abs(entry[4])<.2) vertical++
  }
  total+=entries.length
  largest=Math.max(largest,entries.length)
}
mkdirSync(output,{recursive:true})
writeFileSync(output+'/planes.json',JSON.stringify(results)+'\n')
console.log({buildings:Object.keys(results).length,total,vertical,largest})
