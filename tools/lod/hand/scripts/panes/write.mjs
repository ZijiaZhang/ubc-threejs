// A far mesh as a GLB that keeps the order of its triangles: one part for each class, the colours at the
// corners. The order decides on a fifth of the bytes, and glb.mjs sorts by colour.
//   node write.mjs <built folder> CODE ...    writes the far version to ../hand/<CODE>/<CODE>.glb
import fs from 'node:fs'
import {join} from 'node:path'
import {gzipSync} from 'node:zlib'
const T='../../../'
const {encode,openFar}=await import(T+'mesh.mjs'), {linear}=await import(T+'look.mjs'), {marked}=await import(T+'glass.mjs')
const classes=['plaster','glass','metal','roof','masonry','timber','granite','brick']

export function writeOrdered(file,{position,normal,finish,index},name,clear=()=>0) {
  const groups=new Map()
  for (let t=0;t<index.length/3;t++) {
    const kind=finish[4*index[3*t]+3] & 7, key=classes[kind]+['',' clear'].concat(clear(t)>1 ? ' group '+(clear(t)-1) : [])[Math.min(2,clear(t))]
    if (!groups.has(key)) groups.set(key,{kind,list:[]})
    groups.get(key).list.push(t)
  }
  const parts=[], views=[], accessors=[], materials=[], primitives=[]
  let size=0
  const add=(array,type,part,range)=>{
    const bytes=Buffer.from(array.buffer,array.byteOffset,array.byteLength)
    views.push({buffer:0,byteOffset:size,byteLength:bytes.length})
    accessors.push({bufferView:views.length-1,componentType:part,count:array.length/{SCALAR:1,VEC3:3}[type],type,...range})
    parts.push(bytes)
    size+=bytes.length
    return accessors.length-1
  }
  for (const [key,{kind,list}] of groups) {
    const to=new Map(), p=[], n=[], c=[], ids=[], lo=[Infinity,Infinity,Infinity], hi=[-Infinity,-Infinity,-Infinity]
    for (const t of list) for (let k=0;k<3;k++) {
      const v=index[3*t+k]
      if (!to.has(v)) {
        const l=Math.hypot(normal[3*v],normal[3*v+1],normal[3*v+2]) || 1
        to.set(v,to.size)
        for (let i=0;i<3;i++) {
          const x=Math.fround(position[3*v+i])
          p.push(x)
          lo[i]=Math.min(lo[i],x)
          hi[i]=Math.max(hi[i],x)
          n.push(normal[3*v+i]/l)
          c.push(linear[finish[4*v+i]])
        }
      }
      ids.push(to.get(v))
    }
    materials.push({name:key,doubleSided:true,pbrMetallicRoughness:{baseColorFactor:[1,1,1,1],metallicFactor:kind===2 ? .5 : 0,roughnessFactor:kind===1 ? .1 : .8}})
    primitives.push({material:materials.length-1,indices:add(Uint32Array.from(ids),'SCALAR',5125),
      attributes:{POSITION:add(Float32Array.from(p),'VEC3',5126,{min:lo,max:hi}),NORMAL:add(Float32Array.from(n),'VEC3',5126),COLOR_0:add(Float32Array.from(c),'VEC3',5126)}})
  }
  let text=JSON.stringify({asset:{version:'2.0',generator:'write.mjs'},scene:0,scenes:[{nodes:[0]}],nodes:[{name,mesh:0}],meshes:[{name,primitives}],materials,accessors,bufferViews:views,buffers:[{byteLength:size}]})
  text+=' '.repeat((4-Buffer.byteLength(text)%4)%4)
  const head=Buffer.alloc(20), middle=Buffer.alloc(8), json=Buffer.from(text)
  head.writeUInt32LE(0x46546c67,0)
  head.writeUInt32LE(2,4)
  head.writeUInt32LE(28+json.length+size,8)
  head.writeUInt32LE(json.length,12)
  head.write('JSON',16)
  middle.writeUInt32LE(size,0)
  middle.write('BIN\0',4)
  fs.writeFileSync(file,Buffer.concat([head,json,middle,...parts]))
}

// The order of single quads that packs best: walls of the same size and place above each other.
// quads: [corners...] each, returns the triangles of the mesh from "first" on in the new order.
export function best(m,first,see) {
  const items=[], T=m.index.length/3, at=(t,k)=>m.index[3*t+k]
  for (let t=first;t<T;t++) {
    const two=t+1<T && at(t+1,0)===at(t,0) && at(t+1,1)===at(t,2), v=[at(t,0),at(t,1),at(t,2),...two ? [at(t+1,2)] : []]
    const n=[0,1,2].map(k=>m.normal[3*v[0]+k]), e=v.map(i=>[0,1,2].map(k=>Math.round(m.position[3*i+k]*128)/128)), long=(a,b)=>Math.round(Math.hypot(...[0,1,2].map(k=>a[k]-b[k]))*16)
    const l=Math.hypot(n[0],n[2]), s=l>30 ? [n[2]/l,-n[0]/l] : [1,0]
    items.push({t:two ? [t,t+1] : [t],v,i:items.length,see:see[t-first] ?? 0,kind:m.finish[4*v[0]+3],code:m.finish[4*v[0]]<<16|m.finish[4*v[0]+1]<<8|m.finish[4*v[0]+2],dir:Math.round(Math.atan2(n[0],n[2])*30),up:Math.round(n[1]/20),
      x:e[0][0],y:e[0][1],z:e[0][2],w:long(e[1],e[0]),h:two ? long(e[3],e[0]) : 0,u:Math.round((e[0][0]*s[0]+e[0][2]*s[1])*8),d:Math.round((e[0][0]*n[0]+e[0][2]*n[2])/127*8)})
    if (two) t++
  }
  const ways=[q=>[q.i],q=>[q.dir,q.up,q.w,q.x,q.z,q.y],q=>[q.dir,q.up,q.w,q.h,q.x,q.z,q.y],q=>[q.dir,q.up,q.h,q.w,q.x,q.z,q.y],q=>[q.dir,q.up,q.x,q.z,q.y],q=>[q.dir,q.up,q.u,q.d,q.code,q.y],q=>[q.dir,q.up,q.w,q.code,q.x,q.z,q.y],q=>[q.up,q.dir,q.w,q.x,q.z,q.y],q=>[q.dir,q.up,q.w,q.u,q.x,q.z,q.y]]
  const size=order=>{
    const P=[], N=[], F=[], I=[]
    for (const q of order) {
      const at=P.length/3
      for (const v of q.v) {for (let c=0;c<3;c++) {P.push(q.kind===1 ? m.position[3*v+c] : Math.round(m.position[3*v+c]*128)/128); N.push(m.normal[3*v+c])} for (let c=0;c<4;c++) F.push(m.finish[4*v+c])}
      I.push(at,at+1,at+2)
      if (q.v.length===4) I.push(at,at+2,at+3)
    }
    return gzipSync(encode({position:Float32Array.from(P),normal:Int8Array.from(N),finish:Uint8Array.from(F),index:P.length/3<65536 ? Uint16Array.from(I) : Uint32Array.from(I)}),{level:9}).length
  }
  const tries=ways.map(f=>{
    const key=new Map(items.map(q=>[q,[q.see,q.kind,...f(q)]])), order=items.slice().sort((a,b)=>{const x=key.get(a), y=key.get(b); for (let k=0;k<x.length;k++) if (x[k]!==y[k]) return x[k]-y[k]; return a.i-b.i})
    return {order,size:size(order)}
  }), one=tries.reduce((a,b)=>b.size<a.size ? b : a)
  return {order:one.order.flatMap(q=>q.t),sizes:tries.map(x=>x.size)}
}

if (process.argv[1]===import.meta.filename) {
  const [,,folder,...codes]=process.argv, here=import.meta.dirname, rows=JSON.parse(fs.readFileSync(join(folder,'index.json'))), blocks=JSON.parse(fs.readFileSync(join(folder,'horizon/index.json')))
  for (const c of codes) {
    const row=rows.find(r=>r.code===c), far=openFar(join(here,folder)+'/',blocks[row.uid]), seen=marked(row,far,1)
    fs.mkdirSync(join(here,'../hand',c),{recursive:true})
    writeOrdered(join(here,'../hand',c,c+'.glb'),far,c,t=>seen[t])
    console.log(c,far.count/3)
  }
}
