// node tools/shore/ground/base.mjs : public/shore/ground/base.bin, the page's 8 m grid with the new shore in it (packBase of terrain-fallback.js).
import {readFileSync,writeFileSync,readdirSync,renameSync,realpathSync} from 'node:fs'
import {gunzipSync,gzipSync} from 'node:zlib'
import {pathToFileURL,fileURLToPath} from 'node:url'
import {dirname,resolve} from 'node:path'
globalThis.matchMedia=()=>({matches:false,addEventListener(){}})
const here=dirname(fileURLToPath(import.meta.url)), web=process.env.WEB ?? resolve(here,'../../..'), P=process.env.SITE ?? resolve(realpathSync(web+'/node_modules'),'../public')      // the project that lends its node_modules
const load=f=>import(pathToFileURL(web+'/src/'+f).href)
const {packBase}=await load('terrain-fallback.js'), {decodeTerrain}=await load('terrain-codec.js'), {decodePiece}=await load('shore-ground.js')
const G=web+'/public/shore/ground/', ab=b=>b.buffer.slice(b.byteOffset,b.byteOffset+b.length), open=f=>ab(gunzipSync(readFileSync(f)))
const faces=JSON.parse(readFileSync(G+'faces.json')), rows=JSON.parse(readFileSync(P+'/ground/cells/index.json')), list=[]
for (const [name,parts] of rows) parts.forEach((_,i)=>list.push(name+'.'+i))
// One list of triangles: the old cells without the faces that went, then the shore.
const extra=new Map()
for (const f of readdirSync(G+'1')) {
  const buffer=open(G+'1/'+f), n=new Uint32Array(buffer,0,1)[0], head=new Uint32Array(buffer,0,1+2*n)
  for (let k=0;k<n;k++) { const p=decodePiece(buffer,head[1+2*k]); extra.set('shore '+p.i+' '+p.j,p) }
}
const names=new Set(rows.map(([n])=>n)), sector=n=>n.replace(/\.\d+$/,'')
function original(name) {
  const xyz=[],index=[],finish=[]; let base=0
  const add=(d,dead)=>{ const end=d.index.length-(d.paint??0); for (let i=0;i<d.xyz.length;i++) xyz.push(d.xyz[i]); for (let i=0;i<d.finish.length;i++) finish.push(d.finish[i]); for (let t=0;t<end;t+=3) if (!dead?.(d.sources?d.sources[t/3]:t/3)) index.push(d.index[t]+base,d.index[t+1]+base,d.index[t+2]+base); base+=d.xyz.length/3 }
  if (extra.has(name)) add(extra.get(name))
  else for (const c of list.filter(c=>sector(c)===name)) { const r=faces[c]?.ranges; add(decodeTerrain(new Uint8Array(open(P+'/ground/cells/'+c+'.bin'))),r&&(s=>{for(let i=0;i<r.length;i+=2)if(s>=r[i]&&s<r[i+1])return true;return false})) }
  return {xyz,index,finish,paint:0}
}
// packBase takes the size of the grid from sector names: hand it the sectors, and the shore pieces along with one of them.
const all=[...names], first=all[0], pieces=[...extra.keys()]
const bytes=packBase(all,name=>{ const a=original(name); if (name===first) for (const p of pieces) { const b=original(p), n=a.xyz.length/3; for (const v of b.xyz) a.xyz.push(v); for (const v of b.finish) a.finish.push(v); for (const v of b.index) a.index.push(v+n) } return a })
const old=new Uint8Array(open(P+'/ground/cells/base.bin')); if (old.length!==bytes.length) throw Error('The grid has another size '+old.length+' '+bytes.length)
// The grid is drawn under a sector until all its old cells have come. On the cut slopes of the strip it would stand above the shore: lower it there.
function sink(data) {
  const [left,top,nx,nz]=data, N=32, STEP=8, w=nx*N+1, h=nz*N+1, size=w*h, ox=(left-5)*256, oz=(12-top)*256, q=new Int16Array(2*size), un=c=>(c>>>1)^-(c&1), last=k=>k%w===w-1||k+w>=size, mean=k=>Math.round((q[k]+q[k+1]+q[k+w]+q[k+w+1])/4)
  for (let k=0;k<size;k++) q[k]=un(data[4+k]|data[4+size+k]<<8)+(q[k-1]||0)+(q[k-w]||0)-(q[k-w-1]||0)
  for (let k=0;k<size;k++) if (!last(k)) q[size+k]=un(data[4+2*size+k]|data[4+3*size+k]<<8)+mean(k)
  const pack=out=>{ const put=(o,k,r)=>{ const d=(r<<16)>>16, c=(d<<1)^(d>>31); out[o+k]=c; out[o+size+k]=c>>>8 }
    for (let k=0;k<size;k++) put(4,k,q[k]-(q[k-1]||0)-(q[k-w]||0)+(q[k-w-1]||0))
    for (let k=0;k<size;k++) if (!last(k)) put(4+2*size,k,q[size+k]-mean(k)) }
  const same=data.slice(); pack(same); if (Buffer.compare(Buffer.from(same),Buffer.from(data))) throw Error('base grid: packing does not give the same bytes back')
  // heights of the shore on 1 m nodes, from its coarse and its fine tiles: the lower of the two
  const low=new Map()
  for (const l of [1,0]) for (const f of readdirSync(G+l)) {
    const buffer=open(G+l+'/'+f), n=l ? new Uint32Array(buffer,0,1)[0] : 1, head=l ? new Uint32Array(buffer,0,1+2*n) : [1,0]
    for (let c=0;c<n;c++) { const p=decodePiece(buffer,head[1+2*c]), v=p.xyz, ix=p.index
      for (let t=0;t<ix.length;t+=3) { const [A,B,C]=[ix[t]*3,ix[t+1]*3,ix[t+2]*3], ax=v[A],az=v[A+2],bx=v[B],bz=v[B+2],cx=v[C],cz=v[C+2], d=(bx-ax)*(cz-az)-(cx-ax)*(bz-az); if (Math.abs(d)<1e-6) continue
        for (let z=Math.ceil(Math.min(az,bz,cz));z<=Math.max(az,bz,cz);z++) for (let x=Math.ceil(Math.min(ax,bx,cx));x<=Math.max(ax,bx,cx);x++) { const u=((x-ax)*(cz-az)-(cx-ax)*(z-az))/d, r=((bx-ax)*(z-az)-(x-ax)*(bz-az))/d; if (u<-1e-6||r<-1e-6||u+r>1+1e-6) continue; const y=v[A+1]*(1-u-r)+v[B+1]*u+v[C+1]*r, key=(z+4096)*8192+x+4096; if (!(low.get(key)<=y)) low.set(key,y) } } } }
  const over=new Float32Array(size); let cells=0, most=0
  for (const [key,y] of low) { const z=Math.floor(key/8192)-4096, x=key%8192-4096, i=Math.min(w-2,Math.floor((x-ox)/STEP)), j=Math.min(h-2,Math.floor((z-oz)/STEP)); if (i<0||j<0) continue
    const k=i+j*w, u=(x-ox)/STEP-i, v=(z-oz)/STEP-j, m=q[size+k]/200, du=Math.abs(u-.5), dv=Math.abs(v-.5), e=2*Math.max(du,dv), [a,b,s]=du>dv ? (u<.5?[q[k],q[k+w],v]:[q[k+1],q[k+w+1],v]) : (v<.5?[q[k],q[k+1],u]:[q[k+w],q[k+w+1],u]), at=e<1e-6?.5:(s-.5)/e+.5
    const base=m*(1-e)+(a*(1-at)+b*at)/200*e-.4; over[k]=Math.max(over[k],Math.min(6,base-y+.05)) }
  const down=new Float32Array(size)
  for (let k=0;k<size;k++) if (over[k]>0) { cells++; most=Math.max(most,over[k]); for (const n of [k,k+1,k+w,k+w+1]) down[n]=Math.max(down[n],over[k]) }
  for (let k=0;k<size;k++) if (!last(k)) q[size+k]-=Math.round(200*Math.max(over[k],(down[k]+down[k+1]+down[k+w]+down[k+w+1])/4))
  for (let k=0;k<size;k++) q[k]-=Math.round(200*down[k])
  pack(data)
  console.log('base grid lowered in',cells,'cells of 8 m, at most',most.toFixed(2),'m')
}
sink(bytes)
const z=gzipSync(bytes,{level:9}); writeFileSync(G+'base.bin.part',z); renameSync(G+'base.bin.part',G+'base.bin'); console.log('base.bin',z.length,'bytes, old',readFileSync(P+'/ground/cells/base.bin').length)
