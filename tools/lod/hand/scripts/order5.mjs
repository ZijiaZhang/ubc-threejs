// The place of every triangle of glb.mjs's file in the packed far version: near neighbours pack best in that order.
// node order5.mjs <code> <built folder> <out.json>
import {readFileSync,writeFileSync} from 'node:fs'
const T='../../', {openFar}=await import(T+'mesh.mjs'), {marked}=await import(T+'glass.mjs')
const [code,dir,out]=process.argv.slice(2), row=JSON.parse(readFileSync(dir+'/index.json')).find(r=>r.code===code), m=openFar(dir+'/',JSON.parse(readFileSync(dir+'/horizon/index.json'))[row.uid]), clear=marked(row,m,1), groups=new Map()
for (let t=0;t<m.count/3;t++) {
  const v=4*m.index[3*t], key=[...m.finish.subarray(v,v+4),clear[t]].join()
  if (!groups.has(key)) groups.set(key,[])
  groups.get(key).push(t)
}
writeFileSync(out,JSON.stringify([...groups.values()].flat()))
