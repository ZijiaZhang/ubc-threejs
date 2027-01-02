// Safari keeps a note of every command encoder for as long as a view of a picture lives (WebKit bug 329399, mended in November 2026, not in
// every phone). three.js keeps its views for good, so a page that draws grows by some megabytes a minute until iOS closes it. Where a view shows
// the whole picture the picture itself can be handed over in its place, and nothing is kept. Safari only; ?views=0: never, ?views=1: everywhere.
const wish=new URLSearchParams(globalThis.location?.search).get('views')
const safari=/AppleWebKit/.test(navigator.userAgent) && !/Chrom|CriOS|Edg/.test(navigator.userAgent)
export async function wholePictures(device) {
  if (wish==='0' || !safari && wish!=='1' || !device) return
  const t=device.createTexture({size:[4,4],format:'rgba8unorm',usage:GPUTextureUsage.TEXTURE_BINDING|GPUTextureUsage.RENDER_ATTACHMENT})
  const d=device.createTexture({size:[4,4],format:'depth24plus',usage:GPUTextureUsage.RENDER_ATTACHMENT})
  const works=async f=>{
    device.pushErrorScope('validation')
    let good=true
    try {f()} catch {good=false}
    return !(await device.popErrorScope()) && good
  }
  const binds=await works(()=>{
    const layout=device.createBindGroupLayout({entries:[{binding:0,visibility:GPUShaderStage.FRAGMENT,texture:{}}]})
    device.createBindGroup({layout,entries:[{binding:0,resource:t}]})
  })
  const draws=binds && await works(()=>{
    const e=device.createCommandEncoder()
    e.beginRenderPass({colorAttachments:[{view:t,loadOp:'clear',storeOp:'store'}],depthStencilAttachment:{view:d,depthClearValue:1,depthLoadOp:'clear',depthStoreOp:'store'}}).end()
    device.queue.submit([e.finish()])
  })
  t.destroy()
  d.destroy()
  if (binds) {
    const made=GPUTexture.prototype.createView
    GPUTexture.prototype.createView=function(o={}) {
      const layers=this.depthOrArrayLayers, usual=this.dimension==='3d'?'3d':layers>1?'2d-array':'2d', levels=this.mipLevelCount
      const whole=!(o.baseMipLevel>0) && (o.mipLevelCount??levels)===levels && !(o.baseArrayLayer>0) && (this.dimension==='3d'||(o.arrayLayerCount??layers)===layers) &&
        (o.dimension??usual)===usual && (!o.format||o.format===this.format) && !(o.usage) && (!o.aspect||o.aspect==='all'||/^depth(16|24|32)[a-z]*$/.test(this.format)) && !/stencil/.test(this.format)
      // A picture to draw into: without a word about its aspect or with a label of three.js.
      const target=!o.aspect || /^colorAttachment/.test(o.label||'')
      // Smoothed edges are left alone: there some versions take no picture in place of a view.
      return whole && (!target||draws) && this.sampleCount===1 ? this : made.call(this,o)
    }
  }
  globalThis.wholeViews={binds,draws}
}
