// Desktop engines exercising the iOS branch, not a physical device test.
// Build first. Set ENGINE=webkit with Playwright WebKit installed for WebKit.
import {chromium, webkit} from 'playwright-core'
import assert from 'node:assert/strict'
import {mkdir} from 'node:fs/promises'
import {preview} from 'vite'

const apple=process.env.ENGINE==='webkit'
const server=process.env.URL?null:await preview({preview:{port:0,host:'127.0.0.1'}})
const url=new URL(process.env.URL||server.resolvedUrls.local[0])
url.search='?view=terrace&inspect=1&quality=high&scale=200&aa=taa-smaa'
const full=process.env.BAKE==='full'
if (full) url.searchParams.set('bake','full')
const out='test-results/ios-'+(apple?'webkit':'chrome')+(full?'-full':'')
await mkdir(out,{recursive:true})
const browser=apple ? await webkit.launch() :
  await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist']})
const page=await browser.newPage({
  viewport:{width:393,height:745},deviceScaleFactor:3,hasTouch:true,isMobile:true,
  userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 18_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.4 Mobile/15E148 Safari/604.1',
})
const errors=[]
page.on('pageerror',e=>errors.push(e.message))
page.on('crash',()=>errors.push('Page crashed'))
page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,400))})
const ready=async()=>{
  await page.waitForFunction(()=>window.campus&&!campus.state.busy&&document.querySelector('#loading').hidden
    || document.querySelector('#retry')?.hidden===false,null,{timeout:120000})
  assert(await page.locator('#retry').isHidden(),await page.locator('#status').textContent())
}
const check=async name=>{
  const info=await page.evaluate(()=>{
    const {renderer,view,light,scene,state}=campus
    const gl=renderer.getContext()
    return {pos:view.position.toArray(),yaw:view.yaw,display:light.display(),
      shadow:scene.children.find(o=>o.isSunLight).shadow.mapSize.x,far:scene.fog.far,
      full:state.fullBake,shadowEnabled:renderer.shadowMap.enabled,
      high:state.high,light:state.light,gl:gl.getError(),lost:gl.isContextLost(),...renderer.info.memory}
  })
  console.log(name,info)
  assert.equal(info.gl,0)
  assert.equal(info.full,full)
  assert.equal(info.shadowEnabled,!full)
  assert(!info.lost)
  assert.equal(info.shadow,info.high?1536:1024)
  assert(info.display.width*info.display.height<=(info.high?1310720:2097152))
  assert.deepEqual(errors,[])
  await page.screenshot({path:out+'/'+name+'.jpg',scale:'css',quality:93})
  return info
}
try{
  await page.goto(url.href,{waitUntil:'domcontentloaded'})
  await ready()
  const first=await check('start')
  assert.equal(first.far,745)
  assert(first.display.limited)
  const touch=apple ? null : await page.context().newCDPSession(page)
  // Drag across the look region in Chrome. Playwright WebKit doesn't expose
  // native touch sequences, so advance the same walking camera there.
  for(let turn=0;turn<3;turn++){
    const w=turn===1?745:393,h=turn===1?393:745
    await page.setViewportSize({width:w,height:h})
    await page.waitForTimeout(320)
    if (touch) {
      const dispatch=(type,x)=>touch.send('Input.dispatchTouchEvent',{type,
        touchPoints:x==null?[]:[{x,y:Math.round(h*.5)}]})
      const span=Math.min(w-56,280)
      const n=Math.ceil(2*Math.PI*Math.max(470,h)/(2.7*span))
      for(let i=0;i<n;i++){
        await dispatch('touchStart',w-28)
        for(let j=1;j<=7;j++) await dispatch('touchMove',w-28-j*span/7)
        await dispatch('touchEnd')
      }
    } else {
      for(let i=0;i<36;i++){
        await page.evaluate(()=>{campus.view.yaw+=Math.PI/18})
        await page.waitForTimeout(45)
      }
    }
    await page.waitForTimeout(500)
    const step=await check('turn'+turn)
    assert(step.yaw-first.yaw>(turn+1)*5.5)
  }
  await page.tap('#sky')
  await page.waitForFunction(()=>campus.state.gold)
  await ready()
  await page.waitForTimeout(1400)
  const dusk=await check('evening')
  assert.equal(dusk.light,'gold')
  await page.tap('#sky')
  await page.waitForFunction(()=>campus.state.light==='night')
  await ready()
  await page.waitForTimeout(1400)
  const night=await check('night')
  assert.equal(night.light,'night')
  assert.deepEqual(night.pos,dusk.pos)
  if (!apple) {
    const lost=await page.evaluate(()=>{
      const ext=campus.renderer.getContext().getExtension('WEBGL_lose_context')
      ext?.loseContext()
      return !!ext
    })
    assert(lost)
    await page.locator('#retry').waitFor({state:'visible'})
    await Promise.all([page.waitForEvent('domcontentloaded'),page.click('#retry')])
    await ready()
    const recovered=await check('recover')
    assert.equal(recovered.high,false)
    assert.equal(recovered.display.aa,'off')
    assert.equal(recovered.far,555)
    assert.equal(recovered.light,'night')
    assert(Math.abs(recovered.yaw-night.yaw)<.0001)
    assert.deepEqual(recovered.pos,night.pos)
  }
}finally{
  if (errors.length) console.error(errors)
  await browser.close()
  await server?.close()
}
