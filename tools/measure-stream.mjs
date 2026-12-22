// Compare initial requests with the additional cost of looking around and walking.
// npm run build && node tools/measure-stream.mjs (or set URL to a deployed build).
import { chromium } from 'playwright-core'
import { preview } from 'vite'
import { mkdir, writeFile } from 'node:fs/promises'
import assert from 'node:assert/strict'

const server = process.env.URL ? null : await preview({preview:{port:0,host:'127.0.0.1'}})
const target = new URL(process.env.URL || server.resolvedUrls.local[0])
target.searchParams.set('renderer','original')
target.searchParams.set('inspect','1')
const out = 'test-results/' + (process.env.RUN || 'stream')
await mkdir(out, {recursive:true})
const browser = await chromium.launch({channel:'chrome', args:['--ignore-gpu-blocklist','--disable-backgrounding-occluded-windows']})
const page = await browser.newPage({viewport:{width:1440,height:860}})
const errors=[], failures = new Map()
page.on('pageerror',e => {console.error(e);errors.push(e.message)})
page.on('response', r => {
  if (r.status()>=400) failures.set(r.url(),r.status())
  else if (r.ok()) failures.delete(r.url())
})
page.on('requestfailed', r=> failures.set(r.url(),r.failure()?.errorText))
page.on('console',m=> {if (m.type()==='error'&&!m.text().includes('Failed to load resource')) errors.push(m.text().slice(0,350))})
await page.addInitScript(()=> {
  performance.setResourceTimingBufferSize(10000)
  window.readyAt = 0
  new MutationObserver(()=> {
    if (!window.readyAt && document.querySelector('#loading.fade')) window.readyAt=performance.now()
  }).observe(document,{subtree:true,attributes:true,attributeFilter:['class']})
})
const mib=n=>Number((n/1048576).toFixed(2))
const report={}
const snapshot=async stage=>{
  const {entries,readyAt,distance,shadow,oak,gl,pos,status,retryHidden}=await page.evaluate(()=>{
    const {scene,trees,view,renderer}=window.campus
    const entries=performance.getEntriesByType('resource').map(r=>[r.name,r.encodedBodySize,r.startTime,r.responseEnd])
    return {entries,readyAt:window.readyAt,distance:scene.fog.far,shadow:scene.children.find(o=>o.isSunLight).shadow.camera.far,
      oak:trees.mall.radii.size,gl:renderer.getContext().getError(),pos:view.position.toArray(),
      status:document.querySelector('#status').textContent,retryHidden:document.querySelector('#retry').hidden}
  })
  const rows=entries.filter(row=>stage!=='start'||row[3]<=readyAt)
  const kinds={}
  let size=0
  for (const [url,bytes] of rows) {
    const path = new URL(url).pathname.slice(target.pathname.length)
    const k = path.startsWith('scans/') ? 'textures.scans' : path.match(/\.(?:jpg|png|webp)$/) ? 'textures.'+path.split('/')[0] : path.match(/^(ground|trees|buildings|props|finishes)\//)?.[1]||'other'
    kinds[k]=(kinds[k]||0)+bytes
    size+=bytes
  }
  const result={requested:rows.length,MiB:mib(size),readyMs:Math.round(readyAt),pos:pos.map(n=>n.toFixed(1)),distance,shadow,oak,gl}
  report[stage]={...result,details:Object.fromEntries(Object.entries(kinds).map(([k,n])=>[k,mib(n)])),rows}
  console.log(stage,JSON.stringify(result),JSON.stringify(report[stage].details))
  await writeFile(out+'/requests.json',JSON.stringify(report,null,2))
  await page.screenshot({path:out+'/'+stage+'.jpg',quality:92})
  if (stage==='start' && [...target.searchParams.keys()].every(k=>k==='inspect'||k==='renderer')) {
    assert.equal(distance,745)
    assert.equal(shadow,240)
    assert(result.MiB<60,'Unexpected startup transfers')
    assert(!rows.some(([url])=>url.includes('/finishes/field/gold-')))
  }
  assert.equal(oak,214)
  assert.equal(gl,0)
  assert(retryHidden,status)
  assert.doesNotMatch(status,/\b(?:failed|error|unable|could not)\b/i)
  return pos
}
try{
  await page.goto(target.href,{waitUntil:'domcontentloaded'})
  await page.waitForFunction(()=>window.readyAt||document.querySelector('#retry')?.hidden===false,null,{timeout:120000})
  assert(await page.locator('#retry').isHidden(),await page.locator('#status').innerText())
  const first=await snapshot('start')
  await page.waitForTimeout(4200)
  await snapshot('still')
  if (!process.env.START_ONLY){
    await page.keyboard.down('Shift')
    await page.keyboard.down('w')
    await page.waitForTimeout(7200)
    await page.keyboard.up('w')
    await page.keyboard.up('Shift')
    const end=await snapshot('walk')
    assert(Math.hypot(first[0]-end[0],first[2]-end[2])>12)
    await page.evaluate(()=>{campus.view.yaw+=Math.PI})
    await page.waitForTimeout(4000)
    await snapshot('turn')
    await page.click('#sky')
    await page.waitForFunction(()=>campus.state.gold&&!campus.state.busy,null,{timeout:90000})
    await page.waitForTimeout(2400)
    await snapshot('gold')
  }
  assert.deepEqual(errors,[])
  assert.deepEqual([...failures],[])
}finally{
  if (errors.length || failures.size) console.error(errors.slice(0,3),[...failures].slice(0,3))
  await browser.close()
  await server?.close()
}
