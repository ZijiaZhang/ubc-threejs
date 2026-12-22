import assert from 'node:assert/strict'
import {mkdir} from 'node:fs/promises'
import {chromium,webkit} from 'playwright-core'
import {preview} from 'vite'
import {lightingViews} from '../src/lighting-views.js'

const ios=process.env.ENGINE==='webkit'
const server=process.env.URL?null:await preview({preview:{host:'127.0.0.1',port:0}})
const url=new URL(process.env.URL || server.resolvedUrls.local[0])
url.search='?renderer=original&inspect=1&view=beaty-window&quality=high&aa=taa&scale=100&light=gold'
const browser=ios ? await webkit.launch() :
  await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist']})
const dir='test-results/beaty-'+(ios?'webkit':'chrome')+(process.env.URL?'-live':'')
const errors=[]
try {
  await mkdir(dir,{recursive:true})
  const page=await browser.newPage(ios ? {
    viewport:{width:428,height:768},isMobile:true,hasTouch:true,
    userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 18_4 like Mac OS X) AppleWebKit/605.1.15 Version/18.4 Mobile/15E148 Safari/604.1'
  } : {viewport:{width:1120,height:670}})
  page.on('pageerror',e=>errors.push(e.message))
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,350))})
  const ready=()=>page.waitForFunction(()=>window.campus && !campus.state.busy &&
    document.getElementById('loading').hidden,null,{timeout:120000})
  const shot=async(name,inside)=>{
    await ready()
    await page.waitForTimeout(1250)
    const state=await page.evaluate(()=>[campus.view.museum,campus.beaty.group.children.length,
      campus.renderer.getContext().getError(),campus.view.position.y])
    console.log(name,state)
    assert.deepEqual(state.slice(0,3),[inside,11,0])
    assert.deepEqual(errors,[])
    if(name==='gallery')assert(Math.abs(state[3]-89.006)<.02)
    await page.screenshot({path:dir+'/'+name+'.jpg',quality:95})
  }
  await page.goto(url.href,{waitUntil:'domcontentloaded'})
  await shot('window',false)
  await page.keyboard.down('a')
  const stats=await page.evaluate(async()=>{
    const {light,view,renderer}=campus
    const {hasReflection,probeMix,localReflection,priorReflection}=light.reflection.uniforms
    const frame=()=>new Promise(ok=>requestAnimationFrame(ok))
    const timeout=performance.now()+35000
    while((hasReflection.value<1 || probeMix.value<1) && performance.now()<timeout) await frame()
    const prev=localReflection.value
    const samples=[]
    let complete=false,stale=false
    light.invalidate(true,false)
    const yaw=view.yaw
    while(performance.now()<timeout) {
      await frame()
      view.yaw=yaw+.29*Math.sin(.11*samples.length)
      if(localReflection.value===prev)continue
      if(probeMix.value<1 && priorReflection.value!==prev)stale=true
      samples.push(probeMix.value)
      if(probeMix.value===1){complete=true;break}
    }
    view.yaw=yaw
    return {complete,stale,count:samples.length,worst:Math.max(...samples.map((v,i)=>v-(samples[i-1]||0))),
      gl:renderer.getContext().getError()}
  })
  await page.keyboard.up('a')
  console.log('Reflection transition',stats)
  assert(stats.complete && !stats.stale && stats.count>=7 && stats.worst<.20 && !stats.gl)
  assert.equal(await page.locator('#museum').count(),0)
  await page.evaluate(p=>campus.go(p),lightingViews.beaty)
  await shot('atrium',true)
  await page.keyboard.press('e')
  assert.equal(await page.evaluate(()=>campus.view.museum && !campus.state.busy),true)
  await page.evaluate(p=>campus.go(p),lightingViews['beaty-door'])
  await shot('door',false)
  await page.keyboard.down('w')
  try {
    await page.waitForFunction(()=>campus.view.museum,null,{timeout:15000})
  } finally {await page.keyboard.up('w')}
  await page.evaluate(p=>campus.go(p),lightingViews['beaty-gallery'])
  await shot('gallery',true)
  await page.evaluate(p=>campus.go(p),lightingViews.boxwood)
  await ready()
  assert.deepEqual(await page.evaluate(()=>[campus.view.museum,campus.beaty.group.children.length,
    !document.getElementById('museum')]),[false,0,true])
  assert.deepEqual(errors,[])
}finally{
  await browser.close()
  await server?.close()
}
