// The outer map in the built page. A computer that acts as a phone: sizes are
// real, frame times are not.
//   ROOTS='<dist>;<folder with outer/>;<clone>/public;<shore>/public;<project>/public' node tools/outer/load/page.mjs <test> [folder for pictures]
// spots   triangles, draws and memory of our things at all spots, desktop and phone, day and night, against section 6 of the plan (ONLY=desktop or phone)
// off     ?outer=off asks for nothing and shows the page as it was (BEFORE='<old dist>;<project>/public')
// break   takes away the files one group at a time: the walk goes on (ONLY=<part of a group's name>)
// links   old addresses that now lie inside a house open beside it
// late    a visitor who starts far from the houses and goes to them later: every shader of the old renderer links, and the streets are there
// time    what our meshes cost in a frame at three spots and two campus starts
import { mkdir, writeFile } from 'node:fs/promises'
import { readFileSync, existsSync } from 'node:fs'
import assert from 'node:assert/strict'
import { site, phone, desk } from '../../shore/load/site.mjs'
import { outlineRings } from '../../../src/outer-codec.js'

const [job,out]=process.argv.slice(2), roots=(process.env.ROOTS ?? 'dist').split(';').filter(Boolean)
if (out) await mkdir(out,{recursive:true})
const renderer=process.env.RENDERER ?? 'original'
const spots=[['newton',518,-1040,1.449],['mall',452,-306,-1.361],['pkwy',582,-292,-2.915],['knox',811,-364,-2.932],['acadia',937,-349,1.798],
  ['chancellor',543,-740,-1.658],['torontoW',965,203,1.18],['shops',875,0,-1.5],['kings',1000,128,0],['regent',733,70,0],['lelem',1215,63,0],
  ['swmarine',752,1877,-2.269],['w16',1628,1049,-1.152]].map(([name,x,z,yaw])=>({name,x,z,yaw}))
const campusStarts=[['Main Mall',-87.5,-70,-2.6529],['Library Garden',-16.5,11.6,-2.9]].map(([name,x,z,yaw])=>({name,x,z,yaw}))
const index=JSON.parse(readFileSync(roots.map(r=>r+'/outer/index.json').find(existsSync)))
const bad=[]

const measure=()=>{
  // Bytes of our buffers and pictures on the graphics card, and what is drawn of them.
  const {scene,outer}=campus, seen=new Set(), size={Float32Array:4,Uint32Array:4,Int16Array:2,Uint16Array:2,Int8Array:1,Uint8Array:1}
  // What the camera sees of it: spheres against the six planes.
  const {camera}=campus, m=camera.projectionMatrix.clone().multiply(camera.matrixWorldInverse).elements
  const planes=[0,1,2].flatMap(k=>[1,-1].map(q=>{
    const p=[0,1,2,3].map(c=>m[4*c+3]+q*m[4*c+k]), l=Math.hypot(p[0],p[1],p[2])
    return p.map(v=>v/l)
  }))
  let bytes=0, triangles=0, draws=0
  scene.traverse(o=>{
    let ours=false
    for (let p=o;p;p=p.parent) if (/^outer/i.test(p.name)) ours=true
    if (!o.isMesh || !ours) return
    const g=o.geometry, ball=g.boundingSphere
    let shown=true
    for (let p=o;p;p=p.parent) shown&&=p.visible
    if (shown && ball) {
      const c=ball.center.clone().applyMatrix4(o.matrixWorld), r=ball.radius*o.matrixWorld.getMaxScaleOnAxis()
      if (!o.frustumCulled || planes.every(p=>p[0]*c.x+p[1]*c.y+p[2]*c.z+p[3]>-r)) {
        draws++
        triangles+=Math.min(g.drawRange.count,g.index?.count ?? g.attributes.position.count)/3*(o.isInstancedMesh ? o.count : 1)
      }
    }
    for (const a of [g.index,...Object.values(g.attributes),o.instanceMatrix,o.instanceColor]) {
      const b=a?.data ?? a
      if (!b || seen.has(b)) continue
      seen.add(b)
      bytes+=b.count*(b.stride ?? b.itemSize)*(size[b.array?.constructor.name] ?? (b.itemSize===3 ? 4 : 1))
    }
  })
  return {bytes,seen:Math.round(triangles),draws,count:outer.count(),frame:campus.renderer.info.render.triangles,calls:campus.renderer.info.render.calls}
}
const sky=async(s,page,key)=>{
  while (await page.evaluate(()=>campus.state.light)!==key) {
    await page.evaluate(()=>document.getElementById('sky').click())
    await s.ready(page)
  }
}
const query=(p,extra='')=>`renderer=${renderer}&light=sun${extra}&pose=${p.x},0,${p.z},${p.yaw},0`

if (job==='spots') for (const [kind,mode,limit] of [['desktop',desk,{triangles:350e3,draws:39,bytes:60e6}],['phone',phone,{triangles:75e3+6e3,draws:15,bytes:14e6}]]) {
  if (process.env.ONLY && process.env.ONLY!==kind) continue
  const s=await site()
  try {
    const page=await s.open(mode,query(spots[0]))
    for (const p of spots) {
      await s.go(page,p)
      await s.quiet(page)
      await page.waitForTimeout(1200)
      const r=await page.evaluate(measure), t=r.count.tiles ?? {triangles:0,draws:0}
      console.log(kind.padEnd(8),p.name.padEnd(11),`tiles held ${String(t.triangles).padStart(7)} triangles (${t.near} near, ${t.far} far), in view ${String(r.seen).padStart(7)} triangles ${String(r.draws).padStart(3)} draws,`,
        `ours ${(r.bytes/1e6).toFixed(1)} MB, frame ${r.frame} triangles ${r.calls} draws`,JSON.stringify(Object.fromEntries(Object.entries(r.count).filter(([k,v])=>k!=='tiles' && v))))
      // The plan counts what one view draws: tiles and street things together.
      if (r.seen>limit.triangles) bad.push(`${kind} ${p.name}: ${r.seen} triangles of ${limit.triangles}`)
      if (r.draws>limit.draws) bad.push(`${kind} ${p.name}: ${r.draws} draws of ${limit.draws}`)
      if (r.bytes>limit.bytes) bad.push(`${kind} ${p.name}: ${(r.bytes/1e6).toFixed(1)} MB of ${limit.bytes/1e6}`)
      if (out) await page.screenshot({path:`${out}/${kind}-${p.name}.png`})
    }
    await sky(s,page,'night')
    await s.go(page,spots[3])
    await s.quiet(page)
    if (out) await page.screenshot({path:`${out}/${kind}-knox-night.png`})
    if (s.failed.length) bad.push(kind+' failed requests '+[...new Set(s.failed)])
    if (page.log.length) bad.push(kind+' messages '+[...new Set(page.log)].slice(0,6).map(t=>t.slice(0,300)))
  } finally { await s.close() }
}

if (job==='off') {
  const views=[...campusStarts,spots[3]]
  async function pictures(folders,extra) {
    if (folders) process.env.ROOTS=folders
    const s=await (await import('../../shore/load/site.mjs?'+encodeURIComponent(folders ?? 'now'))).site(), shots=[]
    try {
      const page=await s.open(desk,query(views[0],extra))
      for (const v of views) {
        await s.go(page,v)
        await s.quiet(page)
        await page.waitForTimeout(1200)
        shots.push(await page.evaluate(()=>{
          const {renderer,light}=campus, gl=renderer.getContext()
          renderer.setAnimationLoop(null)
          light.draw()
          const w=gl.drawingBufferWidth, h=gl.drawingBufferHeight, all=new Uint8Array(4*w*h), small=[]
          gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,all)
          for (let y=0;y<h;y+=4) for (let x=0;x<w;x+=4) for (let c=0;c<3;c++) small.push(all[4*(x+w*y)+c])
          return {small,data:renderer.domElement.toDataURL('image/webp',.9)}
        }))
        await page.reload()
        await s.ready(page)
      }
      return {shots,requests:s.requests,failed:s.failed,log:page.log}
    } finally { await s.close() }
  }
  const off=await pictures(null,'&outer=off')
  assert.deepEqual(off.requests.filter(p=>p.startsWith('/outer/')),[],'?outer=off asks for files of the outer map')
  assert.deepEqual(off.failed,[])
  assert.deepEqual(off.log,[])
  console.log('?outer=off: no request below /outer/ in',off.requests.length)
  if (process.env.BEFORE) {
    const before=await pictures(process.env.BEFORE,'')
    for (const [i,v] of views.entries()) {
      const a=off.shots[i].small, b=before.shots[i].small
      assert.equal(a.length,b.length)
      const mean=a.reduce((n,p,k)=>n+Math.abs(p-b[k]),0)/a.length
      console.log(v.name,'mean difference to the page before',mean.toFixed(2),'of 255')
      if (out) for (const [name,shot] of [['off',off.shots[i]],['before',before.shots[i]]])
        await writeFile(`${out}/${v.name.replace(' ','-')}-${name}.webp`,Buffer.from(shot.data.split(',')[1],'base64'))
      // Clouds, leaves and grain move.
      if (mean>=4) bad.push(v.name+' looks different without the outer map')
    }
  }
}

if (job==='break') {
  const groups=[['index.json',p=>p==='/outer/index.json'],['near tiles',p=>p.startsWith('/outer/tiles/near/')],['one near tile',p=>p==='/outer/tiles/near/12_-6.bin'],
    ['far blocks',p=>p.startsWith('/outer/tiles/far/')],['walk.bin',p=>p==='/outer/walk.bin'],...[...new Set(Object.keys(index.files).filter(f=>f.includes('/') && !f.startsWith('tiles/')).map(f=>f.split('/')[0]))]
      .map(part=>[part,p=>p.startsWith(`/outer/${part}/`)]),['everything',p=>p.startsWith('/outer/')]]
  const s=await site()
  try {
    for (const [name,test] of groups) {
      if (process.env.ONLY && !name.includes(process.env.ONLY)) continue
      const t0=performance.now()
      let asked=false
      s.missing=p=>test(p) && (asked=true)
      const page=await s.open(desk,query(spots[3],'&lod=low')), wait=(performance.now()-t0)/1000
      await s.quiet(page,8000)
      const most=await page.evaluate(()=>{
        if (document.getElementById('retry')?.hidden===false) return -1
        const {view}=campus, {x,z}=view.position
        let most=0
        for (let k=0;k<8 && most<3;k++) {
          view.yaw=k*Math.PI/4
          for (let i=0;i<120;i++) view.update(1/30,0,1,false)
          most=Math.max(most,Math.hypot(view.position.x-x,view.position.z-z))
        }
        return most
      })
      const ok=most>=3 && !page.log.some(t=>t.startsWith('error'))
      if (!ok) bad.push('without '+name)
      console.log(ok ? 'holds' : 'BREAKS',name+(asked ? '' : ' (not asked for here)'),most<0 ? 'the page gave up' : `opens in ${wait.toFixed(0)} s, walks ${most.toFixed(1)} m`,page.log.toSorted().slice(0,3).map(t=>t.slice(0,+(process.env.LONG ?? 240))))
      await page.close()
    }
  } finally { await s.close() }
}

if (job==='links') {
  const rings=outlineRings(index), s=await site()
  try {
    for (const [x0,z0,x1,z1] of [[740,-440,880,-290],[380,-1160,700,-760],[700,-60,1000,60],[930,130,1300,330]]) {
      const ring=rings.find(r=>{const [x,z]=r[0];return x>x0 && x<x1 && z>z0 && z<z1})
      if (!ring) {console.log('no house between',x0,z0,x1,z1);continue}
      const x=ring.reduce((n,p)=>n+p[0],0)/ring.length, z=ring.reduce((n,p)=>n+p[1],0)/ring.length
      const page=await s.open(desk,query({x,z,yaw:0},'&lod=low'))
      const r=await page.evaluate(()=>({gone:document.getElementById('retry')?.hidden===false,x:campus.view?.position.x,z:campus.view?.position.z}))
      const inside=ring.reduce((hit,[a,b],i)=>{const [c,d]=ring[(i+1)%ring.length];return (b>r.z)!==(d>r.z) && r.x<a+(r.z-b)*(c-a)/(d-b) ? !hit : hit},false)
      console.log(`pose=${x.toFixed(1)},0,${z.toFixed(1)}`,r.gone ? 'NO PAGE' : `lands ${Math.hypot(r.x-x,r.z-z).toFixed(1)} m beside`,inside ? 'INSIDE' : '')
      if (r.gone || inside) bad.push(`link ${x} ${z}`)
      await page.close()
    }
  } finally { await s.close() }
}

if (job==='late') {
  const s=await site()
  try {
    const page=await s.open(desk,query(spots.find(p=>p.name==='swmarine')).replace('renderer='+renderer,'renderer=original'))
    for (const p of [spots.find(q=>q.name==='swmarine'),spots.find(q=>q.name==='knox')]) {
      await s.go(page,p)
      await s.quiet(page)
      await page.waitForTimeout(1200)
      const r=await page.evaluate(()=>({streets:campus.outer.count().ground?.triangles ?? 0,trees:campus.outer.count().woods?.triangles ?? 0}))
      const broken=page.log.filter(l=>/Shader Error|program not valid/.test(l))
      console.log(p.name.padEnd(10),`streets ${r.streets} triangles, woods ${r.trees} triangles, shader errors ${broken.length}`)
      if (broken.length) bad.push(p.name+' '+broken[0].slice(0,400))
      if (!r.streets || !r.trees) bad.push(p.name+' without streets or trees')
    }
  } finally { await s.close() }
}
if (job==='time') {
  const s=await site()
  try {
    const page=await s.open(desk,query(spots[3]))
    for (const p of [spots[3],spots[4],spots[7],...campusStarts]) {
      await s.go(page,p)
      await s.quiet(page)
      await page.waitForTimeout(700)
      // Our meshes come and go every few frames of one page, so that the load
      // of the computer falls on both alike. The answer is the middle of the
      // differences between neighbours.
      const r=await page.evaluate(pairs=>{
        const {renderer,light,scene}=campus, gl=renderer.getContext(), pixel=new Uint8Array(4), ours=[]
        scene.traverse(o=>{
          for (let q=o;q;q=q.parent) if (/^outer/i.test(q.name) && o.isMesh && o.visible) {ours.push(o);break}
        })
        const frames=on=>{
          for (const o of ours) o.visible=on
          const times=[]
          for (let i=0;i<7;i++) {
            const t=performance.now()
            light.draw()
            gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,pixel)
            times.push(performance.now()-t)
          }
          return times.sort((a,b)=>a-b)[2]
        }
        const middle=a=>a.sort((x,y)=>x-y)[a.length>>1], on=[], off=[], more=[]
        frames(true)
        for (let i=0;i<pairs;i++) {
          const first=i%2===0, a=frames(first), b=frames(!first)
          on.push(first?a:b)
          off.push(first?b:a)
          more.push(on.at(-1)-off.at(-1))
        }
        for (const o of ours) o.visible=true
        const spread=[...more].sort((x,y)=>x-y), low=spread[pairs>>2], high=spread[pairs*3>>2]
        return {on:middle(on),off:middle(off),more:middle(more),low,high,error:.93*(high-low)/Math.sqrt(pairs),meshes:ours.length}
      },campusStarts.includes(p) ? 160 : 40)
      console.log(p.name.padEnd(15),`with ${r.on.toFixed(1)} ms, without ${r.off.toFixed(1)} ms, our ${r.meshes} meshes cost ${r.more.toFixed(2)} ms, give or take ${r.error.toFixed(2)} (half of all pairs between ${r.low.toFixed(2)} and ${r.high.toFixed(2)})`)
      if (campusStarts.includes(p) && r.more-r.error>r.off*.02+.15) bad.push(`${p.name} takes ${(r.more/r.off*100).toFixed(1)} % longer`)
    }
  } finally { await s.close() }
}
assert(['spots','off','break','links','late','time'].includes(job),'Name a test: spots, off, break, links, late or time')
assert.deepEqual(bad,[])
console.log(job+': all inside the limits')
