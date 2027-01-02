import * as T from 'three'
import { unpack } from './assets.js'
import { file } from './dawn.js'
import manifest from './receivers.json' with {type:'json'}

const {width,height,charts}=manifest
const receivers=charts.map(({name,rect,corners})=>{
  const [a,b,c,d]=corners
  const xs=corners.map(p=>p[0]),zs=corners.map(p=>p[2])
  return {
    tag:name.startsWith('seat-')?5:4, rect, a,
    left:Math.min(...xs)-.002,right:Math.max(...xs)+.002,
    top:Math.min(...zs)-.002,bottom:Math.max(...zs)+.002,
    bx:b[0]-a[0],bz:b[2]-a[2],dx:d[0]-a[0],dz:d[2]-a[2],
    cx:a[0]-b[0]+c[0]-d[0],cz:a[2]-b[2]+c[2]-d[2]
  }
})

// The granite treads are tapered. Invert the sampled bilinear quad at
// each exported corner, including the shallow crown at its centre.
export function mapReceivers(g,tile) {
  // The source quads all live in the permanent, large-prop tier.
  // Fine hardware and edge details may share its height and material.
  if (tile.tier!==0) return
  const local=receivers.filter(c=>tile.left<c.right && tile.right>c.left &&
    tile.top<c.bottom && tile.bottom>c.top)
  if (!local.length) return
  const {position,normal,finish}=g.attributes
  const p=position.array
  let uv
  for (let i=0;i<position.count;i++) {
    const tag=finish.array[i*4+3]
    if ((tag!==4 && tag!==5) || normal.array[3*i+1]<120) continue
    const x=p[i*3],y=p[i*3+1],z=p[i*3+2]
    for (const c of local) {
      if (x<c.left || x>c.right || z<c.top || z>c.bottom || c.tag!==tag || Math.abs(y-c.a[1])>.003) continue
      let u=.5,v=.5
      for (let j=0;j<5;j++) {
        const ex=x-c.a[0]-u*c.bx-v*c.dx-u*v*c.cx,ez=z-c.a[2]-u*c.bz-v*c.dz-u*v*c.cz
        const ux=c.bx+v*c.cx,uz=c.bz+v*c.cz,vx=c.dx+u*c.cx,vz=c.dz+u*c.cz
        const det=ux*vz-uz*vx
        u+=(ex*vz-ez*vx)/det
        v+=(ez*ux-ex*uz)/det
      }
      if (!(u>=-.002 && v>=-.002 && u<=1.002 && v<=1.002)) continue
      uv??=new Uint16Array(position.count*3)
      const [left,top,w,h]=c.rect
      uv[i*3]=Math.round(65535*(left+w*T.MathUtils.clamp(u,0,1))/width)
      uv[i*3+1]=Math.round(65535*(top+h*T.MathUtils.clamp(v,0,1))/height)
      uv[i*3+2]=65535
      break
    }
  }
  if (uv) g.setAttribute('receiverUV',new T.BufferAttribute(uv,3,true))
}

const packet=key=>unpack(file('receivers',key)+'.bin',1)

// Only retain the shared sky channel while in walking range. Replacing the
// request token prevents a late packet from relighting a different sky.
export function receiverLight(uniforms) {
  const map=uniforms.receiverMap, active=uniforms.receiverActive
  let sky, key, request, changed=false, retry=0
  function clear() {
    request=null
    if (map.value) {
      map.value.dispose()
      map.value=null
      active.value=0
      changed=true
    }
  }
  function near(point) {
    if (!key || !point) return
    const radius=request?65:48
    if (!receivers.some(c=>Math.abs(point.x-c.a[0])<radius && Math.abs(point.z-c.a[2])<radius &&
        Math.hypot(point.x-c.a[0],point.z-c.a[2])<radius)) {
      clear()
      sky=null
      return
    }
    if (request || performance.now()<retry) return
    const task=request=Promise.all([sky??=packet('sky'),packet(key)])
    task.then(([alpha,color])=>{
      if (request!==task) return
      const n=width*height
      if (alpha.byteLength!==n || color.byteLength!==3*n) throw Error('Invalid surface lighting data size')
      const rgba=new Uint8Array(4*n), rgb=new Uint8Array(color), ao=new Uint8Array(alpha)
      for(let i=0;i<n;i++){
        rgba[4*i]=rgb[i*3]
        rgba[4*i+1]=rgb[i*3+1]
        rgba[4*i+2]=rgb[i*3+2]
        rgba[4*i+3]=ao[i]
      }
      const tex=new T.DataTexture(rgba,width,height)
      tex.minFilter=tex.magFilter=T.LinearFilter
      tex.needsUpdate=true
      map.value=tex
      active.value=1
      changed=true
    }).catch(error=>{
      if(request!==task) return
      sky=request=null
      retry=performance.now()+15000
      console.warn('Continuing to use indirect lighting probes',error)
    })
  }
  return {
    select(next,point) {
      if (next!==key) {clear();key=next;retry=0}
      near(point)
    },
    near,
    stream(point) {
      near(point)
      const dirty=changed
      changed=false
      return dirty
    }
  }
}
