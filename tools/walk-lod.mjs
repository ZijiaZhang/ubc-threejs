// Measure the real keyboard walk, including streaming, shadow and probe refreshes.
import {chromium} from 'playwright-core'
import assert from 'node:assert/strict'
const url = new URL(process.env.URL || 'http://127.0.0.1:4178/')
url.searchParams.set('renderer','original')
url.searchParams.set('inspect','1')
const browser = await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist']})
const p = await browser.newPage({viewport:{width:Number(process.env.WIDTH||1440),height:Number(process.env.HEIGHT||860)}})
const errors=[]
p.on('pageerror',e=>errors.push(e.message))
p.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,350))})
try {
  await p.goto(url.href)
  await p.waitForFunction(()=>window.campus && !campus.state.busy && document.querySelector('#loading').hidden,
    null,{timeout:90000})
  await p.waitForTimeout(1110)
  await p.keyboard.down('Shift')
  await p.keyboard.down('w')
  const report = await p.evaluate(async seconds=>{
    const {view,trees,state,renderer,scene}=campus
    const gl = renderer.getContext()
    const start=view.position.clone(), ms=[]
    const t0=performance.now()
    let prev=t0
    const step=()=>new Promise(resolve=>requestAnimationFrame(resolve))
    while(prev-t0<seconds*1000) {
      const now=await step()
      if (now>prev) ms.push(now-prev)
      prev=now
    }
    ms.sort((a,b)=>a-b)
    const percentile = q => Math.round(ms[Math.floor(ms.length*q)]*10)/10
    const lawn=scene.children.filter(m=>m.name==='Lawn')
    const grassRadius=Math.max(...lawn.map(m=>m.geometry.attributes.reach.array[0]))
    return {
      mode:[state.high,state.distant], pixels:[gl.drawingBufferWidth,gl.drawingBufferHeight],
      trees:trees.mall.radii.size, grassRadius,
      metres:+start.distanceTo(view.position).toFixed(2), frames:ms.length, fps:Math.round(ms.length*1000/(prev-t0)),
      p95ms:percentile(.95),p99ms:percentile(.99), over50:ms.filter(d=>d>50).length,
      gpu:gl.getParameter(gl.getExtension('WEBGL_debug_renderer_info')?.UNMASKED_RENDERER_WEBGL ?? gl.RENDERER),
      error:gl.getError(),
    }
  },Number(process.env.SECONDS||12))
  await p.keyboard.up('w')
  await p.keyboard.up('Shift')
  console.log(report)
  assert.equal(report.trees,214)
  assert.equal(report.grassRadius,report.mode[1]?108:64)
  assert(report.metres>8)
  assert.equal(report.error,0)
  assert.deepEqual(errors,[])
} finally {
  if(errors.length) console.error(errors.slice(0,3))
  await browser.close()
}
