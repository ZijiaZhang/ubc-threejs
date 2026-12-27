// Whether far versions are sound: node tools/lod/check.mjs <built folder> [codes]
//        --from <folder>   the published site data, public/ unless told otherwise
//
// Sizes and places in the tables, corners inside the building, faces that lie so
// close to each other that they would flicker, faces before those of the near
// version, whole patches of a wrong colour, which a mean over the building hides, and
// at night as much light to be seen. At the end the triangles of all
// far versions within 300 m of a building: a phone draws the neighbours too, and
// raising single buildings adds up where towers stand close together.
import assert from 'node:assert/strict'
import {readFileSync,statSync} from 'node:fs'
import {join,resolve} from 'node:path'
import {gunzipSync,gzipSync} from 'node:zlib'
import {marked,rooms} from './glass.mjs'
import {linear,shade} from './look.mjs'
import {decode,open} from './mesh.mjs'
import {dot,paint,parallel,project} from './raster.mjs'

const args=process.argv.slice(2), options={from:'public'}, plain=[]
while (args.length) {
  const a=args.shift()
  if (a.startsWith('--')) options[a.slice(2)]=args.shift()
  else plain.push(a)
}
const [folder,...codes]=plain, from=resolve(options.from,'buildings'), json=file=>JSON.parse(readFileSync(file,'utf8'))
const rows=json(join(folder,'index.json')), blocks=json(join(folder,'horizon/index.json')), old=new Map(json(join(from,'index.json')).map(r=>[r.uid,r]))
assert.equal(rows.length,old.size)

// Of what one sees, the share with another colour less than so many metres below it.
const gap=.015
function flicker({position,index,finish,count,n},bounds,skip) {
  const T=count/3, face=new Float32Array(3*T), pixel=Math.max(.06,Math.sqrt((bounds[3]-bounds[0]+bounds[5]-bounds[2])*(bounds[4]-bounds[1]+3)/200000))
  for (let t=0;t<T;t++) {
    const [a,b,c]=[0,1,2].map(k=>position.subarray(3*index[3*t+k],3*index[3*t+k]+3)), u=[0,1,2].map(k=>b[k]-a[k]), v=[0,1,2].map(k=>c[k]-a[k])
    const m=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]], l=Math.hypot(...m) || 1
    face.set(m.map(x=>x/l),3*t)
  }
  let all=0, bad=0
  for (let i=0;i<10;i++) {
    const v=parallel(bounds,i*.785+.2,i<8 ? .1 : .9,pixel), size=v.W*v.H, first=new Float32Array(size).fill(-1e9), ids=new Int32Array(size).fill(-1)
    const [X,Y,S]=project(v,position,n)
    paint(X,Y,S,index,0,T,v.W,v.H,first,ids,0,skip)
    // The second layer: whatever is not the first one.
    const below=new Float32Array(size).fill(-1e9), under=new Int32Array(size).fill(-1), one=new Float32Array(size), id=new Int32Array(size)
    const shown=new Uint8Array(T)
    for (const t of ids) if (t>=0) shown[t]=1
    for (let t=0;t<T;t++) if (!skip[t]) {
      const p=[0,1,2].map(k=>index[3*t+k]), x0=Math.max(0,Math.floor(Math.min(...p.map(k=>X[k])))), x1=Math.min(v.W-1,Math.ceil(Math.max(...p.map(k=>X[k]))))
      const y0=Math.max(0,Math.floor(Math.min(...p.map(k=>Y[k])))), y1=Math.min(v.H-1,Math.ceil(Math.max(...p.map(k=>Y[k]))))
      for (let y=y0;y<=y1;y++) for (let k=y*v.W+x0;k<=y*v.W+x1;k++) {one[k]=-1e9; id[k]=-1}
      paint(X,Y,S,index,t,t+1,v.W,v.H,one,id)
      for (let y=y0;y<=y1;y++) for (let k=y*v.W+x0;k<=y*v.W+x1;k++) if (id[k]===t && ids[k]!==t && one[k]>below[k]) {below[k]=one[k]; under[k]=t}
    }
    for (let k=0;k<size;k++) if (ids[k]>=0) {
      all++
      if (under[k]<0) continue
      const a=ids[k], b=under[k], m=face.subarray(3*a,3*a+3), cos=Math.abs(dot(m,v.to))
      if ((first[k]-below[k])*cos>gap || cos<.05 || Math.abs(dot(m,face.subarray(3*b,3*b+3)))<.99) continue
      const c=4*index[3*a], d=4*index[3*b]
      if ([0,1,2].reduce((s,q)=>s+Math.abs(finish[c+q]-finish[d+q]),0)>24 || (finish[c+3]===1)!==(finish[d+3]===1)) bad++
    }
  }
  return bad/all
}

// Patches of a clearly wrong colour in means of half a metre, the largest first. Fins
// seen from the side belong to them and cannot be helped, a wall in the colour of its
// back can.
const cell=.6, wrongFrom=75
function look(m) {
  const T=m.count/3, face=new Float32Array(3*T), p=m.position
  for (let t=0;t<T;t++) {
    const [a,b,c]=[0,1,2].map(k=>3*m.index[3*t+k]), u=[0,1,2].map(k=>p[b+k]-p[a+k]), v=[0,1,2].map(k=>p[c+k]-p[a+k])
    const n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]], l=Math.hypot(...n) || 1
    face.set(n.map(x=>x/l),3*t)
  }
  return {...m,face}
}
function patches(near,far,bounds) {
  const pixel=Math.max(.1,Math.sqrt((bounds[3]-bounds[0]+bounds[5]-bounds[2])*(bounds[4]-bounds[1]+3)/150000)), q=Math.max(2,Math.round(cell/pixel)), found=[], pair=[near,far].map(look)
  for (let i=0;i<8;i++) {
    const v=parallel(bounds,i*.785+.2,.1,pixel), w=Math.floor(v.W/q), h=Math.floor(v.H/q)
    const [a,b]=pair.map(m=>{
      const ids=new Int32Array(v.W*v.H).fill(-1), sum=new Float32Array(4*w*h), rg=[0], ba=[0]
      paint(...project(v,m.position,m.n),m.index,0,m.count/3,v.W,v.H,new Float32Array(v.W*v.H).fill(-1e9),ids)
      for (let y=0;y<h*q;y++) for (let x=0;x<w*q;x++) {
        const t=ids[y*v.W+x], k=4*(Math.floor(y/q)*w+Math.floor(x/q)), c=4*m.index[3*t]
        if (t<0) continue
        const n=m.face.subarray(3*t,3*t+3), turn=dot(n,v.to)<0 ? -1 : 1
        shade(linear[m.finish[c]],linear[m.finish[c+1]],linear[m.finish[c+2]],m.finish[c+3],turn*n[0],turn*n[1],turn*n[2],v.to,rg,ba,0)
        sum[k]+=rg[0]&65535; sum[k+1]+=rg[0]>>>16; sum[k+2]+=ba[0]&65535; sum[k+3]++
      }
      return sum
    })
    const wrong=new Uint8Array(w*h).map((_,k)=>a[4*k+3]>.9*q*q && b[4*k+3]>.5*q*q && [0,1,2].reduce((t,c)=>t+Math.abs(a[4*k+c]/a[4*k+3]-b[4*k+c]/b[4*k+3]),0)>wrongFrom ? 1 : 0)
    for (let k=0;k<w*h;k++) if (wrong[k]) {
      const stack=[k], one=[0,0,0], two=[0,0,0]
      let size=0
      wrong[k]=0
      while (stack.length) {
        const j=stack.pop(), x=j%w
        size++
        for (let c=0;c<3;c++) {
          one[c]+=a[4*j+c]/a[4*j+3]
          two[c]+=b[4*j+c]/b[4*j+3]
        }
        for (const [o,ok] of [[-1,x>0],[1,x<w-1],[-w,j>=w],[w,j<w*h-w]]) if (ok && wrong[j+o]) {wrong[j+o]=0; stack.push(j+o)}
      }
      found.push({area:size*(q*pixel)**2,near:one.map(x=>Math.round(x/size)),far:two.map(x=>Math.round(x/size)),from:Math.round((i*.785+.2)*180/Math.PI)})
    }
  }
  return found.sort((a,b)=>b.area-a.area)
}

// The share of the far version that stands more than so many metres before all that
// the near one has there: a face in a wrong plane.
const ahead=.3
function stray(near,far,bounds) {
  const pixel=Math.max(.08,Math.sqrt((bounds[3]-bounds[0]+bounds[5]-bounds[2])*(bounds[4]-bounds[1]+3)/150000)), reach=Math.max(2,Math.round(.2/pixel))
  let all=0, bad=0
  for (let i=0;i<10;i++) {
    const v=parallel(bounds,i*.785+.2,i<8 ? .1 : .9,pixel), size=v.W*v.H
    const [a,b]=[near,far].map(({position,index,count,n})=>{
      const depth=new Float32Array(size).fill(-1e9)
      paint(...project(v,position,n),index,0,count/3,v.W,v.H,depth,new Int32Array(size))
      return depth
    })
    // The foremost of the neighbours, along the rows and then down the columns.
    let wide=a
    for (const [step,length,lines,next] of [[1,v.W,v.H,v.W],[v.W,v.H,v.W,1]]) {
      const from=wide
      wide=new Float32Array(size)
      for (let l=0;l<lines;l++) for (let k=0;k<length;k++) {
        let most=-1e9
        for (let q=Math.max(0,k-reach);q<=Math.min(length-1,k+reach);q++) most=Math.max(most,from[l*next+q*step])
        wide[l*next+k*step]=most
      }
    }
    for (let k=0;k<size;k++) if (b[k]>-1e8) {
      all++
      if (b[k]>wide[k]+ahead) bad++
    }
  }
  return bad/all
}

// The share of a picture that shows panes with a lamp behind them, at dusk and at night.
function lit(mesh,clear,{origin,bounds}) {
  const {position,index,count,n}=mesh, codes=rooms(mesh,clear,origin), pixel=Math.max(.08,Math.sqrt((bounds[3]-bounds[0]+bounds[5]-bounds[2])*(bounds[4]-bounds[1]+3)/100000)), out=[0,0]
  for (let i=0;i<8;i++) {
    const v=parallel(bounds,i*.785+.2,.1,pixel), size=v.W*v.H, ids=new Int32Array(size).fill(-1)
    paint(...project(v,position,n),index,0,count/3,v.W,v.H,new Float32Array(size).fill(-1e9),ids,0,clear)
    for (const t of ids) if (t>=0 && codes[t]) {
      out[1]+=pixel*pixel/8
      if ((codes[t]>>8)%16===1) out[0]+=pixel*pixel/8
    }
  }
  return out
}

let bytes=0, sum=[0,0,0,0], faults=0
const packets=new Map(), places=new Map()
for (const {uid} of rows) {
  const [key,start,end]=blocks[uid]
  if (!packets.has(key)) {
    const file=join(folder,'horizon',key+'.bin')
    packets.set(key,gunzipSync(readFileSync(file)))
    places.set(key,[])
    bytes+=statSync(file).size
  }
  places.get(key).push([start,end])
}
for (const [key,list] of places) {
  list.sort((a,b)=>a[0]-b[0])
  list.forEach(([a],i)=>assert.equal(a,i ? list[i-1][1] : 0,key))
  assert.equal(list.at(-1)[1],packets.get(key).length,key)
}
for (const row of rows) {
  if (codes.length && !codes.includes(row.code) && !codes.includes(row.uid)) continue
  const [key,start,end]=blocks[row.uid], data=packets.get(key).subarray(start,end), m=decode(data), {bounds}=row, was=old.get(row.uid)
  for (const k of ['uid','code','triangles']) assert.equal(row[k],was[k],row.code)
  assert.deepEqual([row.origin,row.bounds,row.sizes[0]],[was.origin,was.bounds,was.sizes[0]],row.code)
  assert.equal(m.count,3*row.proxy,row.code)
  assert(Math.abs(row.sizes[1]/gzipSync(data,{level:9}).length-1)<.03,row.code+' has another size')
  for (const i of m.index) assert(i<m.n,row.code)
  let out=0
  for (let i=0;i<m.position.length;i++) {
    const x=m.position[i], c=i%3
    out=Math.max(out,bounds[c]-x,x-bounds[c+3])
  }
  // The page turns the normal of a triangle that one sees from behind.
  let turned=0
  for (let t=0;t<m.count/3;t++) {
    const [a,b,c]=[0,1,2].map(k=>3*m.index[3*t+k]), p=m.position, u=[0,1,2].map(k=>p[b+k]-p[a+k]), v=[0,1,2].map(k=>p[c+k]-p[a+k]), n=[0,1,2].map(k=>m.normal[a+k]+m.normal[b+k]+m.normal[c+k])
    if ((u[1]*v[2]-u[2]*v[1])*n[0]+(u[2]*v[0]-u[0]*v[2])*n[1]+(u[0]*v[1]-u[1]*v[0])*n[2]<0) turned++
  }
  const clear=marked(row,m,1), near=open(join(from,row.uid+'.bin')), a=lit(near,marked(row,near),row), b=lit(m,clear,row), f=flicker(m,bounds,clear), g=stray(near,m,bounds), [patch]=patches(near,m,bounds)
  sum=sum.map((x,i)=>x+[...a,...b][i])
  const [dusk,night]=a.map((x,i)=>x ? b[i]/x : 1), wrong=f>.01 || g>.004 || out>.3 || turned>.01*row.proxy || patch?.area>30 || a[1]>20 && (Math.abs(1-night)>.25 || Math.abs(1-dusk)>.3)
  if (wrong) faults++
  if (wrong || codes.length) console.log(row.code.padEnd(6),row.uid,`flickers ${(100*f).toFixed(2)} %, ${(100*g).toFixed(2)} % stands too far out, lit panes ${a[1].toFixed(0)} m2 to be seen at night, far ${(100*night).toFixed(0)} %, at dusk far ${(100*dusk).toFixed(0)} %${patch?.area>4 ? `, a patch of ${patch.area.toFixed(0)} m2 is ${patch.far} instead of ${patch.near} from ${patch.from} degrees` : ''}${out>.3 ? ', '+out.toFixed(2)+' m out of its box' : ''}${turned ? ', '+turned+' triangles with a normal to the back' : ''}`)
}
console.log(packets.size,'packets,',bytes,'bytes.',faults,'buildings to look at. Lit panes far to near: dusk',(sum[2]/sum[0]).toFixed(3)+', night',(sum[3]/sum[1]).toFixed(3))
const around=(list,{origin:[x,,z]})=>list.reduce((t,b)=>t+(Math.hypot(b.origin[0]-x,b.origin[2]-z)<300 ? b.proxy : 0),0)
const published=[...old.values()], places300=rows.map(r=>[r.code,around(published,r),around(rows,r)]), most=k=>places300.reduce((a,b)=>b[k]>a[k] ? b : a)
const added=places300.reduce((a,b)=>b[2]-b[1]>a[2]-a[1] ? b : a)
console.log('Within 300 m: most triangles round',most(2)[0],most(2)[2]+', published',most(1)[0],most(1)[1]+'. Most added round',added[0],added[1],'->',added[2])
