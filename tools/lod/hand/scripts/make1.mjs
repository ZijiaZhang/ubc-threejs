// The far version of a building by hand: node hand/make1.mjs CODE [--set least=.02 ...] [--table file]
// near.glb -> make.py -> base.glb (near without windows) -> the tool -> far.glb -> make.py --end -> CODE.glb -> built and measured
import {spawnSync} from 'node:child_process'
import {copyFileSync,existsSync,mkdirSync,readFileSync,rmSync,writeFileSync} from 'node:fs'
import {gzipSync} from 'node:zlib'
import {resolve} from 'node:path'
const S=import.meta.dirname.replaceAll('\\','/'), W=resolve(import.meta.dirname,'../../../..').replaceAll('\\','/'), FROM=S+'/work/from', blender=process.env.BLENDER ?? 'C:/Program Files/Blender Foundation/Blender 4.5/blender.exe'
const {encode}=await import('file:///'+W+'/tools/lod/mesh.mjs'), {readHand}=await import('file:///'+W+'/tools/lod/glb.mjs')
const [code,...rest]=process.argv.slice(2), H=S+'/'+code, work=S+'/work/work/'+code
mkdirSync(work+'/from/buildings/horizon',{recursive:true})
const run=(cmd,args,show=true)=>{const r=spawnSync(cmd,args,{encoding:'utf8',maxBuffer:1e8}); if (r.status || /Error|Traceback/.test(r.stdout+r.stderr)) {console.log(r.stdout.slice(-3000),r.stderr.slice(-3000)); process.exit(1)} if (show) console.log(r.stdout.split('\n').filter(l=>l.startsWith(code) || /triangles,/.test(l)).join('\n')); return r.stdout}
const make=end=>run(blender,['-b','--factory-startup','--python',H+'/make.py','--',work,...(end ? ['--end'] : [])])
if (!existsSync(work+'/near.glb')) run('node',[W+'/tools/lod/glb.mjs',code,work+'/near.glb','--from',FROM],false)
const rows=JSON.parse(readFileSync(FROM+'/buildings/index.json')), row=rows.find(r=>r.code===code)
if (!rest.includes('--again')) {
  make(false)
  // The GLB of Blender as a near file for the tool, one vertex for each place, normal and finish.
  const g=readHand(work+'/base.glb'), seen=new Map(), position=[], normal=[], finish=[], index=new Uint32Array(g.corners.length), clear=new Set()
  g.corners.forEach((i,k)=>{
    const key=[...g.position.slice(3*i,3*i+3),...g.normal.slice(3*i,3*i+3),...g.finish.slice(4*i,4*i+4),g.from[i]].join()
    let j=seen.get(key)
    if (j===undefined) {seen.set(key,j=position.length/3); position.push(...g.position.slice(3*i,3*i+3)); normal.push(...g.normal.slice(3*i,3*i+3)); finish.push(...g.finish.slice(4*i,4*i+4))}
    index[k]=j
  })
  writeFileSync(work+'/from/buildings/'+row.uid+'.bin',gzipSync(encode({position:new Float32Array(position),normal:new Int8Array(normal),finish:new Uint8Array(finish),index:position.length/3<65536 ? Uint16Array.from(index) : index})))
  writeFileSync(work+'/from/buildings/index.json',JSON.stringify(rows.map(r=>r===row ? {...r,triangles:index.length/3} : r)))
  for (const f of ['horizon/index.json','horizon/'+JSON.parse(readFileSync(FROM+'/buildings/horizon/index.json'))[row.uid][0]+'.bin']) copyFileSync(FROM+'/buildings/'+f,work+'/from/buildings/'+f)
  // Blocks of the others are not needed for one building.
  const blocks=JSON.parse(readFileSync(FROM+'/buildings/horizon/index.json')), mine=blocks[row.uid][0], some=rows.filter(r=>blocks[r.uid][0]===mine)
  writeFileSync(work+'/from/buildings/index.json',JSON.stringify(some.map(r=>r.uid===row.uid ? {...r,triangles:index.length/3} : r)))
  writeFileSync(work+'/from/buildings/horizon/index.json',JSON.stringify(Object.fromEntries(some.map(r=>[r.uid,blocks[r.uid]]))))
  const set=existsSync(H+'/set.json') ? JSON.parse(readFileSync(H+'/set.json')) : {}
  rmSync(work+'/base',{recursive:true,force:true})
  console.log(run('node',[W+'/tools/lod/buildings.mjs','--from',work+'/from','--out',work+'/base','--free','--workers','1',...Object.entries(set).flatMap(([k,v])=>['--set',k+'='+(typeof v==='number' ? v : JSON.stringify(v))]),...rest.filter(a=>a!=='--again'),code],false).split('\n').filter(l=>l.startsWith(code) || process.env.TALK).join('\n'))
  run('node',[W+'/tools/lod/glb.mjs',code,work+'/far.glb','--built',work+'/base','--from',work+'/from'])
}
make(true)
copyFileSync(work+'/'+code+'.glb',H+'/'+code+'.glb')
writeFileSync(work+'/table.json',JSON.stringify({all:{},buildings:{[code]:{hand:H+'/'+code+'.glb'}}}))
run('node',[W+'/tools/lod/buildings.mjs','--from',FROM,'--out',S+'/work/hand','--table',work+'/table.json','--workers','1',code])
