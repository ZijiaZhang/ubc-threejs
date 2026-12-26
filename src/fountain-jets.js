import * as T from 'three'
import { inView } from './assets.js'
import { mobile } from './device.js'
import { offer } from './kinds.js'

const tau=2*Math.PI, g=9.81
const {sin,cos,sqrt}=Math
const smooth=T.MathUtils.smoothstep

// StreetStudies_Piper.py places the heads on three open arcs in the garden
// frame. These heights are the crest heights of the individual web meshes.
export const piper={name:'Martha Piper',x:72.3015,y:91.862,z:228.8995,radius:7,heads:[]}
for (const [radius,lo,hi,heights] of [
  [6.24,99,210,[684,680,576,637,695,714,601,725,714,610,631,655,735,615,695,712,709,540,622,656,686,636,712,689]],
  [4.035,30,128,[627,848,665,642,808,782,822,805,789,751]],
  [2.19,152,271,[736,866,844,816,935]],
]) {
  heights.forEach((h,i)=>{
    const a=(28+lo+(hi-lo)*i/(heights.length-1))*Math.PI/180
    piper.heads.push([radius*cos(a),radius*-sin(a),h/1000])
  })
}

// The bronze tips in Garden_Detail.py sit 71 mm above the octagonal pool.
export const buck={name:'Buck',x:29.6308,y:86.637,z:-45.4003,radius:3.2,heads:[
  [1.2112,2.278,.48],[0,0,.62],[-1.2206,-2.2957,.52],
]}
// LandscapeStudies_Village.py. The inset basin runs at 28 degrees.
const village={name:'Wesbrook Village',x:1268.712,y:86.131,z:1335.651,radius:2.6,heads:[]}
const villageHeights=[.569,.969,.510,.697,.635,.423,.687,.587,.515]
villageHeights.forEach((h,k)=>{
  const i=k%3-1,j=Math.floor(k/3)-1
  village.heads.push([.8935*i-.6197*j,-.475*i-1.1655*j,h])
})
// In LandscapeStudies_Community.py the splash pad slopes, so keep each
// outlet's surveyed elevation. Every third head is dry in the source.
// The last two columns are relative elevation and inward drift at the crest.
const pad={name:'Brockhouse',x:1163.726,y:84.25,z:1489.51,radius:8.5,heads:[
  [-.747,-2.191,.526,.091,.250],[-2.270,-.450,.721,.093,.247],
  [.746,2.189,1.168,.029,.157],[2.270,.448,1.117,.012,.267],
  [-.866,-4.651,1.125,.161,.141],[-3.075,-3.595,1.286,.172,.397],
  [-4.650,.865,1.316,.126,.100],[-3.594,3.074,.734,.099,.159],
  [.866,4.649,.895,.051,.154],[3.075,3.593,.581,.029,.258],
  [4.650,-.867,.658,-.008,.191],[3.594,-3.076,.665,.052,.324],
  [-5.687,-5.222,1.167,.261,.233],[-7.713,-.345,.824,.209,.277],
  [-1.679,7.534,.484,.061,.291],[3.558,6.850,1.304,.061,.237],
  [7.365,-2.315,.816,.004,.117],[4.154,-6.508,.488,.162,.332],
]}

// Chancellor's bronze fitting fans out in 14 arcs. The Taylor and
// Mundell garden sprays each have 25 jets from one underwater outlet.
const chancellor={name:'Chancellor',x:221.9005,y:85.044,z:-519.356,radius:1.4,fan:14}
const gardens=[
  ['Taylor North',409.0096,91.592,863.9712,1.615],
  ['Taylor Terrace',424.4684,91.451,898.5033,1.489],
  ['Mundell North',1298.7335,80.096,1601.6774,1.525],
  ['Mundell South',1286.2779,80.033,1631.895,1.528],
].map(([name,x,y,z,h])=>({name,x,y,z,h,radius:2,fan:25}))
const central=[piper,buck]
const pools=[...central,village,pad,chancellor,...gardens]

// Filter faces only. The caller compacts and remaps the surviving vertices
// for lightmap seams. Keep the stonework, water, bronze nozzles and the
// separate tag-7 surfaces at the campus cascades.
export function removeFountainSpray(geometry,tile) {
  if (tile.tier===0) return false
  const overlaps=({x,z,radius:r})=>x+r>=tile.left && x-r<=tile.right &&
    z+r>=tile.top && z-r<=tile.bottom
  const hampton=overlaps({x:1382.65,z:1041.78,radius:1.6})
  if (!hampton && !pools.some(overlaps)) return false
  const p=geometry.attributes.position.array, ink=geometry.attributes.finish.array
  const idx=geometry.index.array
  const finish=new DataView(ink.buffer,ink.byteOffset,ink.byteLength)
  // Village | Cascade was exported as plain grey. Hampton has only
  // small reflecting arcs, which should keep the pond's ripple finish.
  if (hampton) for (let i=0;i<ink.length;i+=4) {
    if (finish.getUint32(i)===0x90a1a600) ink.set([127,153,142,6],i)
  }
  function replaced(v) {
    const key=finish.getUint32(4*v)
    if (key===0x90a1a600) return true // Village | Cascade
    if (key===0x7f998e06) { // Village | Riffle includes both stream glints and garden jets
      const x=p[3*v],z=p[3*v+2]
      for (const pool of gardens) if (Math.abs(x-pool.x)<1.1 && Math.abs(z-pool.z)<1.1) return true
    }
    if (tile.tier!==1 || ((key&255)!==7 && key!==0x1d3d3f06)) return false
    // The 8-corner Buck basin is tier 0. Tier 1 of its Pond material
    // consists solely of the static reflected rings from Buck_Enrichment.
    for (const pool of central) if (Math.abs(p[3*v+1]-pool.y)<1.3 &&
        Math.hypot(p[3*v]-pool.x,p[3*v+2]-pool.z)<pool.radius+1.4) return true
    return false
  }
  let end=0
  for (let i=0;i<idx.length;i+=3) {
    const v=idx[i]
    if (replaced(v)) continue
    if (end!==i) {
      idx[end]=v
      idx[end+1]=idx[i+1]
      idx[end+2]=idx[i+2]
    }
    end+=3
  }
  if (end===idx.length) return false
  geometry.setIndex(new T.BufferAttribute(idx.subarray(0,end),1))
  return true
}

function water(roughness,opacity,properties) {
  return new T.MeshStandardMaterial({
    transparent:true,depthWrite:false,roughness,opacity,
    envMapIntensity:1.5,...properties,
  })
}

// A single indexed mesh per pool. A coherent clear stem breaks up into
// finer aerated streams. Disturbances advance along each filament in
// flight time, slowing down under gravity as they approach its apex.
function streams(pool,heads,random) {
  const geometry=new T.BufferGeometry(), index=[], tracks=[], colors=[]
  const branches=pool.fan?0:pool===buck?7:pool===pad?2:4
  // Cache the angular part of the two harmonics once, rather than
  // recomputing six trigonometric functions for every vertex each frame.
  function section(sides) {
    return Array.from({length:sides},(_,i)=>{
      const a=tau*i/sides
      return {x:cos(a),z:sin(a),c3:cos(a*3),s3:sin(a*3),c5:cos(a*5),s5:sin(a*5)}
    })
  }
  const stem=section(9), fringe=section(5)
  function add(head,branch) {
    const ring=branch?fringe:stem, sides=ring.length, rows=branch?9:15
    const start=colors.length/4
    const phase=random()*tau, angle=head.phase+(branch?branch*tau/branches:0)
    const radius=branch ? head.width*(.25+random()*.3) : head.width
    const spread=branch ? .055+.135*random() : pool.fan ? .004 : .018
    const height=branch ? .65+.44*random() : pool.fan ? 1 : .94
    tracks.push({head,branch,start,ring,rows,radius,phase,height,dx:spread*cos(angle),dz:spread*sin(angle)})
    for (let j=0;j<=rows;j++) {
      const t=j/rows
      for (let i=0;i<sides;i++) {
        const a=start+j*sides+i, b=start+j*sides+(i+1)%sides
        if (j<rows) index.push(a,a+sides,b,b,a+sides,b+sides)
        const air=(branch ? .3 : .06)+t*.47+random()*.2
        const opacity=(branch ? .54 : .72)*(.65+.35*random())*(1-smooth(t,.76,1))
        colors.push(.1+.84*air,.21+.77*air,.26+.72*air,opacity)
      }
    }
  }
  for (const head of heads) add(head,0)
  const simple=index.length
  for (const head of heads) for (let j=1;j<=branches;j++) add(head,j)
  const count=colors.length/4
  const positions=new T.BufferAttribute(new Float32Array(count*3),3).setUsage(T.DynamicDrawUsage)
  const normals=new T.BufferAttribute(new Float32Array(count*3),3).setUsage(T.DynamicDrawUsage)
  geometry.setAttribute('position',positions)
  geometry.setAttribute('normal',normals)
  geometry.setAttribute('color',new T.Uint8BufferAttribute(colors.map(v=>Math.round(v*255)),4,true))
  geometry.setIndex(index)
  geometry.boundingSphere=new T.Sphere(new T.Vector3(),pool.radius)
  const mesh=new T.Mesh(geometry,water(.18,1,{vertexColors:true}))
  mesh.name=pool.name+' · aerated jets'
  mesh.receiveShadow=true
  mesh.renderOrder=2
  function animate(time,detail) {
    geometry.setDrawRange(0,detail?index.length:simple)
    for (const {head,branch,start,ring,rows,radius,phase,height,dx,dz} of tracks) {
      if (!detail && branch) break
      const lift=head.height*height
      const flight=sqrt(2*lift/g), c=cos(phase), s=sin(phase)
      for (let j=0;j<=rows;j++) {
        const f=j/rows, t=branch ? .15+f*.98 : pool.fan ? f*1.7 : f*.94
        const drift=time-flight*t
        const churn=phase+drift*28
        const off=t*t, shear=radius*.42*Math.min(off,1)
        const x=head.x+t*head.dx+off*dx+shear*(sin(churn)+.65*cos(churn*1.63))
        const z=head.z+t*head.dz+off*dz+shear*(cos(churn*.81)+.53*sin(churn*1.31))
        const y=head.base+lift*t*(2-t)
        const r=radius*(1+t*.49)*(1-.65*smooth(f,.76,1))*(1+.15*sin(churn*1.4))
        const twist=.33*sin(churn+.52), ct=cos(twist),st=sin(twist)
        const a=3*twist+churn, b=5*twist-1.6*churn
        const ca=cos(a),sa=sin(a),cb=.6*cos(b),sb=.6*sin(b)
        for (let i=0;i<ring.length;i++) {
          const v=ring[i], u=v.x*ct-v.z*st, w=v.z*ct+v.x*st
          const ridge=v.s3*ca+v.c3*sa, lobe=ridge+v.c5*cb-v.s5*sb
          const dr=r*(1+(.08+.17*f)*lobe)
          const k=start+j*ring.length+i
          positions.setXYZ(k,x+dr*u,y+dr*f*(u*c-w*s)*.47,z+dr*w)
          normals.setXYZ(k,u-w*.23*ridge,.31*lobe+.43*f*f,w+u*.23*ridge)
        }
      }
    }
    positions.needsUpdate=normals.needsUpdate=true
  }
  return {mesh,animate}
}

// Smooth, elongated droplets in world space. Each one follows a complete
// gravity arc, then restarts under the surface. Short secondary flights
// start at the splash ring rather than at the nozzle.
function spray(pool,heads,random) {
  const drops=[], density=pool===buck?112:pool.fan?(mobile?9:16):mobile?36:56
  for (const head of heads) for (let j=0;j<density;j++) {
    const splash=j%4===0, theta=random()*tau, reach=.09+.23*random()
    const start=splash ? .085+.13*random() : .008
    const base=splash?-.006:head.base-head.floor
    const height=splash ? .018+random()**2*.095 : head.h*(.52+.67*random())
    const vy=sqrt(2*g*height)
    const flight=(vy+sqrt(vy*vy+2*g*(base+.009)))/g
    const speed=(splash ? .025+random()*.068 : reach)/flight
    const landing=splash?2:0, drift=splash?0:2/flight
    drops.push({x:head.x+landing*head.dx+cos(theta)*start,z:head.z+landing*head.dz+sin(theta)*start,
      base:base+head.floor,vy,flight,vx:cos(theta)*speed+drift*head.dx,vz:sin(theta)*speed+drift*head.dz,
      phase:random(),r:.0035+.009*random()**2})
  }
  const shape=new T.OctahedronGeometry(1)
  shape.attributes.normal.copyArray(shape.attributes.position.array)
  const mesh=new T.InstancedMesh(shape,water(.15,.78,{color:0xe2f6ff}),drops.length)
  mesh.name=pool.name+' · spray'
  mesh.instanceMatrix.setUsage(T.DynamicDrawUsage)
  mesh.boundingSphere=new T.Sphere(new T.Vector3(),pool.radius)
  mesh.renderOrder=3
  function animate(time,detail) {
    mesh.visible=detail
    if (!detail) return
    const a=mesh.instanceMatrix.array
    for (let i=0;i<drops.length;i++) {
      const {x,z,base,vx,vy,vz,flight,phase,r}=drops[i]
      const t=(time+phase*flight)%flight
      const y=base+t*(vy-.5*g*t), v=vy-g*t
      const scale=r*(.35+.65*smooth(t/flight,.16,.52))
      const k=i*16
      a[k]=a[k+10]=scale
      a[k+4]=vx*.004*Math.sign(v)
      a[k+5]=scale+Math.abs(v)*.004
      a[k+6]=vz*.004*Math.sign(v)
      a[k+12]=x+vx*t
      a[k+13]=y
      a[k+14]=z+vz*t
    }
    mesh.instanceMatrix.needsUpdate=true
  }
  return {mesh,animate}
}

// A small local alpha mask for the millimetre-scale bubbles and broken
// wave crests. No external image, additional scene capture or screen pass.
function foamMap(random,ripples) {
  const canvas=document.createElement('canvas')
  canvas.width=canvas.height=192
  const ctx=canvas.getContext('2d')
  ctx.translate(96,96)
  ctx.fillStyle=ctx.strokeStyle='#fff'
  if (ripples) {
    for (let i=0;i<27;i++) {
      const a=random()*tau, r=79+random()*7
      ctx.globalAlpha=.2+.56*random()
      ctx.lineWidth=.6+random()*1.65
      ctx.beginPath()
      ctx.arc(0,0,r,a,a+.05+random()*.81)
      ctx.stroke()
    }
  } else {
    for (let i=0;i<1300;i++) {
      const a=random()*tau
      const r=17+random()**1.8*64+7*sin(a*6)+3*cos(a*13)
      ctx.globalAlpha=.26+.68*random()
      ctx.beginPath()
      ctx.arc(r*cos(a),r*sin(a),.4+random()**2*3,0,tau)
      ctx.fill()
    }
  }
  const map=new T.CanvasTexture(canvas)
  map.anisotropy=4
  return map
}

function contact(pool,heads,random,ripples) {
  // Vertex alpha lets each expanding wave disappear independently.
  const layers=ripples?2:1, count=heads.length*layers
  const geometry=new T.BufferGeometry(), index=[], uv=[], normals=[]
  const vertices=new T.BufferAttribute(new Float32Array(count*12),3).setUsage(T.DynamicDrawUsage)
  const colors=new T.BufferAttribute(new Uint8Array(count*16).fill(255),4,true).setUsage(T.DynamicDrawUsage)
  for (let i=0;i<count*4;i+=4) {
    index.push(i,i+1,i+2,i,i+2,i+3)
    uv.push(0,1,0,0,1,0,1,1)
    normals.push(0,1,0,0,1,0,0,1,0,0,1,0)
  }
  geometry.setAttribute('position',vertices)
  geometry.setAttribute('color',colors)
  geometry.setAttribute('uv',new T.Float32BufferAttribute(uv,2))
  geometry.setAttribute('normal',new T.Float32BufferAttribute(normals,3))
  geometry.setIndex(index)
  geometry.boundingSphere=new T.Sphere(new T.Vector3(),pool.radius+1)
  const material=water(ripples ? .13 : .53,1,{map:foamMap(random,ripples),vertexColors:true})
  const mesh=new T.Mesh(geometry,material)
  mesh.name=pool.name+(ripples?' · wake':' · foam')
  mesh.renderOrder=1
  function animate(time,detail) {
    mesh.visible=detail || !ripples
    if (!mesh.visible) return
    let i=0
    for (const head of heads) for (let j=0;j<layers;j++) {
      const phase=(time*.81+head.phase+j*.5)%1
      const scale=(ripples ? .34+phase*.96 : .57+.048*sin(time*7+head.phase))*(pool.fan ? .36 : 1)
      const angle=head.phase+(ripples?j*2:time*.55)
      const y=head.floor+(ripples ? .004*(1-phase)+.002 : .008)
      const a=cos(angle)*scale*.5, b=sin(angle)*scale*.5
      const x=head.x+2*head.dx,z=head.z+2*head.dz
      vertices.setXYZ(i,x-a-b,y,z+b-a)
      vertices.setXYZ(i+1,x-a+b,y,z+b+a)
      vertices.setXYZ(i+2,x+a+b,y,z-b+a)
      vertices.setXYZ(i+3,x+a-b,y,z-b-a)
      if (ripples) {
        const fade=smooth(phase,0,.12)*(1-smooth(phase,.4,1))
        for (let k=i;k<i+4;k++) colors.setW(k,fade)
      }
      i+=4
    }
    vertices.needsUpdate=true
    if (ripples) colors.needsUpdate=true
  }
  return {mesh,animate}
}

function create(pool) {
  let seed=pool.fan ? Math.round(pool.x*1000) : 10057
  const random=()=>((seed=Math.imul(seed,1664525)+1013904223)>>>0)/4294967296
  const heads=[]
  if (pool.fan) {
    const small=pool===chancellor
    for (let i=0;i<pool.fan;i++) {
      const a=2.4*i+.489
      const reach=small ? .121+.258*random() : .311+.695*random()
      const h=small ? .547+.335*random() : (.71+.60*random())*(1.5-.73*reach)*pool.h/1.55
      const start=small ? .035 : 0
      heads.push({x:start*cos(a),z:start*sin(a),h,dx:reach*.5*cos(a),dz:reach*.5*sin(a),
        width:small ? .008 : .007+.012*random(),base:small ? .024 : -.004,floor:0,phase:random()*tau})
    }
  } else for (const [x,z,h,floor=0,lean=0] of pool.heads) {
    const d=-lean/Math.max(.01,Math.hypot(x,z))
    const width=pool===pad ? .014 : pool===village ? .022 : .029+random()*.005
    const base=pool===buck ? .062 : pool===pad ? floor+.014 : pool===village ? .011 : -.008
    heads.push({x,z,h,dx:x*d,dz:z*d,base,floor,width,phase:random()*tau})
  }
  const parts=[streams(pool,heads,random),spray(pool,heads,random)]
  if (pool!==pad) parts.push(contact(pool,heads,random,false),contact(pool,heads,random,true))
  const group=new T.Group()
  group.name=pool.name+' Fountain'
  group.position.set(pool.x,pool.y,pool.z)
  for (const part of parts) {
    part.opacity=part.mesh.material.opacity
    group.add(part.mesh)
  }
  let last=-Infinity
  function animate(time,distance) {
    if (time-last<(distance>40 ? .085 : distance>22 ? .04 : 0)) return
    last=time
    const visibility=1-smooth(distance,66,106)
    for (const head of heads) {
      const pressure=1+.073*sin(4.3*time+head.phase)+.058*sin(8.9*time-head.phase*3)
      head.height=head.h*pressure
    }
    for (const part of parts) {
      part.mesh.material.opacity=part.opacity*visibility
      part.animate(time,distance<39)
    }
  }
  function dispose() {
    for (const {mesh} of parts) {
      mesh.material.map?.dispose()
      mesh.material.dispose()
      mesh.geometry.dispose()
      mesh.dispose?.()
    }
  }
  return {group,animate,dispose}
}

// With ?fast=1, see kinds.js: the parts of the one pool that has all of them.
offer('fountain',()=>[...create(buck).group.children],{once:true})

export function fountainJets(scene) {
  const live=new Map()
  return (camera,warm=false)=>{
    const {x,z}=camera.position
    for (const pool of pools) {
      const distance=Math.hypot(pool.x-x,pool.z-z)
      let jets=live.get(pool)
      if (distance>106) {
        if (jets) {
          jets.group.visible=false
          if (distance>118) {
            scene.remove(jets.group)
            jets.dispose()
            live.delete(pool)
          }
        }
        continue
      }
      const r=pool.radius+1
      // Include nearby spray in the loading screen's shader pass, even if
      // the user starts facing away. Restore normal culling before drawing.
      if (!warm && !inView(camera,pool.x-r,pool.z-r,pool.x+r,pool.z+r,1)) {
        if (jets) jets.group.visible=false
        continue
      }
      if (!jets) {
        jets=create(pool)
        live.set(pool,jets)
        scene.add(jets.group)
      }
      jets.group.visible=true
      for (const mesh of jets.group.children) mesh.frustumCulled=!warm
      jets.animate(performance.now()*.001,distance)
    }
  }
}
