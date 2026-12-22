// node tools/bake-oak-distance.mjs
// Requires Chrome with WebGL 2. Serve only local project assets to the bake.
import assert from 'node:assert/strict'
import { readFile, writeFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright-core'

const root = fileURLToPath(new URL('../',import.meta.url))
const output = root+'public/mobile/trees/red-oak/crown.png'
const browser = await chromium.launch({channel:'chrome',args:['--ignore-gpu-blocklist']})
try {
  const page = await browser.newPage()
  const errors = []
  page.on('pageerror',e=>errors.push(e.message))
  page.on('console',m=>{if(m.type()==='error') errors.push(m.text())})
  await page.route('**/*',async route=>{
    const {origin,pathname} = new URL(route.request().url())
    if (origin!=='http://oak.local') return route.abort()
    if (pathname==='/') return route.fulfill({contentType:'text/html',body:`
      <link rel="icon" href="data:,">
      <script type="importmap">{"imports":{"three":"/node_modules/three/build/three.module.js"}}</script>`})
    const dir = /^\/(src|node_modules)\//.test(pathname) ? root : root+'public'
    const body = await readFile(dir+pathname).catch(()=>null)
    if (!body) return route.fulfill({status:404})
    const type = {js:'text/javascript',json:'application/json',webp:'image/webp',png:'image/png'}
    return route.fulfill({body,contentType:type[pathname.split('.').pop()] ?? 'application/octet-stream'})
  })
  await page.goto('http://oak.local/?renderer=original')
  const {png,views,triangles} = await page.evaluate(render)
  assert.deepEqual(errors,[])
  assert(triangles>340000,'Expected the full wood and leaf meshes')
  assert.equal(views.length,4)
  for (const {coverage,x0,x1,y0,y1} of views) {
    assert(coverage>.12 && coverage<.6)
    assert(x0>0 && x1<255 && y0>0 && y1<255,'Clipped silhouette')
  }
  const bytes = Buffer.from(png,'base64')
  assert.equal(bytes.readUInt32BE(16),512)
  assert.equal(bytes.readUInt32BE(20),512)
  assert.equal(bytes[25],6,'Expected RGBA PNG')
  await writeFile(output,bytes)
  console.log({triangles,views,bytes:bytes.length})
} finally {
  await browser.close()
}

async function render() {
  const T = await import('three')
  const {createMallOaks} = await import('/src/oaks.js')
  const renderer = new T.WebGLRenderer({alpha:true})
  renderer.setClearColor(0,0)
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = T.PCFShadowMap
  const camera = new T.OrthographicCamera(-6.5,6.5,6.5,-6.5,.1,40)
  // Let the desktop loader build the original meshes, including the leaf
  // anchors, expanded blades, atlas tiles and low branches' curved leaves.
  const mall = await createMallOaks(new T.Scene(),renderer,camera)
  const sites = await (await fetch('/trees/mall.json')).json()
  mall.place(new Float32Array(3*(1+Math.max(...sites.map(row=>row[0])))))
  await mall.prepareBark({x:0,z:0})
  const scene = new T.Scene()
  for (const name of ['Red oak branches 0','Red oak leaves 1']) {
    const {geometry:g,material:m} = mall.group.getObjectByName(name)
    const material = new T.MeshLambertMaterial({
      map:m.map, color:m.color, vertexColors:true, side:T.DoubleSide, alphaTest:m.alphaTest,
    })
    if (m.alphaTest) {
      // Fold the tile into UVs once so the shadow and colour passes agree.
      const {uv,leafCell} = g.attributes
      for (let i=0;i<uv.count;i++) uv.setXY(i,
        .5*(uv.getX(i)+leafCell.getX(i)),.5*(uv.getY(i)+leafCell.getY(i)))
      material.onBeforeCompile = shader=>{
        shader.fragmentShader = shader.fragmentShader.replace('#include <map_fragment>',`
          vec4 blade = texture2D(map,vMapUv,-.35);
          blade.rgb /= max(.015,blade.a);
          diffuseColor *= sRGBTransferEOTF(blade);
        `)
      }
    } else {
      // Use the mean stem flare of the mature avenue trees, without wind.
      const {position:p,color} = g.attributes
      for (let i=0;i<p.count;i++) {
        const x=p.getX(i), y=p.getY(i), z=p.getZ(i)
        const stem=(1-T.MathUtils.smoothstep(Math.hypot(x,z),.23,.65))*(1-T.MathUtils.smoothstep(y,2.6,4.3))
        const base=1-T.MathUtils.smoothstep(y,-.1,1.15)
        const spread=1+stem*(.34+.72*base)
        p.setXYZ(i,x*spread,y,z*spread)
        const shade=1-.38*base
        color.setXYZ(i,color.getX(i)*shade,color.getY(i)*shade,color.getZ(i)*shade)
      }
    }
    const mesh = new T.Mesh(g,material)
    mesh.castShadow = mesh.receiveShadow = true
    scene.add(mesh)
  }
  // A ring of neutral sky lights bakes soft internal occlusion without
  // fixing a particular sun azimuth, colour temperature or exposure.
  scene.add(new T.AmbientLight(0xffffff,.58*Math.PI))
  for (let i=0;i<7;i++) {
    const angle = i*Math.PI/3
    const light = new T.DirectionalLight(0xffffff,.27*Math.PI)
    light.target.position.set(0,5,0)
    light.position.set(i===6 ? .1 : 13*Math.sin(angle),i===6 ? 22 : 14,i===6 ? 0 : 13*Math.cos(angle))
    light.castShadow = true
    light.shadow.mapSize.set(1024,1024)
    Object.assign(light.shadow.camera,{left:-7,right:7,top:7,bottom:-7,near:1,far:30})
    light.shadow.camera.updateProjectionMatrix()
    light.shadow.bias = -.00045
    light.shadow.normalBias = .01
    light.shadow.autoUpdate = false
    light.shadow.needsUpdate = true
    scene.add(light.target,light)
  }

  const side=256, samples=6, size=side*samples
  const target = new T.WebGLRenderTarget(size,size,{colorSpace:T.SRGBColorSpace})
  const pixels = new Uint8Array(size*size*4)
  const atlas = document.createElement('canvas')
  atlas.width = atlas.height = side*2
  const ctx = atlas.getContext('2d')
  const linear = Array.from({length:256},(_,i)=>new T.Color().setRGB(i/255,0,0,T.SRGBColorSpace).r)
  const colour = new T.Color()
  const views = []
  for (let i=0;i<4;i++) {
    const angle = Math.PI*i/4
    camera.position.set(18*Math.sin(angle),5,18*Math.cos(angle))
    camera.lookAt(0,5,0)
    renderer.setRenderTarget(target)
    renderer.render(scene,camera)
    renderer.readRenderTargetPixels(target,0,0,size,size,pixels)
    if (renderer.getContext().getError()) throw Error('WebGL read failed')
    const tile = ctx.createImageData(side,side)
    let x0=side,y0=side,x1=0,y1=0,total=0
    // Resolve coverage separately from linear diffuse colour. Framebuffer
    // rows start at the bottom, the PNG and flipY=false both start at top.
    for (let y=0;y<side;y++) for (let x=0;x<side;x++) {
      let r=0,g=0,b=0,n=0
      for (let j=0;j<samples;j++) for (let k=0;k<samples;k++) {
        const p=4*((size-1-y*samples-j)*size+x*samples+k)
        if (!pixels[p+3]) continue
        r+=linear[pixels[p]]
        g+=linear[pixels[p+1]]
        b+=linear[pixels[p+2]]
        n++
      }
      if (!n) continue
      total+=n
      x0=Math.min(x0,x)
      x1=Math.max(x1,x)
      y0=Math.min(y0,y)
      y1=Math.max(y1,y)
      const dst=4*(y*side+x)
      colour.setRGB(r/n,g/n,b/n).convertLinearToSRGB()
      tile.data[dst]=255*colour.r
      tile.data[dst+1]=255*colour.g
      tile.data[dst+2]=255*colour.b
      tile.data[dst+3]=255*n/(samples*samples)
    }
    ctx.putImageData(tile,(i%2)*side,(i>>1)*side)
    views.push({angle:i*45,coverage:total/(size*size),x0,x1,y0,y1})
  }
  return {views,png:atlas.toDataURL().split(',')[1],triangles:renderer.info.render.triangles}
}
