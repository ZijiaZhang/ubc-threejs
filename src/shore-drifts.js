// Sand that the wind and the walkers have banked against the driftwood. It is
// made on the spot from the ground beneath and drawn with the ground's own
// material, so that it cannot be told from the beach.
import * as T from 'three'

const CELL=4, STEP=.55, ACROSS=5
const KEYS=[['finish',2,false],['shore',4,true],['bakedLight',4,true],['shade',4,true]]

const hash=n=>{const v=Math.sin(n*127.1+311.7)*43758.5453;return v-Math.floor(v)}
function noise(x) {
  const i=Math.floor(x), t=x-i, s=t*t*(3-2*t)
  return hash(i)*(1-s)+hash(i+1)*s
}
const smooth=(a,b,x)=>{const t=Math.max(0,Math.min(1,(x-a)/(b-a)));return t*t*(3-2*t)}

// Triangles of one drawn tile of the ground in squares of four metres.
const books=new WeakMap()
function book(geometry) {
  let b=books.get(geometry)
  if (b) return b
  const p=geometry.attributes.position.array, index=geometry.index.array, map=new Map()
  for (let t=0;t<index.length;t+=3) {
    const a=3*index[t], q=3*index[t+1], c=3*index[t+2]
    const i0=Math.floor(Math.min(p[a],p[q],p[c])/CELL), i1=Math.floor(Math.max(p[a],p[q],p[c])/CELL)
    const j0=Math.floor(Math.min(p[a+2],p[q+2],p[c+2])/CELL), j1=Math.floor(Math.max(p[a+2],p[q+2],p[c+2])/CELL)
    for (let j=j0;j<=j1;j++) for (let i=i0;i<=i1;i++) {
      const key=i*65536+j, list=map.get(key)
      if (list) list.push(t)
      else map.set(key,[t])
    }
  }
  books.set(geometry,b={p,index,map})
  return b
}
// Fills out={y,a,b,c,wa,wb,wc,geometry} with the triangle under a point.
function under(tiles,x,z,out) {
  for (const tile of tiles) {
    if (x<tile.x0 || x>tile.x1 || z<tile.z0 || z>tile.z1) continue
    const geometry=tile.mesh[0].geometry, {p,index,map}=book(geometry)
    for (const t of map.get(Math.floor(x/CELL)*65536+Math.floor(z/CELL)) ?? []) {
      const a=3*index[t], b=3*index[t+1], c=3*index[t+2]
      const ux=p[b]-p[a], uz=p[b+2]-p[a+2], vx=p[c]-p[a], vz=p[c+2]-p[a+2], det=ux*vz-vx*uz
      if (Math.abs(det)<1e-9) continue
      const dx=x-p[a], dz=z-p[a+2], wb=(dx*vz-dz*vx)/det, wc=(dz*ux-dx*uz)/det, wa=1-wb-wc
      if (wa<-1e-4 || wb<-1e-4 || wc<-1e-4) continue
      out.y=p[a+1]*wa+p[b+1]*wb+p[c+1]*wc
      out.a=a/3; out.b=b/3; out.c=c/3
      out.wa=wa; out.wb=wb; out.wc=wc
      out.geometry=geometry
      return true
    }
  }
  return false
}

// parts: id -> [[x,y,z,r] ...], the trunk of a model at eleven stations.
export function sandDrifts(scene,ctx,trunks) {
  const reach=ctx.mobile ? 9 : 30
  let mesh=null, stale=true, at=null, again=0
  const m=new Float32Array(16), spot={}

  function build(rows,ids,{x,z}) {
    const ground=ctx.ground.shore
    if (!ground?.tiles) return true
    const tiles=[...ground.tiles.values()].filter(t=>Math.hypot(Math.max(0,t.x0-x,x-t.x1),Math.max(0,t.z0-z,z-t.z1))<reach+8)
    if (!tiles.length) return true
    if (tiles.some(t=>!t.mesh[0])) return false
    const position=[], normal=[], index=[], data=KEYS.map(()=>[])
    let material=tiles[0].mesh[0].material
    for (const i of ids) {
      const trunk=trunks.get(rows.part[i])
      if (!trunk) continue
      ctx.codec.rowMatrix(rows,i,m)
      const point=k=>{
        const [px,py,pz]=trunk[k]
        return [m[0]*px+m[4]*py+m[8]*pz+m[12],m[1]*px+m[5]*py+m[9]*pz+m[13],m[2]*px+m[6]*py+m[10]*pz+m[14]]
      }
      const thick=(Math.hypot(m[4],m[5],m[6])+Math.hypot(m[8],m[9],m[10]))/2
      const line=trunk.map((_,k)=>[...point(k),trunk[k][3]*thick])
      const first=line[0], last=line[10], length=Math.hypot(last[0]-first[0],last[2]-first[2])
      const n=Math.max(4,Math.ceil(length/STEP)), dx=(last[0]-first[0])/length, dz=(last[2]-first[2])/length, seed=i*7.31
      for (const side of [-1,1]) {
        // One side has caught more than the other.
        const share=.35+.65*hash(seed+side), start=position.length/3
        let good=0
        const rings=[]
        for (let s=0;s<=n;s++) {
          const f=s/n*10, k=Math.min(9,Math.floor(f)), t=f-k, q=line[k].map((v,c)=>v*(1-t)+line[k+1][c]*t), [cx,cy,cz,r]=q
          let high=0, g=0
          if (under(tiles,cx,cz,spot)) {
            g=spot.y
            const low=cy-r-g, fall=1-smooth(-.02,.10,low)      // nothing lies against wood that hangs above the sand
            high=share*r*(.22+1.05*noise(s*STEP*.42+seed+side*19)**1.4)*fall*smooth(0,1.1,s*length/n)*smooth(0,1.1,length-s*length/n)
            high=Math.min(high,Math.max(0,cy+.45*r-g))
          }
          if (high>.012) good++
          const wide=high*(3.2+2.6*noise(s*STEP*.7+seed*3+side))+.10
          const rise=Math.max(-1,Math.min(1,(g+high-cy)/r)), wall=r*Math.sqrt(1-rise*rise)
          rings.push([cx,cz,wall,high,wide])
        }
        if (good<3) continue
        for (const [cx,cz,wall,high,wide] of rings) {
          for (let c=0;c<ACROSS;c++) {
            const away=c===0 ? wall-.10 : wall+wide*[0,0,.26,.58,1][c]
            const px=cx-dz*side*away, pz=cz+dx*side*away
            if (!under(tiles,px,pz,spot)) {spot.y=-9;spot.geometry=null}
            position.push(px,spot.y+(high>.012 ? high*[1.12,1,.52,.17,0][c] : 0)-(c===4 || high<=.012 ? .025 : 0),pz)
            normal.push(0,1,0)
            KEYS.forEach(([key,size],d)=>{
              const from=spot.geometry?.attributes[key]?.array
              for (let e=0;e<size;e++) data[d].push(!from ? 0 : key==='finish' && e===0 ? from[size*spot.a] :
                Math.round(from[size*spot.a+e]*spot.wa+from[size*spot.b+e]*spot.wb+from[size*spot.c+e]*spot.wc))
            })
          }
        }
        for (let s=0;s<n;s++) for (let c=0;c<ACROSS-1;c++) {
          if (rings[s][3]<=.012 && rings[s+1][3]<=.012) continue
          const a=start+s*ACROSS+c, b=a+ACROSS
          const four=[a,a+1,b,b+1]
          // Only the beach itself: trails and stones keep their ground.
          if (four.some(v=>data[0][2*v]!==9 || position[3*v+1]<-5)) continue
          const [u,v,w]=[a,b,a+1].map(q=>3*q), P=position
          const up=(P[v+2]-P[u+2])*(P[w]-P[u])-(P[v]-P[u])*(P[w+2]-P[u+2])
          if (up>0) index.push(a,b,a+1,a+1,b,b+1)
          else index.push(a,a+1,b,a+1,b+1,b)
        }
      }
    }
    if (mesh) {scene.remove(mesh);mesh.geometry.dispose();mesh=null}
    if (!index.length) return true
    const g=new T.BufferGeometry()
    g.setAttribute('position',new T.Float32BufferAttribute(position,3))
    g.setAttribute('normal',new T.Float32BufferAttribute(normal,3))
    g.setIndex(index)
    g.computeVertexNormals()
    // The foot of the bank lies like the beach, so that no crease shows there.
    const up=g.attributes.normal.array, packed=new Int8Array(up.length)
    for (let v=0;v<up.length;v++) packed[v]=Math.round(127*up[v])
    g.setAttribute('normal',new T.BufferAttribute(packed,3,true))
    KEYS.forEach(([key,size,normalised],d)=>g.setAttribute(key,new T.BufferAttribute(Uint8Array.from(data[d]),size,normalised)))
    mesh=new T.Mesh(g,material)
    mesh.name='Sand against the driftwood'
    mesh.receiveShadow=true
    mesh.matrixAutoUpdate=false
    scene.add(mesh)
    return true
  }
  return {
    get mesh() { return mesh },
    refresh() { stale=true },
    // Every few metres, or when the ground beneath has just come.
    stream(rows,ids,camera) {
      const {x,z}=camera.position, now=performance.now()
      if (!stale && at && Math.hypot(x-at.x,z-at.z)<(ctx.mobile ? 2 : 5)) return
      if (now<again) return
      const near=[]
      for (const i of ids) if (trunks.has(rows.part[i]) && Math.hypot(rows.x[i]-x,rows.z[i]-z)<reach+6) near.push(i)
      at={x,z}
      stale=!build(rows,near,at)
      again=stale ? now+400 : 0
    },
  }
}
