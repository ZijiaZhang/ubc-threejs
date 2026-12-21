// Replace the old strips and identical diamonds after pack-props.mjs.
// Supply the raw Three-space body from the Rose Garden Blender exporter.
// All other props retain their original geometry, normals and material IDs.
import assert from 'node:assert/strict'
import {readFileSync as read,writeFileSync as write} from 'node:fs'
import {encode,decode} from './prop-codec.mjs'

const trim=new Set([0x38532308,0x516f2e00,0x586c3a00])
const profile=[.359,.360,.366,.635,.641,.697,.702,.705]
function clipped(p,i) {
  // RoseGarden/Parterre.py: the same greens also occur on rose stems.
  const x=p[i]-10.44009164, z=p[i+2]+55.54872128
  const u=.88294759*x-.46947156*z, v=-.46947156*x-.88294759*z
  const h=p[i+1]-82.53+.019*(u+74.4)-.011*Math.abs(v-296.15)
  for (const level of profile) if (Math.abs(h-level)<.00022) return true
  return false
}

function oldTip(p,a,b,c) {
  // Both halves of the old flat diamond share this fixed 8 cm diagonal.
  for (const i of [b,c]) {
    if (Math.abs(p[i]-p[a]-.070636)<.0002 &&
        Math.abs(p[i+1]-p[a+1]+.01)<.0002 &&
        Math.abs(p[i+2]-p[a+2]+.037558)<.0002) return true
  }
  return false
}


// Use the same tile layout for the existing pack and the Blender export.
function mesh(data) {
  const [n,m]=new Uint32Array(data,0,2)
  const Index=n<65536?Uint16Array:Uint32Array
  return {n,p:new Float32Array(data,8,n*3),c:new DataView(data,8+n*12,4*n),
    normal:new Int8Array(data,8+16*n,3*n),ids:new Index(data,8+19*n+n%4,m)}
}

const input=read(process.argv[2])
const source=mesh(input.buffer.slice(input.byteOffset,input.byteOffset+input.length))
const dir='public/props/'
const rows=JSON.parse(read(dir+'index.json')),cells=JSON.parse(read(dir+'cells/index.json'))
const files=new Map(), additions=new Map()
// Family 10 is reserved for the complete replacement mesh. Some tree
// wells have identical RGB bytes on individual leaves in family 8.
const body=0x425e280a
let strips=0,tips=0,replaced=0
for(let i=0;i<source.ids.length;i+=3) {
  const j=3*source.ids[i]
  const x=source.p[j],z=source.p[j+2]
  assert(x>-222&&x<-171&&z>-309&&z<-263,'Bad garden transform')
  const key='0_'+Math.floor(x/96)+'_'+Math.floor(z/96)
  if(!additions.has(key)) additions.set(key,[])
  additions.get(key).push(source.ids[i],source.ids[i+1],source.ids[i+2])
}

// Compact in original order. Only new vertices need grid quantisation.
function pack(parts) {
  let n=0,len=0
  for (const part of parts) {
    const map=part.map=new Int32Array(part.g.n).fill(-1)
    for (const i of part.ids) map[i]=0
    for (let i=0;i<map.length;i++) if(map[i]>=0) map[i]=n++
    len+=part.ids.length
  }
  const out=new ArrayBuffer(8+19*n+n%4+len*(n<65536 ? 2 : 4))
  new Uint32Array(out,0,2).set([n,len])
  const result=mesh(out)
  let tail=0
  for(const {g,ids,map} of parts) {
    for (let i=0;i<g.n;i++) {
      const j=map[i]
      if(j<0) continue
      result.c.setUint32(4*j,g===source ? body : g.c.getUint32(4*i))
      for(let q=0;q<3;q++) {
        const f=g.p[3*i+q]
        result.p[3*j+q]=g===source ? Math.round(f*8192)/8192 : f
        result.normal[3*j+q]=g.normal[3*i+q]
      }
    }
    for(const id of ids) result.ids[tail++]=map[id]
  }
  return encode(out)
}

for(const row of rows) {
  const key=row.slice(0,3).join('_')
  if(row[3]>-171||row[4]>-263||row[5]<-222||row[6]<-309) continue
  const parts=cells[key]??[row.slice(3,7)]
  for(const [i,box] of parts.entries()) {
    const file=dir+(cells[key]?'cells/'+key+'_'+i:key)+'.bin'
    const g=mesh(decode(read(file))), ids=[]
    const before=g.ids.length
    for(let j=0;j<before;j+=3) {
      const a=g.ids[j],b=g.ids[j+1],c=g.ids[j+2],colour=g.c.getUint32(a*4)
      if(colour===body) {replaced++;continue}
      if(trim.has(colour)) {
        if(oldTip(g.p,3*a,3*b,3*c)) {tips++;continue}
        if(clipped(g.p,3*a)&&clipped(g.p,3*b)&&clipped(g.p,3*c)) {strips++;continue}
      }
      ids.push(a,b,c)
    }
    const add=additions.get(key)??[]
    if(!add.length&&before===ids.length) continue
    if(add.length) {
      assert(!cells[key])
      for(const v of add) {
        const x=source.p[3*v],z=source.p[3*v+2]
        row[3]=Math.min(row[3],Math.floor(x));row[5]=Math.max(row[5],Math.ceil(x))
        row[4]=Math.min(row[4],Math.floor(z));row[6]=Math.max(row[6],Math.ceil(z))
      }
      additions.delete(key)
    }
    const packet=pack([{g,ids},{g:source,ids:add}])
    if(cells[key]) box[4]=packet.length
    else row[8]=packet.length
    row[7]+=(ids.length+add.length-before)/3
    files.set(file,packet)
  }
}
assert.equal(additions.size,0)
if(replaced) assert.equal(strips+tips,0)
else assert.deepEqual([strips,tips],[2500,4288])
console.log({strips,tips,replaced,body:source.ids.length/3,changed:files.size})
for(const [path,packet] of files) {
  console.log(path,packet.length)
  write(path,packet)
}
write(dir+'index.json',JSON.stringify(rows))
write(dir+'cells/index.json',JSON.stringify(cells))
