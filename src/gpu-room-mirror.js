import * as T from 'three/webgpu'
import { Fn, If, Loop, float, inverseSqrt, max, min, mix, positionLocal, smoothstep, texture, uniform, uv, vec2, vec3, vec4 } from 'three/tsl'
import { forget } from './gpu-reflections.js'
import { liveTexture } from './gpu-room-light.js'
import { roomNodes } from './gpu-room-views.js'
import { TAPS } from './room-mirror.js'

// The TSL twin of the two passes and the reading side of room-mirror.js.
export function gpuMirrorPass(renderer) {
  const native=renderer.coordinateSystem===T.WebGPUCoordinateSystem
  const lens=uniform(new T.Vector4()), cut=uniform(new T.Vector4()), up=uniform(new T.Vector3())
  const lift=uniform(0), spread=uniform(0), size=uniform(new T.Vector2())
  let raw, across, along, first, second
  const quad=new T.QuadMesh()
  quad.name='Floor mirror'

  // Node render targets use top-left UVs on both backends.
  const slope=p=>p.mul(vec2(2,-2)).add(vec2(-1,1)).add(lens.zw).div(lens.xy)
  const sine=e=>up.dot(vec3(e,-1)).mul(inverseSqrt(e.dot(e).add(1)))
  function blur(from,depths,taps) {
    const picture=texture(from.texture), depth=depths && texture(depths)
    // One over the distance from the mirrored eye, 0 for the sky
    const closeness=depth ? Fn(([p])=>{
      const z=depth.sample(p).level(0).r.toVar(), d=slope(p).toVar()
      const near=(native ? z : z.mul(2).sub(1)).sub(cut.xy.dot(d)).add(cut.z).div(cut.w).max(0)
      return z.greaterThan(.9999999).select(0,near.mul(inverseSqrt(d.dot(d).add(1))))
    }) : p=>picture.sample(p).level(0).a
    const m=new T.NodeMaterial()
    m.name=depths ? 'Floor mirror across' : 'Floor mirror along'
    m.depthTest=m.depthWrite=false
    m.fragmentNode=Fn(()=>{
      const st=uv().toVar(), d=slope(st).toVar()
      if (depths) {
        // The picture is cut off just above the floor, and through that gap the
        // street would shine in below a wall. Carry the foot of the wall down.
        // Far enough for a wall that runs steeply through the picture, and past
        // the pixels on its edge: they have its depth and the street in their colour.
        const rise=sine(d).max(0).mul(.02).div(lift).toVar(), above=st.toVar()
        const under=min(closeness(st),closeness(st.add(vec2(0,float(2.5).div(size.y).mul(up.y.sign()))))).toVar()
        Loop({start:1,end:4},({i})=>{
          const gap=float(i).mul(4).div(lens.y.mul(size.y)).add(rise).toVar()
          const q=st.sub(vec2(0,lens.y.mul(gap,up.y.sign(),.5))).toVar(), near=closeness(q).toVar()
          If(near.greaterThan(under).and(sine(slope(q)).sub(lift.mul(near)).lessThan(gap.mul(2))),()=>{ above.assign(q) })
        })
        st.assign(above)
        d.assign(slope(st))
      }
      const len=d.dot(d).add(1).sqrt().toVar(), climb=up.dot(vec3(d,-1)).max(.001).toVar()
      // From the eye to the floor, and the angle at which it arrives there
      const path=lift.mul(len).div(climb).toVar(), nv=climb.div(len).toVar()
      const width=(depths ? vec2(spread.mul(nv).mul(lens.x),0) : vec2(0,spread.mul(lens.y))).toVar()
      const total=vec3(0).toVar(), own=closeness(st).toVar()
      const beyond=near=>path.mul(near).oneMinus().clamp(0,1)
      const share=beyond(own).toVar(), foot=lift.mul(own).toVar(), pixels=width.dot(size).mul(2/taps).toVar()
      Loop(taps,({i})=>{
        // Equal parts of a GGX lobe seen from the side. Each ends on what it
        // meets: close things are sharp, those far from the floor soft.
        const u=float(i).mul(2).add(1).div(taps).sub(1).toVar(), k=u.mul(u).oneMinus().toVar(), x=width.mul(u.mul(inverseSqrt(k))).toVar()
        // Nothing comes from beyond the foot of a wall. The picture is open
        // there, because it is cut off at the floor. Under a table one sees on
        // to the next wall.
        const low=sine(slope(st.add(x))).toVar()
        const most=float(1).toVar()
        If(low.lessThan(foot),()=>{
          const next=min(own,closeness(st.add(x.mul(.95,nv.sub(foot).div(nv.sub(low))))))
          most.assign(nv.sub(lift.mul(next)).div(nv.sub(low)).clamp(0,1))
        })
        const s=min(most,beyond(closeness(st.add(x.mul(min(share,most)))))).toVar()
        s.assign(min(most,beyond(closeness(st.add(x.mul(s))))))
        const level=pixels.mul(s,inverseSqrt(k)).div(k).max(1).log2()
        total.addAssign(min(picture.sample(st.add(x.mul(s))).level(level).rgb,vec3(24)))
      })
      return vec4(total.div(taps),own)
    })()
    return m
  }
  function free() {
    raw?.depthTexture.dispose()
    for (const resource of [raw,across,along,first,second]) resource?.dispose()
    raw=across=along=first=second=null
    if (blank) forget(renderer,blank)
  }
  // The panorama behind what is drawn, see room-mirror.js
  function backdrop(uniforms) {
    const m=new T.NodeMaterial(), room=roomNodes({uniforms}), eye=uniform(uniforms.floorEye.value), plane=uniform(uniforms.floorPlane.value)
    m.name='Floor mirror backdrop'
    m.side=T.BackSide
    m.depthTest=m.depthWrite=m.fog=m.lights=false
    m.colorNode=Fn(()=>{
      const from=vec3(eye.x,plane.x,eye.z).toVar(), ray=eye.add(positionLocal.normalize().mul(30)).sub(from).normalize()
      return vec4(room.view(room.axes(from),room.axes(ray),float(-1)),1)
    })()
    return m
  }
  const pass={
    texture:null,backdrop,
    resize(w,h) {
      free()
      const options={type:T.HalfFloatType,generateMipmaps:true,minFilter:T.LinearMipmapLinearFilter}
      raw=new T.RenderTarget(w,h,{...options,samples:4})
      raw.depthTexture=new T.DepthTexture(w,h)
      across=new T.RenderTarget(w,h,{...options,depthBuffer:false})
      along=new T.RenderTarget(w,h,{...options,depthBuffer:false})
      first=blur(raw,raw.depthTexture,TAPS[0])
      second=blur(across,null,TAPS[1])
      size.value.set(w,h)
      pass.texture=along.texture
    },
    // gpu-renderer.js keeps the shadow maps from following this camera.
    draw(scene,mirror,shape) {
      const prior=renderer.getRenderTarget(), face=renderer.getActiveCubeFace(), level=renderer.getActiveMipmapLevel()
      lens.value.copy(shape.lens)
      cut.value.copy(shape.cut)
      up.value.copy(shape.up)
      lift.value=shape.lift
      spread.value=shape.spread
      try {
        renderer.setRenderTarget(raw)
        renderer.render(scene,mirror)
        for (const [material,to] of [[first,across],[second,along]]) {
          quad.material=material
          renderer.setRenderTarget(to)
          quad.render(renderer)
        }
      } finally {
        renderer.setRenderTarget(prior,face,level)
      }
    },
    dispose() {
      free()
      pass.texture=null
    },
  }
  return pass
}

let blank
function empty() {
  if (blank) return blank
  blank=new T.DataTexture(new Uint16Array(4),1,1,T.RGBAFormat,T.HalfFloatType)
  blank.generateMipmaps=true
  blank.minFilter=T.LinearMipmapLinearFilter
  blank.magFilter=T.LinearFilter
  blank.needsUpdate=true
  return blank
}

export function floorNodes({uniforms:{floorMap,floorView,floorPlane}}) {
  if (!floorMap) return null
  const map=liveTexture(floorMap,empty())
  const view=uniform(floorView.value), plane=uniform(floorPlane.value)
  const place=p=>{
    const q=view.mul(vec4(p,1)).toVar()
    return q.xy.div(q.w).mul(vec2(.5,-.5)).add(.5)
  }
  // Is this pixel on the mirrored floor?
  const on=(at,up)=>plane.y.greaterThan(0).and(at.z.sub(plane.x).abs().lessThan(.0125),up.greaterThan(.99))
  function image(p,ray,flat,range,rough) {
    const beyond=float(1).div(max(map.sample(place(p)).level(0).a,.008)).sub(range).clamp(0,60)
    // The finest bumps are in the blur already.
    const st=place(p.add(mix(flat,ray,.35).normalize().mul(beyond))).toVar(), edge=min(st,st.oneMinus())
    return vec4(map.sample(st).level(rough.sub(plane.z).mul(6).clamp(0,3)).rgb,
      plane.y.mul(smoothstep(0,.03,min(edge.x,edge.y))))
  }
  return {on,image}
}
