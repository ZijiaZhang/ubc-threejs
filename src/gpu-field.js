import { dawnSun, dawnStrength } from './dawn.js'
import { rough } from './tier.js'
import { Color, DataArrayTexture, Vector4 } from 'three/webgpu'
import {
  Fn, If, attribute, cameraPosition, diffuseColor, dot, faceDirection,
  float, floor, int, materialAO, materialEmissive, max, min, mix, normalWorld,
  normalWorldGeometry, positionWorld, property, select, smoothstep, texture,
  varying, vec2, vec3, vec4,
} from 'three/tsl'
import { uniform, uniformArray, ofObject } from './gpu-uniform.js'
import { fieldStream, FLAGS, receiverLayer } from './field-stream.js'
import { receiverLight } from './receiver-light.js'
import { lightUpload } from './light-upload.js'
import { fast } from './fast.js'
import {
  W,H,WIDTH,HEIGHT,COLS,CELLS,BASE,GROUND,WALL,DEPTH,
  GROUND_WIDTH,GROUND_COLS,BAND_PAGES,
} from './field-pages.js'
import { features } from './features.js'
import { mobile } from './device.js'
import { hideCovered } from './light-version.js'

const pageSize=vec2(W,H), extent=vec2(WIDTH,HEIGHT)
const ring=mobile?3:4, group=mobile?1:2
const fade=(a,b,d)=>smoothstep(a,b,d).oneMinus()
const margin=p=>min(p.x,p.y)
// ?under=0: every layer of the baked light is read, also where the next one hides it.
const layered=new URLSearchParams(globalThis.location?.search ?? '').get('under')!=='0'

// Keep a single sampled texture for hemispheres, surface charts, depth
// tests and the near ground ring. Only the small page table is a UBO.
export function gpuField(scene,renderer) {
  const grid=uniform(new Vector4()), pavement=uniform(new Vector4())
  const axes=uniform(new Vector4()), scale=uniform(1)
  const amount=uniform(1), bounce=uniform(new Color())
  const map=texture(new DataArrayTexture(),vec2(0))
  const inputs={
    campusGrid:grid,pavementGrid:pavement,chartFrame:axes,chartScale:scale,
    campusField:map,fieldCoverage:{},groundDetailPages:{},fieldSlots:{},
  }
  const pages=fieldStream(inputs,renderer)
  // Ladner's tapered steps and bench seats have a separate chart per sky.
  // Only the permanent prop tiles near the clock tower carry its coordinates.
  const receiverMap={value:null}, receiverActive=uniform(0)
  const receivers=receiverLight({receiverMap,receiverActive})
  // Share the field sampler even when a tile also binds the mirror, both
  // fading cube probes, the surface atlas and the sun's shadow texture.
  const receiverScale=uniform(new Vector4()), copy=fast ? lightUpload(renderer,W+2,H+2) : null
  function uploadReceivers() {
    if (!receiverMap.value) return
    const {data,width,height}=receiverMap.value.image
    // With ?fast=1 the field has no array beside its copy on the graphics card,
    // see field-stream.js. The layer is put together here and sent by itself.
    if (copy && !map.value.image.data) {
      const stride=4*(W+2), layer=new Uint8Array(stride*(H+2))
      for (let y=0;y<height;y++) layer.set(data.subarray(y*width*4,(y+1)*width*4),y*stride)
      receiverScale.value.set(width/(W+2),height/(H+2),0,0)
      copy(map.value,receiverLayer,layer)
      return
    }
    const target=map.value, stride=4*(W+2), start=stride*(H+2)*receiverLayer
    for (let y=0;y<height;y++)
      target.image.data.set(data.subarray(y*width*4,(y+1)*width*4),start+y*stride)
    receiverScale.value.set(width/(W+2),height/(H+2),0,0)
    target.addLayerUpdate(receiverLayer)
    target.needsUpdate=true
  }
  const fineStart=FLAGS+(mobile?BASE/4:0)
  const entries=Array.from({length:fineStart+(features.groundLight&&!rough()?ring*ring:0)},()=>new Vector4())
  const table=uniformArray(entries,'vec4')
  function sync() {
    const copy=(index,data)=>{
      if (data) for (let i=0;i<data.length;i+=4) entries[index++].fromArray(data,i)
    }
    copy(0,inputs.fieldCoverage.value)
    copy(FLAGS,inputs.fieldSlots.value)
    copy(fineStart,inputs.groundDetailPages.value)
  }
  function scalar(index,base=0) {
    const i=int(index), lane=i.mod(int(4)).toVar()
    // ANGLE's D3D translator can emit duplicate dynamic-index helper
    // functions for UBO components alongside other indexed vec4s.
    const row=table.element(i.div(int(4)).add(int(base))).toVar()
    return select(lane.lessThan(2),select(lane.equal(0),row.x,row.y),select(lane.equal(2),row.z,row.w))
  }
  const read=(uv,layer)=>map.sample(uv).depth(int(layer)).level(0)
  function sample({uv,tile},first) {
    const layer=tile.add(first)
    return read(uv,mobile?scalar(layer,FLAGS):layer)
  }
  function address(pixel,columns) {
    // Page boundaries have a one-texel halo on every side. The incoming
    // coordinates are texel-centred, including the two seam rows per band.
    const coord=pixel.clamp(vec2(.5),vec2(columns*W-.5,HEIGHT-.5)).toVar()
    const cell=floor(coord.div(pageSize)).toVar()
    return {
      tile:cell.x.add(cell.y.mul(columns)).toVar(),
      uv:coord.sub(cell.mul(pageSize)).add(1).div(pageSize.add(2)).toVar(),
    }
  }

  function fineGround(relative,range,texel) {
    const weight=mobile?fade(7,15,range):fade(29,47,range)
    const pixel=relative.div(.05)
    const packet=pageSize.mul(group)
    const id=floor(pixel.div(packet))
    If(weight.greaterThan(0).and(margin(id).greaterThanEqual(0))
      .and(id.x.lessThan(16/group)).and(id.y.lessThan(64/group)),()=>{
      const cell=id.mod(ring)
      const info=table.element(int(cell.x.add(cell.y.mul(ring),fineStart))).toVar()
      If(info.z.greaterThan(0).and(info.x.equal(id.x)).and(info.y.equal(id.y)),()=>{
        const p=pixel.sub(id.mul(packet))
        const sub=mobile?vec2(0):floor(p.div(pageSize))
        const uv=p.sub(sub.mul(pageSize)).add(1).div(pageSize.add(2))
        // Ring entries already contain physical layer numbers.
        texel.assign(mix(texel,read(uv,info.w.add(sub.x,sub.y.mul(2))),weight))
      })
    })
  }

  function groundLight(p,range,paving,above,reach,access,indirect) {
    const dx=p.x.sub(10.44009164), dz=p.z.add(55.54872128)
    const relative=vec2(dx.mul(.88294759).sub(dz.mul(.46947156)).add(79.63),
      dx.mul(-.46947156).sub(dz.mul(.88294759))).sub(pavement.xy)
    const coord=relative.mul(pavement.z), stride=HEIGHT-2
    const remaining=vec2(GROUND_WIDTH,pavement.w.mul(stride)).sub(coord)
    let blend=smoothstep(0,44,margin(min(coord,remaining)))
    if (paving) {
      const tag=attribute('finish','vec4').w.mul(255).round()
      blend=blend.mul(select(tag.equal(9).or(tag.equal(11)),1,0),
        smoothstep(.60,.88,normalWorldGeometry.y),fade(.25,.48,above.abs()))
    } else {
      blend=blend.mul(fade(.55,2.75,above.abs()))
    }
    If(blend.greaterThan(.001),()=>{
      const band=floor(coord.y.div(stride)), first=band.mul(BAND_PAGES)
      const addr=address(vec2(coord.x,coord.y.sub(band.mul(stride)).add(1)),GROUND_COLS)
      const weight=blend.mul(scalar(addr.tile.add(CELLS,first)))
      const texel=sample(addr,first.add(GROUND)).toVar()
      if (features.groundLight&&!rough()) fineGround(relative,range,texel)
      access.assign(mix(access,mix(1,texel.a.mul(.92).add(.08),reach),weight))
      indirect.assign(mix(indirect,texel.rgb.pow2().mul(.25,reach),weight))
    })
  }

  // Converted facades share one material. Their four elevation transforms
  // are object uniforms, so the first building cannot stamp its chart on
  // every later draw using that material.
  const charts=new WeakMap(), empty=new Vector4()
  const rects=Array.from({length:4},(_,i)=>ofObject(new Vector4())
    .onObjectUpdate(({object})=>charts.get(object)?.[i]??empty))
  const chart=ofObject(-1).onObjectUpdate(({object})=>{
    const rows=charts.get(object)
    return rows?pages.chart(rows[0]):-1
  })
  function facadeLight(p,range,access,indirect) {
    const face=normalWorldGeometry.mul(faceDirection)
    const u=dot(face.xz,axes.xy), v=dot(face.xz,axes.zw)
    const major=u.abs().greaterThan(v.abs()), side=select(major,u,v)
    const eligible=smoothstep(.54,.84,side.abs()).mul(fade(.32,.52,face.y.abs()),fade(98,150,range))
    If(chart.greaterThanEqual(0).and(eligible.greaterThan(.001)),()=>{
      const positive=side.greaterThan(0)
      const rect=select(major,select(positive,rects[0],rects[1]),select(positive,rects[2],rects[3]))
      const right=select(major,axes.zw,axes.xy), outward=select(major,axes.xy,axes.zw).mul(side.sign())
      const addr=address(vec2(dot(p.xz,right),p.y).mul(scale).add(rect.xy),COLS)
      const pair=sample(addr,DEPTH)
      const depth=select(rect.w.lessThan(.5),pair.xy,pair.zw)
      const error=rect.z.sub(dot(p.xz,outward)).sub(depth.x.mul(255)).sub(depth.y).abs()
      const weight=eligible.mul(scalar(chart),fade(.085,.32,error))
      const incident=sample(addr,rect.w.mul(CELLS).add(WALL))
      access.assign(mix(access,incident.a.mul(.84).add(.09),weight))
      indirect.assign(mix(indirect,incident.rgb.pow2().mul(.5),weight))
    })
  }

  const applied=new WeakSet()
  let atlas,revision=0
  // 1: ground and slabs the bake found covered keep the light they have without a page, see `lit` and
  // the receivers in apply(). Switched in light-version.js.
  const covered=uniform(hideCovered ? 1 : 0)
  function apply(material,source=material,mesh) {
    if (!material?.isNodeMaterial || !material.lights || material.fragmentNode) return material
    const data=source?.userData??{}
    if (mesh && data.facadeLight) charts.set(mesh,data.facadeLight)
    if (applied.has(material)) return material
    applied.add(material)
    const paving=data.surfaceLight==='paving', ground=paving || data.surfaceLight===true
    const building=!ground && (data.atlasLight || data.facadeLight)
    const surface=!data.vertexLight && atlas?.(material,source)
    // Red, green and blue hold indirect irradiance; alpha attenuates the
    // environment only. Share the result between the AO and emission nodes.
    // How near the ground a wall of the campus is, for its dirt: see weatherWall.
    const foot=material.userData.wallFoot && building && !data.vertexLight ? property('float','wallFoot') : null
    const irradiance=Fn(builder=>{
      // Plain walls of a room read theirs from pages, see gpu-rooms.js.
      if (material.pageLight) return vec4(material.pageLight.rgb.mul(bounce,amount),mix(1,material.pageLight.a,amount))
      if (data.vertexLight) {
        // Vertex-baked surfaces already cover every corner. Decode in the
        // vertex stage and replace both probe terms without a page lookup.
        const light=attribute('bakedLight','vec4')
        // Outdoors some sky reaches every corner. A room is lit by its bake,
        // stored with finer steps in the dark.
        const baked=varying(data.sealed ? vec4(light.rgb.pow2().pow2().mul(.25),light.a.pow2())
          : vec4(light.rgb.pow2().mul(.25),light.a.mul(.92).add(.08)))
        return vec4(baked.rgb.mul(bounce,amount),mix(1,baked.a,amount))
      }
      const p=positionWorld, n=normalWorld.toVar(), range=cameraPosition.sub(p).length().toVar()
      const access=float(1).toVar(), indirect=vec3(0).toVar(), reach=float(0).toVar(), seats=paving && builder.hasGeometryAttribute('receiverUV')
      let lit=null
      if (surface) {
        const {incident,weight}=surface
        // Ground that the bake found under a slab or a court of pavers has
        // neither sky nor bounce on its page: sky 0 or 1 of 255, colour 5 at
        // most. It is in the picture only while the street tile above it is
        // late, or for good where the old road sheet above it is gone. Such
        // ground keeps the light it has without a page until the next bake.
        lit=(ground && !paving ? weight.mul(mix(1,smoothstep(1.5/255,4/255,incident.a)
          .max(smoothstep(6/255,14/255,incident.r.max(incident.g).max(incident.b))),covered)) : weight).toVar()
      }
      const under=()=>{
        const offset=data.lightShift?vec2(...data.lightShift):paving?vec2(0):n.xz.mul(n.y.abs().oneMinus(),1.5)
        const cell=p.xz.add(offset).sub(grid.xy).mul(grid.zw)
        const addr=address(cell.mul(extent),COLS)
        const upper=sample(addr,0).toVar(), lower=sample(addr,CELLS).toVar()
        const coverage=scalar(addr.tile)
        If(coverage.lessThan(1),()=>{
          const low=cell.mul(pageSize).clamp(vec2(.5),pageSize.sub(.5)).add(1).div(pageSize.add(2))
          const base=mobile?0:BASE
          upper.assign(mix(read(low,base),upper,coverage))
          lower.assign(mix(read(low,base+1),lower,coverage))
        })
        const above=p.y.sub(lower.a.mul(127.5).sub(8)).toVar()
        // The height of the ground is kept in steps of half a metre.
        if (foot) foot.assign(max(above,0).div(-.5).exp().mul(.20).add(fade(.5,2.2,above).mul(.05)))
        reach.assign(fade(2,17,above).mul(smoothstep(0,.005,margin(min(cell,cell.oneMinus())))))
        access.assign(mix(1,upper.a.mul(.84).add(.16),reach))
        indirect.assign(mix(lower.rgb.pow2(),upper.rgb.pow2(),n.y.mul(.5).add(.5)).mul(.5,reach))
        if (ground) groundLight(p,range,paving,above,reach,access,indirect)
        if (building) facadeLight(p,range,access,indirect)
      }
      // Where a page of the surface itself covers all, the other layers would not be seen: up to eight reads.
      // The dirt at the foot of a wall and the seats need the height above the ground from them.
      if (lit && !foot && !seats && layered) If(lit.lessThan(1),under)
      else under()
      if (surface) {
        const {incident}=surface
        // A page counts all rays of a wall, also those that go down to the ground: under an open sky it says one half,
        // where the field and the charts of the far walls say one. The light of the sky knows by itself which way a wall looks.
        const open=normalWorldGeometry.y.mul(faceDirection).mul(.5).add(.5).clamp(.4,1)
        access.assign(mix(access,incident.a.div(open).min(1).mul(.92).add(.08),lit))
        indirect.assign(mix(indirect,incident.rgb.pow2().mul(.25),lit))
      }
      if (paving && builder.hasGeometryAttribute('receiverUV')) {
        const uv=attribute('receiverUV','vec3')
        If(receiverActive.greaterThan(.5).and(uv.z.greaterThan(.9999))
          .and(normalWorldGeometry.y.greaterThan(.94)).and(range.lessThan(44)),()=>{
          const light=read(uv.xy.mul(receiverScale.xy),receiverLayer).toVar()
          // A slab that was hidden when the light was baked is black there: it
          // keeps the light it has without a chart, like the ground above.
          const weight=fade(32,44,range).mul(mix(1,smoothstep(1.5/255,4/255,light.a)
            .max(smoothstep(6/255,14/255,light.r.max(light.g).max(light.b))),covered))
          access.assign(mix(access,mix(1,light.a.mul(.92).add(.08),reach),weight))
          indirect.assign(mix(indirect,light.rgb.pow2().mul(.25,reach),weight))
        })
      }
      // Coated sheets (openSheet): the sky lies in them from the side too, and the coarse steps of the bake would be clouds on them.
      if (material.userData.openSheet) access.assign(mix(access,access.mul(.45).add(.85),material.userData.openSheet()))
      // The new houses and hedges of the outer map take some of the sky away.
      if (ground && builder.hasGeometryAttribute('state')) {
        const open=varying(attribute('state','vec4').x)
        access.mulAssign(open)
        indirect.mulAssign(open)
      }
      return vec4(indirect.mul(bounce,amount),mix(1,access,amount))
    })().toVar()
    if (foot) {
      const skin=material.colorNode
      material.colorNode=Fn(()=>{
        irradiance.toStack()
        return skin
      })()
    }
    const priorAO=material.aoNode ?? (material.aoMap?materialAO:null)
    material.aoNode=priorAO?priorAO.mul(irradiance.a):irradiance.a
    const prior=material.emissiveNode ?? (material.emissive?materialEmissive:vec3(0))
    // Into a joint between stones the light from around comes no more than the sky.
    const around=material.userData.joints ? irradiance.rgb.mul(priorAO) : irradiance.rgb
    material.emissiveNode=prior.add(diffuseColor.rgb.mul(around))
    return material
  }
  return {
    apply,amount,bounce,
    // The optional independent surface atlas replaces BOTH hemisphere terms.
    // sample(material,source) returns null or {incident:vec4, weight:float}.
    setAtlas(sample) {atlas=sample},
    enabled(value) {amount.value=value?1:0},
    async select(key,point,distant) {
      const id=++revision
      const field=await pages.select(key,point,distant)
      if (id===revision) {
        receivers.select(key,point)
        const night=key==='night', gold=key==='gold'
        const color=bounce.value
        if (night) color.setRGB(.38,.60,1)
        else if (gold) color.setRGB(1,.361,.104)
        else if (key==='dawn') color.setRGB(...dawnSun)
        else color.set(0xffeace)
        color.multiplyScalar((night ? .145 : gold ? 7.6 : key==='dawn' ? dawnStrength : 6.6)*field.range/Math.PI)
        sync()
      }
      return field
    },
    async update(point,distant) {
      receivers.near(point)
      await pages.update(point,distant)
      sync()
    },
    stream(camera,distant) {
      const seatsChanged=receivers.stream(camera.position)
      if (seatsChanged) uploadReceivers()
      const changed=pages.stream(camera,distant)
      if (changed) sync()
      return seatsChanged || changed
    },
  }
}
