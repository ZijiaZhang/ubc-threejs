// Worker: turns the two pictures of a light page, colour and sky, into one
// block of bytes. The same steps as pixels() and loadAtlasPage() in
// atlas-source.js, away from the thread that draws.
import { squeeze } from './astc.js'
const side=642, canvas=new OffscreenCanvas(side,side)
const context=canvas.getContext('2d',{willReadFrequently:true,alpha:false})

async function pixels(bytes) {
  const image=await createImageBitmap(new Blob([bytes],{type:'image/webp'}),{
    colorSpaceConversion:'none',premultiplyAlpha:'none',imageOrientation:'none',
  })
  try {
    if (image.width!==side || image.height!==side) throw Error('Invalid lightmap page dimensions')
    context.drawImage(image,0,0)
    return new Uint8Array(context.getImageData(0,0,side,side).data.buffer)
  } finally {image.close()}
}

onmessage=async({data:{id,color:a,sky:b,packed}})=>{
  try {
    let color=await pixels(a)
    const sky=await pixels(b)
    for (let i=3;i<color.length;i+=4) color[i]=sky[i-3]
    // Room for the last two columns and rows is filled by squeeze(), which repeats the edge.
    if (packed) color=squeeze(color,side,side)
    postMessage({id,color},[color.buffer])
  } catch (error) {postMessage({id,error:error.message})}
}
