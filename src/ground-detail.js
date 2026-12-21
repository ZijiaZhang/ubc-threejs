import {texture} from './assets.js'
import {mobile} from './device.js'
import {W,H,PAGE} from './field-pages.js'

// Cache nearby 5 cm lighting in the existing irradiance array. Four adjacent
// pages share a download. Each has a real one-texel border for bilinear taps.
// The 16 cm layer stays resident outside the ring and during a map jump.
const size=mobile ? 2 : 4
const step=.05, width=W*2, height=H*2
const cols=8, rows=32
export const detailLayers=size*size*4
const root='./finishes/ground-detail/'
const imageW=width+4, imageH=height+4
let context

function pixels(image) {
  if (image.width!==imageW || image.height!==imageH) throw Error('地面光照尺寸错误')
  if (!context) {
    const canvas=document.createElement('canvas')
    canvas.width=imageW
    canvas.height=imageH
    context=canvas.getContext('2d',{willReadFrequently:true})
  }
  context.drawImage(image,0,0)
  return context.getImageData(0,0,imageW,imageH).data
}

function upload(tex,slot,color,visibility,copy,staging) {
  const rgb=pixels(color), ao=pixels(visibility)
  const buffer=staging ?? tex.image.data
  for(let y=0;y<2;y++) for(let x=0;x<2;x++) {
    const layer=tex.image.depth-detailLayers+slot*4+x+y*2
    let dst=copy?0:layer*PAGE
    for(let j=0;j<H+2;j++) {
      let src=4*((y*H+j+1)*imageW+x*W+1)
      buffer.set(rgb.subarray(src,src+4*(W+2)),dst)
      for(let i=0;i<W+2;i++,src+=4,dst+=4) buffer[dst+3]=ao[src]
    }
    if (copy) copy(tex,layer,buffer)
    else tex.addLayerUpdate(layer)
  }
  if (!copy) tex.needsUpdate=true
}

export function groundDetail(key,tex,origin,copy,scratch) {
  const staging=copy ? scratch.subarray(0,PAGE) : null
  const table=new Float32Array(size*size*4)
  const resident=Array(size*size).fill(-1), pending=new Map()
  let wanted=[], disposed=false, dirty=false, workers=0
  function load(t,priority) {
    if (pending.has(t.id)) return pending.get(t.id)
    const suffix='-'+t.x+'-'+t.y+'.webp'
    const job=Promise.all([texture(root+key+suffix,priority),texture(root+'sky'+suffix,priority)])
      .then(([rgb,sky])=>{
        try {
          if (disposed || !wanted.some(p=>p.id===t.id)) return
          upload(tex,t.slot,rgb.image,sky.image,copy,staging)
          resident[t.slot]=t.id
          table.set([t.x,t.y,1,tex.image.depth-detailLayers+t.slot*4],t.slot*4)
          dirty=true
        } finally {rgb.dispose();sky.dispose()}
      }).catch(error=>{
        // A failed fine tile must not prevent a walk or a change of sky.
        console.warn('暂用中距离地面光照',suffix,error)
      }).finally(()=>pending.delete(t.id))
    pending.set(t.id,job)
    return job
  }
  async function near(point) {
    const dx=point.x-10.44009164,dz=point.z+55.54872128
    const a=(.88294759*dx-.46947156*dz+79.63-origin[0])/(step*width)
    const b=(-.46947156*dx-.88294759*dz-origin[1])/(step*height)
    const tiles=[]
    for(let i=0;i<size;i++) for(let j=0;j<size;j++) {
      const x=Math.round(a)+i-size/2,y=Math.round(b)+j-size/2
      if (x<0 || y<0 || x>=cols || y>=rows) continue
      const d=Math.hypot(Math.max(0,Math.abs(a-x-.5)-.5)*width,
        Math.max(0,Math.abs(b-y-.5)-.5)*height)*step
      const slot=x%size+size*(y%size)
      tiles.push({x,y,slot,d,id:x+cols*y})
    }
    wanted=tiles.sort((a,b)=>a.d-b.d)
    // Load the walker's own tile first. After that stream outwards without
    // blocking the main campus load or tying downloads to camera rotation.
    const jobs=[]
    for(const t of wanted) {
      if(resident[t.slot]===t.id) continue
      if(t.d<8)jobs.push(load(t,0))
      else t.queued=true
    }
    await Promise.all(jobs)
  }
  function stream() {
    if(workers<(mobile?1:2)) {
      const t=wanted.find(p=>p.queued && !pending.has(p.id))
      if(t) {
        t.queued=false
        workers++
        load(t,1).finally(()=>workers--)
      }
    }
    const changed=dirty
    dirty=false
    return changed
  }
  return {table,near,stream,retire(){disposed=true}}
}

export const groundDetailShader=/* glsl */ `
  uniform vec4 groundDetailPages[${size*size}];
  vec4 localIrradiance(vec2 relative, float range, vec4 fallback) {
    // Fade before a cache slot can be needed by the next strip.
    float amount=1.-smoothstep(${mobile?'7.,15.':'29.,47.'},range);
    if(amount<=0.) return fallback;
    vec2 pixel=relative/${step};
    vec2 packet=2.*pageSize;
    ivec2 id=ivec2(floor(pixel/packet));
    if(any(lessThan(id,ivec2(0))) || any(greaterThanEqual(id,ivec2(${cols},${rows})))) return fallback;
    ivec2 cell=id%${size};
    vec4 info=groundDetailPages[cell.x+cell.y*${size}];
    if(info.z==0. || any(notEqual(ivec2(info.xy),id))) return fallback;
    vec2 p=pixel-vec2(id)*packet;
    vec2 page=floor(p/pageSize);
    vec2 uv=(p-page*pageSize+1.)/(pageSize+2.);
    vec3 addr=vec3(uv,info.w+page.x+page.y*2.);
    return mix(fallback,textureLod(campusField,addr,0.),amount);
  }
`
