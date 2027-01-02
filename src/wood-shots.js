// Takes the far pictures of the trees of the woods from the campus trees themselves, for thin/woodsheet.py. Only with ?inspect=1.
import * as T from 'three/webgpu'
import { attribute, vec3, vec4 } from 'three/tsl'
const SIDES=4, MANY=16, FAR=205
export async function shoot({renderer,camera,gatherings,known,pool}) {
  const out={}, scene=new T.Scene(), lens=new T.OrthographicCamera(-1,1,1,-1,1,200), old=camera.position.clone(), clear=renderer.getClearColor(new T.Color()).clone(), alpha=renderer.getClearAlpha()
  const skins=new Map()
  const skin=(m,pass)=>{
    const key=m.uuid+pass
    if (!skins.has(key)) {
      const b=new T.MeshBasicNodeMaterial({side:T.DoubleSide,alphaTest:.36}), leaf=!m.isMeshStandardNodeMaterial
      const at=m.positionNode, a=m.colorNode.a, shade=attribute('color','vec4').x.mul(255/200)
      b.positionNode=m.castShadowPositionNode??at
      b.fog=false;b.toneMapped=false
      b.colorNode=pass?vec4(m.normalNode?m.normalNode.mul(.5).add(.5).xy:vec3(.5,.5,0).xy,leaf?shade.min(1):.35,a):vec4(m.colorNode.rgb,a)
      skins.set(key,b)
    }
    return skins.get(key)
  }
  renderer.setClearColor(0x000000,0)
  for (const [kind,{plants,free,height:H,radius:R}] of pool.kinds) {
    const q=free[0], keep=q.row.slice()
    q.row.splice(0,28,0,0,0,1,1,0,1,1,1,.5,1,0,0,0,1,1,0,0,0,0,1,0,keep[22],0,1,1,1,1e5)
    pool.write(q);pool.send()
    camera.position.set(FAR,0,0)
    const draws=[]
    for (const of of gatherings) {
      const e=of.entries.filter(e=>e.plants===plants&&e.count&&e.level===3)[0]
      if (!e) continue
      of.who.image.data[0]=plants.first+q.index+e.level*32768
      of.who.needsUpdate=true
      const g=new T.BufferGeometry()
      for (const k in of.mesh.geometry.attributes) g.setAttribute(k,of.mesh.geometry.attributes[k])
      g.setIndex(of.mesh.geometry.index)
      g.setDrawRange(e.start,e.count)
      g.boundingSphere=new T.Sphere(new T.Vector3(),1e6)
      const mesh=new T.Mesh(g,of.mesh.material)
      mesh.frustumCulled=false
      draws.push([mesh,of.mesh.material,e.count/3,e.level])
    }
    scene.clear()
    for (const [mesh] of draws) scene.add(mesh)
    const take=async(box,w,h,side,pass,many)=>{
      const target=new T.RenderTarget(w,h,{type:T.FloatType,format:T.RGBAFormat,depthBuffer:true}), sum=new Float32Array(4*w*h), a=side*Math.PI/SIDES
      for (const [mesh,m] of draws) mesh.material=skin(m,pass)
      Object.assign(lens,{left:-box.half,right:box.half,bottom:box.low,top:box.top})
      lens.position.set(Math.sin(a)*90,0,Math.cos(a)*90)
      lens.lookAt(0,0,0)
      for (let i=0;i<many;i++) {
        const u=(i*.7549+.5)%1-.5, v=(i*.5698+.5)%1-.5
        if (many>1) lens.setViewOffset(w,h,u,v,w,h); else lens.clearViewOffset()
        lens.updateProjectionMatrix();lens.updateMatrixWorld()
        renderer.setRenderTarget(target)
        renderer.clear()
        renderer.render(scene,lens)
        const px=await renderer.readRenderTargetPixelsAsync(target,0,0,w,h)
        for (let j=0;j<4*w*h;j+=4) if (px[j+3]>.3) {sum[j]+=px[j];sum[j+1]+=px[j+1];sum[j+2]+=px[j+2];sum[j+3]++}
      }
      renderer.setRenderTarget(null)
      target.dispose()
      const all=new Uint8Array(4*w*h)
      for (let j=0;j<4*w*h;j+=4) {const n=sum[j+3];if (!n) continue
        for (let c=0;c<3;c++) {const v=Math.min(1,Math.max(0,sum[j+c]/n));all[j+c]=255*(pass?v:v<.0031308?12.92*v:1.055*v**(1/2.4)-.055)+.5}
        all[j+3]=255*n/many+.5}
      return all
    }
    // First in a wide box, to find how wide and high the tree is from all sides.
    const wide={half:1.9*R,low:-.04*H,top:1.2*H}, W=128, V=256;let half=0, low=V, top=0
    for (let s=0;s<SIDES;s++) {const a=await take(wide,W,V,s,0,1);for (let j=0;j<V;j++) for (let i=0;i<W;i++) if (a[4*(j*W+i)+3]) {half=Math.max(half,Math.abs(i+.5-W/2)+1.5);low=Math.min(low,j);top=Math.max(top,j)}}
    const box={half:half/(W/2)*wide.half,low:0,top:0}, y=j=>wide.top-(wide.top-wide.low)*j/V
    box.top=y(low-1.5);box.low=Math.max(wide.low,y(top+2))
    const h=H>12?512:256, w=Math.max(64,Math.min(h===512?384:256,32*Math.round(h*2*box.half/(box.top-box.low)/32))), sheets=[]
    for (let s=0;s<SIDES;s++) for (const pass of [0,1]) sheets.push(await take(box,w,h,s,pass,MANY))
    let text='';const bytes=new Uint8Array(sheets.length*4*w*h);sheets.forEach((a,i)=>bytes.set(a,i*4*w*h))
    for (let i=0;i<bytes.length;i+=32768) text+=String.fromCharCode(...bytes.subarray(i,i+32768))
    out[kind]={height:H,radius:R,...box,w,h,forms:draws.map(d=>[d[2],d[3]]),data:btoa(text)}
    q.row.splice(0,28,...keep)
    pool.write(q);pool.send()
  }
  camera.position.copy(old)
  renderer.setClearColor(clear,alpha)
  return out
}
