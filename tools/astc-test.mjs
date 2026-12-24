// Test the development modules and real texture uploads without loading the campus.
import assert from 'node:assert/strict'
import {once} from 'node:events'
import {createServer} from 'node:http'
import {chromium} from 'playwright-core'
import {createServer as createViteServer} from 'vite'

const vite=await createViteServer({
  appType:'custom',
  cacheDir:'test-results/vite',
  server:{middlewareMode:true,hmr:false,host:'127.0.0.1'},
  optimizeDeps:{include:['three']},
  // Let Vite resolve the same Three instance as the texture loaders.
  plugins:[{
    name:'astc-test',
    resolveId:id=>id==='/test-three.js'?id:null,
    load:id=>id==='/test-three.js'?"export * from 'three'":null,
  }],
})
const server=createServer((req,res)=>{
  if(req.url.split('?')[0]!=='/')return vite.middlewares(req,res)
  res.writeHead(200,{'Content-Type':'text/html'})
  res.end('<!doctype html><link rel="icon" href="data:,"><canvas></canvas>')
})
let browser
try{
  server.listen(0,'127.0.0.1')
  await once(server,'listening')
  browser=await chromium.launch({channel:'chrome',args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']})
  const page=await browser.newPage({
    viewport:{width:393,height:745},deviceScaleFactor:3,isMobile:true,hasTouch:true,
    userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 18_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.4 Mobile/15E148 Safari/604.1',
  })
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,400))})
  await page.goto('http://127.0.0.1:'+server.address().port+'/?renderer=original')
  const result=await page.evaluate(async()=>{
    const [T,{trackMemory},{astcMaps},{configureASTC},{gpuTexture,scan}]=await Promise.all([
      import('/test-three.js'),import('/src/gl-budget.js'),import('/src/astc-maps.js'),
      import('/src/astc-textures.js'),import('/src/assets.js'),
    ])
    function check(ok,msg){if(!ok)throw Error(msg)}
    const canvas=document.querySelector('canvas')
    const gl=canvas.getContext('webgl2')
    check(gl?.getSupportedExtensions().includes('WEBGL_compressed_texture_astc'),'SwiftShader lacks ASTC')
    const read=trackMemory(gl)
    const renderer=new T.WebGLRenderer({canvas,context:gl})
    const start=read().textures,count=renderer.info.memory.textures
    configureASTC(renderer)
    check(!gl.getError()&&read().textures===start,'ASTC probe left an error or live texture')
    function upload(key,texture){
      renderer.initTexture(texture)
      const error=gl.getError()
      check(!error&&!gl.isContextLost(),key+' GL error '+error)
      check(renderer.info.memory.textures===count+1,key+' unexpected texture count')
      if(texture.isCompressedTexture)
        check(texture.mipmaps.every(mip=>mip.data==null),key+' retained CPU mip data')
      return read().textures-start
    }
    function release(key,texture){
      texture.dispose()
      check(!gl.getError()&&read().textures===start&&renderer.info.memory.textures===count,key+' not released')
    }
    let packed=0,rgba=0,arrays=0
    for(const [key,[width,height,depth]] of Object.entries(astcMaps)){
      const texture=await gpuTexture(key)
      check(texture instanceof T.Texture&&texture.isCompressedTexture,key+' fell back to an image')
      check(!!texture.isCompressedArrayTexture===(depth>1),key+' incorrect texture target')
      check(texture.format===T.RGBA_ASTC_4x4_Format,key+' incorrect format')
      if(depth>1)arrays++
      let w=width,h=height,expected=0,level=0
      for(;;){
        const bytes=Math.ceil(w/4)*Math.ceil(h/4)*16*depth
        const mip=texture.mipmaps[level++]
        check(mip?.width===w&&mip.height===h&&mip.data.byteLength===bytes,key+' invalid mip '+(level-1))
        expected+=bytes
        rgba+=w*h*depth*4
        if(w===1&&h===1)break
        w=Math.max(1,w>>1)
        h=Math.max(1,h>>1)
      }
      check(level===texture.mipmaps.length,key+' extra mip levels')
      const used=upload(key,texture)
      check(used===expected,key+' texture bytes '+used+' expected '+expected)
      packed+=used
      release(key,texture)
    }
    const key='./finishes/base0.webp'
    const texture=await scan(key)
    texture.colorSpace=T.SRGBColorSpace
    const preview=upload(key,texture)
    const before=texture.image.width
    await texture.loadOriginal()
    const full=upload(key,texture)
    check(texture.isCompressedTexture&&texture.image.width===1024&&before===512,key+' did not upgrade')
    check(full===1398128,key+' unexpected ASTC size '+full)
    release(key,texture)
    renderer.dispose()
    return {maps:Object.keys(astcMaps).length,arrays,packed,rgba,preview,full}
  })
  assert.deepEqual(errors,[])
  assert.equal(result.maps,51)
  assert.equal(result.arrays,2)
  console.log('ASTC 4x4 uploads, disposal and scan upgrade passed (bytes)',result)

  // Only the small textures of a phone are ASTC. Full ones, and the small ones
  // of a computer, are plain pictures even where the browser supports it.
  const computer=await browser.newPage()
  computer.on('pageerror',e=>errors.push(e.message))
  for(const [device,tab,textures,expected] of [
    ['phone',page,'small',['ASTC',1024,'ASTC',1024]],
    ['phone',page,'full',['plain',2048,'plain',1024]],
    ['computer',computer,'small',['plain',1024,'plain',1024]],
    ['computer',computer,'full',['plain',2048,'plain',1024]],
  ]){
    await tab.goto('http://127.0.0.1:'+server.address().port+'/?renderer=original&textures='+textures)
    const got=await tab.evaluate(async()=>{
      const [T,{configureASTC},{texture}]=await Promise.all([
        import('/test-three.js'),import('/src/astc-textures.js'),import('/src/assets.js'),
      ])
      const renderer=new T.WebGLRenderer({canvas:document.querySelector('canvas')}), list=[]
      configureASTC(renderer)
      // The second one has the same size for everybody.
      for(const url of ['./ground/paving.jpg','./ground/PaverWear.png']){
        const map=await texture(url)
        renderer.initTexture(map)
        if(renderer.getContext().getError())throw Error('GL error '+url)
        list.push(map.isCompressedTexture?'ASTC':'plain',map.image.width)
      }
      renderer.dispose()
      return list
    })
    console.log(device,textures,got.join(' '))
    assert.deepEqual(got,expected,device+' '+textures)
  }
  assert.deepEqual(errors,[])
} finally {
  await browser?.close()
  server.close()
  await vite.close()
}
