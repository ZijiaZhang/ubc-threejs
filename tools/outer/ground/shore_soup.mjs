// The ground of the beaches (tools/shore/ground) as plain triangles: node shore_soup.mjs <public folder> <out.f32> x0 x1 z0 z1
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
const [pub,out,...box]=process.argv.slice(2), [x0,x1,z0,z1]=box.map(Number), G=pub+'/shore/ground/'
// The decoder of the page itself; its file cannot be loaded without a browser.
const text=readFileSync(new URL('../../../src/shore-ground.js',import.meta.url),'utf8'), from=text.indexOf('function decodePiece'), to=text.indexOf('\n}\n',from)+3
const decodePiece=new Function('TILE','MAGIC','SKY',text.slice(from,to)+'return decodePiece')(128,0x31474853,{sun:0,gold:1,night:2})
const T=[], K=[]
for (const [i,j] of JSON.parse(readFileSync(G+'manifest.json')).tiles) {
  if ((i+1)*128<x0 || i*128>x1 || (j+1)*128<z0 || j*128>z1) continue
  let raw
  try { raw=readFileSync(`${G}0/${i}_${j}.bin`) } catch { continue }
  const b=gunzipSync(raw), q=decodePiece(b.buffer.slice(b.byteOffset,b.byteOffset+b.length))
  for (let t=0;t<q.index.length;t+=3) {
    const v=[0,1,2].map(k=>3*q.index[t+k])
    for (const a of v) T.push(q.xyz[a],q.xyz[a+1],q.xyz[a+2])
    K.push(q.finish[2*q.index[t]])
  }
}
writeFileSync(out,Buffer.from(Float32Array.from(T).buffer)); writeFileSync(out+'.kind',Uint8Array.from(K)); console.log(K.length,'triangles')
