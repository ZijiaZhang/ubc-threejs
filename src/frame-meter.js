import { BRIGHT, DIM, eyes, frame, respond, unopened } from './eyes.js'

// Without post-processing the picture goes straight to the screen, and no shader
// could measure it. Read a few rows of the finished frame back instead, twice a second
// and without waiting for them, and undo the display curve.
const ROWS=[.2,.34,.45,.55,.66,.8], COLUMNS=24, EVERY=450

// The linear light before three's ACESFilmicToneMapping of a grey byte, for an
// exposure of one
const curve=v=>(v*(v+.0245786)-.000090537)/(v*(.983729*v+.4329510)+.238081)
const linear=b=>(b/=255)<=.04045 ? b/12.92 : ((b+.055)/1.055)**2.4
const before=Float32Array.from({length:256},(_,b)=>{
  let low=0, high=40
  for (let i=0;i<40;i++) {
    const middle=(low+high)/2
    if (curve(middle)<linear(b)) low=middle
    else high=middle
  }
  return low*.6
})

export function frameMeter(renderer) {
  const gl=renderer.getContext()
  let buffer=null, fence=null, bytes=null, width=0, due=0, broken=false
  // What the eye did to the frame that is on its way
  let exposure=1, gain=1, awake=0
  function drop() {
    if (fence) gl.deleteSync(fence)
    fence=null
  }
  function read(key) {
    let sum=0, total=0
    ROWS.forEach((y,row)=>{
      for (let i=0;i<COLUMNS;i++) {
        const x=(i+.5)/COLUMNS, k=4*(row*width+Math.floor(x*width))
        const light=.2126*before[bytes[k]]+.7152*before[bytes[k+1]]+.0722*before[bytes[k+2]]
        const seen=Math.min(BRIGHT,Math.max(DIM,unopened(light/exposure,gain,awake)))
        // The brightest is the sky, which counts less than paths and buildings.
        const weight=Math.exp(-5*((x-.5)**2+(y-.5)**2))*(seen===BRIGHT ? .22 : 1)
        sum+=weight*Math.log2(seen)
        total+=weight
      }
    })
    Object.assign(frame,respond(sum/total,key))
  }
  return {
    // A frame of another place or light tells nothing about this one.
    reset() {
      drop()
      due=0
    },
    // Right after the frame is drawn, while the canvas still holds it
    measure(key,base,now=performance.now()) {
      if (broken) return
      if (fence) {
        const state=gl.clientWaitSync(fence,0,0)
        if (state===gl.TIMEOUT_EXPIRED) return
        drop()
        if (state===gl.WAIT_FAILED) return
        gl.bindBuffer(gl.PIXEL_PACK_BUFFER,buffer)
        gl.getBufferSubData(gl.PIXEL_PACK_BUFFER,0,bytes)
        gl.bindBuffer(gl.PIXEL_PACK_BUFFER,null)
        read(key)
      }
      if (now<due) return
      due=now+EVERY
      const w=gl.drawingBufferWidth, h=gl.drawingBufferHeight
      buffer??=gl.createBuffer()
      gl.bindBuffer(gl.PIXEL_PACK_BUFFER,buffer)
      if (w!==width) {
        width=w
        bytes=new Uint8Array(4*w*ROWS.length)
        gl.bufferData(gl.PIXEL_PACK_BUFFER,bytes.length,gl.STREAM_READ)
      }
      ROWS.forEach((y,row)=>gl.readPixels(0,Math.floor(y*h),w,1,gl.RGBA,gl.UNSIGNED_BYTE,4*w*row))
      gl.bindBuffer(gl.PIXEL_PACK_BUFFER,null)
      fence=gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE,0)
      if (!fence) broken=true
      exposure=base
      gain=eyes.gain
      awake=eyes.awake
    },
  }
}
