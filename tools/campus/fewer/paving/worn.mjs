// Which corners of paving have worn edges in the page today, for blocks.py: src/paver-edges.js
// finds the four edges of a stone in some places and not in others. Tiles in on stdin, one
// byte per corner out.
import fs from 'node:fs'
import { BufferAttribute, BufferGeometry } from 'three'

// What the modules of the page ask for when they load.
const nothing=()=>{}, store={getItem:()=>null,setItem:nothing,removeItem:nothing}
Object.defineProperty(globalThis,'navigator',{value:{userAgent:'Node',maxTouchPoints:0,platform:'Win32'},configurable:true})
for (const name of ['localStorage','sessionStorage']) Object.defineProperty(globalThis,name,{value:store,configurable:true})
Object.assign(globalThis,{location:{search:'',href:'http://localhost/'},matchMedia:()=>({matches:false}),window:globalThis,addEventListener:nothing,
  document:{hidden:false,addEventListener:nothing,getElementById:()=>null,createElement:()=>({getContext:()=>null,style:{}})}})
const { paverEdges }=await import('../../../../src/paver-edges.js')

const input=fs.readFileSync(0), data=input.buffer.slice(input.byteOffset,input.byteOffset+input.length)
for (let at=0;at<data.byteLength;) {
  const [n,m]=new Uint32Array(data,at,2), g=new BufferGeometry()
  at+=8
  g.setAttribute('position',new BufferAttribute(new Float32Array(data,at,3*n),3))
  at+=12*n
  g.setIndex(new BufferAttribute(new Uint32Array(data,at,m),1))
  at+=4*m
  g.setAttribute('finish',new BufferAttribute(new Uint8Array(data,at,4*n),4))
  at+=4*n
  paverEdges(g)
  const edges=g.attributes.paverEdge?.array, out=Buffer.alloc(n)
  if (edges) for (let i=0;i<n;i++) out[i]=edges[4*i] || edges[4*i+1] || edges[4*i+2] || edges[4*i+3] ? 1 : 0
  for (let sent=0;sent<n;) sent+=fs.writeSync(1,out,sent)
}
