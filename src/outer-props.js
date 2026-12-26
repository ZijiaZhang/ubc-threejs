// Street things of the homes: lanterns, hydrants, bins, signs, power poles and
// their wires, as instances. And the loose leaves on the hedges near the walker.
// Hedges, walls, gates and parked cars themselves are in the tiles.
import * as T from 'three'
import { instancer } from './shore-things.js'
import { createOuterCoat } from './outer-coat.js'
import { dress, standIn } from './kinds.js'

// Radiance of a lantern pane at noon it does not have; at dusk and at night.
export const SHINE={gold:[2.6,1.75,.92],night:[4.6,3.0,1.45]}

const lampGlass=()=>new T.MeshBasicMaterial()
const lampHaze=map=>new T.MeshBasicMaterial({map,transparent:true,blending:T.AdditiveBlending,depthWrite:false,fog:false})
function hazeMap(data,size) {
  const map=new T.DataTexture(data,size,size)
  map.minFilter=map.magFilter=T.LinearFilter
  map.needsUpdate=true
  return map
}
// With ?fast=1, see kinds.js: both before any lantern is there.
export const lanternKinds=()=>[
  standIn('Lantern glass',lampGlass(),{position:'f32x3'},{instances:true,receives:false}),
  dress(new T.InstancedMesh(new T.PlaneGeometry(1,1),lampHaze(hazeMap(new Uint8Array(4),1)),1),{name:'Lantern haze',receives:false}),
]

// The lit panes of all lanterns, and a small haze round each that is near.
function lanternGlow(scene,{rows,glass,glow}) {
  const group=new T.Group(), places=[], off=new Map(glow)
  group.name='Outer lantern light'
  const q=new T.Quaternion(), aside=new T.Vector3()
  // Some hang on an arm beside their pole.
  for (let i=0;i<rows.n;i++) if (off.has(rows.part[i])) {
    q.set(rows.quaternion[4*i],rows.quaternion[4*i+1],rows.quaternion[4*i+2],rows.quaternion[4*i+3]).normalize()
    aside.set(off.get(rows.part[i]),0,0).applyQuaternion(q)
    places.push({x:rows.x[i]+aside.x,y:rows.y[i],z:rows.z[i]+aside.z,turn:q.clone()})
  }
  const [lo,y0]=glass.low, [hi,y1]=glass.high, corner=[[-1,-1],[1,-1],[1,1],[-1,1]], position=[], index=[]
  for (let k=0;k<4;k++) {
    const [a,b]=corner[k], [c,d]=corner[(k+1)%4], n=position.length/3
    for (const [x,z,w,y] of [[a,b,lo,y0],[c,d,lo,y0],[c,d,hi,y1],[a,b,hi,y1]]) position.push(x*w*.985,y,z*w*.985)
    index.push(n,n+2,n+1, n,n+3,n+2)
  }
  const g=new T.BufferGeometry()
  g.setAttribute('position',new T.BufferAttribute(new Float32Array(position),3))
  g.setIndex(index)
  const pane=new T.InstancedMesh(g,lampGlass(),places.length), m=new T.Matrix4()
  places.forEach((p,k)=>pane.setMatrixAt(k,m.makeRotationFromQuaternion(p.turn).setPosition(p.x,p.y,p.z)))
  pane.computeBoundingSphere()
  const size=64, data=new Uint8Array(4*size*size)
  for (let v=0;v<size;v++) for (let u=0;u<size;u++) {
    const r=Math.min(1,Math.hypot(u-31.5,v-31.5)/31.5), e=255*(.30*Math.exp(-4.6*r)+.35*Math.exp(-60*r*r))*(1-r)
    data.set([e,e,e,255],4*(v*size+u))
  }
  const most=48, haze=new T.InstancedMesh(new T.PlaneGeometry(1,1),lampHaze(hazeMap(data,size)),most)
  haze.frustumCulled=false
  haze.count=0
  group.add(pane,haze)
  group.visible=false
  scene.add(group)
  const at=new T.Vector3(), scale=new T.Vector3(), way=new T.Vector3()
  return {
    group,
    setSky(key) {
      const c=SHINE[key]
      group.visible=!!c
      if (!c) return
      pane.material.color.setRGB(...c)
      haze.material.color.setRGB(c[0]*.34,c[1]*.34,c[2]*.34)
    },
    // The haze looks at the camera and stands a hand in front of the glass.
    turn(camera) {
      if (!group.visible) return
      const {x,z}=camera.position, near=[]
      for (const p of places) {
        const d=Math.hypot(p.x-x,p.z-z)
        if (d<230) near.push([d,p])
      }
      near.sort((a,b)=>a[0]-b[0])
      haze.count=Math.min(most,near.length)
      for (let k=0;k<haze.count;k++) {
        const [d,p]=near[k], s=Math.max(1.5,d*.02)*(1-T.MathUtils.smoothstep(d,120,230))
        at.set(p.x,p.y+(y0+y1)/2,p.z)
        at.addScaledVector(way.copy(camera.position).sub(at).normalize(),.26)
        haze.setMatrixAt(k,m.compose(at,camera.quaternion,scale.set(s,s,s)))
      }
      haze.instanceMatrix.needsUpdate=true
      haze.visible=haze.count>0
    },
  }
}

export function createOuterProps(scene,ctx) {
  const {manifest,index,mobile}=ctx, coat=mobile ? null : createOuterCoat(scene,ctx)
  const things=manifest?.parts && index.files['props/rows.bin'] && instancer(scene,ctx,{name:'Outer street things',
    rows:'props/rows.bin',parts:manifest.parts.map(p=>({...p,radius:p.size,file:manifest.file}))})
  let sky='sun', glow
  return {
    things,coat,
    async update(point) {
      if (!things) return
      await things.update(point)
      if (!glow && things.rows) {
        glow=lanternGlow(scene,{rows:things.rows,glass:manifest.glass,glow:manifest.glow})
        glow.setSky(sky)
      }
    },
    stream(camera) {
      coat?.stream(camera)
      glow?.turn(camera)
      return things ? things.stream(camera) : false
    },
    setSky(key) {
      sky=key
      things?.setSky(key)
      glow?.setSky(key)
      coat?.setSky(key)
    },
    count:()=>({things:things?.count?.(),leaves:coat?.count()}),
  }
}
