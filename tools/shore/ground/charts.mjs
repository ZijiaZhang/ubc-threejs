// Light charts and light map stitching of every cell that gave faces to the shore:
//   [PROJECT=<folder of the page> LIGHT=<folder ubc-lightmaps>/v2/] node tools/shore/ground/charts.mjs
// Runs the clone's own shapeForAtlas (with closeFaces) and the published charts. A cell that is refused would lose its light.
import {readFileSync,writeFileSync,existsSync,mkdirSync,realpathSync} from 'node:fs'
import {dirname,resolve} from 'node:path'
import {fileURLToPath} from 'node:url'
import {gunzipSync} from 'node:zlib'
globalThis.matchMedia=()=>({matches:false,addEventListener(){}}); 
const src=new URL('../../../src/',import.meta.url), S=src.href, PROJECT=process.env.PROJECT??dirname(realpathSync(fileURLToPath(new URL('../../../node_modules',import.meta.url)))), LM=process.env.LIGHT??resolve(PROJECT,'../ubc-lightmaps/v2')+'/'
const {decodeTerrain}=await import(S+'terrain-codec.js'), {edgeIndex,shapeLawn}=await import(S+'lawn-edge.js'), {openGround}=await import(S+'open-ground.js')
const take=(f,name)=>{const t=readFileSync(new URL(f,src),'utf8'), a=t.search(new RegExp('function '+name+'\\(')), b=t.indexOf('\n}',a); return t.slice(a,b+2)}
const stitch=new Function('return '+take('atlas-uv.js','stitch'))()
const closeFaces=new Function('return '+take('shore-ground.js','closeFaces'))()
const shape=new Function('shapeLawn','openGround','compactSources','mobile','features','closeFaces',take('terrain-cells.js','shapeForAtlas')+';return shapeForAtlas')
const off=JSON.parse(readFileSync(new URL('../../../public/shore/ground/faces.json',import.meta.url))), ab=b=>b.buffer.slice(b.byteOffset,b.byteOffset+b.length), lawn=edgeIndex(ab(gunzipSync(readFileSync(PROJECT+'/public/ground/cells/lawn-edge.bin'))))
const rows=new Map(JSON.parse(gunzipSync(readFileSync(LM+'index.bin'))).meshes.map(m=>[m[0],m])), fn=shape(shapeLawn,openGround,()=>{},false,{atlas:true},closeFaces)
let cells=0,charts=0,dead=0,want=0,bad=0,t0=0,ms=0
for (const [name,{ranges:r}] of Object.entries(off)) {
  const raw=gunzipSync(readFileSync(PROJECT+'/public/ground/cells/'+name+'.bin')), data=decodeTerrain(raw); t0=performance.now()
  const o=fn(data,lawn.get(name),name,r); ms+=performance.now()-t0; cells++; for (let i=0;i<r.length;i+=2) want+=r[i+1]-r[i]
  let k=0; for (let i=0;i<data.index.length;i+=3) if (data.index[i]===data.index[i+1]&&data.index[i]===data.index[i+2]) k++; dead+=k
  const m=rows.get('ground/cells/'+name); if (!m) continue
  charts++
  try { const b=gunzipSync(Buffer.concat(Array.from({length:m[2]},(_,i)=>readFileSync(LM+m[1]+'/uv-'+i+'.bin')))), a=b.buffer.slice(b.byteOffset,b.byteOffset+b.length), [n,e,p]=new Uint32Array(a,0,3), size=n+e, by=new Uint8Array(a,16,4*size)
    if (n!==o.count) throw Error('count '+n+' '+o.count)
    const count=data.xyz.length/3, uv=new Float32Array(3*(count+e)); let q=[0,0,0,0]
    for (let i=0;i<size;i++) { q=q.map((v,j)=>(v+by[i+j*size])&255); const u=q[0]+256*q[1],v=q[2]+256*q[3]; if (u===65535&&v===65535) continue; const d=i>=n?count+i-n:i; uv[3*d]=u/4;uv[3*d+1]=v/4;uv[3*d+2]=m[1] }
    stitch({attributes:{position:{count,array:data.xyz}},index:{array:data.index}},n,null,o.splits,new Uint32Array(a.slice(16+4*size,16+4*size+4*e)),new Uint32Array(a.slice(16+4*(size+e),16+4*(size+e)+24*p)),uv)
  } catch(e) { bad++; if (bad<6) console.log(name,e.message) }
}
console.log('cells',cells,'faces to switch',want,'faces that are points afterwards',dead,'(shapeLawn can split one face into several)','light map charts',charts,'refused by stitch',bad,'reshaping',ms.toFixed(0),'ms for all cells')
