// Trees round the student Nest, local trial: own kinds, heights and crowns after the laser survey of 2023.
// The timber seats of the three terraces before it: slats along the edges, sizes estimated by eye.
import * as T from 'three/webgpu'
import { attribute, float, fract, hash, instanceIndex, mix, positionGeometry, sin, smoothstep, varying, vec2, vec3 } from 'three/tsl'
import { plants } from './nitobe.js'
import { zone } from './nitobe-area.js'
import { walking } from './arrival.js'

function slats(scene,lines) {
  const at=(line,s)=>{                            // a place s metres along a line and its direction
    for (let i=1;i<line.length;i++) {
      const [a,b]=[line[i-1],line[i]], l=Math.hypot(b[0]-a[0],b[1]-a[1])
      if (s<=l || i===line.length-1) { const f=s/l;return [a[0]+(b[0]-a[0])*f,a[2]+(b[2]-a[2])*f,a[1]+(b[1]-a[1])*f,(b[0]-a[0])/l,(b[1]-a[1])/l] }
      s-=l
    }
  }
  const out=[], stops=[], along=(line,z)=>{let s=0;for(let i=1;i<line.length;i++){const l=Math.hypot(line[i][0]-line[i-1][0],line[i][1]-line[i-1][1]);if(line[i][1]>=z)return s+l*(z-line[i-1][1])/(line[i][1]-line[i-1][1]);s+=l}return s}
  for (const [line,from,to,end] of [[lines.first,19.7,27.3,50],[lines.second,24.6,36.2,43],[lines.third,20.0,26.8,36.4]]) {
    const a=along(line,from), b=along(line,to)
    for (let s=a;s<b;s+=.104) out.push(at(line,s))
    for (let s=b+.7;s<along(line,end);s+=1.25) stops.push(at(line,s))
  }
  const wood=new T.MeshStandardNodeMaterial({roughness:.88}), q=positionGeometry, seed=hash(instanceIndex.add(7)), other=hash(instanceIndex.add(911))
  const grain=sin(q.x.mul(190).add(seed.mul(40),sin(q.z.mul(9).add(seed.mul(20))).mul(1.6))).mul(.5).add(.5), blot=sin(q.z.mul(7).add(seed.mul(60))).mul(.5).add(.5)
  wood.colorNode=mix(vec3(.105,.090,.074),vec3(.215,.190,.160),seed.mul(.7).add(other.mul(.3))).mul(grain.mul(.22).add(.80),blot.mul(.14).add(.90))
  const board=new T.BoxGeometry(.082,.07,.5), m=new T.Matrix4()
  const seats=new T.InstancedMesh(board,wood,out.length)
  out.forEach(([x,y,z,dx,dz],i)=>{const nx=dz>0?dz:-dz, nz=dz>0?-dx:dx, k=(Math.sin(i*12.9898)*43758.5453)%1*.004;seats.setMatrixAt(i,m.set(-dx,0,nx,x+nx*.22, 0,1,0,y+.036+k, -dz,0,nz,z+nz*.22, 0,0,0,1))})
  const metal=new T.MeshStandardNodeMaterial({color:0x4a4744,roughness:.6,metalness:.5}), tabs=new T.InstancedMesh(new T.BoxGeometry(.02,.022,.34),metal,stops.length)
  stops.forEach(([x,y,z,dx,dz],i)=>{const nx=dz>0?dz:-dz, nz=dz>0?-dx:dx;tabs.setMatrixAt(i,m.set(-dx,0,nx,x+nx*.17, 0,1,0,y+.010, -dz,0,nz,z+nz*.17, 0,0,0,1))})
  for (const o of [seats,tabs]) { o.castShadow=o.receiveShadow=true;o.name='Nest terrace seats';o.computeBoundingSphere();scene.add(o) }
}

// The old trees stood on a grey disc, with root cones and ivy that come with the street tiles: leave those out.
const seen=new WeakSet()
function thin(scene,trunks) {
  scene.traverse(o=>{
    if (!o.isMesh || seen.has(o)) return
    // What is no street tile is asked by its name once: for every mesh of the campus each .7 s it was 10 ms on a phone.
    if (!(zone?/^\.\/props\/-?\d_/:/^\.\/props\/[12]_/).test(o.name)) {if (o.name) seen.add(o);return}
    if (!o.geometry.index || !o.geometry.attributes.finish) return
    seen.add(o)
    if (!o.geometry.boundingBox) o.geometry.computeBoundingBox()
    const b=o.geometry.boundingBox, near=trunks.filter(([x,z])=>x>b.min.x-3&&x<b.max.x+3&&z>b.min.z-3&&z<b.max.z+3)
    if (!near.length) return
    jobs.push({o,near,i:0,n:0})
  })
}
// A tile has up to a hundred thousand triangles: two milliseconds of them in each picture, all at once behind a loading screen.
const jobs=[]
function trim(until) {
  while (jobs.length) {
    const job=jobs[0], {o,near}=job, {position:P,finish:F}=o.geometry.attributes, a=o.geometry.index?.array
    if (!a || !P?.array || !F?.array) {jobs.shift();continue}
    // only corners move: the baked light goes by the order of the triangles
    for (let i=job.i;i<a.length;i+=3) {
      if (i%6144===0 && i>job.i && performance.now()>until) {job.i=i;return}
      const v=a[i], r=F.array[F.itemSize*v], g=F.array[F.itemSize*v+1]
      if (!(r===176&&g===176 || r===90&&g===95)) continue
      const x=P.getX(v), z=P.getZ(v)
      if (near.some(([p,q])=>(x-p)**2+(z-q)**2<6.8)) { job.n++;for (let j=0;j<3;j++) { const v=a[i+j];if (P.getY(v)>40) P.setXYZ(v,x,30,z) } }
    }
    if (job.n) P.needsUpdate=true
    jobs.shift()
  }
}

export async function createNest(scene,camera,trees) {
  const trunks=[], [update]=await Promise.all([plants(scene,camera,trunks,'./nest/',zone?['plants.json','../zone/plants.json']:['plants.json']),
    fetch('./nest/terraces.json').then(r=>r.ok?r.json():null).then(l=>l&&slats(scene,l))])
  const others=trees.also
  const cells=new Map(), cell=(x,z)=>Math.floor(x/4)*4096+Math.floor(z/4)
  for (const t of trunks) for (const dx of [-1,1]) for (const dz of [-1,1]) { const k=cell(t[0]+dx,t[1]+dz), c=cells.get(k);if (!c) cells.set(k,[t]);else if (!c.includes(t)) c.push(t) }
  trees.also=(x,z)=>others?.(x,z)||!!cells.get(cell(x,z))?.some(([a,b,r])=>(x-a)**2+(z-b)**2<r)
  let next=0
  const move=at=>{
    const now=performance.now()
    if (now>next) { next=now+700; if (zone||at.x>50&&at.x<480&&at.z>-220&&at.z<270) thin(scene,trunks) }
    if (jobs.length) trim(walking() ? now+2 : Infinity)
    return update(at)
  }
  move.settled=update.settled
  return move
}
