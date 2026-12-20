// Extract real GPU mip levels of the runtime scans for progressive loading.
// SRGB8_ALPHA8 base colours filter in linear space. Material channels use RGBA8.
import { chromium } from 'playwright-core'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
const source=process.argv[2] || 'public'
const outputs = new Map()
for(let i=0;i<4;i++) for (const prefix of ['normal','base'])
  outputs.set('finishes/'+prefix+i+'.webp',i===0||i===2?2:3)
for (const name of ['bark','relief']) outputs.set('trees/red-oak/'+name+'.webp',3)
for (const name of ['grass','asphalt','grit','paving']) {
  outputs.set('ground/'+name+'.jpg',2)
  outputs.set('ground/'+name+'-detail.jpg',2)
}
const browser = await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist']})
try {
  const page=await browser.newPage()
  await mkdir('public/mips',{recursive:true})
  let size=0
  for(const [file,level] of outputs) {
    const bytes=await readFile(source+'/'+file)
    const color=file.includes('base')||file.includes('bark')||file.endsWith('.jpg')&&!file.includes('detail')
    const data=await page.evaluate(async({uri,level,color})=>{
      const img=new Image()
      img.src=uri
      await img.decode()
      const gl=document.createElement('canvas').getContext('webgl2')
      gl.bindTexture(gl.TEXTURE_2D,gl.createTexture())
      gl.texImage2D(gl.TEXTURE_2D,0,color ? gl.SRGB8_ALPHA8 : gl.RGBA8,gl.RGBA,gl.UNSIGNED_BYTE,img)
      gl.generateMipmap(gl.TEXTURE_2D)
      const fb=gl.createFramebuffer()
      gl.bindFramebuffer(gl.FRAMEBUFFER,fb)
      gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,
        gl.getParameter(gl.TEXTURE_BINDING_2D),level)
      if (gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE) throw new Error('Incomplete texture')
      const w=img.width>>level, h=img.height>>level
      const out=document.createElement('canvas')
      out.width=w
      out.height=h
      const ctx=out.getContext('2d')
      const pixels=ctx.createImageData(w,h)
      gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array(pixels.data.buffer))
      if(gl.getError()!==gl.NO_ERROR) throw Error('Cannot read mip')
      gl.getExtension('WEBGL_lose_context')?.loseContext()
      ctx.putImageData(pixels,0,0)
      return out.toDataURL().split(',')[1]
    },{uri:'data:image/'+(file.endsWith('.jpg')?'jpeg':'webp')+';base64,'+bytes.toString('base64'),level,color})
    const mip=Buffer.from(data,'base64')
    await writeFile('public/mips/'+file.split('/').at(-1)+'.png',mip)
    size+=mip.length
    console.log(file,level,mip.length)
  }
  console.log('Total bytes',size)
} finally {await browser.close()}
