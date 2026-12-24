// The four beach starts on a phone at three times of day: no failed request, no
// error, triangles per frame below 4 million, GPU memory of the shore below 28 MB.
// A computer that acts as a phone: sizes are real, frame times are not.
//   ROOTS=... node tools/shore/load/phone.mjs [folder for pictures]
import assert from 'node:assert/strict'
import { mkdir } from 'node:fs/promises'
import { site, phone, starts } from './site.mjs'

const out=process.argv[2], bad=[]
if (out) await mkdir(out,{recursive:true})
const s=await site()
try {
  const p=starts[0], page=await s.open(phone,`renderer=original&light=sun&pose=${p.x},0,${p.z},${p.yaw},0`)
  for (const v of starts) for (const key of ['sun','gold','night']) {
    if (key==='sun') await s.go(page,v)
    while (await page.evaluate(()=>campus.state.light)!==key) {
      await page.evaluate(()=>document.getElementById('sky').click())
      await s.ready(page)
    }
    await s.quiet(page)
    await page.waitForTimeout(1500)
    const r=await page.evaluate(()=>{
      // Bytes of what the shore holds on the GPU: buffers of its meshes and its own pictures.
      const {scene,renderer,state,readMemory}=campus, seen=new Set(), maps=new Set()
      let bytes=0, pictures=0, meshes=0, triangles=0
      scene.traverse(o=>{
        let shore=false
        for (let p=o;p;p=p.parent) if (/^shore/i.test(p.name)) shore=true
        if (!o.isMesh || !shore) return
        meshes++
        const g=o.geometry
        if (o.visible) triangles+=(g.drawRange.count===Infinity ? g.index?.count ?? g.attributes.position.count : g.drawRange.count)/3*(o.isInstancedMesh ? o.count : 1)
        for (const a of [g.index,...Object.values(g.attributes),o.instanceMatrix,o.instanceColor]) {
          const b=a?.data ?? a
          if (!b || seen.has(b)) continue
          seen.add(b)
          const size={Float32Array:4,Uint32Array:4,Int16Array:2,Uint16Array:2,Int8Array:1,Uint8Array:1}[b.array?.constructor.name] ?? (b.gpuType ? 4 : 1)
          bytes+=b.count*(b.stride ?? b.itemSize)*size
        }
        for (const m of [o.material].flat()) for (const u of Object.values(m.userData?.shoreMaps ?? {})) maps.add(u)
      })
      for (const m of maps) pictures+=(m.image?.width ?? 0)*(m.image?.height ?? 0)*(m.image?.depth ?? 1)*4*1.33
      const {render}=renderer.info
      return {sky:state.light,frame:render.triangles,calls:render.calls,stats:campus.renderStats?.(),bytes,pictures,meshes,triangles,memory:readMemory?.()}
    })
    assert.equal(r.sky,key)
    const all=(r.bytes+r.pictures)/1e6
    console.log(v.name,key,'frame',r.frame,'triangles',r.calls,'draws; shore',r.meshes,'meshes',Math.round(r.triangles),'triangles',all.toFixed(1),'MB',JSON.stringify(r.stats ?? {}))
    if (r.frame>=4e6) bad.push(`${v.name} ${key}: ${r.frame} triangles`)
    if (all>=28) bad.push(`${v.name} ${key}: ${all.toFixed(1)} MB on the GPU`)
    if (out) await page.screenshot({path:`${out}/${v.name.split(' ')[0].toLowerCase()}-${key}.png`})
  }
  if (s.failed.length) bad.push('failed requests '+[...new Set(s.failed)])
  if (page.log.length) bad.push('messages '+[...new Set(page.log)].slice(0,6))
} finally { await s.close() }
assert.deepEqual(bad,[])
console.log('phone: 4 starts, 3 times of day, all inside the limits')
