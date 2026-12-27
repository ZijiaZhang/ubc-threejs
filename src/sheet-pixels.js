// Worker: puts the four pictures of the small things' sheet into the two layers of one
// block of bytes, see small-sheet.js. Away from the thread that draws.
onmessage=async({data:{parts,side}})=>{
  try {
    const canvas=new OffscreenCanvas(side,side), context=canvas.getContext('2d',{willReadFrequently:true,alpha:false})
    const layer=4*side*side, bytes=new Uint8Array(2*layer)
    for (const [i,part] of parts.entries()) {
      const image=await createImageBitmap(new Blob([part],{type:'image/webp'}),{colorSpaceConversion:'none',premultiplyAlpha:'none',imageOrientation:'none'})
      context.drawImage(image,0,0,side,side)
      image.close()
      const {data}=context.getImageData(0,0,side,side)
      // Colour first, then its alpha, then the slopes along u and v.
      if (i===0) bytes.set(data)
      else {
        const from=i===1 ? 0 : layer
        for (let k=0;k<layer;k+=4) {
          if (i===2) bytes[from+k]=bytes[from+k+1]=bytes[from+k+2]=data[k]
          else bytes[from+k+3]=data[k]
        }
      }
    }
    postMessage({bytes},[bytes.buffer])
  } catch (error) {postMessage({error:error.message})}
}
