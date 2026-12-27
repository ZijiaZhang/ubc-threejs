// Thick stems, trunks and closed masses with fewer triangles between corners they have already (meshoptimizer, part
// of three.js). Reads one job after another from stdin, a name on each line: files of positions, of normals and
// colours, of triangles and of sizes; answers with a line when the result is written.
// Every piece is reckoned by itself: meshoptimizer measures in single precision over the size of what it gets, which
// is off by several millimetres over a square of 24 m, more than a twig is thick.
import fs from 'node:fs'
import readline from 'node:readline'
import {MeshoptSimplifier as M} from 'three/examples/jsm/libs/meshopt_simplifier.module.js'

await M.ready
M.useExperimentalFeatures=true
const read=f=>{const b=fs.readFileSync(f);return b.buffer.slice(b.byteOffset,b.byteOffset+b.length)}
for await (const name of readline.createInterface({input:process.stdin})) {
  const p=new Float32Array(read(name+'.p')), a=new Float32Array(read(name+'.a')), index=new Uint32Array(read(name+'.i'))
  // corners, triangles, tolerance in metres
  const piece=new Float64Array(read(name+'.s')), out=new Uint32Array(index.length)
  let v=0, t=0, n=0
  for (let k=0;k<piece.length;k+=3) {
    const corners=piece[k], triangles=piece[k+1], error=piece[k+2], P=p.slice(3*v,3*(v+corners))
    let size=0
    for (let c=0;c<3;c++) {
      let lo=Infinity, hi=-Infinity
      for (let i=c;i<P.length;i+=3) {lo=Math.min(lo,P[i]);hi=Math.max(hi,P[i])}
      size=Math.max(size,hi-lo)
    }
    // a normal off by .15 counts like a surface off by 1.2 mm, a colour off by .05 like 1 mm
    const normal=.008/size, colour=.02/size
    const [r]=M.simplifyWithAttributes(index.slice(3*t,3*(t+triangles)),P,3,a.slice(6*v,6*(v+corners)),6,[normal,normal,normal,colour,colour,colour],null,0,error,['ErrorAbsolute'])
    for (const i of r) out[n++]=i+v
    v+=corners; t+=triangles
  }
  fs.writeFileSync(name+'.o',out.subarray(0,n))
  process.stdout.write('done\n')
}
