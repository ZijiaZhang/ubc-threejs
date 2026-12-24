// The page's own terrain round the homes and the village as plain triangles: node ground.mjs <public folder> <out.f32> x0 x1 z0 z1
import {readFileSync,writeFileSync,existsSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
const [pub,out,...box]=process.argv.slice(2), [x0,x1,z0,z1]=box.map(Number)
const {decodeTerrain}=await import('../../../src/terrain-codec.js')
const G=pub+'/ground/cells/', T=[], K=[]
for (const [n,ts] of JSON.parse(readFileSync(G+'index.json'))) for (let i=0;i<ts.length;i++) {
  const q=decodeTerrain(gunzipSync(readFileSync(G+n+'.'+i+'.bin')))
  for (let t=0;t<q.index.length-q.paint;t+=3) {
    const k=q.finish[2*q.index[t]], v=[0,1,2].map(j=>3*q.index[t+j])
    const x=v.map(a=>q.xyz[a]), z=v.map(a=>q.xyz[a+2])
    if (k===20 || Math.min(...x)>x1 || Math.max(...x)<x0 || Math.min(...z)>z1 || Math.max(...z)<z0) continue
    for (const a of v) T.push(q.xyz[a],q.xyz[a+1],q.xyz[a+2])
    K.push(k)
  }
}
writeFileSync(out,Buffer.from(Float32Array.from(T).buffer)); writeFileSync(out+'.kind',Uint8Array.from(K)); console.log(K.length,'triangles')
