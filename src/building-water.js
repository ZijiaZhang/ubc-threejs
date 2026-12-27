import { BufferAttribute, BufferGeometry, Mesh } from 'three'

// These pools were exported inside the building shells as metal, glass or
// plaster. Match the exact RGBA finish and surveyed bounds at both LODs.
// UCEN and SITK each have two distinct surface heights.
export const pools = {
  //          finish       min X    min Z   max X    max Z   min Y   max Y
  VBL10093:[0x4f6e6a02, -277.43, -257.62, -245.29, -231.00, 81.604, 81.647],
  VBL10103:[0x2e4d5c01,  645.39,  268.30,  655.47,  277.99, 94.091, 94.092],
  VBL10112:[0x28494d00,  866.55,  420.47,  884.46,  429.63, 95.814, 95.816],
  VBL10249:[0x4d797a02, -273.01, -181.80, -261.16, -166.84, 84.738, 84.739],
  VBL10290:[0x496b7402,  260.70, -536.95,  270.28, -530.42, 85.328, 85.329],
  VBL10345:[0x34464100, 1416.19, 1761.61, 1423.24, 1765.54, 76.021, 76.021],
}

// marks: one byte a triangle for what openRoom takes away. They follow their
// triangles. The water belongs to neither state of the shell, so it is marked too.
export function buildingWater(g, {uid, code, origin}, opaque, material, marks) {
  const bounds=pools[uid]
  if (!bounds || !material) return
  const [key,x0,z0,x1,z1,y0,y1]=bounds
  const {position,normal,finish}=g.attributes
  const f=finish.array, ink=new DataView(f.buffer,f.byteOffset,f.byteLength)
  const [ox,oy,oz]=origin
  function surface(i) {
    if (ink.getUint32(4*i)!==key || normal.getY(i)!==1) return false
    const x=ox+position.getX(i), y=oy+position.getY(i), z=oz+position.getZ(i)
    return x>=x0-.01 && x<=x1+.01 && z>=z0-.01 && z<=z1+.01 && y>=y0-.001 && y<=y1+.001
  }
  // Keep all the original index triples for lightmap seam patches and
  // collision. Only move water outside the draw range, after clear panels.
  const ids=g.index.array, water=[]
  let write=0
  for (let i=0;i<opaque;i+=3) {
    const a=ids[i], b=ids[i+1], c=ids[i+2]
    if (surface(a) && surface(b) && surface(c)) {
      water.push(a,b,c)
    } else {
      if (write!==i) {
        ids[write]=a
        ids[write+1]=b
        ids[write+2]=c
        if (marks) marks[write/3]=marks[i/3]
      }
      write+=3
    }
  }
  if (!water.length) return
  const count=water.length, end=ids.length-count
  ids.copyWithin(write,opaque)
  ids.set(water,end)
  marks?.copyWithin(write/3,opaque/3)
  marks?.fill(1,end/3)
  g.userData.dry=end
  g.setDrawRange(0,end)
  const xyz=new Float32Array(count*3), up=new Int8Array(count*3), finishBytes=new Uint8Array(count*4)
  for (let i=0;i<count;i++) {
    const v=water[i]
    xyz[3*i]=ox+position.getX(v)
    xyz[3*i+1]=oy+position.getY(v)
    xyz[3*i+2]=oz+position.getZ(v)
    up[3*i+1]=127
    finishBytes.set([55,85,100,6],4*i)
  }
  const surfaceGeometry=new BufferGeometry()
  surfaceGeometry.setAttribute('position',new BufferAttribute(xyz,3))
  surfaceGeometry.setAttribute('normal',new BufferAttribute(up,3,true))
  surfaceGeometry.setAttribute('finish',new BufferAttribute(finishBytes,4,true))
  // The site shader works in world metres. Cover the entire 840 m skyline
  // range and cancel the parent shell's translation.
  surfaceGeometry.setAttribute('siteRange',new BufferAttribute(new Uint16Array(count).fill(512),1))
  const mesh=new Mesh(surfaceGeometry,material)
  mesh.name=code+' water'
  mesh.position.fromArray(origin).negate()
  mesh.receiveShadow=true
  mesh.matrixAutoUpdate=false
  mesh.updateMatrix()
  return mesh
}
