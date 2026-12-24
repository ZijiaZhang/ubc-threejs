// The menu pictures of the four beach starts, like tools/menu-previews.mjs makes
// them for the campus: 1920 x 1080, full quality, three times of day.
//   ROOTS=... node tools/shore/load/menu.mjs <output folder> [sun|gold|night|all] [part of a name]
import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { site, starts } from './site.mjs'

const out=process.argv[2], selected=process.argv[3]==='all' ? undefined : process.argv[3], part=process.argv[4] ?? ''
assert(out,'Give the folder for the pictures, public/menu')
await mkdir(out,{recursive:true})
const s=await site()
try {
  const page=await s.open({viewport:{width:1536,height:864},deviceScaleFactor:1.25},'renderer=original&place=22&quality=high&range=long&light='+(selected ?? 'sun'))
  let total=0
  for (const v of starts.filter(v=>v.name.includes(part))) {
    await page.evaluate(name=>campus.go(campus.places.find(p=>p.name===name)),v.name)
    await s.ready(page)
    for (const key of selected ? [selected] : ['sun','gold','night']) {
      while (await page.evaluate(()=>campus.state.light)!==key) {
        await page.evaluate(()=>document.getElementById('sky').click())
        await s.ready(page)
      }
      await s.quiet(page)
      await page.waitForTimeout(2500)
      const shot=await page.evaluate(name=>{
        const {renderer,light,state,view,places}=campus, at=places.findIndex(p=>p.name===name)
        if (Math.hypot(view.position.x-places[at].x,view.position.z-places[at].z)>2) throw Error('Landed beside '+name)
        if (!state.high || !state.distant || !state.baked) throw Error('Not at full quality')
        light.draw()
        // Cobbles and leaves make a picture heavy. Beyond 260 kB it gives up some quality.
        let quality=.82, data
        do data=renderer.domElement.toDataURL('image/webp',quality)
        while (data.length*.75>260e3 && (quality-=.04)>.5)
        return {at,data,width:renderer.domElement.width}
      },v.name)
      assert.equal(shot.width,1920)
      const bytes=Buffer.from(shot.data.split(',')[1],'base64')
      assert(bytes.length>18000,'Suspiciously small picture')
      await writeFile(`${out}/${key}-${shot.at}.webp`,bytes)
      console.log(`${key}-${shot.at}.webp`,v.name,bytes.length,'bytes')
      total+=bytes.length
    }
  }
  assert.deepEqual(s.failed,[])
  assert.deepEqual(page.log.filter(t=>t.startsWith('error')),[])
  console.log(total,'bytes')
} finally { await s.close() }
