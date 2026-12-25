// Build first. Desktop Chrome or ENGINE=webkit, iPhone settings, local preview or URL.
// Logical WebGL storage in MiB. This excludes the default framebuffer, driver
// padding, upload staging, decoded images, deferred frees and browser overhead.
import assert from 'node:assert/strict'
import { chromium, webkit } from 'playwright-core'
import { preview } from 'vite'
import { openGraphics, closeGraphics } from './menu-controls.mjs'

function trackGL(){
  const gl=WebGL2RenderingContext.prototype
  const bytes={buffers:0,textures:0,renderbuffers:0}
  let peak=0,lost=0
  const total=()=>bytes.buffers+bytes.textures+bytes.renderbuffers
  // Keep only byte counters keyed by weak handles, never the source arrays.
  const allocations=new WeakMap()
  function allocate(kind,object,size,slot=0){
    if(!object)return
    let sizes=allocations.get(object)
    if(!sizes)allocations.set(object,sizes=new Map())
    bytes[kind]+=size-(sizes.get(slot)||0)
    sizes.set(slot,size)
    peak=Math.max(peak,total())
  }
  function hook(name,record){
    const original=gl[name]
    gl[name]=function(...args){
      const result=original.apply(this,args)
      record.apply(this,args)
      return result
    }
  }
  for(const type of ['Buffer','Texture','Renderbuffer']){
    hook('delete'+type,object=>{
      const sizes=allocations.get(object)
      if(sizes)for(const size of sizes.values())bytes[type.toLowerCase()+'s']-=size
      allocations.delete(object)
    })
  }
  const bufferBindings=new Map(['ARRAY_BUFFER','ELEMENT_ARRAY_BUFFER','COPY_READ_BUFFER','COPY_WRITE_BUFFER',
    'PIXEL_PACK_BUFFER','PIXEL_UNPACK_BUFFER','UNIFORM_BUFFER','TRANSFORM_FEEDBACK_BUFFER']
    .map(name=>[gl[name],gl[name+'_BINDING']]))
  hook('bufferData',function(target,data,usage,start=0,length=0){
    const binding=bufferBindings.get(target)
    const stride=data.BYTES_PER_ELEMENT||1
    const size=typeof data==='number'?data:length?length*stride:data.byteLength-start*stride
    allocate('buffers',this.getParameter(binding),size)
  })
  function pixelSize(format,type){
    if(format===gl.RGBA32F)return 16
    if(format===gl.RGBA16F||format===gl.RG32F||format===gl.DEPTH32F_STENCIL8)return 8
    if(format===gl.RGB16F)return 6
    if(format===gl.RGB8||format===gl.SRGB8)return 3
    if([gl.RG8,gl.R16F,gl.DEPTH_COMPONENT16,gl.RGB565,gl.RGBA4,gl.RGB5_A1].includes(format))return 2
    if(format===gl.R8||format===gl.STENCIL_INDEX8)return 1
    const channels=({[gl.RGBA]:4,[gl.RGB]:3,[gl.RG]:2,[gl.RED]:1})[format]
    return channels?channels*(type===gl.FLOAT?4:type===gl.HALF_FLOAT?2:1):4
  }
  function binding(ctx,target){
    return ctx.getParameter(target===gl.TEXTURE_2D?gl.TEXTURE_BINDING_2D:
      target===gl.TEXTURE_3D?gl.TEXTURE_BINDING_3D:
      target===gl.TEXTURE_2D_ARRAY?gl.TEXTURE_BINDING_2D_ARRAY:gl.TEXTURE_BINDING_CUBE_MAP)
  }
  // Array layers and cube faces stay constant. Only 3D texture depth shrinks.
  function storage(target,levels,format,w,h,d=1){
    let pixels=0
    for(let level=0;level<Math.trunc(levels);level++){
      pixels+=w*h*d
      w=Math.max(1,w>>1)
      h=Math.max(1,h>>1)
      if(target===gl.TEXTURE_3D)d=Math.max(1,d>>1)
    }
    allocate('textures',binding(this,target),pixels*pixelSize(format)*(target===gl.TEXTURE_CUBE_MAP?6:1))
  }
  hook('texStorage2D',storage)
  hook('texStorage3D',storage)
  // Render targets use mutable images. Count each (cube face, level)
  // separately, including generated mips, without counting regeneration twice.
  const bases=new WeakMap()
  function image(ctx,target,level,format,type,w,h,d=1){
    const texture=binding(ctx,target)
    if(!texture)return
    const bpp=pixelSize(format,type)
    if(level===0)bases.set(texture,{w,h,d,bpp})
    allocate('textures',texture,w*h*d*bpp,target*32+level)
  }
  hook('texImage2D',function(target,level,format,w,h,border,sourceFormat,type){
    if(arguments.length===6){
      type=h
      w=border.width
      h=border.height
    }
    image(this,target,level,format,type,w,h)
  })
  hook('texImage3D',function(target,level,format,w,h,d,border,sourceFormat,type){
    image(this,target,level,format,type,w,h,d)
  })
  hook('generateMipmap',function(target){
    const texture=binding(this,target)
    if(!bases.has(texture))return // Immutable storage already includes mip levels.
    let {w,h,d,bpp}=bases.get(texture)
    const cube=target===gl.TEXTURE_CUBE_MAP
    const levels=Math.floor(Math.log2(Math.max(w,h,target===gl.TEXTURE_3D?d:1)))
    for(let level=1;level<=levels;level++){
      w=Math.max(1,w>>1)
      h=Math.max(1,h>>1)
      if(target===gl.TEXTURE_3D)d=Math.max(1,d>>1)
      for(let face=0;face<(cube?6:1);face++){
        const side=cube?gl.TEXTURE_CUBE_MAP_POSITIVE_X+face:target
        allocate('textures',texture,w*h*d*bpp,side*32+level)
      }
    }
  })
  function renderbuffer(target,samples,format,w,h){
    allocate('renderbuffers',this.getParameter(gl.RENDERBUFFER_BINDING),w*h*pixelSize(format)*Math.max(1,samples))
  }
  hook('renderbufferStorageMultisample',renderbuffer)
  hook('renderbufferStorage',function(target,...args){renderbuffer.call(this,target,1,...args)})
  document.addEventListener('webglcontextlost',()=>lost++,true)
  window.glBudget=()=>{
    const mib=n=>Math.round(n/104857.6)/10
    const result=Object.fromEntries(Object.entries({...bytes,total:total(),peak}).map(([k,v])=>[k,mib(v)]))
    peak=total()
    return {...result,lost}
  }
}

const server=process.env.URL?null:await preview({preview:{host:'127.0.0.1',port:0}})
const url=new URL(process.env.URL||server.resolvedUrls.local[0])
url.search='?place=1&inspect=1&quality=high&scale=auto&aa=auto'
if(process.env.MENU)url.search='?inspect=1&menu=1'
url.searchParams.set('renderer','original')
const apple=process.env.ENGINE==='webkit'
let browser
try{
  browser=apple?await webkit.launch():await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist']})
  const page=await browser.newPage({
    viewport:{width:393,height:745},deviceScaleFactor:3,isMobile:true,hasTouch:true,
    userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 18_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.4 Mobile/15E148 Safari/604.1',
  })
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('crash',()=>errors.push('Page crashed'))
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,300))})
  await page.addInitScript(trackGL)
  const ready=async()=>{
    await page.waitForFunction(()=>window.campus&&!campus.state.busy&&document.querySelector('#loading').hidden
      || document.querySelector('#retry')?.hidden===false,null,{timeout:120000})
    assert(await page.locator('#retry').isHidden(),await page.locator('#status').textContent())
  }
  const check=async(name,high)=>{
    const result=await page.evaluate(()=>{
      const {state,renderer,scene}=campus
      const gl=renderer.getContext()
      // A separate CPU indicator; shared arrays count once per snapshot.
      const seen=new WeakSet()
      let geometryBytes=0
      scene.traverse(o=>{
        if(!o.geometry)return
        for(const a of [o.instanceMatrix,o.instanceColor,o.geometry.index,...Object.values(o.geometry.attributes)]){
          const buffer=a?.array?.buffer
          if(!buffer||seen.has(buffer))continue
          seen.add(buffer)
          geometryBytes+=buffer.byteLength
        }
      })
      return {cpuGeometry:Math.round(geometryBytes/104857.6)/10,seconds:Math.round(performance.now()/100)/10,place:state.place,high:state.high,
        display:campus.light.display(),floating:renderer.extensions.has('EXT_color_buffer_float'),
        far:scene.fog.far,...window.glBudget(),hudMiB:campus.readMemory?.()?.total/1048576,
        error:gl.getError(),contextLost:gl.isContextLost()}
    })
    console.log(name,JSON.stringify(result))
    assert.deepEqual(errors,[])
    assert.equal(result.high,high)
    assert.equal(result.far,high?745:555)
    assert.equal(result.display.aa,high&&result.floating?'fxaa':'off')
    assert(result.display.width*result.display.height<=655360)
    assert.equal(result.place,1)
    assert.equal(result.error,0)
    assert.equal(result.lost,0)
    assert(!result.contextLost)
    assert(result.buffers>0&&result.textures>0&&result.renderbuffers>=0)
    if (Number.isFinite(result.hudMiB))
      assert(Math.abs(result.total-result.hudMiB)<.15,'HUD allocation drift at '+name)
    if(process.env.MAX_GL_MIB)assert(result.peak<=Number(process.env.MAX_GL_MIB),
      name+' peak '+result.peak+' MiB exceeded '+process.env.MAX_GL_MIB+' MiB')
  }
  console.log(apple?'WebKit':'Chrome','Buck Fountain, logical MiB. Peak resets at each sample.')
  await page.goto(url.href,{waitUntil:'domcontentloaded'})
  if(process.env.MENU) {
    await page.selectOption('#spawn','1')
    // The quality is in the graphics sheet, which lies over Start walk.
    await openGraphics(page)
    await page.tap('[data-quality="high"]')
    await page.waitForFunction(()=>document.querySelector('#vista img:last-child')?.src.endsWith('/menu/sun-1.webp'))
    assert.deepEqual(await page.locator('#start-antialias option').evaluateAll(list=>list.map(o=>o.value)),['auto','off','fxaa','smaa','taa','taa-smaa'])
    await closeGraphics(page)
    await page.tap('#start-walk')
  }
  await ready()
  await check('start',true)
  await page.waitForTimeout(4000)
  await check('idle',true)
  await page.evaluate(async()=>{
    const {view}=campus
    const {yaw,pitch}=view
    for(let i=1;i<=48;i++){
      await new Promise(requestAnimationFrame)
      view.yaw=yaw+i*Math.PI/24
      view.pitch=pitch+Math.sin(i*Math.PI/12)*.42
    }
  })
  await page.waitForTimeout(1000)
  await check('turn',true)
  for(const quality of ['low','high']){
    await page.tap('#options')
    await page.tap('#'+quality)
    await ready()
    await page.waitForTimeout(1500)
    await check(quality,quality==='high')
  }
} finally {
  await browser?.close()
  await server?.close()
}
