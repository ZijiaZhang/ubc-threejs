// Paving whose stones are one flat face each: the part that tools/campus/fewer
// adds to a street tile, and the joints that both drawing paths draw from it.
//   node tools/paving-joints-test.mjs
import assert from 'node:assert/strict'
import { once } from 'node:events'
import { createServer } from 'node:http'
import { chromium } from 'playwright-core'
import { BufferAttribute, BufferGeometry } from 'three'
import { createServer as createViteServer } from 'vite'
import { restoreOwnedTile, restoreTile, tileExtra } from '../src/tile-codec.js'
import { roundCrowns } from '../src/round-crowns.js'
import { jointShapes, jointStart } from '../src/joints.js'

// A tile of two flat faces, as its decoded bytes in delta planes.
function tile(extra) {
  const n=8, count=12, body=8+19*n+2*count, out=new Uint8Array(extra ? body+20+8*4 : body)
  const head=new DataView(out.buffer)
  head.setUint32(0,n,true)
  head.setUint32(4,count,true)
  let last=0
  for (let i=0;i<n;i++) {
    const x=8192*(i%4)+100*i, d=x-last
    out[8+i]=2*d^(d>>31)
    out[8+n+i]=(2*d^(d>>31))>>8
    out[8+2*n+i]=(2*d^(d>>31))>>16
    last=x
  }
  for (let i=0,prev=0;i<count;i++) {
    const v=[0,1,2,0,2,3,4,5,6,4,6,7][i], d=v-prev
    out[8+19*n+i]=2*d^(d>>31)
    prev=v
  }
  if (extra) {
    ;[0x544e494a,4,4,0xabc,2].forEach((v,i)=>head.setUint32(body+4*i,v,true))
    for (let c=0;c<4;c++) for (let i=0,prev=0;i<4;i++) {
      const v=extra[i][c], d=v-prev & 65535
      out[body+20+2*c*4+i]=d
      out[body+20+2*c*4+4+i]=d>>8
      prev=v
    }
  }
  return out.buffer
}
const distances=[[32768,100,7,1],[33000,65535,0,2],[1,2,3,4],[50000,40000,30000,20000]]
for (const read of [restoreTile,restoreOwnedTile]) {
  assert.equal(tileExtra(read(tile())),null)
  const extra=tileExtra(read(tile(distances)))
  assert.deepEqual([...extra.edges],distances.flat())
  assert.equal(extra.first,4)
  assert.deepEqual(extra.light,{name:'00000abc',files:2})
}

// The distances follow their corners when others are left out.
{
  const g=new BufferGeometry()
  g.setAttribute('position',new BufferAttribute(new Float32Array(24),3))
  g.setAttribute('normal',new BufferAttribute(new Int8Array(24),3,true))
  g.setAttribute('finish',new BufferAttribute(new Uint8Array(32),4,true))
  g.setIndex([0,1,2,4,5,7])
  g.userData.joints={first:4,edges:Uint16Array.from(distances.flat()),light:null}
  roundCrowns(g,null,true)
  assert.equal(g.userData.joints.first,3)
  assert.deepEqual([...g.userData.joints.edges],[...distances[0],...distances[1],...distances[3]])
}

const vite=await createViteServer({
  appType:'custom',cacheDir:'test-results/vite',server:{middlewareMode:true,hmr:false,host:'127.0.0.1'},
  optimizeDeps:{include:['three','three/webgpu','three/tsl']},
  plugins:[{name:'joints-test',resolveId:id=>/^\/test-(three|gpu|tsl)\.js$/.test(id)?id:null,
    load:id=>({'/test-three.js':"export * from 'three'",'/test-gpu.js':"export * from 'three/webgpu'",'/test-tsl.js':"export * from 'three/tsl'"})[id]}],
})
const server=createServer((req,res)=>{
  if (req.url.split('?')[0]!=='/') return vite.middlewares(req,res)
  res.writeHead(200,{'Content-Type':'text/html'})
  res.end('<!doctype html><link rel="icon" href="data:,">')
})
let browser
try {
  server.listen(0,'127.0.0.1')
  await once(server,'listening')
  browser=await chromium.launch({channel:'chrome',args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']})
  const page=await browser.newPage(), errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('console',m=>{ if (m.type()==='error') errors.push(m.text().slice(0,400)) })
  await page.goto('http://127.0.0.1:'+server.address().port+'/')
  // One stone of .2 by .4 m with the joint around it, seen in both paths: red the
  // share of open joint, green what is left of the sky, blue the tilt along x.
  const seen=await page.evaluate(async start=>{
    const [T,G,S,{drawnJoints,jointLanes,jointShade},{jointLanes:lanes,jointShader}]=await Promise.all([
      import('/test-three.js'),import('/test-gpu.js'),import('/test-tsl.js'),import('/src/gpu-joints.js'),import('/src/paver-finish.js')])
    const size=256, W=.2, H=.4
    function stone(kind,start) {
      const g=new T.BufferGeometry(), at=[[0,0],[W,0],[W,H],[0,H]]
      g.setAttribute('position',new T.BufferAttribute(Float32Array.from(at.flatMap(([x,z])=>[x-W/2,0,H/2-z])),3))
      g.setAttribute('normal',new T.BufferAttribute(Float32Array.from(at.flatMap(()=>[0,1,0])),3))
      const bits=[1,2,4,8].map(b=>kind&b ? 32768 : 0)
      const edge=Uint16Array.from(at.flatMap(([x,z])=>[x,W-x,z,H-z].map((d,i)=>Math.round((d+(kind ? start : 0))*10000)+bits[i])))
      g.setIndex([0,1,2,0,2,3])
      return [g,edge]
    }
    const pixels=draw=>{
      const canvas=document.createElement('canvas'), context=canvas.getContext('2d')
      canvas.width=canvas.height=size
      context.drawImage(draw,0,0)
      return context.getImageData(0,0,size,size).data
    }
    const old=new T.WebGLRenderer({preserveDrawingBuffer:true,antialias:false})
    const gpu=new G.WebGPURenderer({forceWebGL:true,antialias:false})
    await gpu.init()
    for (const r of [old,gpu]) { r.setSize(size,size,false); r.outputColorSpace=T.LinearSRGBColorSpace }
    const classic=new T.ShaderMaterial({
      vertexShader:'attribute vec4 paverEdge; varying vec4 d, s; varying vec3 p;'+lanes+
        'void main() { jointLanes(paverEdge,d,s); p=position; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }',
      fragmentShader:'varying vec4 d, s; varying vec3 p;'+jointShader+
        'void main() { vec3 tone; vec4 j=s.x>0. ? drawnJoint(p,d,s,vec3(0.,1.,0.),normalize(vec3(.8,.15,.5)),tone) : vec4(0.); gl_FragColor=vec4(j.w,jointShade*.5,j.x*.25+.5,1.); }'})
    const node=new G.MeshBasicNodeMaterial(), joints=jointLanes(), joint=drawnJoints(joints,S.vec3(0,1,0),S.vec3(.8,.15,.5).normalize()).toVar()
    node.fragmentNode=S.vec4(joint.w,jointShade.mul(.5),joint.x.mul(.25).add(.5),1)
    const out=[]
    for (const kind of [0,1,4,5,8,10,12]) for (const [height,back] of [[.45,0],[2,0],[9,0],[.5,.5],[2,3]]) {
      const camera=new T.PerspectiveCamera(50,1,.05,50)
      camera.position.set(back*.6,height,back)
      // Askew, so that a joint meets the pixels in every phase.
      if (!back) camera.up.set(.4,0,-1).normalize()
      camera.lookAt(0,0,0)
      const row=[]
      for (const [r,m] of [[old,classic],[gpu,node]]) {
        const [g,edge]=stone(kind,start)
        g.setAttribute('paverEdge',new T.BufferAttribute(edge,4,r===gpu))
        const scene=new T.Scene()
        scene.add(new T.Mesh(g,m))
        r.setClearColor(0x000000,0)
        r.render(scene,camera)
        row.push(pixels(r.domElement))
      }
      let open=0, covered=0, apart=0
      for (let i=0;i<4*size*size;i+=4) {
        if (row[0][i+3]<255 || row[1][i+3]<255) continue
        covered++
        open+=row[0][i]/255
        // The shade in it differs, see joints.js.
        for (const c of [0,2]) apart=Math.max(apart,Math.abs(row[0][i+c]-row[1][i+c]))
      }
      out.push({kind,height,back,covered,open:open/covered,apart})
    }
    return out
  },jointStart)
  assert.deepEqual(errors,[])
  for (const {kind,height,back,covered,open,apart} of seen) {
    const what=`kind ${kind} from ${height} m`
    assert(covered>20,what)
    assert(apart<=3,`${what}: the two paths differ by ${apart}`)
    if (!kind) { assert.equal(open,0,what); continue }
    if (back) continue
    // Straight from above the joint takes the same share of the picture from any height.
    const [half,run]=jointShapes[kind-1], gap=2*(half-run)
    const share=1-(1-gap/.2)*(1-gap/.4)
    assert(Math.abs(open-share)<.25*share+.004,`${what}: ${open.toFixed(4)} of the picture is joint, not ${share.toFixed(4)}`)
  }
  console.log('Paving joints: tile part, moved corners and',seen.length,'views in both drawing paths')
} finally {
  await browser?.close()
  server.close()
  await vite.close()
}
