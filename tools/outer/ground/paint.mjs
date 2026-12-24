// Middle and colour of every painted triangle of the page's ground beyond x0: node paint.mjs <public folder> <out.f32> x0
import {readFileSync,writeFileSync} from 'node:fs'; import {gunzipSync} from 'node:zlib'; import {decodeTerrain} from '../../../src/terrain-codec.js'
const [pub,out,x0]=process.argv.slice(2), G=pub+'/ground/cells/', T=[]
for (const [n,ts] of JSON.parse(readFileSync(G+'index.json'))) for (let i=0;i<ts.length;i++) { const q=decodeTerrain(gunzipSync(readFileSync(G+n+'.'+i+'.bin')))
 for (let t=q.index.length-q.paint;t<q.index.length;t+=3) { const v=[0,1,2].map(j=>3*q.index[t+j]); const x=(q.xyz[v[0]]+q.xyz[v[1]]+q.xyz[v[2]])/3,z=(q.xyz[v[0]+2]+q.xyz[v[1]+2]+q.xyz[v[2]+2])/3; if (x>Number(x0)) T.push(x,z,q.finish[2*q.index[t]]) } }
writeFileSync(out,Buffer.from(Float32Array.from(T).buffer)); console.log(T.length/3)
