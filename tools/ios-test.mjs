// Desktop engines exercising the iOS branch, not a physical device test.
// Build first. Set ENGINE=webkit with Playwright WebKit installed for WebKit.
import {chromium, webkit} from 'playwright-core'
import assert from 'node:assert/strict'
import {mkdir} from 'node:fs/promises'
import {preview} from 'vite'

const apple=process.env.ENGINE==='webkit'
const server=process.env.URL?null:await preview({preview:{port:0,host:'127.0.0.1'}})
const url=new URL(process.env.URL||server.resolvedUrls.local[0])
url.search='?renderer=original&view=terrace&inspect=1&quality=high&scale=200&aa=taa-smaa'
const out='test-results/ios-'+(apple?'webkit':'chrome')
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
    // Count each shared backing buffer once, including inactive instanced
    // meshes. This excludes GPU storage and browser/decoder overhead.
    const arrays=new Set()
    let vertices=0
    scene.traverse(o=>{
      if (!o.geometry) return
      const g=o.geometry
      vertices+=g.attributes.atlasUV?.count??0
      for (const attr of [o.instanceMatrix,o.instanceColor,g.index,...Object.values(g.attributes)]) {
        const buf=attr?.array?.buffer
        if (buf) arrays.add(buf)
      }
    })
    const geometryMiB=[...arrays].reduce((sum,a)=>sum+a.byteLength,0)/1048576
    return {pos:view.position.toArray(),yaw:view.yaw,display:light.display(),vertices,geometryMiB,
      shadow:scene.children.find(o=>o.isSunLight).shadow.mapSize.x,far:scene.fog.far,
      indirect:state.baked,shadowEnabled:renderer.shadowMap.enabled,
      high:state.high,light:state.light,gl:gl.getError(),lost:gl.isContextLost(),...renderer.info.memory}
  })
  console.log(name,info)
  assert.equal(info.gl,0)
  assert.equal(info.indirect,true)
  assert.equal(info.shadowEnabled,true)
  assert(!info.lost)
  assert.equal(info.shadow,1024)
  assert(info.display.width*info.display.height<=655360)
  assert(info.vertices*12<=12*1048576,'mobile atlas UV allocation exceeded its budget')
  assert.deepEqual(errors,[])
  await page.screenshot({path:out+'/'+name+'.jpg',scale:'css',quality:93})
  return info
}
try{
  await page.goto(url.href,{waitUntil:'domcontentloaded'})
  await ready()
  const first=await check('start')
  assert.equal(first.far,745)
  assert.equal(first.display.aa,await page.evaluate(()=>
    campus.renderer.extensions.has('EXT_color_buffer_float')?'fxaa':'off'))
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
  // Chrome sends no click for the first tap after a row of synthetic drags.
  await page.tap('#sky')
  await page.waitForTimeout(700)
  if (await page.evaluate(()=>campus.state.light==='sun')) await page.tap('#sky')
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
  // Stay after the loading screen to include the background upgrades, then
  // cross between areas with large buildings and reload the original stop.
  for (const [place,wait,label] of [[2,12000,'mall'],[1,8000,'buck'],[3,6500,'ikb'],[12,5000,'beaty'],[2,8000,'return']]) {
    await page.evaluate(i=>campus.go(campus.places[i]),place)
    await ready()
    await page.waitForTimeout(wait)
    const state=await check(label)
    if (place===1) {
      assert(state.geometryMiB<112,'Buck Fountain retained too much render geometry')
      await page.evaluate(()=>{campus.view.yaw=-.62;campus.view.pitch=-.22})
      await page.keyboard.down('w')
      await page.waitForTimeout(1400)
      await page.keyboard.up('w')
      await page.waitForTimeout(1200)
      const pool=await check('water')
      const d=Math.hypot(pool.pos[0]-state.pos[0],pool.pos[2]-state.pos[2])
      assert(d>.2 && d<5,'walk to the fountain rim')
      assert(Math.abs(pool.pos[1]-state.pos[1])<.4,'lost the plaza paving')
    }
    if (place===2 && !state.high) assert(state.geometryMiB<160,'Main Mall retained too much geometry')
    const large=await page.evaluate(()=>{
      const invalid=[]
      campus.scene.traverse(o=>{
        if (o.geometry?.attributes.atlasUV?.count>165000) invalid.push(o.name)
      })
      return invalid
    })
    assert.deepEqual(large,[])
  }
}finally{
  if (errors.length) console.error(errors)
  await browser.close()
  await server?.close()
}
