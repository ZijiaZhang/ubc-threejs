// Reproduce first-use hitches during a straight walk. This records browser
// frame intervals and submission events, not GPU execution time.
import {chromium} from 'playwright-core'
import {preview} from 'vite'
import assert from 'node:assert/strict'

const server=process.env.URL ? null : await preview({preview:{host:'127.0.0.1',port:0}})
const browser=await chromium.launch({channel:'chrome'})
const seconds=Number(process.env.SECONDS_WALK||25)
try {
  const page=await browser.newPage({
    viewport:{width:440,height:796},deviceScaleFactor:3,isMobile:true,hasTouch:true,
    userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 18_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.4 Mobile/15E148 Safari/604.1',
  })
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,300))})
  const url=new URL(process.env.URL||server.resolvedUrls.local[0])
  url.search=new URLSearchParams({renderer:'webgpu',place:2,view:'mall-crossing',quality:'high',range:'long',
    aa:'off',scale:100,light:'sun',reflection:'baked',lod:process.env.LOD||'{}',debug:1,inspect:1,
    off:process.env.DISABLED||'',on:process.env.EFFECTS||''})
  await page.goto(url.href,{waitUntil:'domcontentloaded'})
  await page.waitForFunction(()=>window.campus?.renderer&&!campus.state.busy&&document.querySelector('#loading').hidden,
    null,{timeout:90000})
  const start=await page.evaluate(()=>({readyMs:Math.round(performance.now()),samples:campus.light.display().prewarmed}))
  const prewarm=!url.searchParams.get('off').split(',').includes('prewarm')
  assert.equal(start.samples>0,prewarm)
  console.log(start)
  await page.waitForTimeout(5000)
  await page.evaluate(()=>{
    const rows=window.measurements=[], created=[]
    const {renderer,light,view}=campus, {backend}=renderer
    const make=backend.createRenderPipeline, draw=light.draw
    let last=performance.now(),decoded=campus.traffic().decoded,ms=0
    backend.createRenderPipeline=function(object,promises){
      created.push([object.object.name,object.material.name,Object.keys(object.geometry.attributes).join(','),!!promises])
      return make.apply(this,arguments)
    }
    light.draw=function(){
      const t=performance.now()
      draw.apply(this,arguments)
      ms=performance.now()-t
    }
    function sample(){
      const now=performance.now(), d=campus.traffic().decoded
      const {main,shadow}=light.display().triangles
      rows.push({interval:now-last,ms,decoded:d-decoded,z:view.position.z,main,shadow,created:created.splice(0)})
      last=now
      decoded=d
      requestAnimationFrame(sample)
    }
    sample()
  })
  await page.keyboard.down('w')
  await page.waitForTimeout(seconds*1000)
  await page.keyboard.up('w')
  const rows=await page.evaluate(()=>measurements.slice(2))
  assert.deepEqual(errors,[])
  assert(Math.abs(rows.at(-1).z-rows[0].z)>1)
  const sorted=rows.map(r=>r.interval).sort((a,b)=>a-b)
  const pct=q=>+sorted[Math.floor((sorted.length-1)*q)].toFixed(1)
  console.log({frames:rows.length,intervalsMs:[.5,.95,.99,1].map(pct),
    over30:rows.filter(r=>r.interval>30).length,pipelines:rows.flatMap(r=>r.created).length})
  for(const [i,row] of rows.entries()){
    if(row.interval>30||row.created.length)console.log(i,'dt',row.interval.toFixed(1),'draw',row.ms.toFixed(1),
      'MB',(row.decoded/1048576).toFixed(1),'Z',row.z.toFixed(1),'shadow',row.shadow,JSON.stringify(row.created))
  }
}finally{
  await browser.close()
  await server?.close()
}
