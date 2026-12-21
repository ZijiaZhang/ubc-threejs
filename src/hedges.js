import * as T from 'three'
import { hedgeSwatches, leafSwatches } from './hedge-swatches.js'

// Upper finish bits are display-only. Keep the surveyed low nibble for
// collision queries, and never reclassify a face using one tinted vertex.
const body=16, blade=32
// Entire crowns, including the small rounded lobes at Piper and the
// continuous new Rose Garden loft. A small triangle here is still a shrub.
const crowns=new Set([0x425e280a,0x3a552808,0x54693608])
// These colours also occur on signs and architectural details.
function localPlant(k,x,z) {
  switch (k) {
    case 0x334c2600: return (x>-174 && x<-163 && z>-228 && z<-220) ||
                            (x>1447 && x<1480 && z>874 && z<918)
    case 0x4e683200: return x>1372 && x<1397 && z>1385 && z<1400
    case 0x425a2608: case 0x57673408: case 0x717c3a08: case 0x85864a08:
      return x>1552 && x<1560 && z>1380 && z<1390
  }
  return false
}

// Record only the supporting surfaces. A distant tile needs its leaf
// texture, but no instance matrices and no extra draw calls.
export function plantSurfaces(g) {
  const {position,finish}=g.attributes, p=position.array, f=finish.array
  const ink=new DataView(f.buffer,f.byteOffset,f.byteLength), index=g.index.array
  const swatch=i=>(ink.getUint32(i*4)&0xffffff0f)>>>0
  const patches=new Map(), crownStart=g.userData.crownStart??position.count
  for (let i=0;i<index.length;i+=3) {
    const j=index[i], k=index[i+1], l=index[i+2]
    const colour=swatch(j)
    const a=3*j,b=3*k,c=3*l
    const mass=crowns.has(colour) || j>=crownStart
    const hedge=mass||hedgeSwatches.has(colour)||localPlant(colour,p[a],p[a+2])
    const loam=colour===0x43312400 && p[a]<-171 && p[a]>-222 && p[a+2]>-309 && p[a+2]<-263
    if ((hedge || loam || leafSwatches.has(colour)) &&
         colour===swatch(k) && colour===swatch(l)) {
      let style=loam ? 48 : blade
      if (hedge) {
        const ax=p[a],ay=p[a+1],az=p[a+2]
        const ux=p[b]-ax,uy=p[b+1]-ay,uz=p[b+2]-az
        const vx=p[c]-ax,vy=p[c+1]-ay,vz=p[c+2]-az
        const nx=uy*vz-uz*vy, ny=uz*vx-ux*vz, nz=ux*vy-uy*vx
        const area=.5*Math.sqrt(nx*nx+ny*ny+nz*nz)
        if (mass || area>.0075) {
          style=body
          if (ny> -area && area>.00001) {
            const id=Math.floor((ax+(ux+vx)/3)/6)+8192*Math.floor((az+(uz+vz)/3)/6)
            let cell=patches.get(id)
            if (!cell) {
              cell={faces:[],bounds:new T.Box3(),mesh:null}
              patches.set(id,cell)
            }
            const {min,max}=cell.bounds
            min.x=Math.min(min.x,ax,p[b],p[c]); max.x=Math.max(max.x,ax,p[b],p[c])
            min.y=Math.min(min.y,ay,p[b+1],p[c+1]); max.y=Math.max(max.y,ay,p[b+1],p[c+1])
            min.z=Math.min(min.z,az,p[b+2],p[c+2]); max.z=Math.max(max.z,az,p[b+2],p[c+2])
            cell.faces.push(ax,ay,az,ux,uy,uz,vx,vy,vz,area,colour>>>8)
          }
        }
      }
      for (const v of [j,k,l]) {
        const offset=v*4+3
        if (!(f[offset]&body)) f[offset]=(f[offset]&15)|style
      }
    }
  }
  for (const cell of patches.values()) cell.faces=new Float32Array(cell.faces)
  return [...patches.values()]
}

// An elliptical folded blade, with a darker root and lighter upper ridge.
// Seven blades share one draw instance. Y points out of the clipped surface.
function shoot() {
  const positions=[],colours=[],indices=[]
  for (let i=0;i<7;i++) {
    const a=i*2.4+.58*Math.sin(i*1.77), x=Math.cos(a), z=Math.sin(a)
    const length=.047+.008*Math.sin(i*4), rise=.014+.004*i
    const width=.012+.003*Math.cos(i*5), start=i*.0017-.006
    function point(u,v,h,c) {
      const arc=u*(1.-u)
      const cross=width*(v+arc*Math.sin(a*3))
      positions.push(x*u*length-z*cross,start+u*rise+h+arc*.014+v*.003*Math.cos(a),z*u*length+x*cross)
      colours.push(c,c*.99,c*.89)
    }
    const n=positions.length/3
    point(0,0,0,.43)
    point(.42,-1,.002,.88)
    point(.74,-.84,.001,1.03)
    point(1,0,0,1.23)
    point(.74,.84,.002,1.08)
    point(.42,1,0,.86)
    point(.53,0,.004,1.14)
    for (let k=0;k<6;k++) indices.push(n+6,n+(k+1)%6,n+k)
  }
  const g=new T.BufferGeometry()
  g.setAttribute('position',new T.Float32BufferAttribute(positions,3))
  g.setAttribute('color',new T.Float32BufferAttribute(colours,3))
  g.setIndex(indices)
  g.computeVertexNormals()
  return g
}

let twig
const point=new T.Vector3(),u=new T.Vector3(),v=new T.Vector3(),n=new T.Vector3()
const up=new T.Vector3(0,1,0),transform=new T.Object3D(),tint=new T.Color()
function sprout({faces,bounds},material) {
  // Reseed on each decode so turning around or reloading never moves a leaf.
  let seed=Math.round(faces[0]*8192)^Math.imul(8192*faces[2],15731)
  const random=()=>((seed=Math.imul(seed,1664525)+1013904223|0)>>>0)/4294967296
  let area=0
  for (let i=0;i<faces.length;i+=11) area+=faces[i+9]
  // Nested masses can have hundreds of square metres of hidden faces in
  // one patch. Bound their instancing cost without altering the silhouette.
  const density=Math.min(83,1150/area)
  const count=Math.round(area*density)
  if (!count) return null
  const mesh=new T.InstancedMesh(twig??=shoot(),material,count)
  let offset=.5,total=0
  for (let i=0;i<faces.length;i+=11) {
    point.fromArray(faces,i);u.fromArray(faces,i+3);v.fromArray(faces,i+6)
    n.crossVectors(u,v).normalize()
    offset+=faces[i+9]*density
    while (offset>=1 && total<count) {
      offset--
      let s=random(),t=random()
      if (s+t>1) {s=1-s; t=1-t}
      transform.position.copy(point).addScaledVector(u,s).addScaledVector(v,t)
      transform.quaternion.setFromUnitVectors(up,n)
      transform.rotateY(random()*Math.PI*2)
      transform.rotateX(random()*.68-.34)
      const size=.64+random()*.58
      transform.scale.set(size,size*(.75+random()*.64),size*(.7+random()*.58))
      transform.updateMatrix()
      mesh.setMatrixAt(total,transform.matrix)
      tint.setHex(faces[i+10]).multiplyScalar(.67+random()*.85)
      tint.r*=.86+random()*.31
      mesh.setColorAt(total++,tint)
    }
  }
  mesh.count=total
  mesh.name='Clipped shrub shoots'
  mesh.boundingSphere=bounds.getBoundingSphere(new T.Sphere())
  mesh.boundingSphere.radius+=.1
  mesh.matrixAutoUpdate=false
  mesh.receiveShadow=true
  return mesh
}

export function updateShoots(parent,eye,material) {
  for (const cell of parent.userData.shrubs) {
    const distance=cell.bounds.distanceToPoint(eye)
    if (distance<12) {
      if (!cell.mesh && !cell.empty) {
        cell.mesh=sprout(cell,material)
        if (cell.mesh) parent.add(cell.mesh)
        else cell.empty=true
      }
      if (cell.mesh) cell.mesh.visible=true
    } else if (cell.mesh) {
      cell.mesh.visible=false
      if (distance>19) {
        parent.remove(cell.mesh)
        cell.mesh.dispose()
        cell.mesh=null
      }
    }
  }
}

export function shootMaterial() {
  const m=new T.MeshLambertMaterial({side:T.DoubleSide,vertexColors:true})
  m.onBeforeCompile=shader=>{
    shader.vertexShader=shader.vertexShader.replace('#include <begin_vertex>',`
      float d=length(instanceMatrix[3].xyz-cameraPosition);
      vec3 transformed=position*(1.-smoothstep(7.,12.,d));
    `)
    shader.fragmentShader=shader.fragmentShader.replace('#include <opaque_fragment>',`
      outgoingLight+=diffuseColor.rgb*vec3(.24,.26,.19);
      #include <opaque_fragment>
    `)
  }
  return m
}
