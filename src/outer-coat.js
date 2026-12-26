// Loose leaves on the hedges and shrubs round the walker. The hedges are closed
// bodies with a leaf pattern; within a few metres one would see that nothing
// stands off them, and against the sky their edges would be cut with a knife.
// Desktop only: a phone does not keep the corners of a tile in its memory.
import * as T from 'three'
import { leafLighting } from './leaf-light.js'
import { plantUsage } from './plant-geometry.js'
import { inView } from './assets.js'
import { mobile } from './device.js'
import { offer, standIn } from './kinds.js'

const LEAF=9, CELL=4
// Metres to the last leaf on a face and on an edge, sprays to the square metre.
const REACH=13, EDGE=30, DENSE=88
// Cedar, box and yew in clipped hedges, laurel there, and loose twigs on shrubs.
const LIMIT=[7600,4800,5200]
// The rest of a colour by seven says how a plant grows: 0 is clipped, 5 a loose
// shrub. 3 is wild growth, which has leaves of its own to be seen from across the
// street: metres to the last, sprays to the square metre.
const WILD=78, SPARSE=9
// Leaf colours in sRGB to which the sprays are painted: cedar and box, laurel.
const PAINT=[[64,75,36],[78,101,33],[78,101,33]]

// One short twig. Y points out of the hedge, all fronts look that way.
// 0: six scales of cedar in a fan, 1: three leaves of laurel side by side. Both
// lie on the face as shears leave them, at most two centimetres off it.
// 2: four leaves of a shrub to all sides, standing up.
function spray(kind) {
  const position=[], normal=[], colour=[], index=[]
  const broad=kind>0, n=[6,3,4][kind]
  for (let i=0;i<n;i++) {
    const fan=kind<2, u=i/(n-1)-.5
    const a=fan ? u*(broad ? 1.9 : 2.1)+.22*Math.sin(i*4.7) : i*2.4+.5*Math.sin(i*1.9)
    const rise=kind===2 ? .30+.20*(i%3) : broad ? .10+.13*((i*2)%3) : .06+.09*((i*3)%4)
    const c=Math.cos(a)*Math.cos(rise), s=Math.sin(a)*Math.cos(rise), h=Math.sin(rise)
    const length=broad ? .092+.014*Math.sin(i*2.3) : (.050-.022*Math.abs(u))*(1+.16*Math.sin(i*3.1))
    const width=broad ? .021 : .0075, tone=.86+.20*((i*5)%7)/6
    const at=position.length/3, side=[-Math.sin(a)*width,0,Math.cos(a)*width], root=kind===2 ? -.004 : .003
    // A leaf that lies down must not cover its neighbours in one plane.
    const lay=fan ? .0022*((i*3)%n) : 0
    const put=(u,v,lift,shade)=>{
      position.push(c*length*u+side[0]*v,h*length*u+lift+root+lay,s*length*u+side[2]*v)
      const x=c*(fan ? .30 : .55)+side[0]/width*v*.35, y=1, z=s*(fan ? .30 : .55)+side[2]/width*v*.35, l=127/Math.hypot(x,y,z)
      normal.push(x*l,y*l,z*l,0)
      for (const q of PAINT[kind]) colour.push(2*(q*shade*tone/255)**2.2)
    }
    put(0,0,0,fan ? .72 : .56)
    put(.48,-1,broad?.004:0,1.0)
    put(1,0,broad?-.010:0,1.24)
    put(.48,1,broad?.004:0,1.06)
    if (broad) {
      put(.5,0,-.003,1.16)
      index.push(at,at+3,at+4, at+3,at+2,at+4, at+2,at+1,at+4, at+1,at,at+4)
    } else index.push(at,at+3,at+2, at,at+2,at+1)
  }
  const g=new T.BufferGeometry()
  g.setAttribute('position',new T.BufferAttribute(new Float32Array(position),3))
  g.setAttribute('normal',new T.BufferAttribute(new Int8Array(normal),4,true))
  g.setAttribute('color',new T.BufferAttribute(new Float32Array(colour),3))
  g.setIndex(index)
  return g
}

// Dry bunches of seeds hang in patches a bush wide, a few leaves among green ones.
const dry=({x,y,z,warm})=>Math.sin(x*.83+2.1*Math.sin(z*.37))*Math.sin(z*.71+1.7*Math.sin(x*.29))*Math.sin(y*1.3+x*.4)>.34 ? warm>.45 : warm>.965

// Leaves let the sun through and are matt at a flat angle, where a plain
// material turns white. userData.foliage gives the node renderers the same
// light from gpu-plants.js.
function leafSkin() {
  const material=new T.MeshLambertMaterial({side:T.DoubleSide,vertexColors:true})
  material.name='Outer hedge leaves'
  material.userData.vertexLight=true
  material.userData.foliage={kind:'shrub',width:0,height:0,wax:.09}
  // Whole leaves are a single flat triangle here: against the low sun the wax
  // of leaf-light.js would turn each one white from end to end.
  material.onBeforeCompile=shader=>{
    shader.fragmentShader=leafLighting(shader.fragmentShader,false).replace('+vec3(wax)','+vec3(min(wax,.03))')
  }
  material.customProgramCacheKey=()=>'outer-leaves'
  return material
}
// With ?fast=1, see kinds.js. A phone has no such leaves.
offer('hedge-leaves',()=>mobile ? [] : [standIn('Outer hedge leaves',leafSkin(),{position:'f32x3',normal:'i8x4n',color:'f32x3'},
  {each:{bakedLight:'u8x4n'},instances:true,colors:true})],{once:true})

export function createOuterCoat(scene,ctx) {
  const group=new T.Group(), coats=new Map(), eye=new T.Vector3(Infinity), look=new T.Quaternion()
  group.name='Outer hedge leaves'
  scene.add(group)
  const material=leafSkin()
  let kinds, sky, stale=false
  const linear=new Float32Array(256).map((_,i)=>(i/255)**2.2)

  function start() {
    kinds=LIMIT.map((size,k)=>{
      const g=spray(k)
      g.setAttribute('bakedLight',new T.InstancedBufferAttribute(new Uint8Array(4*size),4,true).setUsage(plantUsage))
      const mesh=new T.InstancedMesh(g,material,size)
      mesh.instanceColor=new T.InstancedBufferAttribute(new Float32Array(3*size),3).setUsage(plantUsage)
      mesh.instanceMatrix.setUsage(plantUsage)
      mesh.name=['Cedar sprays','Laurel leaves','Shrub leaves'][k]
      mesh.receiveShadow=true
      mesh.visible=false
      mesh.boundingSphere=new T.Sphere()
      group.add(mesh)
      return {mesh,size,paint:PAINT[k].map(v=>linear[v]),n:0}
    })
  }
  // Which leafy faces of a tile stand in which square of four metres.
  function survey(row) {
    const g=row.mesh.geometry, p=g.attributes.position.array, f=g.attributes.finish.array
    const index=g.index.array, cells=new Map(), {x,y,z}=row.mesh.position
    for (let i=0;i<index.length;i+=3) {
      const a=index[i], b=index[i+1], c=index[i+2]
      if (f[4*a+3]!==LEAF || f[4*b+3]!==LEAF || f[4*c+3]!==LEAF) continue
      const u=Math.floor((x+(p[3*a]+p[3*b]+p[3*c])/3)/CELL), v=Math.floor((z+(p[3*a+2]+p[3*b+2]+p[3*c+2])/3)/CELL)
      const key=u+'_'+v
      let cell=cells.get(key)
      if (!cell) cells.set(key,cell={faces:[],wild:null,mist:null,x0:Infinity,z0:Infinity,x1:-Infinity,z1:-Infinity,twigs:null,id:u*7919+v*104729})
      cell.faces.push(i)
      if (f[4*a]%7===3 && f[4*a+1]%7===3 && f[4*a+2]%7===3) (cell.wild??=[]).push(i)
      for (const q of [a,b,c]) {
        cell.x0=Math.min(cell.x0,x+p[3*q]); cell.x1=Math.max(cell.x1,x+p[3*q])
        cell.z0=Math.min(cell.z0,z+p[3*q+2]); cell.z1=Math.max(cell.z1,z+p[3*q+2])
      }
    }
    return {mesh:row.mesh,origin:[x,y,z],cells:[...cells.values()]}
  }
  // Sprays of one square, those seen from farthest away first. The same
  // place always gets the same leaves.
  function sprout(coat,cell,wild) {
    const g=coat.mesh.geometry, p=g.attributes.position.array, q=g.attributes.normal.array, f=g.attributes.finish.array, index=g.index.array
    let seed=(wild ? cell.id^54321 : cell.id)|0
    const random=()=>((seed=Math.imul(seed^seed>>>15,2246822519)+1013904223|0)>>>0)/4294967296
    const found=[]
    let owed=.5
    for (const i of wild ? cell.wild : cell.faces) {
      const a=index[i], b=index[i+1], c=index[i+2]
      const ax=p[3*a], ay=p[3*a+1], az=p[3*a+2]
      const ux=p[3*b]-ax, uy=p[3*b+1]-ay, uz=p[3*b+2]-az, vx=p[3*c]-ax, vy=p[3*c+1]-ay, vz=p[3*c+2]-az
      const area=.5*Math.hypot(uy*vz-uz*vy,uz*vx-ux*vz,ux*vy-uy*vx)
      owed+=area*(wild ? SPARSE : DENSE)
      while (owed>=1) {
        owed--
        let s=random(), t=random()
        if (s+t>1) {s=1-s; t=1-t}
        const r=1-s-t
        let nx=r*q[4*a]+s*q[4*b]+t*q[4*c], ny=r*q[4*a+1]+s*q[4*b+1]+t*q[4*c+1], nz=r*q[4*a+2]+s*q[4*b+2]+t*q[4*c+2]
        const l=1/Math.hypot(nx,ny,nz)
        nx*=l; ny*=l; nz*=l
        if (ny<-.5) continue
        // The shoulder is what stands against the sky or the hedge behind.
        const edge=ny>.22 && ny<.93, far=random()
        const reach=wild ? 30+(WILD-30)*far**1.15 : edge && far>.45 ? 9+(EDGE-9)*random()**1.4 : 2.4+(REACH-2.4)*(1-far**.8)
        const lot=wild ? random() : 0
        const k=s>t ? (s>r ? b : a) : (t>r ? c : a)
        const green=f[4*k+1], leafy=wild ? lot>.2 : f[4*k+2]<.385*green && f[4*k]<green
        const loose=wild || green%7===5, broad=loose ? leafy ? 2 : 0 : leafy ? 1 : 0
        found.push({reach,broad,k,x:coat.origin[0]+ax+ux*s+vx*t,y:coat.origin[1]+ay+uy*s+vy*t,z:coat.origin[2]+az+uz*s+vz*t,
          nx,ny,nz,spin:random()*6.283,lean:random()-.5,loose,size:(.72+.62*random())*(wild ? 1.75 : loose ? 1.12 : edge ? 1.1 : 1),shade:.80+.42*random(),warm:random()})
      }
    }
    found.sort((a,b)=>b.reach-a.reach)
    const n=found.length, T_=cell[wild ? 'mist' : 'twigs']={n,reach:new Float32Array(n),pose:new Float32Array(12*n),tint:new Float32Array(3*n),vertex:new Uint32Array(n),broad:new Uint8Array(n)}
    const base=PAINT.map(rgb=>rgb.map(v=>linear[v]))
    found.forEach((o,i)=>{
      // Up in the frame of the spray is out of the hedge, leaning a little to the light.
      const lean=o.lean*(o.loose ? .5 : .22)
      let nx=o.nx+lean*o.nz, ny=o.ny+(o.loose ? .18 : .06), nz=o.nz-lean*o.nx
      let l=1/Math.hypot(nx,ny,nz); nx*=l; ny*=l; nz*=l
      let ex=Math.abs(ny)<.9 ? nz : 0, ey=Math.abs(ny)<.9 ? 0 : -nz, ez=Math.abs(ny)<.9 ? -nx : ny
      l=1/Math.hypot(ex,ey,ez); ex*=l; ey*=l; ez*=l
      const gx=ny*ez-nz*ey, gy=nz*ex-nx*ez, gz=nx*ey-ny*ex, c=Math.cos(o.spin), s=Math.sin(o.spin)
      const ax=ex*c+gx*s, ay=ey*c+gy*s, az=ez*c+gz*s
      // z = x cross y keeps the fronts in front.
      const bx=ay*nz-az*ny, by=az*nx-ax*nz, bz=ax*ny-ay*nx
      T_.pose.set([ax*o.size,ay*o.size,az*o.size,nx*o.size,ny*o.size,nz*o.size,bx*o.size,by*o.size,bz*o.size,o.x,o.y,o.z],12*i)
      T_.reach[i]=o.reach
      T_.vertex[i]=o.k
      T_.broad[i]=o.broad
      const paint=base[o.broad], rust=wild ? dry(o) : !o.broad && o.warm>.955
      for (let k=0;k<3;k++) {
        const ratio=linear[f[4*o.k+k]]/paint[k]*o.shade*(rust ? (wild ? [2.6,1.35,1.5] : [1.9,1.05,.7])[k] : 1+(o.warm-.5)*[.30,.12,-.10][k])
        T_.tint[3*i+k]=.5*ratio
      }
    })
    cell[wild ? 'wild' : 'faces']=null
  }
  function fill(camera) {
    const {x,y,z}=camera.position
    const boxes=kinds.map(()=>[Infinity,Infinity,Infinity,-Infinity,-Infinity,-Infinity])
    for (const kind of kinds) kind.n=0
    const order=[]
    for (const coat of coats.values()) for (const cell of coat.cells) {
      if (!cell.twigs && !cell.mist) continue
      const d=Math.hypot(Math.max(0,cell.x0-x,x-cell.x1),Math.max(0,cell.z0-z,z-cell.z1))
      if (d>=(cell.mist ? WILD : EDGE) || !inView(camera,cell.x0,cell.z0,cell.x1,cell.z1,2.5)) continue
      if (cell.twigs && d<EDGE) order.push([d,coat,cell.twigs,false])
      if (cell.mist) order.push([d,coat,cell.mist,true])
    }
    order.sort((a,b)=>a[0]-b[0])
    for (const [near,coat,twigs,wild] of order) {
      const {n,reach,pose,tint,vertex,broad}=twigs, light=coat.mesh.geometry.attributes.bakedLight.array
      for (let i=0;i<n && reach[i]>near;i++) {
        const kind=kinds[broad[i]], k=kind.n
        if (k===kind.size) continue
        const px=pose[12*i+9], py=pose[12*i+10], pz=pose[12*i+11], d=Math.hypot(px-x,py-y,pz-z)
        // Nobody sees the leaves behind a bush.
        if (wild && (x-px)*pose[12*i+3]+(y-py)*pose[12*i+4]+(z-pz)*pose[12*i+5]<-.5*d) continue
        // Leaves shrink away before they go.
        const left=(1-d/reach[i])*3.4
        if (left<.12) continue
        const s=Math.min(1,left)*(1+(wild ? d/EDGE : Math.min(1,d/EDGE)*.75)), m=kind.mesh.instanceMatrix.array, a=16*k
        for (let c=0;c<3;c++) for (let r=0;r<3;r++) m[a+4*c+r]=pose[12*i+3*c+r]*s
        m[a+3]=m[a+7]=m[a+11]=0
        m[a+12]=px; m[a+13]=py; m[a+14]=pz; m[a+15]=1
        const t=kind.mesh.instanceColor.array, b=kind.mesh.geometry.attributes.bakedLight.array, v=4*vertex[i]
        t[3*k]=tint[3*i]; t[3*k+1]=tint[3*i+1]; t[3*k+2]=tint[3*i+2]
        b[4*k]=light[v]; b[4*k+1]=light[v+1]; b[4*k+2]=light[v+2]; b[4*k+3]=light[v+3]
        const box=boxes[broad[i]]
        box[0]=Math.min(box[0],px); box[1]=Math.min(box[1],py); box[2]=Math.min(box[2],pz)
        box[3]=Math.max(box[3],px); box[4]=Math.max(box[4],py); box[5]=Math.max(box[5],pz)
        kind.n++
      }
    }
    kinds.forEach((kind,k)=>{
      const {mesh,n}=kind, b=boxes[k]
      mesh.count=n
      mesh.visible=n>0
      if (!n) return
      mesh.boundingSphere.center.set((b[0]+b[3])/2,(b[1]+b[4])/2,(b[2]+b[5])/2)
      mesh.boundingSphere.radius=Math.hypot(b[3]-b[0],b[4]-b[1],b[5]-b[2])/2+.3
      for (const a of [mesh.instanceMatrix,mesh.instanceColor,mesh.geometry.attributes.bakedLight]) {
        a.clearUpdateRanges()
        a.addUpdateRange(0,n*a.itemSize)
        a.needsUpdate=true
      }
    })
  }
  return {
    group,
    stream(camera) {
      const {x,z}=camera.position, tiles=ctx.modules.tiles?.near
      if (!tiles) return
      const now=performance.now()
      let spent=false
      for (const [key,coat] of coats) {
        const row=tiles.get(key)
        if (!row?.shown || row.mesh!==coat.mesh) {coats.delete(key); stale=true}
      }
      for (const [key,row] of tiles) {
        if (!row.shown || coats.has(key) || Math.hypot(Math.max(0,row.x0-x,x-row.x1),Math.max(0,row.z0-z,z-row.z1))>WILD) continue
        if (performance.now()-now>3) {spent=true; break}
        coats.set(key,survey(row))
      }
      const open=[]
      for (const coat of coats.values()) for (const cell of coat.cells) if (!cell.twigs || cell.wild) {
        const d=Math.hypot(Math.max(0,cell.x0-x,x-cell.x1),Math.max(0,cell.z0-z,z-cell.z1))
        if (!cell.twigs && d<EDGE) open.push([d,coat,cell,false])
        // The few wild ones first: they make the outline.
        if (cell.wild && d<WILD) open.push([d-WILD,coat,cell,true])
      }
      open.sort((a,b)=>a[0]-b[0])
      for (const [,coat,cell,wild] of open) {
        if (performance.now()-now>6) {spent=true; break}
        sprout(coat,cell,wild)
        stale=true
      }
      if (!coats.size && !kinds) return
      if (!stale && eye.distanceToSquared(camera.position)<.2 && look.angleTo(camera.quaternion)<.05) return
      if (!kinds) start()
      eye.copy(camera.position)
      look.copy(camera.quaternion)
      stale=false
      fill(camera)
    },
    setSky(key) {if (key!==sky) {sky=key; stale=true}},
    count:()=>kinds ? kinds.reduce((s,{mesh,n})=>({draws:s.draws+(n>0),triangles:s.triangles+(mesh.visible ? n*mesh.geometry.index.count/3 : 0),sprays:s.sprays+n}),{draws:0,triangles:0,sprays:0}) : {draws:0,triangles:0,sprays:0},
  }
}
