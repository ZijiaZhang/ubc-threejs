// Exercise the production path from a walkable viewpoint without requiring
// a complete bake. The clock tower is in the first published batch.
import assert from 'node:assert/strict'
import {chromium,webkit} from 'playwright-core'
import {preview} from 'vite'

const apple=process.env.ENGINE==='webkit'
const server=process.env.URL ? null : await preview({preview:{host:'127.0.0.1',port:0}})
const url=new URL(process.env.URL || server.resolvedUrls.local[0])
url.search='?renderer=original&view=ladner-steps&inspect=1&quality=high&scale=100&light=gold'
const browser=apple ? await webkit.launch() : await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist']})
try {
  const page=await browser.newPage(apple ? {
    viewport:{width:393,height:790}, isMobile:true, hasTouch:true,
    userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 18_4 like Mac OS X) AppleWebKit/605.1.15 Version/18.4 Mobile/15E148 Safari/604.1'
  } : {viewport:{width:1104,height:680}})
  const parts=[], errors=[]
  page.on('response',r=>{
    const path=new URL(r.url()).pathname
    if (r.ok() && path.includes('/finishes/ios-atlas/')) parts.push('area.bin')
    if (r.ok() && /\/v[12]\//.test(path)) parts.push(path.split('/').pop())
  })
  page.on('pageerror',e=>errors.push(e.message))
  page.on('console',m=>{
    if(m.type()==='error' && /WebGL|shader/i.test(m.text())) errors.push(m.text().slice(0,350))
  })
  await page.goto(url.href,{waitUntil:'domcontentloaded'})
  const check=async active=>{
    await page.waitForFunction(expected=>{
      if(!window.campus || campus.state.busy || !document.querySelector('#loading').hidden) return false
      const {renderer,scene}=campus, gl=renderer.getContext()
      let hasUV=false, found=false
      scene.traverse(o=>{if(o.geometry?.attributes.atlasUV) hasUV=true})
      for(const {program} of renderer.info.programs){
        const loc=gl.getUniformLocation(program,'atlasActive')
        if (loc && gl.getUniform(program,loc)===expected) {found=true;break}
      }
      return hasUV && found && campus.state.baked===!!expected
    },active,{timeout:120000})
    const report=await page.evaluate(()=>{
      const {renderer,scene,state}=campus, gl=renderer.getContext()
      let meshes=0
      scene.traverse(o=>{if(o.geometry?.attributes.atlasUV)meshes++})
      return [gl.getError(),gl.isContextLost(),meshes,state.light,state.baked]
    })
    console.log(report,parts.length,'atlas requests')
    assert.deepEqual(report.slice(0,2),[0,false])
    assert.deepEqual(errors,[])
  }
  await check(1)
  const bundled=parts.some(p=>/^pack-\d+\.bin$/.test(p))
  for (const name of [apple?'area.bin':'index.bin','uv-0.bin',...(bundled?[]:['-sky-0.bin','-gold-0.bin'])])
    assert(parts.some(p=>p.endsWith(name)),name)
  assert(!parts.some(p=>/-night-|-sun-/.test(p)))
  await page.keyboard.press('b')
  await check(0)
  await page.keyboard.press('b')
  await check(1)
  await page.click('#sky')
  await page.waitForFunction(()=>campus.state.light==='night')
  await check(1)
  if (!bundled) assert(parts.some(p=>p.endsWith('-night-0.bin')))
  await page.screenshot({path:'test-results/atlas-'+(apple?'webkit':'chrome')+'-night.jpg'})
}finally{
  await browser.close()
  await server?.close()
}
