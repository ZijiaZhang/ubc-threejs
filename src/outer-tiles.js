// Houses, village, hedges and curbs: near meshes per tile of 64 m and far ones
// per block of 256 m. A near tile takes its place out of the far block, so
// nothing is drawn twice.
import { BufferAttribute, BufferGeometry, Mesh, Sphere, Vector3 } from 'three'
import { staticUpload } from './assets.js'
import { decodeTile, tileLight } from './outer-codec.js'
import { outerWarm } from './outer-warm.js'
import { note } from './frame-notes.js'
import { gate } from './arrival.js'
import { stays, lanes } from './film-shelf.js'

// Metres to a near tile, play before it goes, and triangles of all near tiles.
// Phones end the far tiles before the fog does: from 430 m on it leaves less
// than a sixth of a house, and a third of the triangles stands out there.
// Where much stands around them they end earlier: near and far tiles together
// have at most `total` triangles, but the far ones always reach `least`
// metres. Tiles closer than `stand` are near ones whatever they cost.
// tools/outer/load/phone_load.py counts this for every place on the map.
const DESKTOP={reach:140,play:20,cap:290000,stand:26,jobs:4,end:Infinity}
const PHONE={reach:40,play:12,cap:46000,stand:16,jobs:1,end:430,least:110,total:80000}

export function createOuterTiles(scene,ctx) {
  const {index,load,material,mobile}=ctx, limit=mobile ? PHONE : DESKTOP
  let sky='sun', dirty=false, running=0
  const near=new Map(), far=[]
  const warm=outerWarm(scene,ctx,()=>{dirty=true})
  // [i, j, triangles, lowest and highest point, then the box x0 z0 x1 z1]
  const rows=(list,kind)=>{
    for (let k=0;k<list.length;k+=9) {
      const [i,j,triangles,low,high,x0,z0,x1,z1]=list.slice(k,k+9)
      const row={kind,i,j,triangles,low,high,x0,z0,x1,z1,file:`tiles/${kind}/${i}_${j}.bin`,mesh:null}
      if (kind==='near') near.set(i+'_'+j,row)
      else far.push(row)
    }
  }
  rows(index.near ?? [],'near')
  rows(index.far ?? [],'far')
  const away=(row,x,z)=>Math.hypot(Math.max(0,row.x0-x,x-row.x1),Math.max(0,row.z0-z,z-row.z1))

  function build(row,record) {
    const g=new BufferGeometry()
    g.setAttribute('position',new BufferAttribute(record.position,3))
    g.setAttribute('normal',new BufferAttribute(record.normal,4,true))
    g.setAttribute('finish',new BufferAttribute(record.finish,4,true))
    const light=new BufferAttribute(tileLight(record,sky),4,true)
    g.setAttribute('bakedLight',light)
    const whole=record.index
    g.setIndex(new BufferAttribute(row.kind==='far' ? whole.slice() : whole,1))
    const [x,y,z]=record.origin
    const low=new Vector3(row.x0-x,row.low-y,row.z0-z), high=new Vector3(row.x1-x,row.high-y,row.z1-z)
    g.boundingSphere=new Sphere(low.clone().add(high).multiplyScalar(.5),low.distanceTo(high)/2+1)
    const mesh=new Mesh(g,material)
    mesh.name=`Outer ${row.kind} ${row.i} ${row.j}`
    mesh.position.set(x,y,z)
    mesh.castShadow=mesh.receiveShadow=true
    mesh.matrixAutoUpdate=false
    mesh.updateMatrix()
    row.sky=sky
    row.setSky=next=>{
      if (row.sky===next) return
      row.sky=next
      light.array=tileLight(record,next,light.array ?? undefined)
      light.needsUpdate=true
    }
    if (row.kind==='far') {
      row.whole=whole
      row.ranges=record.ranges
      row.cut=''
      // A block that comes back has to be cut again, or all of it is drawn.
      row.set=false
    }
    if (mobile) {
      // The packet stays on the graphics card only. Light can be written
      // again from the table, the index of a far block is kept above.
      // Before the packet goes, staticUpload notes where which surface is:
      // the loader of the close-up textures asks every mesh for that.
      staticUpload(g)
      g.index.onUpload(()=>{})
      record.position=record.normal=record.finish=null
    }
    return row.mesh=mesh
  }
  function show(row) {
    if (row.shown || row.held===row.mesh) return
    row.shown=true
    scene.add(row.mesh)
    dirty=true
  }
  function drop(row) {
    if (!row.mesh) return
    scene.remove(row.mesh)
    row.mesh.geometry.dispose()
    // The node renderer would keep the mesh and its arrays with the shared material.
    row.mesh.dispatchEvent({type:'dispose'})
    row.mesh=row.whole=row.ranges=row.setSky=null
    row.shown=false
    dirty=true
  }
  function fetch(row,priority) {
    if (row.mesh) return Promise.resolve()
    if (row.wait) {
      // Asked for again, now urgently.
      if (priority<row.priority) {
        row.priority=priority
        load(row.file,priority).catch(()=>{})
      }
      return row.wait
    }
    row.priority=priority
    running++
    return row.wait=load(row.file,priority).then(buffer=>{
      if (!row.wanted) return
      const since=performance.now(), mesh=build(row,decodeTile(buffer))
      note('house',since)
      // With ?fast=1 it is shown once its shaders are there, see arrival.js.
      // Until then the far block keeps its place.
      const shaders=gate(mesh)
      row.held=shaders ? mesh : null
      shaders?.then(()=>{
        if (row.held!==mesh) return
        row.held=null
        dirty=true
      })
    }).catch(error=>{
      row.retryAt=performance.now()+10000
      throw error
    }).finally(()=>{
      running--
      row.wait=null
    })
  }
  const quiet=(row,priority)=>fetch(row,priority).catch(error=>console.warn('A tile of the outer map is missing. Trying again later.',row.file,error))

  // A block reaches further than its first tile, so phones end it tile by tile.
  const here={x:0,z:0}, T=index.tile ?? 64
  let end=limit.end, fresh=true
  const apart=r=>Math.hypot(Math.max(0,r.i*T-here.x,here.x-(r.i+1)*T),Math.max(0,r.j*T-here.z,here.z-(r.j+1)*T))
  function beyond(r) {
    if (limit.end===Infinity) return false
    return r.out=apart(r)>end+(r.out===false ? 4 : 0)
  }
  // Which near tiles belong on the screen, nearest first until the cap.
  function choose(x,z,arrived=false) {
    here.x=x
    here.z=z
    let left=limit.cap*(ctx.levels?.()?.outer ?? 1), held=0
    const wanted=[]
    for (const row of near.values()) {
      row.d=away(row,x,z)
      if (row.d<limit.reach+(row.shown ? limit.play : 0)) wanted.push(row)
      else row.wanted=false
    }
    wanted.sort((a,b)=>a.d-(a.shown?6:0)-b.d+(b.shown?6:0))
    for (const row of wanted) {
      row.wanted=row.d<limit.stand || row.triangles<=left
      if (row.wanted) { left-=row.triangles; held+=row.triangles }
    }
    if (mobile) {
      // The far tiles that fit, nearest first.
      const rest=[]
      for (const row of far) for (const r of row.ranges ?? []) if (!near.get(r.i+'_'+r.j)?.wanted) rest.push([apart(r),r.count/3])
      rest.sort((a,b)=>a[0]-b[0])
      let goal=limit.end
      for (const [d,triangles] of rest) if ((held+=triangles)>limit.total) {
        goal=Math.max(limit.least,Math.min(goal,d-.01))
        break
      }
      // A step of a few metres at a time, nobody shall see the last houses go.
      // Only right after an arrival, while the blocks are still coming, at once.
      if (arrived) fresh=true
      end=fresh ? goal : end+Math.max(-5,Math.min(5,goal-end))
    }
    const last=Math.min(limit.end,ctx.state.distant ? 745 : 555)
    for (const row of far) {
      row.d=away(row,x,z)
      row.wanted=row.d<last+(row.mesh ? 60 : 0)
    }
    return wanted.filter(row=>row.wanted)
  }
  // Everything that arrived appears, and far blocks open for near tiles.
  function settle() {
    for (const row of near.values()) {
      if (row.wanted && row.mesh) show(row)
      else if (!row.wanted && row.mesh) {
        if (row.shown) {
          scene.remove(row.mesh)
          row.shown=false
          dirty=true
        }
        if (row.d>(mobile ? 80 : 260) && !stays()) drop(row)
      }
    }
    for (const row of far) {
      if (!row.wanted) {
        // For the film (film-shelf.js) it only leaves the picture.
        if (!stays()) drop(row)
        else if (row.shown) {
          scene.remove(row.mesh)
          row.shown=false
          dirty=true
        }
        continue
      }
      if (!row.mesh) continue
      const open=row.ranges.filter(r=>!beyond(r) && !near.get(r.i+'_'+r.j)?.shown), cut=open.map(r=>r.start).join()
      const g=row.mesh.geometry
      if (cut!==row.cut || !row.set) {
        row.cut=cut
        row.set=true
        let at=0
        const array=g.index.array ?? (g.index.array=row.whole.slice())
        for (const r of open) {
          array.set(row.whole.subarray(r.start,r.start+r.count),at)
          at+=r.count
        }
        g.setDrawRange(0,at)
        g.index.needsUpdate=true
        row.mesh.visible=at>0
        dirty=true
      }
      show(row)
    }
  }

  return {
    near,far,
    async update(point) {
      const {x,z}=point, wanted=choose(x,z,true), wait=[]
      for (const row of wanted) if (row.d<limit.stand+14) wait.push(quiet(row,0))
      for (const row of far) if (row.wanted && row.d<180) wait.push(quiet(row,0))
      if (wait.length) wait.push(warm.wait())
      await Promise.all(wait)
      settle()
    },
    // About six times a second. True when casters came or went.
    stream(camera) {
      const {x,z}=camera.position, now=performance.now(), wanted=choose(x,z)
      const jobs=[...wanted.map(row=>[row,row.d]),...far.filter(row=>row.wanted).map(row=>[row,row.d*.4])]
        .filter(([row])=>!row.mesh && !row.wait && !(row.retryAt>now)).sort((a,b)=>a[1]-b[1])
      if (!jobs.length && !running) fresh=false
      for (const [row,d] of jobs) {
        if (running>=lanes(limit.jobs)) break
        warm.start()
        quiet(row,d<limit.reach ? 1 : 2)
      }
      settle()
      const changed=dirty
      dirty=false
      return changed
    },
    setSky(key) {
      sky=key
      for (const row of [...near.values(),...far]) row.setSky?.(key)
    },
    count() {
      const sum={near:0,far:0,nearTriangles:0,farTriangles:0,held:0,triangles:0,draws:0}
      for (const row of [...near.values(),...far]) {
        if (row.mesh) sum.held++
        if (!row.shown || !row.mesh.visible) continue
        sum[row.kind]++
        const g=row.mesh.geometry, t=row.kind==='near' ? row.triangles : g.drawRange.count/3
        sum[row.kind+'Triangles']+=t
        sum.triangles+=t
        sum.draws++
      }
      return sum
    },
  }
}
