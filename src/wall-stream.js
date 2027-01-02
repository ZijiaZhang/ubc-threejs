import * as T from 'three'
import { texture, unpack } from './assets.js'
import { mobile } from './device.js'
import { backup } from './light-files.js'
import { features } from './features.js'
import { holdCapture, reserveAtlas } from './capture-budget.js'
import { lightUpload } from './light-upload.js'

const root=backup('walls/'), width=256, height=128, layers=24
const pageLimit=mobile?2:4

function write(array,i,x,y,z,w) {
  array[i]=x
  array[i+1]=y
  array[i+2]=z
  array[i+3]=w
}

// The index and page numbers are shared by all three skies. Only publish a
// wall after its layer is complete, leaving the area panorama underneath.
export function wallStream(renderer,camera,uniforms) {
  const {wallAtlas,wallCount,wallCenters,wallNormals,wallOrigins,wallSizes}=uniforms
  const pages=new Map(), retry=new Map(), wanted=new Map(), resident=new Map()
  const slots=Array(layers).fill(null)
  const frustum=new T.Frustum(), matrix=new T.Matrix4(), sphere=new T.Sphere()
  const orientation=new T.Quaternion(), target=new T.Vector3()
  // Phones only, as before: on a computer lightUpload() gave nothing here
  // until ?fast=1 let it serve the light field and the surface atlas.
  const copy=mobile ? lightUpload(renderer,width,height) : null
  let key,index,loading=false,generation=0,context,source,crop
  let nextPlan=0,nextUpload=0,stillAt=0,last=0

  function drop(page) {
    const map=pages.get(page)
    map.image.removeAttribute('src')
    map.dispose()
    pages.delete(page)
  }

  function reset() {
    generation++
    key=null
    for (const page of pages.keys()) drop(page)
    wanted.clear()
    resident.clear()
    retry.clear()
    slots.fill(null)
    wallCount.value=0
    wallAtlas.value?.dispose()
    wallAtlas.value=null
    nextPlan=nextUpload=stillAt=last=0
  }

  // Share the background transfer queue with geometry. A stale request
  // keeps its slot until completion, even if the user switches skies twice.
  async function load(page) {
    const ticket=generation
    loading=true
    let map
    try {
      if (page==='index') {
        const bytes=await unpack(root+'index.bin',2)
        index=JSON.parse(new TextDecoder().decode(bytes))
        nextPlan=0
        return
      }
      map=await texture(root+key+'/'+page+'.webp',2,true)
      if (ticket!==generation) return
      await map.image.decode()
      if (ticket!==generation) return
      if (map.image.width!==512 || map.image.height!==256) throw Error('Invalid wall reflection page dimensions')
      if (pages.size>=pageLimit) drop(pages.keys().next().value)
      pages.set(page,map)
      map=null
    } catch(error) {
      if (ticket===generation) {
        retry.set(page,performance.now()+30000)
        console.warn('Using regional reflections',page,error)
      }
    } finally {
      if (map) {
        map.image.removeAttribute('src')
        map.dispose()
      }
      loading=false
    }
  }

  function plan(rows,now) {
    nextPlan=now+220
    camera.updateMatrixWorld()
    frustum.setFromProjectionMatrix(matrix.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse),camera.coordinateSystem,camera.reversedDepth)
    const eye=camera.position, candidates=[]
    for (const row of rows) {
      const walls=index[row.uid]
      if (!walls || !row.mesh) continue
      if (row.world && (!frustum.intersectsBox(row.world) || row.world.distanceToPoint(eye)>155)) continue
      for (const wall of walls) {
        const [x,y,z,nx,ny,nz,w,,area,page,tile,res,span]=wall
        const dx=eye.x-x,dy=eye.y-y,dz=eye.z-z
        const d2=dx*dx+dy*dy+dz*dz
        if (d2>=155*155 || !(area>0)) continue
        if (!Number.isInteger(page) || page<0 || !Number.isInteger(tile) || tile<0 ||
            !(res===128 || res===256) || tile>=(512/res)**2 || !(span>0)) continue
        sphere.center.set(x,y,z)
        sphere.radius=.5*Math.hypot(w,span)+2
        if (!frustum.intersectsSphere(sphere)) continue
        // Glazing can be visible from either side. The normal's sign is
        // arbitrary after merging coplanar panes and their reverse faces.
        const facing=Math.abs(nx*dx+ny*dy+nz*dz)/Math.sqrt(d2+1)
        const score=(resident.has(wall)?1.3:1)*area*Math.max(.04,facing)/(25+d2)
        candidates.push({wall,origin:row.origin,score})
      }
    }
    candidates.sort((a,b)=>b.score-a.score)
    wanted.clear()
    for (const entry of candidates) {
      if (wanted.size===layers) break
      if (!(retry.get(entry.wall[9])>now)) wanted.set(entry.wall,entry)
    }
  }

  function canvas(w,h) {
    const el=document.createElement('canvas')
    el.width=w
    el.height=h
    return el.getContext('2d',{alpha:false,willReadFrequently:true})
  }

  function upload(image,wall,slot) {
    const tile=wall[10],res=wall[11],columns=512/res
    const x=tile%columns*res, y=Math.floor(tile/columns)*res/2
    context??=canvas(width,height)
    // Isolate smaller tiles before scaling to avoid sampling adjacent skies.
    // The encoded south pole is the first row, matching texture v=0.
    if (res<width) {
      crop??=canvas(res,res/2)
      if (crop.canvas.width!==res) {
        crop.canvas.width=res
        crop.canvas.height=res/2
      }
      crop.drawImage(image,x,y,res,res/2,0,0,res,res/2)
      context.drawImage(crop.canvas,0,0,width,height)
    } else context.drawImage(image,x,y,width,height,0,0,width,height)
    if (!wallAtlas.value) {
      const tex=new T.DataArrayTexture(null,width,height,layers)
      tex.wrapS=T.RepeatWrapping
      tex.magFilter=tex.minFilter=T.LinearFilter
      tex.source.dataReady=false
      tex.needsUpdate=true
      wallAtlas.value=tex
    }
    if (copy) {
      const pixels=context.getImageData(0,0,width,height).data
      copy(wallAtlas.value,slot,new Uint8Array(pixels.buffer,pixels.byteOffset,pixels.byteLength))
    } else {
      source??=new T.Texture(context.canvas)
      renderer.copyTextureToTexture(source,wallAtlas.value,null,target.set(0,0,slot))
    }
  }

  function stream(now) {
    if (now<nextUpload || holdCapture()) return
    const slot=slots.indexOf(null)
    if (slot<0) return
    // Use all selected tiles from a cached sheet before fetching the next.
    let missing
    for (const [wall,entry] of wanted) {
      const page=wall[9]
      if (resident.has(wall) || retry.get(page)>now) continue
      const map=pages.get(page)
      if (!map) {missing??=page;continue}
      pages.delete(page)
      pages.set(page,map)
      // With WebP lighting disabled there is no atlas tick to clear a
      // reservation. The local upload timer still limits the wall stream.
      if (features.atlas) reserveAtlas('Uploading wall reflections')
      nextUpload=now+(mobile?95:25)
      try {
        upload(map.image,wall,slot)
        slots[slot]=wall
        resident.set(wall,{origin:entry.origin,slot,fade:0})
      } catch(error) {
        retry.set(page,now+30000)
        drop(page)
        console.warn('Using regional reflections',page,error)
      }
      return
    }
    if (!loading && missing!==undefined) load(missing)
  }

  function update(next,rows) {
    if (key!==next) {
      reset()
      key=next
    }
    if (!rows?.length) return
    const now=performance.now()
    if (!index) {
      if (!loading && !(retry.get('index')>now)) load('index')
      return
    }
    if (orientation.angleTo(camera.quaternion)>.055) {
      orientation.copy(camera.quaternion)
      stillAt=now+(mobile?230:100)
      nextPlan=0
    }
    if (now>=stillAt) {
      if (now>=nextPlan) plan(rows,now)
      stream(now)
    }
    const step=Math.min(.3,(now-last)/300)
    last=now
    let i=0
    for (const [wall,entry] of resident) {
      const keep=wanted.has(wall)
      entry.fade=T.MathUtils.clamp(entry.fade+(keep?step:-step),0,1)
      if (!keep && !entry.fade) {
        slots[entry.slot]=null
        resident.delete(wall)
        continue
      }
      const [x,y,z,nx,ny,nz,w]=wall
      const distance=Math.hypot(x-camera.position.x,y-camera.position.y,z-camera.position.z)
      write(wallCenters.value,i,x,y,z,entry.fade*(1-T.MathUtils.smoothstep(distance,110,155)))
      write(wallNormals.value,i,nx,ny,nz,entry.slot)
      wallOrigins.value.set(entry.origin,i)
      write(wallSizes.value,i,w,wall[12],wall[13],0)
      i+=4
    }
    wallCount.value=i/4
  }

  // For the demo film, which shows a place only when its glass is complete:
  // walls chosen for this view that are not on the glass yet (a sheet that
  // failed is not waited for), and walls still fading in or out.
  function waiting() {
    const now=performance.now()
    let missing=0, fading=0
    for (const wall of wanted.keys()) if (!resident.has(wall) && !(retry.get(wall[9])>now)) missing++
    for (const [wall,entry] of resident) if (entry.fade!==(wanted.has(wall) ? 1 : 0)) fading++
    return {missing,fading}
  }

  return {reset,update,stats:()=>({active:wallCount.value,loading:Number(loading),pages:pages.size,...waiting()})}
}
