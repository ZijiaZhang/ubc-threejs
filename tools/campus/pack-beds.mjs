// node tools/campus/pack-beds.mjs [path/to/garden.json]
// The input uses Y-up metres and Blender's per-face linear LeafTint.
import assert from 'node:assert/strict'
import { readFileSync, mkdirSync, writeFileSync } from 'node:fs'
import { gzipSync } from 'node:zlib'

const source=process.argv[2] ?? 'test-results/modular/props-cache/garden.json'
const {models,beds}=JSON.parse(readFileSync(source))
const dir='public/beds/'
mkdirSync(dir,{recursive:true})
let bytes=0, largest=0
function save(name,arrays) {
  const out=gzipSync(Buffer.concat(arrays.map(a=>Buffer.from(a.buffer))),{level:9})
  writeFileSync(dir+name+'.bin',out)
  bytes+=out.length
  largest=Math.max(largest,out.length)
}

// Three orthographic views share a texture. Rasterize the actual leaves,
// including the spaces between them. Downsample premultiplied pigment so
// linear filtering and mipmapping do not leave black rims.
const size=64
function project({p,t,rgba},span) {
  const side=size*2
  const image=new Uint8Array(3*size*size*4)
  const axes=[[0,1,2],[2,1,0],[0,2,1]]
  axes.forEach(([u,v,w],layer)=>{
    const pixels=new Int32Array(side*side).fill(-1)
    const depth=new Float32Array(side*side).fill(-Infinity)
    const plane=p.map(a=>[(a[u]/span+.5)*side-.5,(a[v]/span+.5)*side-.5,a[w]])
    for(let i=0;i<t.length;i++) {
      const [[x,y,z],[bx,by,bz],[cx,cy,cz]]=t[i].map(id=>plane[id])
      const dx=bx-x,dy=by-y,ex=cx-x,ey=cy-y, det=dx*ey-ex*dy
      if(Math.abs(det)<1e-8) continue
      for(let j=Math.ceil(Math.min(y,by,cy));j<=Math.max(y,by,cy);j++) {
        for(let k=Math.ceil(Math.min(x,bx,cx));k<=Math.max(x,bx,cx);k++) {
          const a=((k-x)*ey-(j-y)*ex)/det, b=(dx*(j-y)-dy*(k-x))/det
          if(a<0 || b<0 || a+b>1) continue
          const d=z+a*(bz-z)+b*(cz-z), index=j*side+k
          if(d>depth[index]) { pixels[index]=i;depth[index]=d }
        }
      }
    }
    for(let y=0;y<size;y++) for(let x=0;x<size;x++) {
      const i=(layer*size*size+y*size+x)*4, j=2*(y*side+x)
      const sum=[0,0,0,0]
      for(const k of [j,j+1,j+side,j+side+1]) if(pixels[k]>=0) {
        const c=rgba[pixels[k]]
        for(let d=0;d<3;d++) sum[d]+=Math.sqrt(c[d])
        sum[3]++
      }
      for(let d=0;d<4;d++) image[i+d]=Math.round(sum[d]*255/4)
    }
  })
  return image
}

// Split a vertex only where two faces use different pigments. Preserve the
// Blender normal even across a split. LeafTint alpha is transmission, not coverage.
const library=models.map((model,id)=>{
  const {name,p,n,t,rgba}=model
  assert(p.length===n.length && t.length===rgba.length && t.length)
  const span=2.08*Math.max(...p.flat().map(Math.abs))
  const xyz=[],normal=[],tint=[],indices=[],seen=new Map()
  t.forEach((face,i)=>{
    const c=rgba[i]
    assert(face.length===3 && c.length===4 && c.every(x=>x>=0&&x<=1))
    const ink=c.map((x,j)=>Math.round(255*(j===3?x:Math.sqrt(x))))
    for(const a of face) {
      const key=a+','+ink.join(',')
      if(!seen.has(key)) {
        assert(p[a].every(x=>Math.abs(x)<=1) && n[a].every(x=>Math.abs(x)<=1.00001))
        seen.set(key,seen.size)
        for(const x of p[a]) xyz.push(Math.round(x*32767))
        for(const x of n[a]) normal.push(Math.round(x*127))
        tint.push(...ink)
      }
      indices.push(seen.get(key))
    }
  })
  assert(seen.size<65535)
  save('m'+id,[new Uint16Array(indices),new Int16Array(xyz),new Int8Array(normal),new Uint8Array(tint)])
  save('v'+id,[project(model,span)])
  const transmission=rgba.reduce((sum,c)=>sum+c[3],0)/t.length
  return {name,n:seen.size,faces:t.length,span,transmission,count:0}
})

const tiles=new Map()
let instances=0,triangles=0
for(const bed of beds) for(const row of bed.placements) {
  const [id,x,y,z,angle,sx,sy,sz]=row
  assert(row.every(Number.isFinite) && library[id] && Math.min(sx,sy,sz)>0)
  const x0=Math.floor(x/64)*64,z0=Math.floor(z/64)*64
  const file='c'+x0+'_'+z0
  if(!tiles.has(file)) tiles.set(file,{file,x0,z0,rows:[]})
  const tile=tiles.get(file)
  const word=[id,Math.floor((x-x0)*1024),Math.round(y*512),Math.floor((z-z0)*1024),
    Math.round(angle*65536/(2*Math.PI))&65535,...[sx,sy,sz].map(s=>Math.round(s*16384))]
  assert(word.every(x=>x>=0 && x<=65535))
  tile.rows.push(...word)
  library[id].count++
  instances++
  triangles+=library[id].faces
}
const cells=Array.from(tiles.values(),({file,x0,z0,rows})=>{
  save(file,[new Uint16Array(rows)])
  return [file,x0,z0]
})
const manifest=JSON.stringify({size,models:library,cells})
writeFileSync(dir+'index.json',manifest)
console.log({beds:beds.length,models:models.length,instances,triangles,cells:cells.length,
  manifest:manifest.length,bytes,largest})
