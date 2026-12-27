// node seen.mjs CODE...: glb/<code>-near.glb, -far.glb and -seen.f32: square metres that one sees of each near
// triangle, the mean of 12 directions at eye level, in the order of the GLB
import {readFileSync,writeFileSync} from 'node:fs'
import {execFileSync} from 'node:child_process'
const W='../../../', S=import.meta.dirname, P=process.env.DATA ?? 'public'
const {open,openFar}=await import('file:///'+W+'mesh.mjs'), {parallel,project,paint}=await import('file:///'+W+'raster.mjs'), {marked}=await import('file:///'+W+'glass.mjs')
const grouped=(m,clear)=>{
  const groups=new Map()
  for (let t=0;t<m.count/3;t++) {const v=4*m.index[3*t], kind=m.finish[v+3]>7?4:m.finish[v+3], key=[kind,m.finish[v],m.finish[v+1],m.finish[v+2],clear[t]].join(); if(!groups.has(key))groups.set(key,[]); groups.get(key).push(t)}
  return [...groups.values()].flat()
}
const base=process.env.BASE||S+'/../shells'
for (const code of process.argv.slice(2)) {
  if(!process.env.FARONLY) execFileSync('node',[W+'glb.mjs',code,S+'/glb/'+code+'-near.glb','--from',P])
  execFileSync('node',[W+'glb.mjs',code,S+'/glb/'+code+'-far.glb','--built',base,'--from',P])
  const rowF=JSON.parse(readFileSync(base+'/index.json')).find(r=>r.code===code), mf=openFar(base+'/',JSON.parse(readFileSync(base+'/horizon/index.json'))[rowF.uid]), of=grouped(mf,marked(rowF,mf,1))
  writeFileSync(S+'/glb/'+code+'-far.i32',Buffer.from(Int32Array.from(of).buffer))
  if(process.env.FARONLY) continue
  const row=JSON.parse(readFileSync(P+'/buildings/index.json')).find(r=>r.code===code), m=open(P+'/buildings/'+row.uid+'.bin'), T=m.count/3, seen=new Float32Array(T), clear=marked(row,m)
  const px=Math.max(.035,Math.sqrt((row.bounds[3]-row.bounds[0]+row.bounds[5]-row.bounds[2])*(row.bounds[4]-row.bounds[1]+3)/1.2e6))
  for (let i=0;i<12;i++) {
    const v=parallel(row.bounds,i*Math.PI/6+.19,i%2?.02:-.1,px), n=v.W*v.H, ids=new Int32Array(n).fill(-1)
    paint(...project(v,m.position,m.n),m.index,0,T,v.W,v.H,new Float32Array(n).fill(-1e9),ids,0,clear)
    for (const t of ids) if (t>=0) seen[t]+=px*px/12
  }
  const list=grouped(m,clear)
  const out=new Float32Array(T); let k=0; for (const t of list) out[k++]=seen[t]
  writeFileSync(S+'/glb/'+code+'-seen.f32',Buffer.from(out.buffer)); console.log(code,T,px.toFixed(3),seen.reduce((a,b)=>a+b,0).toFixed(0)+' m2')
}
