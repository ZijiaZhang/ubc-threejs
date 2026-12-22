// Exercise the streamed receiver patch and the nearby plaza in production.
import { chromium, webkit } from 'playwright-core'
import { preview } from 'vite'
import { mkdir } from 'node:fs/promises'
import assert from 'node:assert/strict'
import { lightingViews } from '../src/lighting-views.js'

const apple = process.env.ENGINE==='webkit'
const server = process.env.URL ? null : await preview({preview:{host:'127.0.0.1',port:0}})
const url = new URL(process.env.URL || server.resolvedUrls.local[0])
url.search='?renderer=original&view=ladner-steps&light=gold&quality=high&inspect=1&scale=100'
const out='test-results/surface-'+(apple?'webkit':'chrome')+(server?'':'-live')
const browser=apple ? await webkit.launch() : await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist']})
try {
  await mkdir(out,{recursive:true})
  const page=await browser.newPage(apple ? {
    viewport:{width:412,height:785},isMobile:true,hasTouch:true,
    userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 18_4 like Mac OS X) AppleWebKit/605.1.15 Version/18.4 Mobile/15E148 Safari/604.1'
  } : {viewport:{width:1104,height:680}})
  const errors=[], packets=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('console',m=>{if(m.type()==='error') errors.push(m.text().slice(0,800))})
  page.on('response',r=>{
    if(r.status()>=400) errors.push(r.url()+' '+r.status())
    if(r.url().includes('/finishes/receivers/')) packets.push(new URL(r.url()).pathname.split('/').pop())
  })
  await page.goto(url.href,{waitUntil:'domcontentloaded'})
  async function check(name) {
    await page.waitForFunction(()=>window.campus && !campus.state.busy && document.querySelector('#loading').hidden,
      null,{timeout:120000})
    await page.waitForTimeout(1350)
    const state=await page.evaluate(()=>{
      const {renderer,view,scene}=campus
      const gl=renderer.getContext()
      let receivers=0
      scene.traverse(o=>{
        const a=o.geometry?.attributes.receiverUV
        if(a?.array) for(let i=2;i<a.array.length;i+=3) if(a.array[i]) receivers++
      })
      return [gl.getError(),gl.isContextLost(),view.position.toArray(),receivers]
    })
    console.log(name,state,packets)
    assert.deepEqual(errors,[])
    assert.deepEqual(state.slice(0,2),[0,false])
    const {x,z}=lightingViews[name]
    assert(Math.hypot(x-state[2][0],z-state[2][2])<1)
    if(name.startsWith('ladner')) assert(state[3]>0)
    await page.screenshot({path:out+'/'+name+'.jpg',quality:92,timeout:45000})
  }
  await check('ladner-steps')
  assert.deepEqual(packets.slice().sort(),['gold.bin','sky.bin'])
  for(const key of ['ladner-seat','ikb-pavers','ikb-lamp']) {
    await page.evaluate(place=>campus.go(place),lightingViews[key])
    await check(key)
  }
  assert.deepEqual(packets.slice().sort(),['gold.bin','sky.bin'])
} finally {await browser.close();await server?.close()}
