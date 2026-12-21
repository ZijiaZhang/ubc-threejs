// node tools/bake-sky.mjs [output-directory]
// Integrate the same linear panoramas and light settings as src/light.js.
// One gzip packet expands to a single 512 x 512 RG8 array layer, flipY=false.
import {mkdirSync, readFileSync, writeFileSync} from 'node:fs'
import {join} from 'node:path'
import {fileURLToPath} from 'node:url'
import {gzipSync, gunzipSync} from 'node:zlib'
import {Color, DataUtils, MathUtils} from 'three'
import {twilight} from '../src/night-sky.js'

const root=fileURLToPath(new URL('../',import.meta.url))
const output=process.argv[2] || join(root,'test-results/baked-sky')
const read=name=>readFileSync(join(root,'public/finishes',name))
const {gi}=JSON.parse(process.argv[3] ? readFileSync(process.argv[3]) : read('field/index.json'))
const pi=Math.PI, {smoothstep,degToRad}=MathUtils
const {toHalfFloat:half,fromHalfFloat:linear}=DataUtils
const size=128

// Retain the source's half precision and altitude warp. The gold sky
// contains a small disc added after highlight compression.
function panorama(key,altitude) {
  if (key==='night') return {...twilight().image,angle:0}
  const {w,h,u,v,median}=JSON.parse(read(key+'.json'))
  const src=gunzipSync(read(key+'.bin')), data=new Uint16Array(src.length)
  const gain=Array.from({length:256},(_,e)=>2**(e-128)/(255*median))
  const ratio=Math.tan(pi*(.5-v))/Math.tan(altitude)
  const gold=key==='gold'
  for (let y=0,k=0;y<h;y++) {
    const blend=smoothstep(y/h,.495,.57)
    const a=pi*(.5-(y+.5)/h)
    const sy=a<=0 ? y : Math.max(0,(.5-Math.atan(Math.tan(a)*ratio)/pi)*h-.5)
    const t=sy-Math.floor(sy)
    const dusk=gold ? (1-smoothstep(a,.04,.68))*(1-blend) : 0
    for (let x=0;x<w;x++,k+=4) {
      const i=4*(Math.floor(sy)*w+x), j=Math.min(i+w*4,src.length-4)
      const l=gain[src[i+3]]*(1-blend)*(1-t), r=gain[src[j+3]]*(1-blend)*t
      const red=src[i]*l+src[j]*r, green=src[i+1]*l+src[j+1]*r, blue=src[i+2]*l+src[j+2]*r
      const knee=1/(1+Math.max(0,green-.9)*(gold ? .50:.18))
      data[k]=half(Math.min(22,red*knee*(1+.34*dusk)+.18*blend))
      data[k+1]=half(Math.min(22,green*knee*(1-.37*dusk)+.195*blend))
      data[k+2]=half(Math.min(22,blue*knee*(1-.74*dusk)+.145*blend))
    }
  }
  if (gold) {
    const cx=w*u-.5, cy=h*(.5-altitude/pi)-.5
    const dx=2*pi/w*Math.cos(altitude), dy=pi/h, radius=degToRad(.265)
    for (let y=Math.floor(cy)-24;y<=cy+24;y++) {
      for (let x=Math.floor(cx)-24;x<=cx+24;x++) {
        const d=Math.hypot((x-cx)*dx,(y-cy)*dy)
        const flux=18*(1-smoothstep(d,radius-.55*dy,radius+.55*dy))+1.5*Math.exp(-d/.012)
        for (let c=0;c<3;c++) {
          const i=(y*w+x)*4+c
          data[i]=half(linear(data[i])+flux*(c===0 ? 1 : c===1 ? .43 : .135))
        }
      }
    }
  }
  return {data,width:w,height:h,angle:2*pi*(u-.5)}
}

// Integrate every source texel into equal angular bins, preserving its
// solid angle. This keeps the small solar disc stable during convolution.
function skySamples({data,width,height,angle},bearing) {
  // The 2048 and 1536 pixel panoramas both divide evenly into 128 bins.
  const cols=128, rows=64
  const bins=new Float64Array(6*cols*rows)
  for (let y=0,k=0;y<height;y++) {
    const row=Math.floor(y*rows/height)
    const omega=2*pi/width*(Math.cos(y*pi/height)-Math.cos((y+1)*pi/height))
    for (let x=0;x<width;x++,k+=4) {
      const j=6*(row*cols+Math.floor(x*cols/width))
      bins[j+3]+=linear(data[k])*omega
      bins[j+4]+=linear(data[k+1])*omega
      bins[j+5]+=linear(data[k+2])*omega
    }
  }
  for (let y=0,j=0;y<rows;y++) {
    const polar=(y+.5)*pi/rows
    for (let x=0;x<cols;x++,j+=6) {
      // Three samples with inverse environmentRotation. The panorama's
      // brightest longitude therefore maps to the world-space bearing.
      const azimuth=((x+.5)/cols-.5)*2*pi+bearing-angle
      bins[j]=Math.cos(azimuth)*Math.sin(polar)
      bins[j+1]=Math.cos(polar)
      bins[j+2]=Math.sin(azimuth)*Math.sin(polar)
    }
  }
  return bins
}

function octNormal(i,j) {
  // The equatorial tips fall halfway between two identical edge texels.
  // Pin both to the exact cardinal normal so vertical walls do not pick
  // up a downward tilt of one half cell from the folded hemisphere.
  if ((i===0 || i===size-1) && Math.abs(2*j+1-size)===1) return [i ? 1 : -1,0,0]
  if ((j===0 || j===size-1) && Math.abs(2*i+1-size)===1) return [0,0,j ? 1 : -1]
  let x=2*i/(size-1)-1, z=2*j/(size-1)-1
  const y=1-Math.abs(x)-Math.abs(z)
  if (y<0) [x,z]=[(1-Math.abs(z))*Math.sign(x),(1-Math.abs(x))*Math.sign(z)]
  const length=Math.hypot(x,y,z)
  return [x/length,y/length,z/length]
}

function bake(key) {
  const [bearing,elevation]=gi.lights[key].map(degToRad)
  const samples=skySamples(panorama(key,elevation),bearing)
  const gold=key==='gold', night=key==='night'
  const env=night ? .057 : gold ? .16 : .265
  const fill=(night ? .09 : gold ? .425 : .42)/pi
  const upper=new Color(night ? 0xa2c5ff : 0xb1d7ff).multiplyScalar(fill).toArray()
  const lower=new Color(night ? 0x8d8176 : 0xf4cda2).multiplyScalar(fill).toArray()
  const sun=night ? new Color(.38,.60,1) : gold ? new Color(1,.361,.104) : new Color(0xffe3ba)
  const beam=sun.multiplyScalar((night ? .145 : gold ? 7.6 : 6.6)/pi).toArray()
  const sx=Math.cos(bearing)*Math.cos(elevation), sy=Math.sin(elevation), sz=Math.sin(bearing)*Math.cos(elevation)
  const bytes=Buffer.alloc(512*512*2)
  function store(x,y,value) {
    if (!(value>=0 && value<=1)) throw Error(key+' invalid radiance '+value)
    bytes.writeUInt16BE(Math.round(65535*value),2*(y*512+x))
  }
  for (let j=0;j<size;j++) for (let i=0;i<size;i++) {
    const [x,y,z]=octNormal(i,j)
    let red=0,green=0,blue=0
    // PMREM's roughness-one convolution is a cosine-weighted hemisphere.
    // Dividing its irradiance by pi also accounts for the diffuse BRDF.
    for (let t=0;t<samples.length;t+=6) {
      const cos=x*samples[t]+y*samples[t+1]+z*samples[t+2]
      if (cos<=0) continue
      red+=cos*samples[t+3]
      green+=cos*samples[t+4]
      blue+=cos*samples[t+5]
    }
    const sky=[red,green,blue], up=.5*y+.5
    const incidence=Math.max(0,x*sx+y*sy+z*sz)
    for (let c=0;c<3;c++) {
      store(i+c*size,j,sky[c]*env/pi+lower[c]*(1-up)+upper[c]*up)
      store(i+c*size,j+size,beam[c]*incidence/2.5)
    }
  }
  const packed=gzipSync(bytes,{level:9})
  writeFileSync(join(output,key+'.bin'),packed)
  console.log(key,packed.length,'bytes')
}

mkdirSync(output,{recursive:true})
for (const key of ['sun','gold','night']) bake(key)
