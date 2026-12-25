// Worker: turns the two pictures of a light page, colour and sky, into one
// block of bytes. The same steps as pixels() and loadAtlasPage() in
// atlas-source.js, away from the thread that draws.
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

onmessage=async({data:{id,color:a,sky:b}})=>{
  try {
    const color=await pixels(a), sky=await pixels(b)
    for (let i=3;i<color.length;i+=4) color[i]=sky[i-3]
    postMessage({id,color},[color.buffer])
  } catch (error) {postMessage({id,error:error.message})}
}
