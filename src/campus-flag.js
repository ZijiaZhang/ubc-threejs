import * as T from 'three'
import { offer } from './kinds.js'
import { flagCloth } from './gpu-flag.js'
import { makeCloth, smooth, FINE, WIDE, HIGH } from './flag-cloth.js'
import { start } from './flag-start.js'
import { squares } from './gpu-hidden.js'
import { strength } from './wind.js'

// Crescent Road, Garden frame in Flag_Plaza.py. Leave the stone base, pole,
// halyard and finial in the standard street packets.
const pole=new T.Vector3(-172.79272,87.32752,-230.28938)

export function removeStaticFlag(g,tile) {
  if (tile.tier!==2 || tile.right<pole.x || tile.left>pole.x+5 ||
      tile.bottom<pole.z-4 || tile.top>pole.z+1) return false
  const p=g.attributes.position.array, f=g.attributes.finish.array, idx=g.index.array
  let end=0
  for (let i=0;i<idx.length;i+=3) {
    const a=idx[i]*3,b=idx[i]*4
    if (p[a]>-172.71 && p[a]<-169.29 && p[a+1]>105.16 && p[a+1]<108.03 &&
        p[a+2]>-232.94 && p[a+2]<-230.33 &&
        ((f[b]===166 && f[b+1]===15 && f[b+2]===20 && f[b+3]===5) ||
         (f[b]===173 && f[b+1]===171 && f[b+2]===166 && f[b+3]===0))) continue
    idx[end++]=idx[i]
    idx[end++]=idx[i+1]
    idx[end++]=idx[i+2]
  }
  if (end===idx.length) return false
  g.setIndex(new T.BufferAttribute(idx.subarray(0,end),1))
  return true
}

const plain=map=>{
  map.colorSpace=T.NoColorSpace
  map.anisotropy=8
  return map
}
// Red channel: where the cloth is red. Green: how near the
// edge of the leaf is, three centimetres to each side. The cloth itself is in gpu-flag.js.
function pattern() {
  const width=1024, height=512, canvas=document.createElement('canvas')
  canvas.width=width
  canvas.height=height
  const ctx=canvas.getContext('2d',{alpha:false})
  ctx.fillStyle='#000'
  ctx.fillRect(0,0,width,height)
  ctx.globalCompositeOperation='lighter'
  // The eleven points of the leaf in cloth coordinates.
  const side=[[0,-.46],[.078,-.31],[.096,-.302],[.179,-.347],[.14,-.124],
    [.155,-.115],[.252,-.219],[.269,-.151],[.283,-.142],[.43,-.172],
    [.394,-.035],[.401,-.021],[.463,.005],[.235,.19],[.23,.21],[.253,.274],
    [.029,.248],[.016,.26],[.023,.466]]
  const leaf=new Path2D()
  for (const [x,y] of side) leaf.lineTo(512+512*x,256+512*y)
  for (const [x,y] of [...side].reverse()) leaf.lineTo(512-512*x,256+512*y)
  leaf.closePath()
  ctx.fillStyle='#f00'
  ctx.fillRect(0,0,256,height)
  ctx.fillRect(768,0,256,height)
  ctx.fill(leaf)
  // Strokes of growing width, each adding a little: a soft edge on every browser.
  ctx.lineJoin='round'
  ctx.strokeStyle='#002400'
  for (let w=1;w<=7;w++) { ctx.lineWidth=2*w; ctx.stroke(leaf) }
  return plain(new T.CanvasTexture(canvas))
}

function makeFlag(map=pattern()) {
  const g=new T.PlaneGeometry(WIDE,HIGH,FINE.cols,FINE.rows)
  g.attributes.position.setUsage(T.DynamicDrawUsage)
  g.attributes.normal.setUsage(T.DynamicDrawUsage)
  g.boundingSphere=new T.Sphere(new T.Vector3(2.2,-1.3,0),3.9)
  const flag=new T.Mesh(g,flagCloth(map))
  flag.userData.map=map
  flag.name='Flag Pole Plaza | Canada'
  flag.position.copy(pole)
  flag.position.y+=20.69
  flag.rotation.y=28*Math.PI/180
  flag.receiveShadow=true
  return flag
}

// With ?fast=1, see kinds.js: a flag without its picture.
offer('flag',()=>[makeFlag(plain(new T.Texture()))],{once:true})

export function campusFlag(scene) {
  let flag, cloth, last=0
  const frustum=new T.Frustum(),projection=new T.Matrix4()
  const bounds=new T.Sphere(pole.clone().add(new T.Vector3(2,19.35,-1)),4)
  // Behind a house the cloth hangs still: its sums took a millisecond of every picture of the garden at the clock tower.
  const place={box:bounds.getBoundingBox(new T.Box3())}
  return (camera,warm=false)=>{
    const d=camera.position.distanceToSquared(pole)
    if (!flag && d<155**2) {
      flag=makeFlag()
      cloth=makeCloth(start())
      scene.add(flag)
    }
    if (!flag) return
    if (d>185**2) {
      scene.remove(flag)
      flag.geometry.dispose()
      flag.userData.map.dispose()
      flag.material.dispose()
      flag=cloth=null
      return
    }
    flag.frustumCulled=!warm
    if (!warm) {
      camera.updateMatrixWorld()
      projection.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse)
      frustum.setFromProjectionMatrix(projection,camera.coordinateSystem)
      if (!frustum.intersectsSphere(bounds) || squares.covered(place)) return
    }
    const now=performance.now()*.001, {position,normal}=flag.geometry.attributes
    const l=strength().level
    cloth.advance(now-last,l<1 ? .07+.93*l : 1+.30*(l-1))
    last=now
    smooth(cloth.p,position.array,normal.array)
    position.needsUpdate=normal.needsUpdate=true
  }
}
