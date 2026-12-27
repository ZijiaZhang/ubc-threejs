// Near and far version of buildings side by side, and how much they differ.
//
//   node tools/lod/compare.mjs <built folder> <folder for pictures> [codes]
//        --from <folder>   the published site data, public/ unless told otherwise
//        --near            pictures from 40 m in full size instead of cropped halves
//        --workers <n>     4 unless told otherwise
//
// Four sides from 40 m with the angular resolution of a phone, and from 300 m
// with that of a computer. Off: the share of the building that looks clearly
// different, gone: the share that is missing, worst: the worst side, pc: off at
// 300 m. The folder receives <code>_<uid>.png with the worst side, near on the
// left and far on the right, index.html with all of them and result.json.
import {mkdirSync,readFileSync,writeFileSync} from 'node:fs'
import {join,resolve} from 'node:path'
import {deflateSync} from 'node:zlib'
import {Worker,isMainThread,parentPort,workerData} from 'node:worker_threads'
import {open,openFar} from './mesh.mjs'
import {paint} from './raster.mjs'
import {linear,shade} from './look.mjs'

const W=1200, H=900, fine=2, sides=[.6,2.17,3.74,5.31], sky=[169,192,216]
const json=file=>JSON.parse(readFileSync(file,'utf8'))

function prepare({position:p,finish,normal,index,count,n}) {
  const T=count/3, ink=new Float32Array(3*T), kind=new Uint8Array(T), face=new Float32Array(3*T)
  for (let t=0;t<T;t++) {
    const v=index[3*t]
    kind[t]=finish[4*v+3]>15 ? 1 : finish[4*v+3]
    for (let k=0;k<3;k++) ink[3*t+k]=linear[finish[4*v+k]]
    const x=normal[3*v], y=normal[3*v+1], z=normal[3*v+2], l=Math.hypot(x,y,z) || 1
    face.set([x/l,y/l,z/l],3*t)
  }
  return {position:p,index,n,T,ink,kind,face}
}

function camera([x0,,z0,x1,y1,z1],azimuth,distance) {
  const cx=(x0+x1)/2, cz=(z0+z1)/2, dx=Math.sin(azimuth), dz=Math.cos(azimuth), eye=1.7
  const t=Math.min(Math.abs((x1-x0)/2/(dx||1e-9)),Math.abs((z1-z0)/2/(dz||1e-9)))
  const at=[cx+dx*(t+distance),eye,cz+dz*(t+distance)], to=[cx,Math.min(eye+distance*.28,Math.max(eye,y1*.5)),cz]
  const f=to.map((x,k)=>x-at[k]), l=Math.hypot(...f), d=f.map(x=>x/l), m=Math.hypot(d[0],d[2]), right=[-d[2]/m,0,d[0]/m]
  return {at,d,right,up:[right[1]*d[2]-right[2]*d[1],right[2]*d[0]-right[0]*d[2],right[0]*d[1]-right[1]*d[0]]}
}

const w=fine*W, h=fine*H, depth=new Float32Array(isMainThread ? 0 : w*h), ids=new Int32Array(isMainThread ? 0 : w*h)
function shot(mesh,{at,d,right,up},fov) {
  const {position:p,index,n,T,ink,kind}=mesh, k=h/2/Math.tan(fov*Math.PI/360), X=new Float64Array(n), Y=new Float64Array(n), S=new Float64Array(n), Z=new Float64Array(n)
  for (let i=0;i<n;i++) {
    const x=p[3*i]-at[0], y=p[3*i+1]-at[1], z=p[3*i+2]-at[2], q=x*d[0]+y*d[1]+z*d[2]
    Z[i]=q
    S[i]=1/q
    X[i]=w/2+k*(x*right[0]+z*right[2])/q
    Y[i]=h/2-k*(x*up[0]+y*up[1]+z*up[2])/q
  }
  const skip=new Uint8Array(T), cut=[]
  for (let t=0;t<T;t++) {
    const a=index[3*t], b=index[3*t+1], c=index[3*t+2]
    if (Z[a]>=.5 && Z[b]>=.5 && Z[c]>=.5) continue
    skip[t]=1
    if (Z[a]>=.5 || Z[b]>=.5 || Z[c]>=.5) cut.push(t)
  }
  // The page turns the normal of what one sees from behind.
  const face=mesh.face.slice()
  for (let t=0;t<T;t++) {
    const [a,b,c]=[3*index[3*t],3*index[3*t+1],3*index[3*t+2]], ux=p[b]-p[a], uy=p[b+1]-p[a+1], uz=p[b+2]-p[a+2], vx=p[c]-p[a], vy=p[c+1]-p[a+1], vz=p[c+2]-p[a+2]
    if ((uy*vz-uz*vy)*(at[0]-p[a])+(uz*vx-ux*vz)*(at[1]-p[a+1])+(ux*vy-uy*vx)*(at[2]-p[a+2])<0) for (let k=0;k<3;k++) face[3*t+k]*=-1
  }
  depth.fill(0)
  ids.fill(-1)
  paint(X,Y,S,index,0,T,w,h,depth,ids,0,skip)
  // What reaches behind the eye ends half a metre in front of it.
  for (const t of cut) {
    const points=[]
    for (let i=0;i<3;i++) {
      const a=index[3*t+i], b=index[3*t+(i+1)%3], q=v=>{const x=p[3*v]-at[0], y=p[3*v+1]-at[1], z=p[3*v+2]-at[2]; return [x*right[0]+z*right[2],x*up[0]+y*up[1]+z*up[2],Z[v]]}
      const u=q(a), v=q(b)
      if (u[2]>=.5) points.push(u)
      if (u[2]>=.5!==v[2]>=.5) {const f=(.5-u[2])/(v[2]-u[2]); points.push(u.map((x,i)=>x+f*(v[i]-x)))}
    }
    const xs=points.map(q=>w/2+k*q[0]/q[2]), ys=points.map(q=>h/2-k*q[1]/q[2]), ss=points.map(q=>1/q[2])
    for (let i=2;i<points.length;i++) paint(xs,ys,ss,[0,i-1,i],0,1,w,h,depth,ids,t)
  }
  const rg=new Int32Array(T), ba=new Int32Array(T), some=new Uint8Array(T), one=[0], two=[0], out=new Uint8Array(4*W*H)
  for (let y=0,j=0;y<H;y++) for (let x=0;x<W;x++,j+=4) {
    let r=0, g=0, b=0, a=0
    for (let v=0;v<fine;v++) for (let u=0;u<fine;u++) {
      const sx=fine*x+u, sy=fine*y+v, t=ids[sy*w+sx]
      if (t<0) {r+=sky[0]; g+=sky[1]; b+=sky[2]; continue}
      let c, e
      if (kind[t]===1) {
        const px=(sx+.5-w/2)/k, py=(h/2-sy-.5)/k, l=Math.hypot(px,py,1), to=[0,1,2].map(i=>-(d[i]+px*right[i]+py*up[i])/l)
        shade(ink[3*t],ink[3*t+1],ink[3*t+2],1,face[3*t],face[3*t+1],face[3*t+2],to,one,two,0)
        c=one[0]; e=two[0]
      } else {
        if (!some[t]) {some[t]=1; shade(ink[3*t],ink[3*t+1],ink[3*t+2],0,face[3*t],face[3*t+1],face[3*t+2],d,rg,ba,t)}
        c=rg[t]; e=ba[t]
      }
      r+=c&255; g+=c>>>16; b+=e&255; a+=255
    }
    const m=fine*fine
    out[j]=r/m; out[j+1]=g/m; out[j+2]=b/m; out[j+3]=a/m
  }
  return out
}

// The mean of three by three pixels, at every other pixel.
function differ(A,B) {
  let cover=0, gone=0, off=0
  for (let y=1;y<H-1;y+=2) for (let x=1;x<W-1;x+=2) {
    const i=4*(y*W+x), a=A[i+3]>127, b=B[i+3]>127
    if (!a && !b) continue
    cover++
    if (a!==b) {off++; if (a) gone++; continue}
    let d=0
    for (let k=0;k<3;k++) {
      let s=0
      for (let v=-1;v<2;v++) for (let u=-1;u<2;u++) s+=A[i+4*(v*W+u)+k]-B[i+4*(v*W+u)+k]
      d+=Math.abs(s)/9
    }
    if (d>60) off++
  }
  return cover ? [off/cover,gone/cover] : [0,0]
}

const table=Int32Array.from({length:256},(_,n)=>{for (let k=0;k<8;k++) n=n&1 ? 0xedb88320^(n>>>1) : n>>>1; return n})
function png(width,height,rgb) {
  const crc=b=>{let c=-1; for (const x of b) c=table[(c^x)&255]^(c>>>8); return (c^-1)>>>0}
  const chunk=(name,data)=>{
    const body=Buffer.concat([Buffer.from(name),data]), out=Buffer.alloc(body.length+8)
    out.writeUInt32BE(data.length,0)
    body.copy(out,4)
    out.writeUInt32BE(crc(body),body.length+4)
    return out
  }
  const head=Buffer.alloc(13), rows=Buffer.alloc((3*width+1)*height)
  head.writeUInt32BE(width,0)
  head.writeUInt32BE(height,4)
  head.set([8,2,0,0,0],8)
  for (let y=0;y<height;y++) {
    const at=y*(3*width+1)
    rows[at]=1
    for (let x=0;x<3*width;x++) rows[at+1+x]=rgb[3*width*y+x]-(x>2 ? rgb[3*width*y+x-3] : 0)
  }
  return Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk('IHDR',head),chunk('IDAT',deflateSync(rows)),chunk('IEND',Buffer.alloc(0))])
}

// Both pictures cut to the building, scaled to one half of the sheet each.
function sheet(A,B,whole) {
  let l=W, r=0, t=H, b=0
  for (let y=0;y<H;y+=3) for (let x=0;x<W;x+=3) if (A[4*(y*W+x)+3]>127 || B[4*(y*W+x)+3]>127) {l=Math.min(l,x); r=Math.max(r,x); t=Math.min(t,y); b=Math.max(b,y)}
  const cw=whole ? W : 596, ch=whole ? H : 447, wide=whole ? W : Math.max(r-l,(b-t)*4/3,160)*1.08, x0=whole ? 0 : (l+r)/2-wide/2, y0=whole ? 0 : (t+b)/2-wide*3/8, q=wide/cw
  const width=2*cw+8, out=new Uint8Array(3*width*ch).fill(255)
  for (const [P,left] of [[A,0],[B,cw+8]]) for (let y=0;y<ch;y++) for (let x=0;x<cw;x++) {
    const n=Math.max(1,Math.ceil(q)), c=[0,0,0]
    for (let v=0;v<n;v++) for (let u=0;u<n;u++) {
      const px=Math.floor(x0+(x+(u+.5)/n)*q), py=Math.floor(y0+(y+(v+.5)/n)*q), i=4*(py*W+px), inside=px>=0 && px<W && py>=0 && py<H
      for (let k=0;k<3;k++) c[k]+=inside ? P[i+k] : sky[k]
    }
    for (let k=0;k<3;k++) out[3*(y*width+x+left)+k]=c[k]/n/n
  }
  return png(width,ch,out)
}

export function compare(near,far,bounds,whole) {
  const a=prepare(near), b=prepare(far), at=(z,distance,fov)=>{const c=camera(bounds,z,distance); return [shot(a,c,fov),shot(b,c,fov)]}
  const mean=list=>+(list.reduce((t,x)=>t+x,0)/list.length).toFixed(4)
  let worst=-1, best
  const phone=sides.map(z=>{
    const pair=at(z,40,52.8), d=differ(...pair)
    if (d[0]>worst) {worst=d[0]; best=pair}
    return d
  })
  const pc=sides.map(z=>differ(...at(z,300,29.9))[0])
  return {off:mean(phone.map(x=>x[0])),gone:mean(phone.map(x=>x[1])),worst:+worst.toFixed(4),pc:mean(pc),picture:sheet(...best,whole)}
}

// Compare what a folder holds with the published near versions.
export async function pictures(from,built,folder,codes,workers=4,whole=false) {
  mkdirSync(folder,{recursive:true})
  const rows=json(join(built,'index.json')), old=json(join(from,'index.json')), queue=rows.map((r,i)=>[r,old[i].proxy]).filter(([r])=>!codes.length || codes.includes(r.code) || codes.includes(r.uid))
  const result=[]
  await Promise.all(Array.from({length:Math.min(workers,queue.length)},()=>new Promise((done,fail)=>{
    const worker=new Worker(new URL(import.meta.url),{workerData:{from,built,folder,whole}})
    const next=()=>{
      const job=queue.shift()
      if (job) worker.postMessage(job)
      else worker.terminate().then(done)
    }
    worker.on('message',m=>{result.push(m); next()})
    worker.on('error',fail)
    next()
  })))
  result.sort((a,b)=>b.off-a.off)
  writeFileSync(join(folder,'result.json'),JSON.stringify(result))
  const percent=x=>(100*x).toFixed(1)
  const name=r=>`${r.code} ${r.uid} off ${percent(r.off)} %, gone ${percent(r.gone)} %, worst ${percent(r.worst)} %, at 300 m ${percent(r.pc)} %, ${r.full} near, ${r.old} before, ${r.far} now`
  writeFileSync(join(folder,'index.html'),'<!doctype html><meta charset="utf8"><title>Near and far</title><style>body{font:15px sans-serif;margin:12px}img{max-width:100%;display:block;margin:2px 0 14px}</style>'
    +result.map(r=>`<div>${name(r)}<img loading="lazy" src="${r.id}.png"></div>`).join('\n'))
  return result.map(r=>({...r,text:name(r)}))
}

if (!isMainThread && workerData?.built) {
  const {from,built,folder,whole}=workerData, places=json(join(built,'horizon/index.json'))
  parentPort.on('message',([row,old])=>{
    const {picture,...r}=compare(open(join(from,row.uid+'.bin')),openFar(built+'/',places[row.uid]),row.bounds,whole), id=row.code+'_'+row.uid
    writeFileSync(join(folder,id+'.png'),picture)
    parentPort.postMessage({id,code:row.code,uid:row.uid,full:row.triangles,old,far:row.proxy,...r})
  })
} else if (isMainThread && process.argv[1]===import.meta.filename) {
  const args=process.argv.slice(2), options={from:'public',workers:4}, plain=[]
  while (args.length) {
    const a=args.shift()
    if (a==='--near') options.near=true
    else if (a.startsWith('--')) options[a.slice(2)]=args.shift()
    else plain.push(a)
  }
  const [built,folder,...codes]=plain
  if (!folder) throw Error('node tools/lod/compare.mjs <built folder> <folder for pictures> [codes]')
  const list=await pictures(resolve(options.from,'buildings'),resolve(built),resolve(folder),codes.map(c=>c.toUpperCase()),+options.workers,options.near)
  for (const r of list) console.log(r.text)
}
