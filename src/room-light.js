import * as T from 'three'
import { binary, roomFile, unpack } from './assets.js'
import { mobile } from './device.js'
import { smallTextures } from './detail-size.js'

// The baked light of the plain walls, floors and ceilings of a room, on pages
// from tools/campus/export_rooms.py. Per page the campus keeps three layers:
//   the light of one time of day, and the share of the sky
//   the light of the lamps, and how open a place is for reflections
//   where the two come from, as a tilt along two axes of the face
// Small textures are pages of half the size without the third. Everything tiny or
// curved has its light in the vertices, a file for each time of day.
export const LAYERS=smallTextures ? 2 : 3
const LEAN=1.5

// 'VGL1', the number of files, their lengths, the files
export function pictures(buffer) {
  const head=new DataView(buffer), count=head.getUint32(4,true)
  if (head.getUint32(0,true)!==0x314c4756) throw Error('Unexpected container of room pictures')
  let at=8+4*count
  return Array.from({length:count},(_,i)=>{
    const size=head.getUint32(8+4*i,true)
    at+=size
    if (at>buffer.byteLength) throw Error('Incomplete room pictures')
    return new Uint8Array(buffer,at-size,size)
  })
}

// As in atlas-source.js: the browser decodes in the background, and the bytes
// stay clear of colour management.
let context
async function pixels(part,width,height) {
  const blob=new Blob([part],{type:'image/webp'}), url=mobile ? URL.createObjectURL(blob) : null
  const image=mobile ? new Image() : await createImageBitmap(blob,{
    colorSpaceConversion:'none',premultiplyAlpha:'none',imageOrientation:'none',
  })
  try {
    if (mobile) {
      image.src=url
      await image.decode()
    }
    if (!context) {
      const canvas=document.createElement('canvas')
      canvas.width=canvas.height=smallTextures ? 321 : 642
      context=canvas.getContext('2d',{willReadFrequently:true,alpha:false})
    }
    context.drawImage(image,0,0,width,height)
    return new Uint32Array(context.getImageData(0,0,width,height).data.buffer)
  } finally {
    if (url) {
      image.removeAttribute('src')
      URL.revokeObjectURL(url)
    } else image.close()
  }
}

// Five pictures per space: three times of day, the lamps, and the mask of
// their lenses, which goes to the alpha of the layers of room-views.js.
export async function unpackViews(buffer,width,spaces) {
  const parts=pictures(buffer), n=width*width/2, data=new Uint32Array(4*spaces*n)
  if (parts.length!==5*spaces) throw Error('Unexpected number of room panoramas')
  for (let i=0;i<spaces;i++) {
    for (let k=0;k<4;k++) data.set(await pixels(parts[5*i+k],width,width/2),(4*i+k)*n)
    const mask=await pixels(parts[5*i+4],width,width/2)
    for (let j=0;j<4*n;j++) data[4*i*n+j]=data[4*i*n+j]&0xffffff | mask[j%n]<<24
  }
  return data.buffer
}

// 'VGI3', the numbers of vertices and triangles, a digest of the mesh, RGBA8
async function corner({name,light,vertices,triangles},path,key,priority) {
  const packet=await unpack(roomFile(path+light[key]),priority), head=new DataView(packet)
  if (packet.byteLength!==44+4*vertices || head.getUint32(0)!==0x56474933 || head.getUint32(4,true)!==vertices || head.getUint32(8,true)!==triangles)
    throw Error('Lighting does not match the mesh '+name)
  return [name,new Uint8Array(packet,44)]
}

async function read(renderer,{pages,meshes},path,key,fine,priority,wanted) {
  const {count}=pages, {size,files}=fine ? pages : pages.small
  const [corners,...packets]=await Promise.all([
    Promise.all(meshes.filter(m=>m.light?.[key]).map(m=>corner(m,path,key,priority))),
    ...[key,'lamps'].map(name=>binary(roomFile(path+files[name]),priority))])
  const [day,own]=packets.map(pictures)
  if (day.length!==2*count || own.length!==2*count) throw Error('Unexpected number of light pages')
  if (!wanted()) return
  const n=size*size, data=new Uint32Array(n*LAYERS*count)
  const map=new T.DataArrayTexture(new Uint8Array(data.buffer),size,size,LAYERS*count)
  map.magFilter=map.minFilter=T.LinearFilter
  try {
    // Page by page, so that no frame waits for the whole building.
    for (let p=0;p<count;p++) {
      const get=part=>pixels(part,size,size)
      const parts=[day[2*p],day[2*p+1],own[2*p],own[2*p+1]], got=[]
      if (mobile) for (const part of parts) got.push(await get(part))
      else got.push(...await Promise.all(parts.map(get)))
      if (!wanted()) return map.dispose()
      const [a,b,c,d]=got, at=LAYERS*p*n
      for (let i=0;i<n;i++) {
        data[at+i]=a[i]&0xffffff | (b[i]&0xff00)<<16
        data[at+n+i]=c[i]&0xffffff | (d[i]&0xff00)<<16
      }
      if (LAYERS>2) for (let i=0;i<n;i++)
        data[at+2*n+i]=b[i]&0xff | (b[i]&0xff0000)>>>8 | (d[i]&0xff)<<16 | (d[i]&0xff0000)<<8
      for (let k=0;k<LAYERS;k++) map.addLayerUpdate(LAYERS*p+k)
      map.needsUpdate=true
      renderer.initTexture(map)
    }
    map.image.data=null
    return {map,corners}
  } catch (error) {
    map.dispose()
    throw error
  }
}

// The baked light of one room. The next set is prepared beside the one that
// shows, so a change of the time or of the size never leaves the room dark,
// and the corners change in the same frame as the pages.
export function roomPages(renderer,index,path) {
  const uniforms={pageMap:{value:null},pageKey:{value:0}}, attributes={}
  let shown='', next, job, wish=''
  function drop() {
    next?.map.dispose()
    next=null
  }
  function show(key) {
    if (next?.key!==key) return
    const old=uniforms.pageMap.value
    uniforms.pageMap.value=next.map
    old?.dispose()
    for (const [name,light] of next.corners) {
      const a=attributes[name]??=new T.BufferAttribute(light,4,true)
      if (a.array===light) continue
      a.array=light
      a.needsUpdate=true
    }
    uniforms.pageKey.value=key==='night'?2:key==='gold'?1:0
    shown=next.name
    next=null
  }
  return {
    uniforms,attributes,show,
    async want(key,fine,priority) {
      const name=wish=key+(fine?' fine':'')
      if (shown===name) return drop()
      if (next?.name===name) return
      if (job?.name!==name) {
        const mine=job={name}
        mine.done=read(renderer,index,path,key,fine,priority,()=>wish===name && job===mine)
          .finally(()=>{ if (job===mine) job=null })
      }
      const {map,corners}=await job.done ?? {}
      if (!map || next?.map===map || uniforms.pageMap.value===map) return
      if (wish!==name) return map.dispose()
      drop()
      next={name,key,map,corners}
    },
    dispose() {
      wish=shown=''
      job=null
      drop()
      const old=uniforms.pageMap.value
      uniforms.pageMap.value=null
      old?.dispose()
    },
  }
}

// Page and place on it, and the brightness of the page here for four lights
export const pageVertex=/* glsl */ `
  attribute vec4 pagePlace,pageGain;
  uniform float pageKey;
  varying highp vec3 vPage;
  varying vec2 vPageGain;
`
export const pageBegin=/* glsl */ `
  vec4 pageRange=exp2(pageGain*15.9375-15.9375);
  vPage=vec3(pagePlace.xy,floor(pagePlace.z*65535.+.5));
  vPageGain=vec2(pageKey<.5?pageRange.x:pageKey<1.5?pageRange.y:pageRange.z,pageRange.w);
`
// The day as the vertices of irradiance.js have it, the lamps, and the space
// around for reflections. The relief turns towards where each light comes from.
export const pageShader=/* glsl */ `
  varying highp vec3 vPage;
  varying vec2 vPageGain;
  uniform highp sampler2DArray pageMap;
  float pageLean(vec2 tilt,vec3 t1,vec3 t2,vec3 turn,float relief) {
    vec2 lean=(tilt-.5)*${(2*LEAN).toFixed(1)};
    return mix(1.,clamp(1.+dot(turn,lean.x*t1+lean.y*t2),.35,2.2),relief);
  }
  void roomPage(vec3 wall,vec3 turn,float relief,out vec4 day,out vec3 own,out float open) {
    float layer=floor(vPage.z+.5)*${LAYERS}.;
    vec4 a=textureLod(pageMap,vec3(vPage.xy,layer),0.),b=textureLod(pageMap,vec3(vPage.xy,layer+1.),0.);
    day=vec4(.25*a.rgb*a.rgb*vPageGain.x,a.a*a.a);
    own=b.rgb*b.rgb*vPageGain.y;
    open=b.a;
    #if ${LAYERS}>2
      if (relief>0.) {
        vec4 tilt=textureLod(pageMap,vec3(vPage.xy,layer+2.),0.);
        vec3 t1=abs(wall.z)>.7?normalize(vec3(1.,0.,0.)-wall*wall.x):normalize(vec3(-wall.y,wall.x,0.)),t2=cross(wall,t1);
        day.rgb*=pageLean(tilt.xy,t1,t2,turn,relief);
        own*=pageLean(tilt.zw,t1,t2,turn,relief);
      }
    #endif
  }
`
