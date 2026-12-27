// Thick stems, trunks and closed masses with fewer triangles between corners they have already (meshoptimizer, part
// of three.js). Reads one job after another from stdin, a line of JSON each: files of positions and of normals and
// colours, triangles, how far the surface may move in metres; answers with a line when the result is written.
import fs from 'node:fs'
import readline from 'node:readline'
import {MeshoptSimplifier as M} from 'three/examples/jsm/libs/meshopt_simplifier.module.js'

await M.ready
M.useExperimentalFeatures=true
const read=f=>{const b=fs.readFileSync(f);return b.buffer.slice(b.byteOffset,b.byteOffset+b.length)}
for await (const line of readline.createInterface({input:process.stdin})) {
  const {name,error,normal,colour}=JSON.parse(line)
  const p=new Float32Array(read(name+'.p')), a=new Float32Array(read(name+'.a')), index=new Uint32Array(read(name+'.i'))
  const [out]=M.simplifyWithAttributes(index,p,3,a,6,[normal,normal,normal,colour,colour,colour],null,0,error,['ErrorAbsolute','Sparse'])
  fs.writeFileSync(name+'.o',out)
  process.stdout.write('done\n')
}
