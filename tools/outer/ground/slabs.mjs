// Flat faces of the page's own street furniture (public/props) round the homes and the village: slabs of its paths and curbs lie some
// centimetres over the ground and would come through what we lay: node slabs.mjs <public folder> <out.f32> x0 x1 z0 z1
import {readFileSync,writeFileSync,existsSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {decode} from '../../prop-codec.mjs'
const [pub,out,...box]=process.argv.slice(2), [x0,x1,z0,z1]=box.map(Number), D=pub+'/props/', T=[], K=[]
const cells=JSON.parse(readFileSync(D+'cells/index.json'))
for (const [tier,i,j,left,top,right,bottom] of JSON.parse(readFileSync(D+'index.json'))) {
  const key=tier+'_'+i+'_'+j
  for (const [id,b] of (cells[key] ?? [[left,top,right,bottom]]).entries()) {
    if (b[0]>x1 || b[2]<x0 || b[1]>z1 || b[3]<z0) continue
    const data=decode(readFileSync(D+(cells[key] ? 'cells/'+key+'_'+id : key)+'.bin')), [n]=new Uint32Array(data,0,2)
    const p=new Float32Array(data,8,3*n), ink=new DataView(data,8+12*n,4*n), at=8+19*n+n%4, I=new (n<65536 ? Uint16Array : Uint32Array)(data,at)
    for (let t=0;t+2<I.length;t+=3) {
      const [a,b,c]=[3*I[t],3*I[t+1],3*I[t+2]], ux=p[b]-p[a],uy=p[b+1]-p[a+1],uz=p[b+2]-p[a+2],vx=p[c]-p[a],vy=p[c+1]-p[a+1],vz=p[c+2]-p[a+2]
      const nx=uy*vz-uz*vy,ny=uz*vx-ux*vz,nz=ux*vy-uy*vx, l=Math.hypot(nx,ny,nz)
      if (l<1e-7 || Math.abs(ny)<.94*l) continue
      for (const q of [a,b,c]) T.push(p[q],p[q+1],p[q+2])
      K.push(ink.getUint32(4*I[t],true))
    }
  }
}
writeFileSync(out,Buffer.from(Float32Array.from(T).buffer)); writeFileSync(out+'.kind',Buffer.from(Uint32Array.from(K).buffer)); console.log(K.length,'flat faces')
