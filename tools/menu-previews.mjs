// Photos of the offered starting places (src/destinations.js) for the main menu,
// 1920 x 1080, taken in the page with WebGPU as a visitor sees it.
//   npx vite build, then
//   node tools/menu-previews.mjs [sun|gold|night|all] [folder of the build] [numbers, 2,20]
// Then python tools/menu-small.py makes the small copies for the row of places.
// Build again afterwards to publish them.
import { strict as assert } from 'node:assert'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright-core'
import { preview } from 'vite'
import { offers } from '../src/destinations.js'

const [time='all',site='dist',only='']=process.argv.slice(2)
const times=time==='all' ? ['sun','gold','night'] : [time]
assert(times.every(t=>['sun','gold','night'].includes(t)),'Expected sun, gold, night or all')
const root=fileURLToPath(new URL('../',import.meta.url)), out=root+'public/menu/'
const names=JSON.parse(readFileSync(root+'src/starts.json')).map(([name])=>name)
const list=only ? only.split(',').map(Number) : offers(names)
mkdirSync(out,{recursive:true})
const server=await preview({root,build:{outDir:site},preview:{host:'localhost',port:0}})
const browser=await chromium.launch({channel:process.env.CHANNEL||'chrome',args:['--ignore-gpu-blocklist','--enable-unsafe-webgpu']})
try {
  for (const light of times) {
    const page=await browser.newPage({viewport:{width:1920,height:1080}}), errors=[]
    page.on('pageerror',e=>errors.push(e.message))
    page.on('response',r=>{if (r.status()>=400) errors.push(r.status()+' '+r.url())})
    const url=new URL(server.resolvedUrls.local[0])
    url.search='?inspect=1&debug=0&quality=high&range=long&scale=100&light='+light+'&place='+list[0]
    await page.goto(url.href,{waitUntil:'commit'})
    const ready=()=>page.waitForFunction(()=>window.campus && !campus.state.busy,null,{timeout:170000,polling:100})
    await ready()
    await page.addStyleTag({content:'body>*:not(#world){visibility:hidden!important}'})
    for (const i of list) {
      await page.evaluate(i=>campus.go(campus.places[i]),i)
      await ready()
      // Until nothing has been loading for a second, then the eye gets used to the light.
      const seen=await page.evaluate(async i=>{
        const start=performance.now()
        for (let quiet=start; performance.now()-quiet<1000 && performance.now()-start<20000;) {
          await new Promise(done=>setTimeout(done,100))
          const {active,waiting}=campus.traffic()
          if ([...active,...waiting].some(Boolean)) quiet=performance.now()
        }
        await new Promise(done=>setTimeout(done,1500))
        const p=campus.places[i], q=campus.view.position
        return {away:Math.hypot(p.x-q.x,p.z-q.z),light:campus.state.light}
      },i)
      assert(seen.away<2,names[i]+': landed '+seen.away.toFixed(1)+' m away')
      assert.equal(seen.light,light)
      const png=(await page.screenshot({type:'png'})).toString('base64')
      const data=await page.evaluate(async png=>{
        const image=await createImageBitmap(await (await fetch('data:image/png;base64,'+png)).blob())
        const canvas=new OffscreenCanvas(image.width,image.height)
        canvas.getContext('2d').drawImage(image,0,0)
        const bytes=new Uint8Array(await (await canvas.convertToBlob({type:'image/webp',quality:.82})).arrayBuffer())
        let text=''
        for (let n=0;n<bytes.length;n+=32768) text+=String.fromCharCode(...bytes.subarray(n,n+32768))
        return btoa(text)
      },png)
      const bytes=Buffer.from(data,'base64')
      assert(bytes.length>18000,'Suspiciously small photo of '+names[i])
      writeFileSync(out+light+'-'+i+'.webp',bytes)
      console.log(light+'-'+i,names[i],bytes.length)
    }
    assert.deepEqual(errors,[])
    await page.close()
  }
} finally {
  await browser.close()
  await server.close()
}
