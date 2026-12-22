// node tools/bake-fountain.mjs
// Requires local Chrome with float render targets. If ../ubc-lightmaps/v1
// is available it supplies the same WebP surface charts as the hosted app.
// Capture above the Buck Fountain water and clip the rim and spray.
// Each gzip packet contains tightly packed RGB8 rows, wrapS=RepeatWrapping.
// The output byte rows are south pole first for Three DataTexture, flipY=false.
import {chromium} from 'playwright-core'
import {createServer} from 'vite'
import {existsSync,createReadStream} from 'node:fs'
import {mkdir,writeFile} from 'node:fs/promises'
import {resolve} from 'node:path'
import {fileURLToPath} from 'node:url'
import {gzipSync,gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'

const started=Date.now()
const project=fileURLToPath(new URL('../',import.meta.url))
const dst=resolve(project,'test-results/bake-fountain')
const publicDir=resolve(project,'public/finishes/reflections')
const root=resolve(project,'../ubc-lightmaps/v1')
const limit=380*1024
const place=1
const local=existsSync(resolve(root,'index.bin'))
const settings={width:1024,height:512,face:512,center:[29.683,86.66,-45.451],near:6.8,far:900}
await mkdir(dst,{recursive:true})
const server=await createServer({
  root:project,
  server:{host:'127.0.0.1',port:0,watch:null,hmr:false},cacheDir:dst+'/.vite',logLevel:'error',
  define:local?{'import.meta.env.VITE_ATLAS_ROOT':JSON.stringify('/__atlas/')}:{},
  plugins:[{name:'buck-bake',configureServer(s){
    s.middlewares.use('/__atlas/',(req,res,next)=>{
      const name=req.url.slice(1).split('?')[0]
      if(!/^(?:\d+\/)?[a-z\d-]+\.bin$/.test(name))return next()
      const file=resolve(root,name)
      if(!existsSync(file))return next()
      res.setHeader('Content-Type','application/octet-stream')
      createReadStream(file).pipe(res)
    })
  }}]
})
await server.listen()
let browser
const timings={}
const packets=new Map()
try {
  browser=await chromium.launch({channel:'chrome',headless:true,
    args:['--ignore-gpu-blocklist','--disable-background-timer-throttling']})
  const page=await browser.newPage({viewport:{width:896,height:512}})
  page.on('pageerror',e=>console.warn('page error',e.message))
  page.on('console',m=>{if(m.type()==='error'||m.type()==='warning')console.warn(m.text().slice(0,450))})
  const url=server.resolvedUrls.local[0]+'?renderer=original&inspect=1&place='+place+'&quality=high&range=long&off=water,glass&light=sun'
  console.log(url,{local})
  await page.goto(url,{waitUntil:'domcontentloaded'})
  for(const key of ['sun','gold','night']){
    if(key!=='sun')await page.evaluate(()=>document.getElementById('sky').click())
    await page.waitForFunction(k=>window.campus?.state.light===k&&!campus.state.busy ||
      document.getElementById('retry')?.hidden===false,key,{timeout:120000})
    assert(await page.locator('#retry').isHidden(),await page.locator('#status').textContent())
    console.log(key,'scene ready',Math.round((Date.now()-started)/1000))
    const frame=await page.evaluate(capture,{...settings,key})
    assert.equal(frame.stats.sky,key)
    const {rgb,packet,quantum}=pack(frame.rgba)
    packets.set(key,packet)
    const preview=await page.evaluate(makePreview,{data:rgb.toString('base64'),key,...settings})
    await writeFile(dst+'/'+key+'.png',Buffer.from(preview,'base64'))
    timings[key]={...frame.stats,bytes:packet.length,quantum,elapsed:Math.round((Date.now()-started)/1000)}
    console.log(key,timings[key])
  }
  // Only replace the previous probes once all three captures passed.
  await mkdir(publicDir,{recursive:true})
  for (const [key,packet] of packets)
    await writeFile(resolve(publicDir,place+'-'+key+'.bin'),packet)
  await writeFile(dst+'/report.json',JSON.stringify({...settings,local,periods:timings},null,2))
} finally {
  await browser?.close()
  await server.close()
}

// Compress linear scene RGB using sqrt(c / (1 + c)). Keep the encoded
// value below 255 so the inverse q² / (1 - q²) is always finite.
function pack(rgba) {
  const colors=Buffer.from(rgba,'base64')
  const rgb=Buffer.alloc(settings.width*settings.height*3)
  assert.equal(colors.length,settings.width*settings.height*4)
  let packet,quantum
  for(quantum of [1,2,3,4,5,6,8]){
    for(let i=0,j=0;i<colors.length;i+=4)for(let c=0;c<3;c++)
      rgb[j++]=Math.min(254,Math.round(colors[i+c]/quantum)*quantum)
    packet=gzipSync(rgb,{level:9})
    if(packet.length<limit)break
  }
  assert(packet.length<limit)
  assert.deepEqual(gunzipSync(packet),rgb)
  return {rgb,packet,quantum}
}

// The browser functions are passed to Playwright and run without Node scope.
async function capture({key,width,height,face,center,near,far}) {
  // Import the same prebundled Three.js as Vite's application.
  const entry=await (await fetch('/src/main.js')).text()
  const link=entry.match(/from\s*["']([^"']*three[^"']*)["']/)[1]
  const T=await import(link)
  const {renderer,scene,view,traffic,state,renderStats}=campus
  const gl=renderer.getContext()
  if(!gl.getExtension('EXT_color_buffer_float'))throw Error('HDR rendering unavailable')
  const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms))
  const nextFrame=()=>new Promise(resolve=>requestAnimationFrame(resolve))
  const start=-.87692
  view.pitch=.14
  for(let i=1;i<=8;i++){
    view.yaw=start+(i-8)*Math.PI/4
    await delay(key==='sun'?700:430)
    await nextFrame()
  }
  // Let all four quadrants finish queued local transfers. Remote web
  // atlas jobs can continue but must not mutate the scene during capture.
  for(let i=0;i<20;i++){
    await delay(120)
    const {active,waiting}=traffic()
    if(i>3 && !active.some(Boolean) && !waiting.some(Boolean))break
  }
  await nextFrame()
  const sh=renderer.shadowMap
  const old={auto:sh.autoUpdate,needs:sh.needsUpdate,tone:renderer.toneMapping,
    clear:renderer.autoClear,target:renderer.getRenderTarget()}
  const cube=new T.WebGLCubeRenderTarget(face,{type:T.HalfFloatType,format:T.RGBAFormat,
    colorSpace:T.LinearSRGBColorSpace,generateMipmaps:false,minFilter:T.LinearFilter,magFilter:T.LinearFilter})
  const camera=new T.CubeCamera(near,far,cube)
  camera.position.set(...center)
  const output=new T.WebGLRenderTarget(width,height,{depthBuffer:false,type:T.UnsignedByteType,
    colorSpace:T.NoColorSpace,generateMipmaps:false})
  const quad=new T.Mesh(new T.PlaneGeometry(2,2),new T.ShaderMaterial({
    uniforms:{sky:{value:cube.texture},size:{value:new T.Vector2(width,height)}},
    depthTest:false,depthWrite:false,toneMapped:false,
    vertexShader:'void main(){gl_Position=vec4(position.xy,0.,1.);}',
    fragmentShader:`
      uniform samplerCube sky;
      uniform vec2 size;
      vec3 sampleWorld(vec2 uv){
        vec2 angles=(uv-.5)*vec2(6.283185307179586,3.141592653589793);
        float a=angles.x,e=angles.y;
        vec3 dir=vec3(cos(e)*cos(a),sin(e),cos(e)*sin(a));
        return textureCube(sky,dir).rgb;
      }
      void main(){
        vec3 c=vec3(0.);
        for(int y=0;y<3;y++) for(int x=0;x<3;x++)
          c+=sampleWorld((gl_FragCoord.xy+(vec2(float(x),float(y))-1.)/3.)/size);
        c=max(c/9.,vec3(0.));
        gl_FragColor=vec4(sqrt(c/(1.+c)),1.);
      }`
  }))
  quad.frustumCulled=false
  const pixels=new Uint8Array(width*height*4)
  try{
    sh.autoUpdate=sh.needsUpdate=false
    renderer.toneMapping=T.NoToneMapping
    renderer.autoClear=true
    camera.update(renderer,scene)
    renderer.setRenderTarget(output)
    renderer.render(quad,new T.OrthographicCamera(-1,1,1,-1,0,1))
    renderer.readRenderTargetPixels(output,0,0,width,height,pixels)
    if(gl.getError() || gl.isContextLost()) throw Error('WebGL capture failed')
  } finally {
    renderer.setRenderTarget(old.target)
    sh.autoUpdate=old.auto;sh.needsUpdate=old.needs
    renderer.toneMapping=old.tone;renderer.autoClear=old.clear
    cube.dispose();output.dispose();quad.material.dispose();quad.geometry.dispose()
  }
  let encoded=''
  for(let i=0;i<pixels.length;i+=32768)encoded+=String.fromCharCode(...pixels.subarray(i,i+32768))
  return {rgba:btoa(encoded),stats:{...renderStats(),sky:state.light,distant:state.distant,
    geometries:renderer.info.memory.geometries,origin:view.position.toArray()}}
}

// Display the decoded packet with the north pole at the top. Exposure here
// only affects the PNGs in test-results.
function makePreview({data,key,width,height}) {
  const encoded=atob(data)
  const canvas=document.createElement('canvas')
  canvas.width=width;canvas.height=height
  const ctx=canvas.getContext('2d'),image=ctx.createImageData(width,height)
  for(let y=0,k=0;y<height;y++)for(let x=0;x<width;x++){
    const src=((height-y-1)*width+x)*3
    for(let c=0;c<3;c++){
      const a=encoded.charCodeAt(src+c)/255
      const v=a*a/(1-a*a)*(key==='night'?5:1.2)
      image.data[k++]=Math.round(255*Math.pow(v/(1+v),1/2.2))
    }
    image.data[k++]=255
  }
  ctx.putImageData(image,0,0)
  return canvas.toDataURL('image/png').split(',')[1]
}
