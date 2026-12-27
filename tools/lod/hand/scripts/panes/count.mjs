import fs from 'node:fs'
import {gzipSync} from 'node:zlib'
import {windows} from './windows.mjs'
import {open,encode} from '../../../mesh.mjs'
const P=(process.env.DATA ?? 'public/')+'buildings/',rows=JSON.parse(fs.readFileSync(P+'index.json')),table=JSON.parse(fs.readFileSync('table.json')).buildings
const names=['rest','pane','plate','blade','cross','run','clear run','blind'], set={},codes=[]
for (const a of process.argv.slice(2)) {const [k,v]=a.split('='); if (v===undefined) codes.push(k); else set[k]=+v}
export function some(m,keep) {
  const place=new Map(),pos=[],nor=[],fin=[],ids=[]
  for (let t=0;t<m.count/3;t++) if (keep(t)) for (let k=0;k<3;k++) {const i=m.index[3*t+k]; if (!place.has(i)) {place.set(i,pos.length/3); pos.push(...m.position.subarray(3*i,3*i+3)); nor.push(...m.normal.subarray(3*i,3*i+3)); fin.push(...m.finish.subarray(4*i,4*i+4))} ids.push(place.get(i))}
  return {n:pos.length/3,count:ids.length,position:new Float32Array(pos),normal:Int8Array.from(nor),finish:Uint8Array.from(fin),index:pos.length/3<65536 ? Uint16Array.from(ids) : Uint32Array.from(ids)}
}
if (process.argv[1]===import.meta.filename) for (const c of codes) {
  const row=rows.find(r=>r.code===c),{mesh,what,note}=windows(open(P+row.uid+'.bin'),row,set),n=Array(8).fill(0)
  for (const w of what) n[w]++
  console.log(c,'now',row.proxy,'tool',(table[c] ?? table[row.uid])?.triangles,'rooms',note.otherRooms,names.map((x,i)=>`${x} ${n[i]}${i ? ' ('+Math.round(gzipSync(encode(some(mesh,t=>what[t]===i)),{level:9}).length/100)/10+'K)' : ''}`).join('  '))
}
