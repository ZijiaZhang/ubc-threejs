// Kerb stones where the roads and car parks of the campus meet lawn or a bed at the same height. fix/shared/kerbs.py finds
// the lines, model.py packs them; the stones are built here, 15 cm wide and 12 cm high, for each square of 160 m when one
// first comes within 260 m: farther off they are less than a pixel. They are no obstacle and carry nobody, one walks over
// them without a jolt.
import * as T from 'three/webgpu'

const WIDE=.15, DEEP=.10, FAR=260

export async function createKerbs(scene,street) {
  const [rows,packed]=await Promise.all([fetch('./shared/shared.json').then(r=>r.json()),fetch('./shared/shared.bin')])
  const raw=new Uint8Array(await new Response(packed.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()), total=raw.length/13
  const bytes=new Uint8Array(12*total), xyz=new Float32Array(bytes.buffer), up=raw.subarray(12*total)
  for (let k=0;k<12;k++) for (let i=0;i<total;i++) bytes[12*i+k]=raw[k*total+i]
  const squares=rows.map(row=>({row,mesh:null,center:new T.Vector3(...row.sphere),radius:row.sphere[3]}))
  const show=square=>{
    const mesh=square.mesh=Object.assign(new T.Mesh(stones(square.row,xyz,up),street),{name:'Kerbs',matrixAutoUpdate:false,receiveShadow:true,castShadow:true})
    scene.add(mesh)
  }
  return at=>{
    let made=0
    for (const square of squares) {
      const near=square.center.distanceTo(at)<square.radius+FAR
      if (near && !square.mesh && made<2) { show(square); made++ }
      if (square.mesh) square.mesh.visible=near
    }
  }
}

function stones({at,runs},xyz,up) {
  let n=0, faces=0
  for (let r=0;r<runs.length;r+=3) { n+=6*runs[r]; faces+=6*(runs[r]-1) }
  const position=new Float32Array(3*n), normal=new Int8Array(3*n), finish=new Uint8Array(4*n), index=new Uint32Array(3*faces)
  let v=0, f=0, p=at
  for (let r=0;r<runs.length;r+=3) {
    const m=runs[r], side=runs[r+1], ring=runs[r+2], X=i=>xyz[3*(p+i)], Y=i=>xyz[3*(p+i)+1], Z=i=>xyz[3*(p+i)+2]
    // No two runs have quite the same grey.
    const tone=1+.05*(((p*2654435761)>>>0)/4294967296*2-1), first=v
    // The way from corner i to the next, turned by a right angle: away from the road.
    const out=i=>{const x=X(i+1)-X(i), z=Z(i+1)-Z(i), l=Math.hypot(x,z)||1;return [z/l*side,-x/l*side]}
    for (let i=0;i<m;i++) {
      const a=out(i?i-1:ring?m-2:0), b=out(i<m-1?i:ring?0:m-2)
      let x=a[0]+b[0], z=a[1]+b[1];const l=Math.hypot(x,z)||1;x/=l;z/=l
      const w=WIDE/Math.max(x*b[0]+z*b[1],.5), top=Y(i)+up[p+i]/1000, low=Y(i)-DEEP
      for (let k=0;k<6;k++) {
        const back=k>2, flat=k===2||k===3, s=back?1:-1
        position[3*v]=X(i)+(back?x*w:0); position[3*v+1]=k===0||k===5?low:top; position[3*v+2]=Z(i)+(back?z*w:0)
        normal[3*v]=flat?0:Math.round(127*s*x); normal[3*v+1]=flat?127:0; normal[3*v+2]=flat?0:Math.round(127*s*z)
        finish[4*v]=141*tone; finish[4*v+1]=139*tone; finish[4*v+2]=134*tone
        v++
      }
      if (i<m-1) for (let k=0;k<6;k+=2) {
        const c=first+6*i+k, d=c+1, e=c+7, g=c+6
        index.set(side>0 ? [c,e,d,c,g,e] : [c,d,e,c,e,g],f); f+=6
      }
    }
    p+=m
  }
  const g=new T.BufferGeometry()
  g.setAttribute('position',new T.BufferAttribute(position,3))
  g.setAttribute('normal',new T.BufferAttribute(normal,3,true))
  g.setAttribute('finish',new T.BufferAttribute(finish,4,true))
  g.setAttribute('siteRange',new T.BufferAttribute(new Uint16Array(n).fill(512),1))
  g.setIndex(new T.BufferAttribute(index,1))
  g.computeBoundingSphere()
  return g
}
