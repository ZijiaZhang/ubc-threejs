import { Box3, Matrix4, Quaternion, Vector3 } from 'three/webgpu'

// Leaves out what stands completely behind buildings, hedges and hills. After the
// scene is drawn, the card compares a box around every object with the finished
// depth picture and says a few frames later which boxes showed no pixel at all.
//
// The answer is about one place of the eye. Turning the head hides and shows
// nothing, only the edge of the picture moves, so a box that lay wholly inside the
// picture stays answered. While the visitor walks, boxes are tested with a rim as
// wide as anything can come out from behind an edge until the next answer.
const EDGE=2.5        // metres to the nearest edge that hides something
const LATE=.09        // seconds until an answer is used and replaced by the next
const MOST=1400, STRIDE=8
// The boxes are compared with a picture a quarter as wide and high: hundreds of large boxes, one behind the other, took 5 to 7 ms
// at 3656 x 2268, more than half of what the scene itself did. Each of its points holds the farthest depth of the sixteen it
// stands for, and the rim of every box is counted in its points, so it hides at most what the whole picture would hide.
const SMALL=4
const shrink=`
@group(0) @binding(0) var whole:texture_depth_2d;
@vertex fn corner(@builtin(vertex_index) v:u32) -> @builtin(position) vec4f {
  return vec4f(vec2f(f32((v<<1u)&2u),f32(v&2u))*2.-1.,0.,1.);
}
@fragment fn farthest(@builtin(position) at:vec4f) -> @builtin(frag_depth) f32 {
  let first=vec2i(at.xy)*${SMALL}; let last=vec2i(textureDimensions(whole))-1;
  var d=0.;
  for (var y=0;y<${SMALL};y++) { for (var x=0;x<${SMALL};x++) { d=max(d,textureLoad(whole,min(first+vec2i(x,y),last),0)); } }
  return d;
}`
const code=`
struct View { clip:mat4x4f, eye:vec4f }
@group(0) @binding(0) var<uniform> view:View;
@group(0) @binding(1) var<storage,read> boxes:array<vec4f>;
@vertex fn main(@builtin(vertex_index) v:u32,@builtin(instance_index) i:u32) -> @builtin(position) vec4f {
  let corner=array<u32,36>(0,1,3,0,3,2, 4,6,7,4,7,5, 0,4,5,0,5,1, 2,3,7,2,7,6, 0,2,6,0,6,4, 1,5,7,1,7,3)[v];
  let sign=vec3f(f32(corner&1u),f32((corner>>1u)&1u),f32((corner>>2u)&1u))*2.-1.;
  let c=boxes[2u*i]; let h=boxes[2u*i+1u];
  return view.clip*vec4f(c.xyz+sign*h.xyz,1.);
}`

// Asked by gpu-parts.js about a square of ground with trees on it: {box, frame}. Nothing is hidden where nobody looks.
export const squares={hides:()=>false,covered:()=>false}
export function hiddenObjects(renderer,scene,camera) {
  const {device}=renderer.backend, pipeline=renderer.drawingPipeline, cull=pipeline.isCulled
  const facts=new WeakMap(), asked=[], box=new Box3(), centre=new Vector3(), half=new Vector3(), clip=new Matrix4(), corner=new Vector3()
  const lastEye=new Vector3(Infinity,0,0)
  let looking=false, measured=0, tests, free=[], frame=0, speed=0, time=0
  // An object that changed its geometry or its rows has to be asked again.
  const stamp=o=>{
    if (o.box) return 0
    if (o.isInstancedMesh) return o.geometry.id*4096+o.instanceMatrix.version*64+o.count
    const ball=o.boundingSphere
    return o.geometry.id*4096+(ball ? (o.count ?? 0)+ball.center.x*.37+ball.center.z*.73+ball.radius : 0)
  }
  function trusted(f,object) {
    if (globalThis.benchShow) return false      // bench.js
    if (!f?.hidden || f.stamp!==stamp(object)) return false
    if (f.eye.distanceToSquared(camera.position)>f.reach*f.reach) return false
    return f.whole || Math.abs(f.turn.dot(camera.quaternion))>1-1e-9
  }
  pipeline.isCulled=function(object,view) {
    if (cull.call(this,object,view)) return true
    if (!looking || view!==camera || !object.frustumCulled || !object.isMesh || object.userData.shown) return false
    const f=facts.get(object)
    if (asked.length<MOST) asked.push(object)
    if (!trusted(f,object)) return false
    return true
  }
  let round=0
  squares.hides=(square,view)=>{
    if (!looking || view!==camera) return false
    if (square.round!==round) {
      square.round=round
      if (asked.length<MOST) asked.push(square)
      square.out=trusted(facts.get(square),square)
    }
    return square.out
  }
  // For who works before the picture is drawn: was this place hidden in the last one? Asked anew in every picture.
  const places=new Set()
  squares.covered=square=>{
    places.add(square)
    return trusted(facts.get(square),square)
  }
  function setup() {
    const layout=device.createBindGroupLayout({entries:[
      {binding:0,visibility:GPUShaderStage.VERTEX,buffer:{}},{binding:1,visibility:GPUShaderStage.VERTEX,buffer:{type:'read-only-storage'}}]})
    const module=device.createShaderModule({code})
    const uniform=device.createBuffer({size:80,usage:GPUBufferUsage.UNIFORM|GPUBufferUsage.COPY_DST})
    const boxes=device.createBuffer({size:MOST*32,usage:GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_DST})
    tests={uniform,boxes,data:new Float32Array(MOST*STRIDE),view:new Float32Array(20),pipes:new Map(),layout,module,
      group:device.createBindGroup({layout,entries:[{binding:0,resource:{buffer:uniform}},{binding:1,resource:{buffer:boxes}}]}),
      set:device.createQuerySet({type:'occlusion',count:MOST}),
      resolved:device.createBuffer({size:MOST*8,usage:GPUBufferUsage.QUERY_RESOLVE|GPUBufferUsage.COPY_SRC})}
  }
  // The sides of a box that look at the eye are wound clockwise. The eye is never inside one, see below, so its other sides add nothing.
  function pipe(format) {
    if (!tests.pipes.has(format)) tests.pipes.set(format,device.createRenderPipeline({
      layout:device.createPipelineLayout({bindGroupLayouts:[tests.layout]}),vertex:{module:tests.module},primitive:{cullMode:'front'},
      depthStencil:{format,depthWriteEnabled:false,depthCompare:'less-equal'}}))
    return tests.pipes.get(format)
  }
  // The depth picture at a quarter of its size, made anew for every test.
  function smaller(encoder,texture) {
    const w=Math.ceil(texture.width/SMALL), h=Math.ceil(texture.height/SMALL)
    if (tests.of!==texture) {
      if (!tests.shrink) {
        const module=device.createShaderModule({code:shrink})
        tests.shrink=device.createRenderPipeline({layout:'auto',vertex:{module},fragment:{module,targets:[]},
          depthStencil:{format:'depth32float',depthWriteEnabled:true,depthCompare:'always'}})
      }
      if (tests.small?.width!==w || tests.small.height!==h) {
        tests.small?.destroy()
        tests.small=device.createTexture({label:'depth for hidden objects',size:[w,h],format:'depth32float',usage:GPUTextureUsage.RENDER_ATTACHMENT})
        tests.smallView=tests.small.createView()
      }
      tests.source=device.createBindGroup({layout:tests.shrink.getBindGroupLayout(0),entries:[{binding:0,resource:texture.createView({aspect:'depth-only'})}]})
      tests.of=texture
    }
    const pass=encoder.beginRenderPass({colorAttachments:[],
      depthStencilAttachment:{view:tests.smallView,depthLoadOp:'clear',depthClearValue:1,depthStoreOp:'store'}})
    pass.setPipeline(tests.shrink)
    pass.setBindGroup(0,tests.source)
    pass.draw(3)
    pass.end()
    return tests.smallView
  }
  function bounds(object) {
    if (object.box) {
      object.box.getCenter(centre)
      return object.box.getSize(half).multiplyScalar(.5)
    }
    // The rows of a batch stand far apart. three.js keeps a ball around all of them. A mesh whose shader puts its rows in
    // their places (trees, nitobe.js) has such a ball as well: its geometry alone stands at the middle of the map, and the
    // trees round the Nest were left out whenever nobody moved.
    if (object.isInstancedMesh || object.boundingSphere) {
      if (!object.boundingSphere) object.computeBoundingSphere()
      const {center,radius}=object.boundingSphere
      centre.copy(center).applyMatrix4(object.matrixWorld)
      return half.setScalar(radius*object.matrixWorld.getMaxScaleOnAxis())
    }
    const g=object.geometry
    if (!g.boundingBox) {
      const at=g.attributes.position
      if (!at?.array) return null
      // A large one takes milliseconds: one in a picture, the others are drawn untested until their turn.
      if (at.count>2000 && measured++) return null
      g.computeBoundingBox()
    }
    box.copy(g.boundingBox).applyMatrix4(object.matrixWorld)
    box.getCenter(centre)
    return box.getSize(half).multiplyScalar(.5)
  }
  function test(depth) {
    const texture=depth && renderer.backend.get(depth).texture
    if (!texture || !asked.length) return
    tests ?? setup()
    clip.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse)
    const eye=camera.position, now=performance.now(), moved=eye.distanceTo(lastEye)
    // A jump to another place leaves every old answer behind by itself.
    const pace=moved>3 ? 5 : now>time ? 1000*moved/(now-time) : moved ? 5 : 0
    speed=Math.min(8,Math.max(pace,speed*.9))
    if (speed<.02) speed=0
    time=now
    lastEye.copy(eye)
    // Ahead of the answer the eye moves by this much, and an edge EDGE away then
    // uncovers a strip as wide as this angle.
    const reach=Math.min(2,speed*LATE), rim=reach/EDGE
    // Anti-aliasing moves the picture by parts of a pixel from frame to frame, and
    // far away one step of the depth picture is metres long. Both would lose a thin
    // strip of ground at the horizon, so every box is a pixel and a half wider.
    const pixel=3*SMALL/(camera.projectionMatrix.elements[5]*texture.height), step=2/(camera.near*2**24)
    const list=[], {data}=tests
    measured=0
    for (const object of asked) {
      const size=bounds(object)
      if (!size) continue
      const {x,y,z}=half, far=centre.distanceTo(eye)+Math.hypot(x,y,z), extra=.06+(rim+pixel)*far+step*far*far
      half.addScalar(extra)
      // The eye inside the box, or a box that crosses the near plane
      const dx=Math.max(0,Math.abs(centre.x-eye.x)-half.x), dy=Math.max(0,Math.abs(centre.y-eye.y)-half.y), dz=Math.max(0,Math.abs(centre.z-eye.z)-half.z)
      if (dx*dx+dy*dy+dz*dz<.25) {
        facts.delete(object)
        continue
      }
      let whole=true, beside=15
      for (let i=0;i<8 && (whole || beside);i++) {
        const e=clip.elements, px=centre.x+(i&1?half.x:-half.x), py=centre.y+(i&2?half.y:-half.y), pz=centre.z+(i&4?half.z:-half.z)
        const w=e[3]*px+e[7]*py+e[11]*pz+e[15]
        const u=e[0]*px+e[4]*py+e[8]*pz+e[12], v=e[1]*px+e[5]*py+e[9]*pz+e[13]
        whole&&=w>.11 && Math.abs(u)<w && Math.abs(v)<w && e[2]*px+e[6]*py+e[10]*pz+e[14]<w
        beside&=(u<-w?1:0)|(u>w?2:0)|(v<-w?4:0)|(v>w?8:0)
      }
      // A box beside the picture shows no pixel either, and that says nothing about what stands in front of it.
      if (beside) {
        facts.delete(object)
        continue
      }
      const o=STRIDE*list.length
      data[o]=centre.x; data[o+1]=centre.y; data[o+2]=centre.z
      data[o+4]=half.x; data[o+5]=half.y; data[o+6]=half.z
      list.push({object,whole,stamp:stamp(object)})
    }
    if (!list.length) return
    const {view,uniform,boxes,set,resolved,group}=tests
    view.set(clip.elements)
    device.queue.writeBuffer(uniform,0,view)
    device.queue.writeBuffer(boxes,0,data,0,list.length*STRIDE)
    const encoder=device.createCommandEncoder({label:'hidden objects'}), small=smaller(encoder,texture)
    const pass=encoder.beginRenderPass({colorAttachments:[],occlusionQuerySet:set,
      depthStencilAttachment:{view:small,depthReadOnly:true}})
    pass.setViewport(0,0,texture.width/SMALL,texture.height/SMALL,0,1)
    pass.setPipeline(pipe('depth32float'))
    pass.setBindGroup(0,group)
    for (let i=0;i<list.length;i++) {
      pass.beginOcclusionQuery(i)
      pass.draw(36,1,0,i)
      pass.endOcclusionQuery()
    }
    pass.end()
    const read=free.pop() ?? device.createBuffer({size:MOST*8,usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.MAP_READ}), bytes=list.length*8
    encoder.resolveQuerySet(set,0,list.length,resolved,0)
    encoder.copyBufferToBuffer(resolved,0,read,0,bytes)
    device.queue.submit([encoder.finish()])
    const from=eye.clone(), turn=camera.quaternion.clone(), mine=++frame
    read.mapAsync(GPUMapMode.READ,0,bytes).then(()=>{
      const pixels=new BigUint64Array(read.getMappedRange(0,bytes))
      list.forEach(({object,whole,stamp},i)=>{
        const f=facts.get(object) ?? {frame:0,hidden:false,whole:false,stamp:0,eye:from,turn,reach:0}
        if (f.frame>mine) return
        f.frame=mine
        f.hidden=pixels[i]===0n
        f.whole=whole
        f.stamp=stamp
        f.eye=from
        f.turn=turn
        f.reach=reach+.001
        facts.set(object,f)
      })
      read.unmap()
      free.push(read)
    }).catch(()=>{})
  }
  return {
    // Everything drawn in between belongs to the visitor's own view or is left alone.
    look() {
      looking=true
      asked.length=0
      round++
      for (const place of places) asked.push(place)
      places.clear()
    },
    test(depth) {
      if (looking) test(depth)
      looking=false
    },
  }
}
