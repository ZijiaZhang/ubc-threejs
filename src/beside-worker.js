// Worker: what has to be unpacked while somebody walks or a film plays, away from the thread that
// draws. beside.js hands it over. The bytes are those that the same steps give on the page.
import { decodeRows } from './shore-rows.js'

let canvas, context
async function pixels(bytes,width,height,exact) {
  const image=await createImageBitmap(new Blob([bytes],{type:'image/webp'}),{
    colorSpaceConversion:'none',premultiplyAlpha:'none',imageOrientation:'none'})
  try {
    if (exact && (image.width!==width || image.height!==height)) throw Error('Invalid dimensions of a picture')
    if (!context) {
      canvas=new OffscreenCanvas(width,height)
      context=canvas.getContext('2d',{willReadFrequently:true,alpha:false})
    }
    if (canvas.width<width || canvas.height<height) {
      canvas.width=Math.max(canvas.width,width)
      canvas.height=Math.max(canvas.height,height)
    }
    context.drawImage(image,0,0,width,height)
    return context.getImageData(0,0,width,height).data
  } finally {image.close()}
}
const words=data=>new Uint32Array(data.buffer)

const jobs={
  // ground-detail.js: a packet of four pages, its colour and its share of the sky
  async ground({color,sky,W,H}) {
    const imageW=2*W+4, imageH=2*H+4, page=4*(W+2)*(H+2), out=new Uint8Array(4*page)
    const rgb=await pixels(color,imageW,imageH,true), ao=await pixels(sky,imageW,imageH,true)
    for (let j=0;j<2;j++) for (let i=0;i<2;i++) {
      let dst=(i+2*j)*page
      for (let row=0;row<H+2;row++) {
        let src=4*((j*H+row+1)*imageW+i*W+1)
        out.set(rgb.subarray(src,src+4*(W+2)),dst)
        for (let k=0;k<W+2;k++,src+=4,dst+=4) out[dst+3]=ao[src]
      }
    }
    return out
  },
  // room-light.js, read(): one page
  async page({parts,size,layers}) {
    const n=size*size, data=new Uint32Array(n*layers), got=[]
    for (const part of parts) got.push(words(await pixels(part,size,size)))
    const [a,b,c,d]=got
    for (let i=0;i<n;i++) {
      data[i]=a[i]&0xffffff | (b[i]&0xff00)<<16
      data[n+i]=c[i]&0xffffff | (d[i]&0xff00)<<16
    }
    if (layers>2) for (let i=0;i<n;i++)
      data[2*n+i]=b[i]&0xff | (b[i]&0xff0000)>>>8 | (d[i]&0xff)<<16 | (d[i]&0xff0000)<<8
    return data
  },
  // room-light.js, unpackViews(): the panoramas of a building
  async views({parts,width,spaces}) {
    const n=width*width/2, data=new Uint32Array(4*spaces*n)
    for (let i=0;i<spaces;i++) {
      for (let k=0;k<4;k++) data.set(words(await pixels(parts[5*i+k],width,width/2)),(4*i+k)*n)
      const mask=words(await pixels(parts[5*i+4],width,width/2))
      for (let j=0;j<4*n;j++) data[4*i*n+j]=data[4*i*n+j]&0xffffff | mask[j%n]<<24
    }
    return data
  },
  // buildings.js, pairedScans(): a scan at the size of the pair, its rows from the bottom up
  scan({image,size}) {
    const plain=new OffscreenCanvas(size,size), ctx=plain.getContext('2d',{willReadFrequently:true})
    ctx.setTransform(1,0,0,-1,0,size)
    ctx.drawImage(image,0,0,size,size)
    image.close()
    return ctx.getImageData(0,0,size,size).data
  },
  rows:({buffer})=>decodeRows(buffer),
}
onmessage=async({data:{id,kind,what}})=>{
  try {
    const done=await jobs[kind](what), all=new Set()
    for (const x of ArrayBuffer.isView(done) ? [done] : Object.values(done)) if (ArrayBuffer.isView(x)) all.add(x.buffer)
    postMessage({id,done},[...all])
  } catch (error) {postMessage({id,error:error.message})}
}
