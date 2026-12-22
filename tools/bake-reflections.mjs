// Bake south-pole-first, companded RGB8 reflections with the public assets of
// the site. Use node tools/bake-reflections.mjs [place numbers] to regenerate.
// Use a private snapshot so edits to the walking app cannot mix revisions.
import {chromium} from 'playwright-core'
import {createServer} from 'vite'
import {mkdir,writeFile,mkdtemp} from 'node:fs/promises'
import {resolve} from 'node:path'
import {gzipSync,gunzipSync} from 'node:zlib'
import {execFileSync} from 'node:child_process'
import assert from 'node:assert/strict'

const started=Date.now()
const dst=resolve('public/finishes/reflections')
const settings={width:512,height:256,face:256,near:.75,far:900}
// Place 1 has its own Buck Fountain capture shared with the pond.
const defaults=[3,20,2,0,4,21,5,6,7,8,9,10,11,12,13,14,17,16,19,18,15]
const places=process.argv.length>2?process.argv.slice(2).map(Number):defaults
assert(places.every(i=>defaults.includes(i)))
await mkdir(dst,{recursive:true})
await mkdir('test-results',{recursive:true})
const snapshot=await mkdtemp(resolve('test-results/reflections-'))
const revision=process.env.REVISION??'HEAD'
const files=execFileSync('git',['archive',revision,'src','tools/groundTurf.js','index.html'],{maxBuffer:16*1024*1024})
execFileSync('tar',['-xf','-','-C',snapshot],{input:files})
const server=await createServer({
  root:snapshot, publicDir:resolve('public'),configFile:false,
  server:{host:'127.0.0.1',port:0,watch:null,hmr:false,fs:{allow:[resolve('.')]}},
  cacheDir:snapshot+'/.vite',logLevel:'error',
})
await server.listen()
let browser
const timings={}
try {
  browser=await chromium.launch({channel:'chrome',headless:true,
    args:['--ignore-gpu-blocklist','--disable-background-timer-throttling']})
  const page=await browser.newPage({viewport:{width:528,height:288}})
  page.on('pageerror',e=>console.warn('page error',e.message))
  page.on('console',m=>{if(m.type()==='error')console.warn(m.text().slice(0,450))})
  const url=server.resolvedUrls.local[0]+'?renderer=original&inspect=1&place='+places[0]+'&quality=low&range=long&aa=off&off=water,glass,atlas,post&light=sun'
  console.log(url,snapshot)
  await page.goto(url,{waitUntil:'domcontentloaded'})
  async function ready(){
    await page.waitForFunction(()=>window.campus&&!campus.state.busy||
      document.getElementById('retry')?.hidden===false,null,{timeout:120000})
    assert(await page.locator('#retry').isHidden(),await page.locator('#status').textContent())
  }
  await ready()
  await page.evaluate(async()=>{
    const entry=await (await fetch('/src/main.js')).text()
    const link=entry.match(/from\s*["']([^"']*three[^"']*)["']/)[1]
    window.probeThree=await import(link)
  })
  for(const place of places){
    if(place!==places[0]){
      await page.evaluate(i=>campus.go(campus.places[i]),place)
      await ready()
    }
    await page.evaluate(async i=>{
      const {view,traffic,places,state}=campus
      if(state.place!==i)throw Error("Unable to reach probe "+i)
      const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms))
      const start=places[i].yaw
      view.pitch=.07
      for(let side=1;side<=4;side++){
        view.yaw=start+(side-4)*Math.PI/2
        await delay(227)
        await new Promise(requestAnimationFrame)
      }
      for(let j=0;j<12;j++){
        await delay(87)
        const {active,waiting}=traffic()
        if(j>=2&&!active.some(Boolean)&&!waiting.some(Boolean))break
      }
    },place)
    for(let t=0;t<3;t++){
      if(t){
        await page.evaluate(()=>document.getElementById('sky').click())
        await ready()
      }
      const frame=await page.evaluate(async({width,height,face,near,far})=>{
        const T=window.probeThree
        const {renderer,scene,state,renderStats}=campus
        const gl=renderer.getContext()
        if(!gl.getExtension('EXT_color_buffer_float'))throw Error('HDR rendering unavailable')
        await new Promise(requestAnimationFrame)
        // The player position is ground level. Start just above eye height.
        const center=campus.camera.position.toArray()
        center[1]+=.25
        // Reuse the stable sun shadow map across all six faces.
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
          geometries:renderer.info.memory.geometries,origin:center}}
      },settings)
      const key=frame.stats.sky, name=place+'-'+key
      const rgba=Buffer.from(frame.rgba,'base64')
      const rgb=Buffer.alloc(settings.width*settings.height*3)
      for(let j=0,i=0;i<rgba.length;i+=4)for(let c=0;c<3;c++)rgb[j++]=Math.min(254,rgba[i+c])
      const packet=gzipSync(rgb,{level:9})
      assert(packet.length>2000&&packet.length<380*1024)
      assert.deepEqual(gunzipSync(packet),rgb)
      assert(!timings[name])
      await writeFile(dst+'/'+name+'.bin',packet)
      timings[name]={...frame.stats,bytes:packet.length,elapsed:Math.round((Date.now()-started)/1000)}
      console.log(name,packet.length,frame.stats.origin,timings[name].elapsed)
    }
  }
  await writeFile(snapshot+'/report.json',JSON.stringify({...settings,periods:timings},null,2))
} finally {
  await browser?.close()
  await server.close()
}
