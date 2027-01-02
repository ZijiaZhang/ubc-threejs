import { squeeze, squeezeAll } from './astc.js'
self.onmessage=({data:{id,buffer,w,h,row,color,bytes,levels}})=>{
  if (levels) {
    const mips=levels.map(({w,h,row,at,layers})=>{
      const one=16*Math.ceil(w/4)*Math.ceil(h/4), data=new Uint8Array(one*layers), tight=new Uint8Array(4*w*h)
      for (let k=0;k<layers;k++) {
        for (let y=0;y<h;y++) tight.set(new Uint8Array(bytes,at+row*(k*h+y),4*w),4*w*y)
        data.set(squeeze(tight,w,h),one*k)
      }
      return {data,width:w,height:h}
    })
    return self.postMessage({id,mips},mips.map(m=>m.data.buffer))
  }
  let rgba=new Uint8Array(buffer)
  if (row!==4*w) {const tight=new Uint8Array(4*w*h);for (let y=0;y<h;y++) tight.set(rgba.subarray(y*row,y*row+4*w),4*w*y);rgba=tight}
  const mips=squeezeAll(rgba,w,h,color)
  self.postMessage({id,mips},mips.map(m=>m.data.buffer))
}
