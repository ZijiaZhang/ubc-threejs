// Fewer triangles between the corners of a mesh, for strips.py: the mesh in on stdin,
// the new indices out. three.js brings the simplifier of meshoptimizer along.
import fs from 'node:fs'
import { MeshoptSimplifier as simplifier } from 'three/examples/jsm/libs/meshopt_simplifier.module.js'

await simplifier.ready
simplifier.useExperimentalFeatures=true
const input=fs.readFileSync(0), data=input.buffer.slice(input.byteOffset,input.byteOffset+input.length)
const [n,m]=new Uint32Array(data,0,2), tolerance=new Float32Array(data,8,1)[0]
let at=12
const take=(Kind,size)=>{ const a=new Kind(data,at,size); at+=a.byteLength; return a }
const tile=take(Uint32Array,n), lock=Uint8Array.from(take(Uint32Array,n)), place=take(Float32Array,3*n), extra=take(Float32Array,9*n), index=take(Uint32Array,m)
// One number for all corners of a tile that look the same.
const seen=new Map(), same=new Uint32Array(n), look=new Float32Array(6*n)
for (let v=0;v<n;v++) {
  const own=extra.subarray(9*v,9*v+9)
  const key=[tile[v],...place.subarray(3*v,3*v+3),...own.subarray(3),...own.subarray(0,3).map(x=>Math.round(3*x))].join()
  if (!seen.has(key)) seen.set(key,v)
  same[v]=seen.get(key)
  look.set(own.subarray(3),6*v)
}
const [result]=simplifier.simplifyWithAttributes(index.map(v=>same[v]),place,3,look,6,[2,2,2,2,.4,.4],lock,3,tolerance,['ErrorAbsolute','Sparse'])
const out=Buffer.from(new Uint32Array(result).buffer)
for (let sent=0;sent<out.length;) sent+=fs.writeSync(1,out,sent)
