// Use dist or URL. ENGINE=webkit selects Playwright WebKit, LIGHT=sun|night
// selects one route. ONE_WAY=1 stops at the first target. SPEED is metres/sec.
// MAX_GL_MIB optionally enforces a logical GPU budget. Chrome heap samples
// exclude the GPU and driver, and are collected without forcing GC mid-walk.
// ASTC=1 uses Chrome SwiftShader and requires actual ASTC uploads. LITE=1
// keeps compilation and full GPU uploads, reducing triangle calls between
// full frames at the two target views. The triangle count is Three's request.
import assert from 'node:assert/strict'
import {chromium,webkit} from 'playwright-core'
import {preview} from 'vite'

const targets={sun:[62,0],night:[44.9,-38.8]}
const lights=process.env.LIGHT?[process.env.LIGHT]:Object.keys(targets)
const speed=Number(process.env.SPEED||4.25),oneWay=process.env.ONE_WAY==='1'
assert(speed>0&&speed<=10&&lights.every(k=>Object.hasOwn(targets,k)))
const apple=process.env.ENGINE==='webkit'
const astc=process.env.ASTC==='1',lite=process.env.LITE==='1'
assert(!(apple&&astc),'ASTC=1 requires Chrome. Unset ENGINE=webkit.')
const server=process.env.URL?null:await preview({preview:{host:'127.0.0.1',port:0}})
let browser

function monitor({astc,lite}) {
  const counts=window.resources={}
  const proto=WebGL2RenderingContext.prototype
  document.addEventListener('webglcontextlost',()=>{window.lost=true},true)
  for(const kind of ['Buffer','Texture','VertexArray']) for(const verb of ['create','delete']) {
    const key=verb+kind, native=proto[key]
    counts[key]=0
    proto[key]=function(...args){
      const result=native.apply(this,args)
      if(verb==='create'?result:args[0])counts[key]++
      return result
    }
  }
  if (astc) {
    // Extension availability alone doesn't prove the assets took this path.
    counts.astcUploads=0
    for (const [key,index] of Object.entries({compressedTexImage2D:2,compressedTexSubImage2D:6,
      compressedTexImage3D:2,compressedTexSubImage3D:8})) {
      const native=proto[key]
      proto[key]=function(...args){
        const result=native.apply(this,args),format=args[index]
        if ((format>=0x93b0&&format<=0x93bd)||(format>=0x93d0&&format<=0x93dd)) counts.astcUploads++
        return result
      }
    }
  }
  if (lite) {
    counts.reducedDraws=0
    counts.fullDraws=0
    for (const [key,index] of Object.entries({drawArrays:2,drawElements:1,drawRangeElements:3,
      drawArraysInstanced:2,drawElementsInstanced:1})) {
      const native=proto[key]
      proto[key]=function(...args){
        if (args[0]===this.TRIANGLES && window.fullFrame) counts.fullDraws++
        else if (args[0]===this.TRIANGLES && args[index]>1000 && window.campus && !campus.state.busy) {
          // Keep the one-time PMREM generation and sky intact.
          args[index]=3
          if (key.endsWith('Instanced')) args[args.length-1]=Math.min(1,args[args.length-1])
          counts.reducedDraws++
        }
        return native.apply(this,args)
      }
    }
  }
}

function follow({target,speed,oneWay}) {
  const {view,ground,camera,renderer,state,scene}=campus
  const {position:p}=view,eye=camera.position.y-p.y
  const start=[p.x,p.z],distance=Math.hypot(target[0]-p.x,target[1]-p.z)
  const bearing=Math.atan2(p.x-target[0],p.z-target[1])
  const legs=[]
  let phase='spawn',elapsed=0,from=start,angle=view.yaw
  function leg(name,duration,to,yaw) {
    legs.push({name,duration,from,to,angle,yaw})
    from=to
    angle=yaw
  }
  leg('leave',.65,start,bearing)
  leg('out',distance/speed,target,bearing)
  leg('target',2.2,target,bearing)
  leg('look',1.8,target,bearing+Math.PI)
  leg('pause',2,target,angle)
  if(!oneWay) {
    leg('back',distance/speed,start,angle)
    leg('return',1.4,start,view.yaw)
    leg('settle',4,start,view.yaw)
  }
  // Drive the existing tick at walking height, without go(), loading screens
  // or resetting the streaming queues. The route bypasses obstacle collision.
  const update=view.update
  view.update=(dt,...args)=>{
    const leg=legs[0]
    if(!leg){phase='done';return}
    update(dt,...args)
    phase=leg.name
    window.fullFrame=(phase==='target'||phase==='pause') && elapsed<1.4 && elapsed+dt>=1.4
    if (window.fullFrame && window.resources.reducedDraws) campus.light.invalidate()
    elapsed=Math.min(leg.duration,elapsed+dt)
    const t=elapsed/leg.duration
    p.x=leg.from[0]+(leg.to[0]-leg.from[0])*t
    p.z=leg.from[1]+(leg.to[1]-leg.from[1])*t
    const y=ground.sample(p.x,p.z)?.y
    if(Number.isFinite(y))p.y=y
    view.yaw=leg.angle+(leg.yaw-leg.angle)*t
    camera.rotation.y=view.yaw
    camera.position.copy(p)
    camera.position.y+=eye
    if(t===1){legs.shift();elapsed=0}
  }
  const since=performance.now(),mib=n=>Math.round(n/104857.6)/10,round=n=>Math.round(n*10)/10
  const mb=values=>Object.fromEntries(Object.entries(values).map(([k,v])=>[k,mib(v)]))
  window.sampleWalk=()=>{
    const gl=renderer.getContext(),{render,memory}=renderer.info
    const {active,waiting,decoded}=campus.traffic()
    const groups={},seen=new WeakSet()
    scene.traverse(o=>{
      const g=o.geometry
      if(!g)return
      const key=o.name.startsWith('Red oak')?'oak':o.name==='Lawn'?'grass':o.name.includes('props/')?'props':
        o.isInstancedMesh?'plants':g.attributes.finish?.itemSize===4?'buildings':g.attributes.finish?'ground':'other'
      for(const a of [o.instanceMatrix,o.instanceColor,g.index,...Object.values(g.attributes)]){
        const b=a?.array?.buffer
        if(!b||seen.has(b))continue
        seen.add(b)
        groups[key]=(groups[key]||0)+b.byteLength
      }
    })
    return {phase,t:round((performance.now()-since)/1000),pose:[p.x,p.y,p.z].map(round),
      ...mb(campus.readMemory()),active,waiting,decoded:mib(decoded),geometries:memory.geometries,
      textureCount:memory.textures,calls:render.calls,
      triangles:render.triangles,stats:campus.renderStats(),resources:{...window.resources},
      cpuGeometry:mb(groups),error:gl.getError(),lost:!!window.lost||gl.isContextLost()}
  }
  const gl=renderer.getContext()
  return [state.place,state.light,state.high,state.distant,state.reflection,state.debug,
    [gl.drawingBufferWidth,gl.drawingBufferHeight],campus.light.display().aa,
    Object.entries(state.features).every(([name,on])=>on===!['fog','ao','bloom','exposure'].includes(name))]
}

async function run(light) {
  const url=new URL(process.env.URL||server.resolvedUrls.local[0])
  url.searchParams.delete('menu')
  for(const [k,v] of new URLSearchParams('renderer=original&inspect=1&place=1&quality=high&range=long&aa=off&scale=100&reflection=baked&debug=1&off=&light='+light))
    url.searchParams.set(k,v)
  const page=await browser.newPage({viewport:{width:393,height:711},deviceScaleFactor:3,isMobile:true,hasTouch:true,
    userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 18_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.4 Mobile/15E148 Safari/604.1'})
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('crash',()=>errors.push('Page crashed'))
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,240))})
  await page.addInitScript(monitor,{astc,lite})
  const cdp=apple?null:await page.context().newCDPSession(page)
  await page.goto(url.href,{waitUntil:'domcontentloaded'})
  await page.waitForFunction(()=>window.campus&&!campus.state.busy||document.querySelector('#retry')?.hidden===false,null,{timeout:astc?240000:120000})
  assert(await page.locator('#retry').isHidden(),await page.locator('#status').textContent())
  if (astc) assert(await page.evaluate(()=>!!campus.renderer.getContext().getExtension('WEBGL_compressed_texture_astc')),
    'SwiftShader did not expose WEBGL_compressed_texture_astc')
  const config=await page.evaluate(follow,{target:targets[light],speed,oneWay})
  assert.deepEqual(config,[1,light,true,true,'baked',true,[601,1088],'off',true])
  let peak=0,cpuPeak=0,closest=Infinity,done=false,reflections=false,pages=0,peakAt,resources
  const heap=async()=>{
    const {usedSize,backingStorageSize}=await cdp.send('Runtime.getHeapUsage')
    return {heap:Math.round(usedSize/104857.6)/10,external:Math.round(backingStorageSize/104857.6)/10}
  }
  while(!done){
    const row=await page.evaluate(()=>window.sampleWalk())
    resources=row.resources
    if(cdp)Object.assign(row,await heap())
    if(row.peak>peak){
      peak=row.peak
      peakAt={phase:row.phase,pose:row.pose}
    }
    cpuPeak=Math.max(cpuPeak,row.external||0)
    reflections||=row.stats.glassMap&&row.stats.waterMap
    pages=Math.max(pages,row.stats.pages)
    closest=Math.min(closest,Math.hypot(row.pose[0]-targets[light][0],row.pose[2]-targets[light][1]))
    console.log(light,JSON.stringify(row))
    assert(!row.lost&&!row.error&&row.t<(astc?5:1)*(90+250/speed))
    assert.equal(row.stats.glass+row.stats.water+row.stats.overlap,0)
    assert.deepEqual(errors,[])
    done=row.phase==='done'
    if(!done)await page.waitForTimeout(450)
  }
  if(cdp)await cdp.send('HeapProfiler.collectGarbage')
  console.log('summary',JSON.stringify({light,astc,lite,resources,peak,peakAt,pages,reflections,
    externalPeak:cdp?cpuPeak:null,gc:cdp?await heap():null}))
  if(astc)assert(resources.astcUploads>0,'ASTC extension available but no ASTC mip was uploaded')
  if(lite)assert(resources.reducedDraws>0 && resources.fullDraws>0,'Missing sampled views')
  assert(closest<.2,'Missed target')
  assert(reflections&&pages>0,'Missing precomputed maps or WebP pages')
  if(process.env.MAX_GL_MIB) assert(peak<=Number(process.env.MAX_GL_MIB),'GPU budget exceeded')
  if(process.env.CHECK_RELOAD==='1') {
    await page.reload({waitUntil:'domcontentloaded'})
    await page.locator('#menu').waitFor({state:'visible',timeout:10000})
    assert(await page.locator('#last-debug pre').textContent().then(text=>text.includes('WebGL')))
    assert.equal(await page.evaluate(()=>!!window.campus),false)
    console.log('Reload stopped at menu with debug sample')
  }
  await page.close()
}

try {
  const args=['--ignore-gpu-blocklist']
  if(astc)args.push('--enable-webgl','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader')
  browser=apple?await webkit.launch():await chromium.launch({channel:'chrome',args})
  for(const light of lights)await run(light)
} finally {
  await browser?.close()
  await server?.close()
}
