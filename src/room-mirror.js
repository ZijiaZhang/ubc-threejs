import * as T from 'three'
import { FullScreenQuad } from 'three/addons/postprocessing/Pass.js'
import { renderCapture } from './atlas-light.js'
import { skinRows } from './room-skins.js'
import { roomViewShader } from './room-views.js'
import { reflectCamera, cropCamera, clipCamera } from './mirror-camera.js'
import { dress } from './kinds.js'

// A polished floor under the visitor mirrors the room itself: the columns, the
// windows and the lamps start at the foot of each object and get softer with
// their height, as the light of a rough surface does. The room and its building
// are drawn once more from below the floor, in front of the panorama, which has
// the campus outside the windows. That picture is then blurred, first across
// and then along the view, where the lobe of a rough surface is much longer.
// Everything else that shines keeps the panoramas of room-views.js.

// Objects that the mirror draws
export const MIRROR=5
// Smoother than this, and level within a deck of the walk
const SMOOTH=.35, CELL=2, REACH=60
// The mirror is a wide strip, half as fine as the picture
export const TAPS=[9,21]
const MARGIN=.16
function mirrorSize({width,height}) {
  const k=Math.min(1,1600/width)*.5
  return [Math.round(width*k/8)*8,Math.round(height*k*.62/8)*8]
}

// The level floors of a room that are smooth enough, by height, in squares.
export function smoothFloors(index,meshes) {
  const {kinds}=index.walk, rows=skinRows(kinds,index.code), rough=code=>rows[rows.length/kinds.length*(code&31)+1].y
  const decks=[0,...index.walk.decks.filter(([,,[a,b]])=>!a && !b).map(d=>d[1])]
  const heights=new Map()
  for (const {index:tri,attributes:{position:{array:p},normal,grain}} of meshes) {
    // The casters of a phone have neither.
    if (!grain) continue
    const n=normal.array
    for (let i=0;i<tri.count;i+=3) {
      const [a,b,c]=[tri.array[i],tri.array[i+1],tri.array[i+2]], y=p[3*a+1]
      if (n[3*a+1]<125 || n[3*b+1]<125 || Math.abs(p[3*b+1]-y)>.004 || Math.abs(p[3*c+1]-y)>.004) continue
      if (rough(grain.array[4*a])>SMOOTH || !decks.some(d=>Math.abs(d-y)<.03)) continue
      const key=Math.round(y*100)
      if (!heights.has(key)) heights.set(key,{sum:0,area:0,rough:0,cells:new Map()})
      const row=heights.get(key), x=[p[3*a],p[3*b],p[3*c]], z=[p[3*a+2],p[3*b+2],p[3*c+2]]
      const cross=(u,v,s,t,q,r)=>(s-u)*(r-v)-(t-v)*(q-u)
      const twice=cross(x[0],z[0],x[1],z[1],x[2],z[2]), area=Math.abs(twice)/2
      row.sum+=y*area
      row.area+=area
      row.rough+=rough(grain.array[4*a])*area
      const add=(i,j,m)=>row.cells.set(i+'/'+j,(row.cells.get(i+'/'+j) ?? 0)+m)
      const [i0,i1,j0,j1]=[Math.min(...x),Math.max(...x),Math.min(...z),Math.max(...z)].map(v=>Math.floor(v/CELL))
      if (i0===i1 && j0===j1 || area<CELL) add(Math.floor((x[0]+x[1]+x[2])/3/CELL),Math.floor((z[0]+z[1]+z[2])/3/CELL),area)
      else for (let i=i0;i<=i1;i++) for (let j=j0;j<=j1;j++) {
        const u=(i+.5)*CELL, v=(j+.5)*CELL
        if ([0,1,2].every(k=>cross(x[k],z[k],x[(k+1)%3],z[(k+1)%3],u,v)*twice>=0)) add(i,j,CELL*CELL)
      }
    }
  }
  return [...heights.values()].filter(row=>row.area>6).map(({sum,area,rough,cells})=>({
    height:sum/area, rough:rough/area,
    cells:[...cells].filter(([,m])=>m>.15).map(([key,m])=>{
      const [i,j]=key.split('/').map(Number)
      return [i*CELL,j*CELL,Math.min(m,CELL*CELL)]
    }),
  }))
}

// draw({view,lens,cut,up,lift,spread}) of the pass renders the scene from view and
// blurs it. The rest here is the same for both renderers.
export function floorMirror(scene,camera,pass) {
  const map={value:null}, matrix={value:new T.Matrix4()}, from={value:new T.Vector3()}
  const mirror=new T.PerspectiveCamera(), frustum=new T.Frustum(), clip=new T.Matrix4(), last=new T.Matrix4()
  const eye=new T.Vector3(), box=new T.Box3(), corner=new T.Vector4()
  const shape={lens:new T.Vector4(),cut:new T.Vector4(),up:new T.Vector3(),lift:0,spread:0}
  mirror.layers.set(MIRROR)
  mirror.matrixAutoUpdate=true
  const outside=new T.Mesh(new T.IcosahedronGeometry(50,1))
  outside.name='Floor mirror backdrop'
  outside.layers.set(MIRROR)
  outside.frustumCulled=false
  outside.renderOrder=-1000
  let room, floor, weight=0, drawn=-Infinity, listed=-Infinity, idle=0, size='', members=[], relit=true

  function member(o) {
    return o===room.group || o.isLight || o.name===room.code
  }
  // Objects come and go while the campus streams.
  function enlist(now) {
    listed=now
    for (const o of members) o.layers.disable(MIRROR)
    members=[]
    for (const child of scene.children) if (member(child)) child.traverse(o=>{
      o.layers.enable(MIRROR)
      members.push(o)
    })
  }

  // How much of the picture a floor fills, and how far up it reaches
  function seen(row,origin) {
    const y=origin.y+row.height, lift=eye.y-y
    let share=0, top=-1
    if (lift<.3) return {share,top}
    for (const [x,z,area] of row.cells) {
      const u=x+origin.x, v=z+origin.z, d=Math.hypot(u+CELL/2-eye.x,v+CELL/2-eye.z,lift)
      if (d>REACH) continue
      box.min.set(u,y,v)
      box.max.set(u+CELL,y,v+CELL)
      if (!frustum.intersectsBox(box)) continue
      share+=area*lift/Math.max(d,1)**3
      for (let k=0;k<4;k++) {
        corner.set(u+CELL*(k&1),y,v+CELL*(k>>1),1).applyMatrix4(clip)
        if (corner.w>.1) top=Math.max(top,Math.min(1,corner.y/corner.w))
      }
    }
    return {share,top}
  }

  function start(where,row) {
    room=where
    floor=row
    listed=-Infinity
    outside.material=pass.backdrop({...room.uniforms,floorEye:from})
    scene.add(outside)
  }
  function stop() {
    if (room) {
      room.plane.value.y=0
      scene.remove(outside)
      outside.material.dispose()
    }
    room=floor=undefined
    weight=0
    drawn=-Infinity
  }
  function dispose() {
    stop()
    map.value=null
    pass.dispose()
    size=''
    for (const o of members) o.layers.disable(MIRROR)
    members=[]
  }

  // where is the room around the visitor, or undefined.
  function reflect(where,feet,display,dt) {
    // Leave the first frame of another sky to the picture itself. Its light is
    // prepared there, and the old reflection would not fit.
    if (relit) {
      relit=false
      stop()
      return false
    }
    const now=performance.now()
    let next, top=-1
    if (api.enabled && where?.floors?.length) {
      camera.updateWorldMatrix(true,false)
      eye.setFromMatrixPosition(camera.matrixWorld)
      clip.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse)
      frustum.setFromProjectionMatrix(clip,camera.coordinateSystem,camera.reversedDepth)
      let best=.004
      for (const row of where.floors) {
        if (row.height>feet-where.group.position.y+.15) continue
        const {share,top:high}=seen(row,where.group.position), score=share*(row===floor ? 1.6 : 1)
        if (score>best) { best=score; next=row; top=high }
      }
    }
    // Fade the old floor out before the next one takes the picture.
    const same=next && next===floor
    weight=Math.min(1,Math.max(0,weight+(same ? dt : -dt)*4))
    if (!same && (!weight || !floor)) {
      stop()
      if (next) start(where,next)
    }
    if (!floor) {
      idle+=dt
      if (size && idle>4) dispose()
      return false
    }
    idle=0
    room.plane.value.set(floor.height,map.value ? weight : 0,floor.rough,0)
    if (!same && next!==floor) return false
    // The picture is only valid from where it was taken.
    clip.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse)
    const moved=clip.elements.some((v,i)=>Math.abs(v-last.elements[i])>1e-6*Math.max(1,Math.abs(v)))
    if (!moved && now-drawn<300) return false
    if (now-listed>700) enlist(now)
    // Without a depth map the sun would reach every corner of the picture.
    if (members.some(o=>o.castShadow && o.shadow && !o.shadow.map)) return false
    const [w,h]=mirrorSize(display)
    if (size!==w+'x'+h) {
      size=w+'x'+h
      pass.resize(w,h)
      map.value=pass.texture
    }
    const height=room.group.position.y+floor.height
    reflectCamera(mirror,camera,eye,height)
    cropCamera(mirror,-1,1,-1,Math.max(-.6,top),MARGIN)
    const [m0,,,,,m5,,,m8,m9]=mirror.projectionMatrix.elements
    shape.lens.set(m0,m5,m8,m9)
    outside.position.copy(mirror.position)
    from.value.copy(mirror.position).sub(room.group.position)
    // Mats and inlays lie up to 14 mm above the floor.
    if (!clipCamera(mirror,height+.016)) return false
    const m=mirror.projectionMatrix.elements, e=mirror.matrixWorld.elements
    shape.cut.set(m[2],m[6],m[10],m[14])
    shape.up.set(e[1],e[5],e[9])
    shape.lift=eye.y-height
    shape.spread=floor.rough**2
    pass.draw(scene,mirror,shape)
    last.copy(clip)
    drawn=now
    // From the axes of the room
    matrix.value.multiplyMatrices(mirror.projectionMatrix,mirror.matrixWorldInverse)
      .multiply(room.group.matrixWorld)
    return true
  }
  const api={uniforms:{floorMap:map,floorView:matrix},enabled:true,reflect,dispose,
    renew() { relit=true },
    // With ?fast=1, see kinds.js: what only the mirror draws, for a room with these uniforms.
    kinds:uniforms=>[dress(new T.Mesh(outside.geometry,pass.backdrop({...uniforms,floorEye:from})),{name:outside.name,receives:false,layer:MIRROR})],
    release(old) { if (old===room) dispose() }}
  return api
}

const blur=/* glsl */`
  varying vec2 st;
  uniform sampler2D picture,depths;
  uniform vec4 lens,cut;
  uniform vec3 up;
  uniform float lift,spread;
  uniform vec2 size;
  vec2 slope(vec2 uv) { return (uv*2.-1.+lens.zw)/lens.xy; }
  // One over the distance from the mirrored eye, 0 for the sky
  #ifdef ACROSS
    float closeness(vec2 uv) {
      float z=textureLod(depths,uv,0.).r;
      if (z>.9999999) return 0.;
      vec2 d=slope(uv);
      return max(0.,(z*2.-1.-dot(cut.xy,d)+cut.z)/cut.w)*inversesqrt(dot(d,d)+1.);
    }
  #else
    float closeness(vec2 uv) { return textureLod(picture,uv,0.).a; }
  #endif
  float sine(vec2 e) { return dot(up,vec3(e,-1.))*inversesqrt(dot(e,e)+1.); }
  void main() {
    vec2 p=st,d=slope(p);
    #ifdef ACROSS
      // The picture is cut off just above the floor, and through that gap the
      // street would shine in below a wall. Carry the foot of the wall down.
      // Far enough for a wall that runs steeply through the picture, and past
      // the pixels on its edge: they have its depth and the street in their colour.
      float rise=.02*max(sine(d),0.)/lift,under=min(closeness(p),closeness(p-vec2(0.,2.5/size.y*sign(up.y))));
      vec2 above=p;
      for (int i=1;i<4;i++) {
        float gap=4.*float(i)/(lens.y*size.y)+rise;
        vec2 q=p+vec2(0.,.5*lens.y*gap*sign(up.y));
        float near=closeness(q);
        if (near>under && sine(slope(q))-lift*near<2.*gap) above=q;
      }
      d=slope(p=above);
    #endif
    float len=sqrt(dot(d,d)+1.),climb=max(dot(up,vec3(d,-1.)),.001);
    // From the eye to the floor, and the angle at which it arrives there
    float path=lift*len/climb,nv=climb/len;
    #ifdef ACROSS
      vec2 width=vec2(spread*nv*lens.x,0.);
    #else
      vec2 width=vec2(0.,spread*lens.y);
    #endif
    vec3 total=vec3(0.);
    float own=closeness(p),share=clamp(1.-path*own,0.,1.),foot=lift*own,pixels=dot(width,size)*2./float(TAPS);
    for (int i=0;i<TAPS;i++) {
      // Equal parts of a GGX lobe seen from the side. Each ends on what it
      // meets: close things are sharp, those far from the floor soft.
      float u=(2.*float(i)+1.)/float(TAPS)-1.,k=1.-u*u;
      vec2 x=width*u*inversesqrt(k),e=slope(p+x);
      // Nothing comes from beyond the foot of a wall. The picture is open
      // there, because it is cut off at the floor. Under a table one sees on
      // to the next wall.
      float low=sine(e),most=1.;
      if (low<foot) {
        float next=min(own,closeness(p+x*.95*(nv-foot)/(nv-low)));
        most=clamp((nv-lift*next)/(nv-low),0.,1.);
      }
      float s=min(most,clamp(1.-path*closeness(p+x*min(share,most)),0.,1.));
      s=min(most,clamp(1.-path*closeness(p+x*s),0.,1.));
      total+=min(textureLod(picture,p+x*s,max(0.,log2(pixels*s*inversesqrt(k)/k))).rgb,vec3(24.));
    }
    gl_FragColor=vec4(total/float(TAPS),own);
  }
`
const backdrop={
  vertex:/* glsl */`
    varying vec3 ray;
    void main() { ray=position; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }
  `,
  fragment:/* glsl */`
    varying vec3 ray;
    uniform vec3 floorEye;
    uniform vec4 floorPlane;
    uniform float lamps,lens;
    ${roomViewShader}
    void main() {
      // From the floor at the visitor's feet to what the mirrored eye sees at
      // 30 m. The space around the visitor closes the gap below its walls.
      vec3 from=vec3(floorEye.x,floorPlane.x,floorEye.z);
      gl_FragColor=vec4(roomView(roomAxes(from),roomAxes(normalize(floorEye+30.*normalize(ray)-from)),-1.),1.);
    }
  `,
}
// The two passes of the original renderer
export function mirrorPass(renderer) {
  let raw, across, along
  const quad=new FullScreenQuad()
  const uniforms={picture:{value:null},depths:{value:null},lens:{value:null},cut:{value:null},up:{value:null},
    lift:{value:0},spread:{value:0},size:{value:new T.Vector2()}}
  const program=(defines,name)=>new T.ShaderMaterial({name,defines,uniforms,fragmentShader:blur,
    vertexShader:'varying vec2 st;\nvoid main() { st=uv; gl_Position=vec4(position.xy,0.,1.); }',
    depthTest:false,depthWrite:false,toneMapped:false})
  const first=program({ACROSS:1,TAPS:TAPS[0]},'Floor mirror across'), second=program({TAPS:TAPS[1]},'Floor mirror along')
  function free() {
    raw?.depthTexture.dispose()
    for (const target of [raw,across,along]) target?.dispose()
    raw=across=along=null
  }
  const pass={
    texture:null,
    backdrop:uniforms=>new T.ShaderMaterial({name:'Floor mirror backdrop',uniforms,vertexShader:backdrop.vertex,
      fragmentShader:backdrop.fragment,side:T.BackSide,depthTest:false,depthWrite:false,toneMapped:false}),
    resize(w,h) {
      free()
      const options={type:T.HalfFloatType,generateMipmaps:true,minFilter:T.LinearMipmapLinearFilter}
      // A strip light far away is thinner than a texel. With one sample its soft
      // image on the floor comes and goes while the visitor turns.
      raw=new T.WebGLRenderTarget(w,h,{...options,samples:4})
      raw.depthTexture=new T.DepthTexture(w,h,T.UnsignedIntType)
      across=new T.WebGLRenderTarget(w,h,{...options,depthBuffer:false})
      along=new T.WebGLRenderTarget(w,h,{...options,depthBuffer:false})
      uniforms.size.value.set(w,h)
      pass.texture=along.texture
    },
    draw(scene,mirror,shape) {
      const prior=renderer.getRenderTarget(), face=renderer.getActiveCubeFace(), level=renderer.getActiveMipmapLevel()
      const shadows=renderer.shadowMap, {autoUpdate,needsUpdate}=shadows, {autoClear}=renderer
      for (const [name,value] of Object.entries(shape)) uniforms[name].value=value
      try {
        shadows.autoUpdate=shadows.needsUpdate=false
        renderer.autoClear=true
        renderer.setRenderTarget(raw)
        renderCapture(renderer,scene,mirror)
        for (const [material,from,to] of [[first,raw,across],[second,across,along]]) {
          uniforms.picture.value=from.texture
          uniforms.depths.value=from===raw ? raw.depthTexture : null
          quad.material=material
          renderer.setRenderTarget(to)
          quad.render(renderer)
        }
      } finally {
        uniforms.picture.value=uniforms.depths.value=null
        renderer.setRenderTarget(prior,face,level)
        renderer.autoClear=autoClear
        shadows.autoUpdate=autoUpdate
        shadows.needsUpdate=needsUpdate
      }
    },
    dispose() {
      free()
      first.dispose()
      second.dispose()
      pass.texture=null
    },
  }
  return pass
}

// p in the axes of the model, ray and flat the mirrored directions of the bumpy
// and of the level floor. The fourth number is how far the picture counts.
export const mirrorShader=/* glsl */ `
  uniform sampler2D floorMap;
  uniform mat4 floorView;
  uniform vec4 floorPlane;
  vec4 floorMirror(vec3 p,vec3 ray,vec3 flat_,float range,float rough) {
    vec4 q=floorView*vec4(p,1.);
    float beyond=clamp(1./max(textureLod(floorMap,q.xy/q.w*.5+.5,0.).a,.008)-range,0.,60.);
    // The finest bumps are in the blur already.
    q=floorView*vec4(p+normalize(mix(flat_,ray,.35))*beyond,1.);
    vec2 uv=q.xy/q.w*.5+.5, edge=min(uv,1.-uv);
    return vec4(textureLod(floorMap,uv,clamp(6.*(rough-floorPlane.z),0.,3.)).rgb,
      floorPlane.y*smoothstep(0.,.03,min(edge.x,edge.y)));
  }
`
