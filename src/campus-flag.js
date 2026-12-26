import * as T from 'three'
import { offer } from './kinds.js'

// Crescent Road, Garden frame in Flag_Plaza.py. Leave the stone base, pole,
// halyard and finial in the standard street packets.
const pole=new T.Vector3(-172.79272,87.32752,-230.28938)
const width=4.42,height=2.21,cols=64,rows=24
const {sin,cos}=Math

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

const woven=map=>{
  map.colorSpace=T.SRGBColorSpace
  map.anisotropy=4
  return map
}
function pattern() {
  const canvas=document.createElement('canvas')
  canvas.width=1024
  canvas.height=512
  const ctx=canvas.getContext('2d',{alpha:false})
  ctx.fillStyle='#dc1023'
  ctx.fillRect(0,0,1024,512)
  ctx.fillStyle='#fcfaf4'
  ctx.fillRect(256,0,512,512)
  ctx.fillRect(0,0,10,512)
  // Draw the eleven points in cloth coordinates, independent of tessellation.
  const side=[[0,-.46],[.078,-.31],[.096,-.302],[.179,-.347],[.14,-.124],
    [.155,-.115],[.252,-.219],[.269,-.151],[.283,-.142],[.43,-.172],
    [.394,-.035],[.401,-.021],[.463,.005],[.235,.19],[.23,.21],[.253,.274],
    [.029,.248],[.016,.26],[.023,.466]]
  ctx.beginPath()
  for (const [x,y] of side) ctx.lineTo(512+512*x,256+512*y)
  for (const [x,y] of side.reverse()) ctx.lineTo(512-512*x,256+512*y)
  ctx.fillStyle='#dc1023'
  ctx.fill()
  ctx.strokeStyle='rgba(64,27,26,.28)'
  ctx.strokeRect(8.5,4.5,1010,503)
  ctx.setLineDash([2,1])
  ctx.strokeStyle='rgba(255,246,207,.52)'
  ctx.strokeRect(10.5,6.5,1006,499)
  return woven(new T.CanvasTexture(canvas))
}

// Integrate the tangent along each row so a gust cannot stretch the maple
// leaf. The hoist is fixed, short waves accumulate only towards the fly.
export function flutter(g,t) {
  const p=g.attributes.position, gust=sin(.86*t)
  for (let j=0,k=0;j<=rows;j++) {
    const v=j/rows
    let x=.17,z=0
    for (let i=0;i<=cols;i++) {
      const u=i/cols
      if (i) {
        const a=.13+.09*gust+(.27+.12*u)*sin(8.8*u-3.4*t+1.15*v)
          +(.09+.13*u)*sin(16.3*u-5.4*t-2.3*v)+.11*u*u*sin(28*u-7.1*t+4.8*v)
        x+=cos(a)*width/cols
        z-=sin(a)*width/cols
      }
      const y=-height*v-(.34+.10*gust)*u**1.4+.075*u*sin(8.8*u-3.4*t-1.5*v)
        +.055*u*u*sin(19*u-6*t+3.5*v)
      p.setXYZ(k++,x,y,z)
    }
  }
  p.needsUpdate=true
  g.computeVertexNormals()
}

function makeFlag(map=pattern()) {
  const g=new T.PlaneGeometry(width,height,cols,rows)
  g.attributes.position.setUsage(T.DynamicDrawUsage)
  g.attributes.normal.setUsage(T.DynamicDrawUsage)
  g.boundingSphere=new T.Sphere(new T.Vector3(2.2,-1.3,0),3.9)
  const cloth=new T.MeshStandardMaterial({
    map,side:T.DoubleSide,roughness:.92,metalness:0,envMapIntensity:.45,
    emissiveMap:map,emissive:0xffffff,emissiveIntensity:.035
  })
  const flag=new T.Mesh(g,cloth)
  flag.name='Flag Pole Plaza | Canada'
  flag.position.copy(pole)
  flag.position.y+=20.69
  flag.rotation.y=28*Math.PI/180
  flag.receiveShadow=true
  return flag
}

// With ?fast=1, see kinds.js: a flag without its picture.
offer('flag',()=>[makeFlag(woven(new T.Texture()))],{once:true})

export function campusFlag(scene) {
  let flag
  const frustum=new T.Frustum(),projection=new T.Matrix4()
  const bounds=new T.Sphere(pole.clone().add(new T.Vector3(2,19.35,-1)),4)
  return (camera,warm=false)=>{
    const d=camera.position.distanceToSquared(pole)
    if (!flag && d<155**2) {
      flag=makeFlag()
      scene.add(flag)
    }
    if (!flag) return
    if (d>185**2) {
      scene.remove(flag)
      flag.geometry.dispose()
      flag.material.map.dispose()
      flag.material.dispose()
      flag=null
      return
    }
    flag.frustumCulled=!warm
    if (!warm) {
      camera.updateMatrixWorld()
      projection.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse)
      frustum.setFromProjectionMatrix(projection,camera.coordinateSystem)
      if (!frustum.intersectsSphere(bounds)) return
    }
    flutter(flag.geometry,performance.now()*.001)
  }
}
