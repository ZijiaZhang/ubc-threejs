import * as T from 'three'
import { json, unpack } from './assets.js'
import { mobile } from './device.js'
import { outerOn, outerIndex, outerLoad } from './outer-files.js'

// A 6 m world grid, lamp records and four interleaved shadow maps per tile
// share one sampler. This fits the terrain pass on 16-sampler mobile GPUs.
// The streets of the outer map reach further north: metres from the first row
// of cells to z 0, and the number of rows.
// 1 while the lanterns burn. Eyes see little colour then, see nightly() in the woods.
export const darkness={value:0}
export const streetGrid=outerOn ? {north:1344,rows:680} : {north:720,rows:576}
const {north}=streetGrid, W=1024, H=streetGrid.rows, top=H+3, S=128
function bakeAtlas(lamps,depth) {
  if (lamps.length>W || depth.length!==lamps.length*S*S) throw Error('Streetlight depth data does not match the light positions')
  const rows=top+S*Math.ceil(lamps.length/32)
  const data=new Uint8Array(W*rows*4)
  const grid=new Map()
  for(const [i,[x,y,z,h,r,type,strength=1]] of lamps.entries()) {
    const j=4*(H*W+3*i), south=Math.round((z+north)*20)
    function word(k,num) {
      if(num<0 || num>65535) throw Error('Streetlight coordinate exceeds the encoding range')
      data[k]=num&255
      data[k+1]=num>>8
    }
    word(j,Math.round((x+640)*24))
    word(j+2,Math.round(y*512))
    word(j+4,south&65535)
    // A byte: a mast above 9.1 m counts as that high, or it would wrap to a low one.
    data[j+6]=Math.min(255,Math.round(h*28))
    data[j+7]=Math.round(r*500)
    data[j+8]=type
    data[j+9]=south>>16
    data[j+10]=Math.round(100*strength)
    const u=(x+640)/6-.5,v=(z+north)/6-.5
    // A cutoff shoulder ensures negligible energy at a cell boundary.
    const reach=Math.min(24,3*h+3)
    const radius=(reach+4.25)/6
    for(let b=Math.ceil(v-radius);b<=v+radius;b++) for(let a=Math.ceil(u-radius);a<=u+radius;a++) {
      const d2=(a-u)**2+(b-v)**2
      if(d2>radius*radius || a<0 || b<0 || a>=512 || b>=H) continue
      const key=512*b+a
      if(!grid.has(key)) grid.set(key,[])
      grid.get(key).push({id:i+1,score:d2/Math.max(1,h*h)})
    }
    const ox=((i>>2)&7)*S,oy=top+(i>>5)*S
    for(let p=i*S*S,b=0;b<S;b++) for(let a=0;a<S;a++)
      data[((oy+b)*W+ox+a)*4+(i&3)]=depth[p++]
  }
  for(const [k,items] of grid) {
    items.sort((a,b)=>a.score-b.score)
    for(let j=0;j<Math.min(4,items.length);j++) {
      data[k*8+j]=items[j].id&255
      data[k*8+j+4]=items[j].id>>8
    }
  }
  const tex=new T.DataTexture(data,W,rows)
  tex.needsUpdate=true
  return tex
}

// Each fixture has a lens on the authored mesh. The additional soft halo is
// depth tested and attenuates with distance, including in the low preset.
function glow(lamps) {
  const base=new T.PlaneGeometry(1,1)
  const g=new T.InstancedBufferGeometry()
  g.index=base.index
  g.setAttribute('position',base.attributes.position)
  const offsets=[],profiles=[]
  for(const [x,y,z,h,r,type,strength,halo] of lamps) {
    offsets.push(x,y-(type===0 || type===4 ? .02 : .042),z)
    profiles.push(halo ?? r,type)
  }
  g.setAttribute('origin',new T.InstancedBufferAttribute(new Float32Array(offsets),3))
  g.setAttribute('profile',new T.InstancedBufferAttribute(new Float32Array(profiles),2))
  g.instanceCount=lamps.length
  // gpu-street.js puts its own material on it.
  const m=new T.MeshBasicMaterial()
  const lights=new T.Mesh(g,m)
  lights.frustumCulled=false
  lights.name='Campus luminaires'
  return lights
}

// The lanterns of the outer map with their shadows, see tools/outer/load/lamps.py:
// eight numbers each, then the depths as differences along every row.
async function outerLamps() {
  if (!outerOn || !(await outerIndex()).files['lamps.bin']) return null
  const buffer=await outerLoad('lamps.bin'), [magic,n,side]=new Uint32Array(buffer,0,3)
  if (magic!==0x314D4C4F || side!==S) throw Error('Not a list of lanterns')
  const rows=new Float32Array(buffer,12,8*n), depth=new Uint8Array(buffer,12+32*n)
  for (let k=0;k<depth.length;k++) if (k%S) depth[k]+=depth[k-1]
  return {lamps:Array.from({length:n},(_,i)=>[...rows.subarray(8*i,8*i+8)]),depth}
}

export function streetLighting(scene) {
  const uniforms={afterDark:{value:0},streets:{value:null}}
  let halo,lamps,live=null
  async function select(night) {
    if(night) {
      // The list and its depth maps are one pair: an old one beside a new one
      // stops the night. Raise the word in both whenever either file changes.
      lamps ??= await json('./finishes/street-lamps.json?v=level5')
      if(!live) {
        // The night of the campus does not wait for, or depend on, the rest.
        const [depth,extra]=await Promise.all([unpack('./finishes/lamp-depth.bin?v=street'),
          outerLamps().catch(error=>{console.warn('The lanterns of the outer map stay dark',error);return null})])
        let all=lamps, maps=new Uint8Array(depth)
        if(extra) {
          all=[...lamps,...extra.lamps]
          maps=new Uint8Array(all.length*S*S)
          maps.set(new Uint8Array(depth))
          maps.set(extra.depth,depth.byteLength)
        }
        live=bakeAtlas(all,maps)
        if(!halo) scene.add(halo=glow(all))
      }
    }
    if(halo) halo.visible=night
    if(!night && mobile) {
      live?.dispose()
      live=null
    }
    uniforms.streets.value=night ? live : null
    uniforms.afterDark.value=darkness.value=night?1:0
  }
  return {uniforms,select}
}

