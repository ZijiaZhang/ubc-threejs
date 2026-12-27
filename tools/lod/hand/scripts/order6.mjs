// The faces of a GLB from Blender in the order they have in the automatic far version:
// what belongs together there packs best. Vertex colours take the place of a material
// for each colour, which would tear that order apart.
//   node order6.mjs <code> <built folder of the automatic one> <file.glb>
import {readFileSync,writeFileSync} from 'node:fs'
const T='../../'
const {openFar}=await import(T+'mesh.mjs'), {marked}=await import(T+'glass.mjs'), {readHand}=await import(T+'glb.mjs'), {linear}=await import(T+'look.mjs')
const [code,dir,file,chunk=1e9]=process.argv.slice(2), row=JSON.parse(readFileSync(dir+'/index.json')).find(r=>r.code===code)
const m=openFar(dir+'/',JSON.parse(readFileSync(dir+'/horizon/index.json'))[row.uid]), g=readHand(file)
// The packed file knows places to 1/8192 m and shifts them by its origin: back onto the
// grid of 1/128 m on which the tool had put them, panes as well.
g.position=g.position.map(x=>Math.abs(x*128-Math.round(x*128))<.03 ? Math.round(x*128)/128 : x)
const classes=['plaster','glass','metal','roof','masonry','timber','granite','brick']
const name=(p,f)=>p.map(q=>q.map(x=>Math.round(x*1024)).join()).sort().join(' ')
const places=new Map()
for (let t=0;t<m.count/3;t++) {
  const v=[0,1,2].map(k=>m.index[3*t+k]), key=name(v.map(i=>[...m.position.subarray(3*i,3*i+3)]))
  if (!places.has(key)) places.set(key,[])
  places.get(key).push(t)
}
const n=g.source.length, list=[]
let last=0, found=0
for (let t=0;t<n;t++) {
  const p=[0,1,2].map(k=>g.position.slice(9*t+3*k,9*t+3*k+3)), old=places.get(name(p))
  const at=old?.length ? old.shift() : -1
  if (at>=0) found++
  list.push({t,at,kind:g.finish[12*t+3],clear:g.clear[t]})
}
const groups=new Map()
for (const x of list) {
  const key=classes[x.kind]+['',' clear'].concat(x.clear>1 ? ' group '+(x.clear-1) : [])[Math.min(2,x.clear)]
  // A part of the building at a time, or else windows, frames and walls lie far apart.
  const part=x.at<0 ? 1e6 : Math.floor(x.at/chunk), name=String(part).padStart(8,'0')+' '+key
  if (!groups.has(name)) groups.set(name,[])
  groups.get(name).push(x)
}
const parts=[], views=[], accessors=[], materials=[], primitives=[]
let size=0
const add=(array,type,range)=>{
  const bytes=Buffer.from(array.buffer,array.byteOffset,array.byteLength)
  views.push({buffer:0,byteOffset:size,byteLength:bytes.length})
  accessors.push({bufferView:views.length-1,componentType:array instanceof Uint32Array ? 5125 : 5126,count:array.length/(type==='SCALAR' ? 1 : 3),type,...range})
  parts.push(bytes); size+=bytes.length
  return accessors.length-1
}
for (const [name,some] of [...groups].sort(([a],[b])=>a<b ? -1 : 1)) {
  const key=name.slice(9)
  some.sort((a,b)=>(a.at<0)-(b.at<0) || (a.at<0 ? a.t-b.t : a.at-b.at))
  const seen=new Map(), p=[], q=[], c=[], ids=[]
  for (const {t,at} of some) for (let k=0;k<3;k++) {
    const i=3*t+k, normal=g.normal.slice(3*i,3*i+3), ink=g.finish.slice(4*i,4*i+3)
    // Blender's normals are a hair off: take the old one where it is meant.
    if (at>=0) for (let j=0;j<3;j++) {
      const v=m.index[3*at+j]
      if ([0,1,2].every(x=>Math.abs(m.position[3*v+x]-g.position[3*i+x])<2e-3)) for (let x=0;x<3;x++) normal[x]=m.normal[3*v+x]
    }
    const one=[...g.position.slice(3*i,3*i+3),...normal,...ink,g.from[i]].join()
    let j=seen.get(one)
    if (j===undefined) {
      seen.set(one,j=seen.size)
      p.push(...g.position.slice(3*i,3*i+3))
      const l=Math.hypot(...normal) || 1
      q.push(...normal.map(x=>x/l))
      c.push(...ink.map(x=>linear[x]))
    }
    ids.push(j)
  }
  const range=f=>[0,1,2].map(k=>p.reduce((m,x,i)=>i%3===k ? f(m,x) : m,f===Math.min ? Infinity : -Infinity))
  if (!materials.some(x=>x.name===key)) materials.push({name:key,doubleSided:true,pbrMetallicRoughness:{metallicFactor:key[0]==='m' ? .5 : 0,roughnessFactor:key.startsWith('glass') ? .1 : .8}})
  primitives.push({material:materials.findIndex(x=>x.name===key),indices:add(Uint32Array.from(ids),'SCALAR'),
    attributes:{POSITION:add(Float32Array.from(p),'VEC3',{min:range(Math.min),max:range(Math.max)}),NORMAL:add(Float32Array.from(q),'VEC3'),COLOR_0:add(Float32Array.from(c),'VEC3')}})
}
let text=JSON.stringify({asset:{version:'2.0',generator:'order6.mjs'},scene:0,scenes:[{nodes:[0]}],nodes:[{name:code,mesh:0}],meshes:[{name:code,primitives}],materials,accessors,bufferViews:views,buffers:[{byteLength:size}]})
text+=' '.repeat((4-Buffer.byteLength(text)%4)%4)
const head=Buffer.alloc(20), middle=Buffer.alloc(8), json=Buffer.from(text)
head.writeUInt32LE(0x46546c67,0); head.writeUInt32LE(2,4); head.writeUInt32LE(28+json.length+size,8); head.writeUInt32LE(json.length,12); head.write('JSON',16)
middle.writeUInt32LE(size,0); middle.write('BIN\0',4)
writeFileSync(file,Buffer.concat([head,json,middle,...parts]))
console.log(code,n,'triangles,',found,'of',m.count/3,'as in the automatic one')
