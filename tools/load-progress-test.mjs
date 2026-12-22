// Run against dist or URL. FAIL_LOAD=1 also checks a failed campus manifest.
import assert from 'node:assert/strict'
import { existsSync } from 'node:fs'
import { chromium } from 'playwright-core'
import { preview } from 'vite'

const server=process.env.URL?null:await preview({preview:{host:'127.0.0.1',port:0}})
let browser,page

// Install before the action. A fast cached step can finish between frames.
function observe() {
  const $=id=>document.getElementById(id), loading=$('loading'), track=$('track')
  const run=window.loadRun={values:[],tasks:[],statuses:[],bytes:0,hidden:false,late:false}
  const observer=new MutationObserver(records=>{
    if (run.hidden) {run.late=true;return}
    if (loading.hidden) {run.hidden=run.values.length>0;return}
    // Recover intermediate writes in the same microtask. The first oldValue
    // belongs to the previous operation and can be 100.
    const series=name=>records.filter(r=>r.attributeName===name).slice(1)
      .map(r=>r.oldValue).concat(track.getAttribute(name))
    for (const raw of series('aria-valuenow')) {
      const value=raw?.trim()?Number(raw):null
      if (value!==run.values.at(-1)) run.values.push(value)
    }
    const status=$('status').textContent.trim()
    if (status && status!==run.statuses.at(-1)) run.statuses.push(status)
    const tasks=track.getAttribute('aria-valuetext')?.match(/^(\d+)\s*\/\s*(\d+) tasks? complete$/)
    run.tasks.push([run.values.at(-1),Number(tasks?.[1]),Number(tasks?.[2])])
    const bytes=$('transfer').textContent.match(/^(\d+(?:\.\d+)?) (?:[KMG]i?)?B read · \d+ resources? · \d+(?:\.\d+)? s$/)
    if (bytes) run.bytes=Math.max(run.bytes,Number(bytes[1]))
  })
  observer.observe(loading,{attributes:true,attributeFilter:['hidden']})
  observer.observe(track,{attributes:true,attributeOldValue:true,attributeFilter:['aria-valuenow','aria-valuetext']})
  for (const id of ['status','transfer']) observer.observe($(id),{childList:true,subtree:true,characterData:true})
  window.endLoadRun=()=>{observer.disconnect();return run}
}

async function check(name,action,fail=false) {
  await page.evaluate(observe)
  await action()
  await page.waitForFunction(()=>loadRun.hidden || !document.querySelector('#retry').hidden,null,{timeout:120000})
  assert.equal(await page.isVisible('#retry'),fail,name+' · '+await page.textContent('#status'))
  // Let background streaming and any stray elapsed-time timer run after hiding.
  if (!fail) await page.waitForTimeout(1100)
  const {values,tasks,statuses,bytes,hidden,late}=await page.evaluate(()=>endLoadRun())
  console.log(name,values.join(' → '),statuses.join(' · '),tasks.at(-1),bytes)
  assert.equal(values[0],0,name+' did not reset')
  assert(values.every((v,i)=>Number.isFinite(v)&&v<=100&&(!i||v>=values[i-1])),name+' regressed')
  assert(statuses.length&&statuses.every(s=>/[a-z]/i.test(s)&&!/\p{Script=Han}/u.test(s)),name+' expected English status')
  if (fail) return assert(!values.includes(100)&&!hidden,'Failed load reported success')
  assert(hidden&&!late,name+' updated after hiding')
  assert(values.length>2&&values.at(-1)===100&&statuses.length>1&&bytes>0,name+' missing progress')
  for (const [pct,done,total] of tasks) {
    assert(total>0&&done>=0&&done<=total&&Math.abs(pct-100*done/total)<1,name+' invalid task count')
    assert.equal(pct===100,done===total,name+' completion mismatch')
  }
}

try {
  const binary=chromium.executablePath()
  browser=await chromium.launch(process.env.PLAYWRIGHT_BROWSERS_PATH&&existsSync(binary)?{executablePath:binary}:{channel:'chrome'})
  page=await browser.newPage({viewport:{width:440,height:796}})
  const url=new URL(process.env.URL||server.resolvedUrls.local[0])
  url.search='?menu=1&renderer=webgpu&inspect=1&place=2&light=sun&lod=low&aa=off&off=atlas'
  await page.goto(url.href,{waitUntil:'domcontentloaded'})
  await page.locator('#menu').waitFor()
  assert.equal(await page.inputValue('#renderer'),'webgpu')
  assert.equal(await page.getAttribute('#track','role'),'progressbar')
  await check('start',()=>page.click('#start-walk'))
  assert(await page.evaluate(()=>campus.renderer.backend.isWebGPUBackend))
  await check('map',()=>page.evaluate(()=>campus.go(campus.places[14])))
  assert.equal(await page.evaluate(()=>campus.state.place),14)
  await check('sky',()=>page.click('#sky'))
  assert.equal(await page.evaluate(()=>campus.state.light),'gold')
  if (process.env.FAIL_LOAD==='1') {
    await page.route('**/places.json*',route=>route.fulfill({status:404,body:'Unavailable'}))
    await page.goto(url.href,{waitUntil:'domcontentloaded'})
    await check('failure',()=>page.click('#start-walk'),true)
  }
} finally {
  await browser?.close()
  await server?.close()
}
