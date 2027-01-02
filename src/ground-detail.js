import {binary,texture} from './assets.js'
import {beside,hasBeside} from './beside.js'
import {mobile} from './device.js'
import {W,H,PAGE} from './field-pages.js'

// A WebP packet holds 2 x 2 pages. Desktop retains complete packets.
// On iOS each 19.2 x 22.4 m page is independently addressable. A 3 x 3
// window around the eye covers the full 15 m lighting radius, even at a
// corner. New strips have over 4 m of lead time at a walking crossing.
const size=mobile ? 3 : 4, group=mobile ? 1 : 2
const step=.05, cols=8, rows=32, perPacket=2/group
export const detailLayers=size*size*group*group
import { far } from './dawn.js'
import { backup } from './light-files.js'
const root=backup('ground-detail/')
const imageW=W*2+4, imageH=H*2+4
let context

// Mobile reads just the requested page with its original one-texel halo.
// Never rescale or filter the source data during the crop.
function pixels(image,x,y) {
  if (image.width!==imageW || image.height!==imageH) throw Error('Invalid ground lightmap dimensions')
  if (!context) {
    const canvas=document.createElement('canvas')
    canvas.width=mobile ? W+2 : imageW
    canvas.height=mobile ? H+2 : imageH
    context=canvas.getContext('2d',{willReadFrequently:true})
    context.imageSmoothingEnabled=false
  }
  if (mobile) {
    context.drawImage(image,x*W+1,y*H+1,W+2,H+2,0,0,W+2,H+2)
    return context.getImageData(0,0,W+2,H+2).data
  }
  context.drawImage(image,0,0)
  return context.getImageData(0,0,imageW,imageH).data
}

function upload(tex,target,color,visibility,copy,staging) {
  const {x,y,slot}=target
  const rgb=pixels(color,x%2,y%2), ao=pixels(visibility,x%2,y%2)
  const buffer=staging ?? tex.image.data
  const first=tex.image.depth-detailLayers+slot*group*group
  for(let j=0;j<group;j++) for(let i=0;i<group;i++) {
    const layer=first+i+j*group
    let dst=copy?0:layer*PAGE
    for(let row=0;row<H+2;row++) {
      let src=mobile ? 4*row*(W+2) : 4*((j*H+row+1)*imageW+i*W+1)
      buffer.set(rgb.subarray(src,src+4*(W+2)),dst)
      for(let k=0;k<W+2;k++,src+=4,dst+=4) buffer[dst+3]=ao[src]
    }
    if (copy) copy(tex,layer,buffer)
    else tex.addLayerUpdate(layer)
  }
  if (!copy) tex.needsUpdate=true
  return first
}

function send(tex,{slot},pages,copy) {
  const first=tex.image.depth-detailLayers+slot*group*group
  for (let k=0;k<group*group;k++) copy(tex,first+k,pages.subarray(k*PAGE,(k+1)*PAGE))
  return first
}

export function groundDetail(key,tex,origin,copy,scratch) {
  const staging=copy ? scratch.subarray(0,PAGE) : null
  const table=new Float32Array(size*size*4)
  const resident=Array(size*size).fill(-1), pending=new Map()
  let wanted=[], disposed=false, dirty=false, left, top
  function load(t,priority) {
    if (pending.has(t.id)) return pending.get(t.id)
    t.queued=false
    const suffix='-'+t.x+'-'+t.y+'.webp'
    // With workers the packet arrives as its four pages, ready for the card.
    const apart=copy && !mobile && hasBeside(), from=[far('ground-detail',key)+suffix,root+'sky'+suffix]
    const plain=()=>Promise.all(from.map(f=>texture(f,priority)))
    const job=(apart ? Promise.all(from.map(f=>binary(f,priority))).then(([color,sky])=>beside('ground',{color,sky,W,H})).then(pages=>{
      if (!pages) throw Error('No worker')
      return {pages}
    }).catch(plain) : plain())
      .then(got=>{
        const [rgb,sky]=got.pages ? [] : got
        try {
          // A moving window can request different pages of the same packet
          // mid-flight. Only publish targets from the latest window.
          const current=wanted.find(p=>p.id===t.id)
          if (disposed || !current) return
          current.queued=false
          for(const page of current.pages) {
            const first=got.pages ? send(tex,page,got.pages,copy) : upload(tex,page,rgb.image,sky.image,copy,staging)
            resident[page.slot]=page.id
            table.set([page.x,page.y,1,first],page.slot*4)
            dirty=true
          }
        } finally {rgb?.dispose();sky?.dispose()}
      }).catch(error=>{
        console.warn('Temporarily using the mid-range ground lightmap',suffix,error)
        setTimeout(()=>{t.queued=true},30000)
      }).finally(()=>pending.delete(t.id))
    pending.set(t.id,job)
    return job
  }

  function plan(point,force) {
    const dx=point.x-10.44009164,dz=point.z+55.54872128
    const a=(.88294759*dx-.46947156*dz+79.63-origin[0])/(step*group*W)
    const b=(-.46947156*dx-.88294759*dz-origin[1])/(step*group*H)
    let x0=mobile ? Math.floor(a)-1 : Math.round(a)-size/2
    let y0=mobile ? Math.floor(b)-1 : Math.round(b)-size/2
    // Don't reload a whole strip when the 1.8 cm walking sway straddles
    // a page boundary. A one-texel deadband still leaves 4.15 m of lead.
    if (mobile && a>left+1-1/W && a<left+2+1/W) x0=left
    if (mobile && b>top+1-1/H && b<top+2+1/H) y0=top
    if (!force && left===x0 && top===y0) return
    left=x0
    top=y0
    const packets=new Map()
    for(let i=0;i<size;i++) for(let j=0;j<size;j++) {
      const x=x0+i,y=y0+j
      if (x<0 || y<0 || x>=cols*perPacket || y>=rows*perPacket) continue
      const slot=x%size+size*(y%size),id=x+cols*perPacket*y
      if (resident[slot]===id) continue
      const px=Math.floor(x/perPacket),py=Math.floor(y/perPacket)
      const packet=px+cols*py
      if(!packets.has(packet)) packets.set(packet,{id:packet,x:px,y:py,d:Infinity,pages:[],queued:true})
      const t=packets.get(packet)
      const d=Math.hypot(Math.max(0,Math.abs(a-x-.5)-.5)*W,
        Math.max(0,Math.abs(b-y-.5)-.5)*H)*step*group
      t.d=Math.min(t.d,d)
      t.pages.push({x,y,id,slot})
    }
    wanted=[...packets.values()].sort((a,b)=>a.d-b.d)
  }
  async function near(point) {
    plan(point,true)
    await Promise.all(wanted.filter(t=>t.d<8).map(t=>load(t,0)))
  }
  function stream(point) {
    // Recenter on the camera at each crossing, independently of the
    // eight-metre walk update. The old ring remains valid until replaced.
    if (mobile && point && !disposed) plan(point,false)
    if(!disposed && pending.size<(mobile?1:2)) {
      const t=wanted.find(p=>p.queued && !pending.has(p.id))
      if(t) load(t,mobile && t.d<23 ? 0 : 1)
    }
    const changed=dirty
    dirty=false
    return changed
  }
  return {table,near,stream,retire(){disposed=true}}
}

