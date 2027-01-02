import { MeshStandardNodeMaterial, Vector2, Vector3 } from 'three/webgpu'
import { gpuPaver } from './gpu-ground.js'
import { drawnJoints, jointGloss, jointLanes, jointShade, jointTone, jointWorn } from './gpu-joints.js'
import { gpuMuseum } from './gpu-museum.js'
import { gpuRooms } from './gpu-rooms.js'
import { gpuSkins, hash, brickFace } from './gpu-outer-skins.js'
import { gpuLeaf } from './gpu-outer-leaf.js'
import { gpuShops } from './gpu-outer-shops.js'
import { gpuPanes } from './gpu-outer-panes.js'
import { gpuSmall } from './gpu-small.js'
import { blades } from './pitch.js'
import { gpuField, fieldKinds, underside } from './gpu-fields.js'
import { gpuMetal } from './gpu-metal.js'
import { strength as strong, dustColour, roughness, FLOOR, openness } from './small-sheet.js'
import {
  Fn, If, attribute, cameraPosition, cameraViewMatrix, dFdx, dFdy, faceDirection, float, fract, fwidth,
  interleavedGradientNoise, max, min, mix, positionLocal, positionWorld, property, screenCoordinate,
  sign, sin, smoothstep, step, texture, time,
  varying, vec2, vec3, vec4, specularColor, specularColorBlended, specularF90,
} from 'three/tsl'
import { uniform, ofObject, given } from './gpu-uniform.js'

// buildings.js and props.js close over the campus scans and their live lighting
// controls. Streaming upgrades the same Texture objects in place.
const bindings=source=>source.inputs?.() ?? {}

const level=control=>control ? uniform(0).onRenderUpdate(()=>control.value) : float(0)
const is=(value,id)=>step(.5,value.sub(id).abs()).oneMinus()
const sunward=uniform(new Vector3(0,1,0)).onRenderUpdate(({scene},self)=>{
  const sun=scene?.children.find(o=>o.isSunLight)
  if (sun) self.value.copy(sun.position).normalize()
})
const noCourse=new Vector3(), steady=new Vector2(0,1)
const facing=normal=>normal.dot(cameraPosition.sub(positionWorld).normalize()).abs().saturate()

function standard(source) {
  const m=new MeshStandardNodeMaterial({
    side:source.side,transparent:source.transparent,opacity:source.opacity,
    depthWrite:source.depthWrite,depthTest:source.depthTest,roughness:.79,
  })
  m.forceSinglePass=source.forceSinglePass
  return m
}

function siteWater(m,raw,water,jet,u,base,n) {
  // Tag 7 is only the moving spray. Avoid evaluating three oscillators on
  // the millions of ordinary vertices that use this same site material.
  m.positionNode=Fn(()=>{
    const moved=positionLocal.toVar()
    If(raw.sub(7).abs().lessThan(.5),()=>{
      const phase=positionLocal.dot(vec3(3.9,9.7,6.4)).sub(time.mul(10))
      moved.addAssign(vec3(phase.mul(.73).sin().mul(.006),phase.sin().mul(.012),phase.mul(.91).cos().mul(.006)))
    })
    return moved
  })()
  const P=positionWorld, p=P.xz, eye=cameraPosition.sub(P)
  const pixel=eye.dot(eye).mul(.00125).div(max(eye.y.abs(),eye.length().mul(.14)))
  const plaza=p.sub(vec2(72.3015,228.8995)), disc=p.sub(vec2(76.6755,228.3065))
  const local=p.sub(vec2(29.683,-45.451))
  const buck=local.x.abs().lessThan(5.5).and(local.y.abs().lessThan(6.2)).and(P.y.sub(86.63696).abs().lessThan(.015))
  const piper=plaza.dot(plaza).lessThan(86).and(P.y.sub(91.862).abs().lessThan(.015))
  const calm=disc.dot(disc).lessThan(2.9).and(P.y.sub(91.996).abs().lessThan(.015))
  const sample=(uv,lod)=>texture(u.siteDetail.value,uv).depth(1).level(lod).sub(128/255)
  // Match spillUv in pool-surface.js. Height unfolds the waterfalls onto
  // their downstream axis, including the vertical sections between steps.
  const run=P.x.lessThan(0).select(vec2(0,1),vec2(.883,-.469))
  const spillUv=p.sub(run.mul(P.y.mul(.79).add(time.mul(1.05))))
  const spill=base.r.greaterThan(.049)
  // Keep the animated texture fetches inside the water branch. xy stores
  // the perturbed normal, z the shallow-water mix and w the visible bed.
  const layer=Fn(()=>{
    const result=vec4(0).toVar()
    If(water.greaterThan(.5),()=>{
      const lod=max(0,max(.001,pixel).mul(53).log2()).toVar()
      const uv=spill.select(spillUv,p).toVar()
      const a=sample(uv.mul(.103).add(time.mul(vec2(-.019,.013))),lod).rg.toVar()
      const b=sample(uv.yx.mul(.241).add(time.mul(vec2(.031,.017)),a.mul(.021)),lod.add(1)).gr.toVar()
      const c=sample(uv.mul(.476).add(time.mul(vec2(.025,-.036)),b.mul(.013)),lod.add(2)).rg.toVar()
      const slope=a.mul(.093).add(b.mul(.078),c.mul(.042)).toVar()
      If(buck.or(piper).or(calm),()=>{
        const edge=min(plaza.length().negate().add(9.1875),disc.length().sub(1.918)).toVar()
        If(buck,()=>{
          const d=vec2(local.dot(vec2(.88294759,-.46947156)),local.dot(vec2(.46947156,.88294759))).abs()
          edge.assign(min(min(d.x.negate().add(3.75),d.y.negate().add(5.85)),vec2(3.75,4.55).sub(d).dot(vec2(.6306,.7761))))
        })
        If(calm,()=>{
          edge.assign(min(disc.length().negate().add(1.661),disc.length().sub(.418)))
          slope.mulAssign(.20)
        }).Else(()=>{
          const at=buck.select(local.div(.068).add(vec2(416,160)),plaza.div(.06).add(vec2(160)))
            .add(a.mul(1.18),b.mul(.63)).toVar()
          const angle=time.mul(6.15).add(a.x.mul(.84),b.y.mul(.55))
          const spin=vec2(angle.cos(),angle.sin())
          const difference=d=>sample(at.add(d).div(512),0).ba.sub(sample(at.sub(d).div(512),0).ba).dot(spin)
          slope.addAssign(vec2(difference(vec2(.65,0)),difference(vec2(0,.65))).mul(.135,smoothstep(.026,.105,pixel).oneMinus()))
        })
        const shoal=smoothstep(.025,1.15,edge).oneMinus()
        const bed=p.sub(eye.xz.div(max(eye.length(),.001)).mul(shoal.mul(-.15).add(.23))).add(slope.mul(.25))
        const grain=texture(u.stone.value,bed.div(2.7)).level(lod.add(1)).g.div(u.stoneMean.value.y).clamp(.45,1.65)
        const caustic=smoothstep(.18,.57,a.sub(b).add(c.mul(.54)).length())
        const light=mix(1,grain,shoal.mul(.19).add(.28)).mul(caustic.mul(.31).add(.89),smoothstep(0,.15,edge).mul(.45).add(.55))
        result.assign(vec4(slope,shoal,light))
      }).Else(()=>{
        // Outside the two fountains, z in [-2,-1] encodes local flow.
        const flow=spill.select(1,n.xz.length().mul(11).saturate())
        const gust=smoothstep(.11,.55,a.add(b.mul(.66)).length())
        slope.mulAssign(gust.mul(.48).add(flow.mul(.52),.34))
        result.assign(vec4(slope,flow.sub(2),gust))
      })
    }).ElseIf(jet.greaterThan(.5),()=>{
      const spray=sample(spillUv.mul(.56).add(time.mul(vec2(.017,-.042))),1).rg
      result.w.assign(smoothstep(-.42,.42,spray.x.add(spray.y)))
    })
    return result
  })().toVar()
  // The bluer water of before, at the user's wish (1 January 2027); brown after street view looked yellow.
  const deep=mix(vec3(.014,.062,.076),base,.24)
  const tint=mix(deep,vec3(.074,.148,.12),layer.z.mul(.76)).mul(layer.w)
  const flow=layer.z.add(2), gust=layer.w, pond=layer.z.lessThan(0)
  const current=base.mul(gust.mul(.22).add(.67)).add(vec3(.023,.048,.051).mul(flow,gust))
  const rough=calm.select(.118,smoothstep(.009,.06,pixel).mul(.055).add(.152))
  return {bump:vec3(layer.x,0,layer.y),color:pond.select(current,tint),foam:layer.w,
    rough:rough.add(pond.select(flow.mul(.073).sub(.016),0))}
}

// Behind a closed window of the campus. By day a room is dark, at sunset a lamp is
// on in one of four, and in any light some have curtains and three of seven kinds
// of room a blind. After the glass branch of buildings.js, keep them together.
// own: the colour of the pane itself. taken: a window with a room of its own, not
// a wall of glass. low: not as high as a glass door. cloth: how much of the lamp
// comes through a curtain. Returns the colour, and how bright the lamp makes it.
const behindGlass=Fn(([pane,ray,face,distance,room,height,taken,low,own,cloth])=>{
  const back=pane.sub(ray.mul(2.35)).toVar(), shade=pane.sub(ray.mul(.34)).add(vec2(room.mul(2.3),0)).toVar()
  const wall=back.x.mul(1.46).add(back.y.mul(1.9).sin().mul(.41)).sin().mul(.5).add(.5).toVar()
  const curtain=smoothstep(.15,.87,shade.x.mul(1.81).add(shade.x.mul(.65).sin().mul(.56)).sin()).mul(mix(.4,1,taken)).toVar()
  const folds=shade.x.mul(31).add(shade.x.mul(26).sin().mul(.32),shade.y.mul(.15)).sin().mul(.18,smoothstep(16,46,distance).oneMinus(),taken).add(.82).toVar()
  const phase=fract(room.mul(.391).add(.29)).toVar(), bay=fract(room.mul(.618).add(.24))
  // A blind hangs close to the glass, down to where its cord was let go. It is darker
  // towards the sill, and no two in a row have the same grey.
  const slats=smoothstep(.62,.95,fract(pane.y.div(.05))).mul(-.34,smoothstep(6,18,distance).oneMinus()).add(1)
    .mul(pane.x.mul(.9).add(pane.y.mul(1.1),room.mul(2.4)).sin().mul(.17).add(height.mul(.16),.92)).toVar()
  const down=height.sub(ray.y.mul(.04)).sub(fract(phase.mul(7.3)).oneMinus()), soft=distance.mul(.0008).add(.008)
  const blind=smoothstep(soft.negate(),soft,down).mul(step(.63,bay),taken,low).toVar()
  const ceiling=smoothstep(.74,.98,height.sub(ray.y.mul(.61))).mul(taken)
  const inside=mix(own.mul(.68),vec3(.050,.064,.062),wall).toVar()
  inside.assign(mix(inside,vec3(.086,.093,.090).mul(folds,fract(phase.mul(3.1)).mul(1.4).add(.8)),curtain.mul(.72)))
  inside.assign(mix(inside,vec3(.155,.168,.165).mul(slats),blind))
  const glow=mix(wall.mul(.062).add(.045,ceiling.mul(wall.mul(.117).add(.05))),mix(folds,slats,blind).mul(cloth),max(curtain.mul(.94),blind))
  // Only a pale blind still shows from further off, under the sky in the glass. Of
  // the rest the mean light.
  const seen=smoothstep(.22,.76,face).mul(max(smoothstep(42,95,distance).oneMinus(),blind.mul(smoothstep(190,290,distance).oneMinus()))).toVar()
  const veil=smoothstep(20,70,distance).mul(-.45).add(.25)
  return vec4(mix(own,inside,seen.mul(blind.mul(veil).add(.68))),mix(height.mul(.075).add(.045),glow,seen))
})

// Walls that have stood outside: rain runs down them, some fields stay damp longer, and
// their foot is splashed from the ground. The soil of the paving scan drawn out in
// height, so two reads and no noise of its own. After weatherWall in buildings.js.
const weatherWall=(map,st,dx,dy,mask,near,pale)=>Fn(()=>{
  const out=vec3(1).toVar()
  If(mask.greaterThan(.004),()=>{
    const long=vec2(2.7,19), wide=vec2(11.3,9.1)
    const run=texture(map,st.div(long)).grad(dx.div(long),dy.div(long)).g.toVar()
    const field=texture(map,st.div(wide).add(.37)).grad(dx.div(wide),dy.div(wide)).g.toVar()
    const wet=smoothstep(.47,.74,run.mul(.66).add(field.mul(.34)))
    const foot=property('float','wallFoot').mul(run.mul(.9).add(.45))
    // From far off only the fields are left, the runs would repeat. Paint is cleaner.
    const dirt=wet.mul(near,.13).add(field.sub(.45).mul(.24),foot).mul(mask,mix(1,.7,pale))
    out.assign(vec3(1).sub(dirt.mul(vec3(.96,1,1.08))))
  })
  return out
})()

function campus(source,u,site,edges,reflections,outer,solid) {
  const m=standard(source)
  const ink=attribute('finish','vec4'), raw=ink.a.mul(255), tag=raw.round()
  const evening=level(u.evening)
  const night=u.nightMode ? level(u.nightMode) : step(.995,evening)
  const channel=is(tag,8).add(is(tag,10))
  const kind=site ? tag.mod(16) : mix(tag,mix(tag.sub(8),float(1),night),channel)
  const glass=site ? is(kind,1) : is(kind,1).add(step(16,tag))
  const base=ink.rgb.pow(2.2)
  const n=attribute('normal','vec3').normalize()
  let panes, gloss=float(.113)
  const facingEye=facing(n), grazing=facingEye.oneMinus().pow(4)
  // Tiles of paving and the small things have the same corners. What a slab says of its edges is
  // the place on the shared picture for a small thing. No small thing is drawn with the copy
  // for tiles without a fade, and nothing would work out its factors there: they were 0, black.
  const near=site && edges && !solid && !source.transparent ? gpuSmall({wear:u.paverWear?.value,n,tag,distance:cameraPosition.sub(positionWorld).length()}) : null
  if (site) {
    // Every vertex has the same tile radius. Keep it as an object uniform
    // rather than uploading a widened Uint32 per vertex on WebGPU.
    const reach=ofObject(512).onObjectUpdate(({object})=>
      2*(object.geometry.attributes.siteRange?.array?.[0] || 256))
    // Stand-ins for what fades out there fade in by the same pattern, see far in
    // props.js. With zero, which all other tiles have, everything passes.
    const from=ofObject(0).onObjectUpdate(({object})=>object.userData.siteFrom ?? 0)
    const metres=positionWorld.xz.sub(cameraPosition.xz).length().toVar()
    const cutoff=smoothstep(reach.mul(.88),reach,metres), entry=smoothstep(from.mul(.88),from.max(.001),metres)
    // The noise is never below zero, so nothing is discarded inside 88 % of the
    // reach. "solid" is the same material for a tile that lies wholly in there,
    // without the test (?fast=1, see solidTiles in fast.js).
    // fade: two levels of a small thing share the pixels, see small-things.js.
    if (!solid) {
      const fade=ofObject(new Vector2(0,1)).onObjectUpdate(({object})=>object.userData.fade ?? steady)
      const noise=interleavedGradientNoise(screenCoordinate.xy).toVar()
      const shown=noise.sub(max(cutoff,fade.x)).mul(fade.y).greaterThanEqual(0).and(noise.lessThan(entry))
      m.maskNode=near ? near.there.greaterThan(.5).and(shown) : shown
    }
    // Shadow passes bind the cascade camera, hundreds of metres from the
    // walker. Reusing the view fade there makes nearby roofs stop casting
    // as the view turns. props.js already limits opaque shadow casters.
    if (!source.transparent) m.maskShadowNode=float(1).greaterThan(0)
  }
  if (source.transparent) {
    m.colorNode=site ? vec3(.033,.073,.08) : base.mul(vec3(.55,.65,.68))
    m.opacityNode=mix(given(source.opacity),.85,grazing)
    m.roughness=.072
    m.emissiveNode=vec3(.027,.032,.04).mul(night)
    // Glass with a strong colour of its own (Koerner) mirrors in that colour too: the sunlit walls opposite made it beige from afar.
    const most=max(base.r,max(base.g,base.b)).max(.001), least=min(base.r,min(base.g,base.b))
    reflections?.apply(m,n,float(1),null,!site,null,site ? null : mix(vec3(1),base.div(most).mul(vec3(1,.82,1)).add(.05).mul(.72),smoothstep(.70,.84,least.div(most).oneMinus())))
    return m
  }
  const metal=is(kind,2), cedar=is(kind,5)
  const water=site ? is(kind,6) : float(0), jet=site ? is(kind,7) : float(0)
  // Modelled roads, walks and treads have no finish of their own: grey faces that look
  // up, of plain or masonry finish. The wall scan drew the marks of its formwork on
  // them. White paint, timber and turf keep the plain finish.
  const palest=max(base.r,max(base.g,base.b)), spread=palest.sub(min(base.r,min(base.g,base.b)))
  const walked=outer ? float(0) : is(tag,0).add(is(tag,4)).mul(step(.9,n.y),step(palest,.5),step(spread,palest.mul(.42)))
  const paver=site ? is(kind,9).add(is(kind,11),walked) : is(kind,11).mul(step(.88,n.y)).add(walked)
  const T=n.y.abs().greaterThan(.87).select(vec3(1,0,0),vec3(n.z,0,n.x.negate())).normalize()
  const B=n.cross(T).normalize()
  const P=positionWorld
  const st=vec2(T.dot(P),B.dot(P)), distance=cameraPosition.sub(P).length()
  const stone=site ? u.stone?.value : u.albedoScans?.value[0]
  const stoneN=site ? u.stoneN?.value : u.detailScans?.value[0]
  const stoneMean=site ? u.stoneMean?.value : u.averages?.value[0]
  const wood=site ? u.wood?.value : u.albedoScans?.value[2]
  const woodN=site ? u.woodN?.value : u.detailScans?.value[1]
  const woodMean=site ? u.woodMean?.value : u.averages?.value[2]
  const uv=st.div(site ? 2.18 : mix(4,.91,is(kind,7)))
  const grain=st.div(site ? 1.64 : 1.8), pane=vec2(T.dot(positionLocal),B.dot(positionLocal))
  let tint=null, texel=null, pairs=null
  let strength=site ? mix(.61,.23,is(kind,0)) : float(.41)
  if (!site) {
    // Masonry and granite share a sampler. A higher-resolution scan can
    // replace the backing array between frames, including on a cached LOD.
    // Sample one node twice. Two nodes would differ for the first frame after
    // that, and a shader built just then would exceed 16 textures.
    const shared=scans=>scans && texture(scans.value,vec2(0)).onRenderUpdate(()=>scans.value)
    const relief=shared(u.pairedScans), albedo=shared(u.pairedColors)
    // A stone that is modelled has its own joints. It takes the one large face
    // of the masonry scan, folded back at its edges.
    const block=is(kind,12).add(is(kind,13)), size=vec2(.28,.13), fold=st.div(3.55).div(size).mod(2).toVar()
    const face=vec2(.385,.488).add(size.mul(fold.sub(1).abs().oneMinus())), turn=mix(vec2(1),step(fold,vec2(1)).mul(2).sub(1),block)
    pairs=[[4,1,3.55],[6,3,2.65]].map(([id,layer,scale])=>{
      const mask=layer===1 ? is(kind,id).add(block) : is(kind,id), coord=layer===1 ? mix(st.div(scale),face,block) : st.div(scale)
      strength=mix(strength,layer===1 ? .81 : .66,mask)
      return {mask,coord,layer,scale,mean:u.averages.value[layer],relief,albedo,block,turn}
    })
    strength=mix(strength,.4,is(kind,13))
  }
  // Houses whose brick courses are modelled, see courses in buildings.js: height of a
  // course, foot of the first one in the house's own metres, 1. The bricks are the
  // brown faces of finish 0 and 4, with 2 not the palest of them, which is plaster.
  // Neither has the marks of a concrete wall or the blocks of the masonry scan.
  const course=site || outer ? null : ofObject(new Vector3()).onObjectUpdate(({object})=>object.userData.course ?? noCourse)
  const brown=course ? course.z.min(1).mul(is(tag,0).add(is(tag,4)),step(.06,base.r.sub(base.b)),step(n.y.abs(),.5)).toVar() : float(0)
  const laid=course ? brown.mul(max(step(course.z,1.5),step(base.b,.11))).toVar() : float(0)
  if (course) strength=strength.mul(brown.mul(is(tag,4).mul(.2).add(.65)).oneMinus())
  // The scan of all plain surfaces is concrete and has the marks of its formwork: hardly any of it on white paint.
  if (outer) strength=strength.mul(smoothstep(.44,.62,min(base.r,min(base.g,base.b))).mul(is(kind,0),.75).oneMinus())
  // 15 is the paint of a car: no metal, a clear coat that mirrors sky and street.
  const coat=outer ? is(kind,15) : float(0)
  const surface=glass.add(metal,coat).add(water).add(jet).add(paver).oneMinus()
  const fade=smoothstep(site?32:90,site?134:290,distance).oneMinus()
  let amount=mix(strength,.66,cedar).mul(fade).mul(surface)
  // Sports fields, raked sand, soil and court paint; sheets of metal. Not on the houses of the outer map.
  const fields=outer ? null : fieldKinds(ink,tag,n)
  if (fields) amount=amount.mul(fields.any.oneMinus())
  // The cool pale greys of roller doors and coated panels (USB, Angus, Ponderosa, Sauder; 207,212,217 the ICICS tower), finish 0: sheets too, and no concrete.
  let coated=site || outer ? null : step(min(ink.rgb.mul(255).sub(vec3(150,153,155)).abs().dot(vec3(1)),min(ink.rgb.mul(255).sub(vec3(165,168,173)).abs().dot(vec3(1)),ink.rgb.mul(255).sub(vec3(207,212,217)).abs().dot(vec3(1)))),1.2).mul(step(tag,.5)).toVar()
  // Smooth cladding, coated in a works and washed by every rain: no clouds, no runs, hardly a bulge, and a share of the sky in it, which keeps it bright in
  // the shade. 207,212,217 ICICS tower; 229,232,234 panels, 122,128,135 corners of Orchard Commons; 219,215,232 and 210,218,219 panes of the gymnasium.
  const sheetOf=()=>step([[207,212,217],[229,232,234],[122,128,135],[219,215,232],[210,218,219],[186,208,210],[96,108,122]].map(c=>ink.rgb.mul(255).sub(vec3(...c)).abs().dot(vec3(1))).reduce((a,b)=>min(a,b)),1.2).mul(step(tag,.5))
  const smooth=coated && sheetOf().toVar()
  if (smooth) {
    coated=max(coated,smooth).toVar()
    m.userData.openSheet=sheetOf
  }
  if (coated) amount=amount.mul(coated.oneMinus())
  // The scans are for walls. On the paint and the boards of a small thing they drew upright streaks,
  // which went away one level nearer. Concrete keeps its own.
  if (near) amount=amount.mul(near.small.mul(is(kind,4).oneMinus()).oneMinus())
  if (!site) {
    // Of the four pairs of scans a face shows one, and where amount is 0 none: paving, panes, metal,
    // far walls. Reading all eight for every pixel was a third of the cost of a wall.
    texel=property('vec3','wallTexel')
    tint=Fn(()=>{
      const out=vec3(1).toVar(), dx=st.dFdx().toVar(), dy=st.dFdy().toVar()
      const even=(c,mean)=>c.div(vec3(mean.x,mean.y,mean.z)).clamp(.22,2.4)
      const read=(map,at,size)=>texture(map,at).grad(dx.div(size),dy.div(size)).rgb
      const layer=(map,p)=>map.sample(p.coord).depth(p.layer>>1).grad(dx.div(p.scale),dy.div(p.scale)).rgb
      const [brick,board]=pairs
      texel.assign(vec3(.5,.5,.81))
      If(amount.greaterThan(0),()=>{
        If(brick.mask.greaterThan(.5),()=>{
          out.assign(even(layer(brick.albedo,brick),brick.mean).mul(mix(vec3(1),vec3(.994,.983,.975),brick.block)))
          if (brick.relief) texel.assign(layer(brick.relief,brick))
          texel.assign(vec3(texel.xy.sub(.5).mul(brick.turn).add(.5),texel.z))
        }).ElseIf(board.mask.greaterThan(.5),()=>{
          out.assign(even(layer(board.albedo,board),board.mean))
          if (board.relief) texel.assign(layer(board.relief,board))
        }).ElseIf(cedar.greaterThan(.5),()=>{
          if (wood && woodMean) out.assign(even(read(wood,grain,1.8),woodMean))
          if (woodN) texel.assign(read(woodN,grain,1.8))
        }).Else(()=>{
          const size=mix(4,.91,is(kind,7))
          if (stone && stoneMean) out.assign(even(read(stone,uv,size),stoneMean))
          if (stoneN) texel.assign(read(stoneN,uv,size))
        })
      })
      return out
    })().toVar()
  }
  if (site) {
    // Read only what shows: on paving, panes, water and small things amount is 0, and stone and timber exclude each other.
    texel=property('vec3','siteTexel')
    tint=Fn(()=>{
      const out=vec3(1).toVar(), dx=st.dFdx().toVar(), dy=st.dFdy().toVar()
      const read=(map,at,size)=>texture(map,at).grad(dx.div(size),dy.div(size)).rgb
      const even=(c,mean)=>c.div(vec3(mean.x,mean.y,mean.z)).clamp(.22,2.4)
      texel.assign(vec3(.5,.5,.81))
      If(amount.greaterThan(0),()=>{
        If(cedar.greaterThan(.5),()=>{
          if (wood && woodMean) out.assign(even(read(wood,grain,1.64),woodMean))
          if (woodN) texel.assign(read(woodN,grain,1.64))
        }).Else(()=>{
          if (stone && stoneMean) out.assign(even(read(stone,uv,2.18),stoneMean))
          if (stoneN) texel.assign(read(stoneN,uv,2.18))
        })
      })
      return out
    })().toVar()
  }
  let color=base.mul(mix(vec3(1),tint,amount)), sheen=null
  let bump=T.mul(texel.r.sub(.5)).add(B.mul(texel.g.sub(.5))).mul(amount)
  let rough=mix(.81,.55,cedar).add(texel.b.sub(.81).mul(amount))
  let metallic=metal.mul(.55).add(glass.mul(.29))
  let emission=vec3(0), clear=base.mul(vec3(.58,.77,.78)), turn=vec2(0)
  // 242: a shop window. Its colour is a place in the room behind it, or what
  // is lit from inside and mirrors nothing. No varyings of its own: a pane has
  // the same bytes in all corners, and WebGPU stops at 16.
  const shop=outer && is(raw,242), id=outer && ink.b.mul(255).round()
  const box=outer && shop.mul(step(6.5,id.mod(8)),step(15.5,id))

  if (!site) {
    // The campus brickwork uses staggered 228 x 79 mm courses.
    const pitch=vec2(.228,.079), grid=st.div(pitch)
    const cell=vec2(grid.x.add(grid.y.floor().mod(2).mul(.5)),grid.y)
    const aa=max(fwidth(st).mul(.5),vec2(.0001))
    const face=outer && brickFace(st,is(kind,7).mul(smoothstep(.0012,.005,max(aa.x,aa.y)).oneMinus())).toVar()
    let d=vec2(.5).sub(fract(cell).sub(.5).abs()).mul(pitch)
    if (outer) d=d.add(face.yz).toVar()
    const seam=smoothstep(vec2(.0045).sub(aa),vec2(.0045).add(aa),d).oneMinus()
    const wide=max(aa.x,aa.y), brick=is(kind,7), kept=smoothstep(.01,.04,wide).oneMinus()
    let joint=max(seam.x,seam.y).mul(brick,kept)
    if (outer) {
      // From a few steps on, joints melt into the colour of the wall; what is
      // left is that no brick has the colour of the next.
      const drawn=max(seam.x.mul(min(1,float(.0045).div(aa.x))),seam.y.mul(min(1,float(.0045).div(aa.y))))
      joint=mix(.13,drawn,smoothstep(.0035,.010,wide).oneMinus()).mul(brick,kept)
      const fired=hash(cell.floor()).toVar()
      color=color.mul(vec3(.27,.36,.42).mul(fired.x.sub(.5)).mul(brick,smoothstep(.014,.039,wide).oneMinus()).add(1)).mul(face.x)
      // The joint lies back: round edges, and a shadow under every brick.
      const edge=smoothstep(vec2(.0040),vec2(.0095).add(aa),d).oneMinus().mul(seam.oneMinus()).mul(sign(fract(cell).sub(.5)))
      bump=bump.add(T.mul(edge.x).add(B.mul(edge.y)).mul(brick,smoothstep(.0012,.005,wide).oneMinus(),.42))
    }
    if (!outer) {
      // Upright joints between the modelled courses, mortar in the level ones, which a flat
      // pier has only from here, and that no two bricks are alike.
      const height=positionLocal.y.sub(course.y).div(course.x.max(.01)).add(.043).toVar(), row=height.floor()
      const place=vec2(st.x.div(pitch.x).add(row.mod(2).mul(.5)),row).toVar()
      const upright=smoothstep(aa.x.negate().add(.0045),aa.x.add(.0045),fract(place.x).sub(.5).abs().negate().add(.5).mul(pitch.x)).oneMinus()
      color=color.mul(vec3(.27,.36,.42).mul(hash(place.floor()).x.sub(.5)).mul(laid,smoothstep(.014,.039,wide).oneMinus()).add(1))
      const level=smoothstep(aa.y.negate().add(.0035),aa.y.add(.0035),fract(height).sub(.5).abs().negate().add(.5).mul(course.x)).oneMinus()
      joint=max(joint,max(upright,level.mul(min(1,float(.0035).div(aa.y)))).mul(laid,kept))
    }
    color=mix(color,outer ? vec3(.235,.212,.182) : vec3(.29,.264,.224),joint.mul(.76))
    if (!outer) {
      // Dark window frames are bronzed metal, not black: a sheen of the sky, no grain of concrete.
      const dark=is(kind,0).mul(smoothstep(.022,.045,max(base.r,max(base.g,base.b))).oneMinus(),step(n.y.abs(),.5))
      color=mix(color,max(color,vec3(.014,.0144,.0149)),dark)
      rough=mix(rough,.6,dark)
      bump=bump.mul(dark.oneMinus())
    }
    // Dusk occupancy is encoded per corner. Resolve the flag before the
    // sill-to-head value interpolates across the window.
    const dusk=varying(is(raw.round().mod(16),1).mul(step(16,raw)))
    const room=raw.sub(9).div(32).floor()
    const lamp=mix(vec3(1,.56,.27),vec3(.93,.88,.84),fract(room.mul(.618).add(.24)))
    let glow, atDusk=lamp.mul(evening,.12)
    if (outer) {
      // About a third of the panes have a lamp, the others stay dark. The room
      // is brighter towards its ceiling, rooms 1, 4 and 6 have
      // folds of curtains and a blind drawn half down, shops use the others.
      const taken=varying(step(16,raw)), height=raw.sub(17).sub(room.mul(32)).div(16).clamp()
      const phase=fract(room.mul(.391).add(.29)), curtained=step(.63,fract(room.mul(.618).add(.24))), blind=curtained.mul(smoothstep(.52,.56,height))
      const folds=st.x.mul(31).add(st.x.mul(26).sin().mul(.32)).sin().mul(.13).mul(smoothstep(12,40,distance).oneMinus()).sub(.13).mul(curtained).add(1)
      glow=mix(height.mul(.115).add(.045),float(.052),blind).mul(phase.mul(.95).add(.5)).mul(folds).mul(taken)
    } else {
      const taken=step(16,raw), height=mix(.5,raw.sub(17).sub(room.mul(32)).div(16).clamp(),taken).toVar()
      const own=clear, eye=cameraPosition.sub(P).normalize(), face=n.dot(eye).abs()
      const view=Fn(()=>{
        const out=vec4(own,height.mul(.075).add(.045)).toVar()
        // From sill to head the byte rises by 16. No blind in a glass door.
        const low=smoothstep(1.9,2.1,fwidth(P.y).mul(16).div(max(fwidth(raw),.00001))).oneMinus().toVar()
        If(glass.greaterThan(.5).and(n.y.abs().lessThan(.15),distance.lessThan(290)),()=>{
          out.assign(behindGlass(pane,vec2(T.dot(eye),B.dot(eye)).div(max(face,.22)),face,distance,room,height,taken,low,own,mix(.030,.050,night)))
        })
        return out
      })().toVar()
      clear=view.rgb
      // Not all lamps are on yet, and by the light of the evening they are orange.
      const phase=fract(room.mul(.391).add(.29)), dimmer=evening.sub(phase.mul(.43)).mul(1.8).clamp().mul(phase.mul(.43).add(.72))
      atDusk=mix(vec3(1,.812,.613),vec3(1,.527,.245),step(3,room)).mul(view.a,dimmer,1.8)
      // At night every room is lit, some more than others, with the same curtains in it.
      glow=view.a.mul(1.36,mix(1,phase.mul(.8).add(.63),taken))
      // No two windows hang alike, and every pane bulges a little.
      turn=vec2(fract(room.mul(.618).add(.24)),fract(room.mul(.391).add(.29))).sub(.5).mul(.026).add(vec2(0,height.sub(.5).mul(.012))).mul(taken)
    }
    emission=glass.mul(mix(atDusk.mul(dusk),lamp.mul(glow),night))
    if (outer) emission=mix(emission,gpuShops({mask:shop,code:ink.rgb,eye:cameraPosition.sub(P).normalize(),T,B,N:n,distance,day:evening.oneMinus(),night:max(night,evening.mul(.8))}),shop)
    if (outer) {
      // Dressed panes draw their own room, see outer-panes.js.
      const taken=varying(step(16,raw))
      panes=gpuPanes({ink,coat,glass:glass.mul(box.mul(-.88).add(1)),kind:raw,n,P,evening,night,lit:mix(evening.mul(dusk).mul(3.2),taken,night)})
      emission=mix(emission,panes.lamp,panes.mask)
    }
    // 241 is the glass of a porch lamp.
    if (outer) emission=emission.add(vec3(2,1.2,.54).mul(is(raw,241)).mul(evening.max(night)))
  } else {
    const surface=siteWater(m,raw,water,jet,u,base,n)
    bump=bump.add(surface.bump)
    const foam=surface.foam
    color=mix(color,surface.color,water)
    color=mix(color,mix(vec3(.09,.18,.21),vec3(.69,.82,.84),foam),jet)
    rough=mix(rough,surface.rough,water)
    rough=mix(rough,foam.mul(.15).add(.12),jet)
    emission=vec3(2.4,1.44,.65).mul(is(tag,64)).mul(evening)
      .add(vec3(.087,.054,.035).mul(night).mul(glass))
    if (u.siteDetail?.value) {
      const body=is(tag.div(16).floor().mod(4),1)
      const leaf=Fn(()=>{
        const out=vec4(.5,.5,1,0).toVar(), dx=st.dFdx().div(.64).toVar(), dy=st.dFdy().div(.64).toVar()
        If(body.greaterThan(.5),()=>{ out.assign(texture(u.siteDetail.value,st.div(.64)).depth(0).grad(dx,dy)) })
        return out
      })().toVar()
      color=mix(color,base.mul(mix(vec3(.66,.83,.82),vec3(1.17,1.04,.73),leaf.a)).mul(leaf.b).mul(1.67),body)
      bump=bump.add(T.mul(leaf.r.sub(.5)).add(B.mul(leaf.g.sub(.5))).mul(body))
    }
  }

  if (outer) {
    // The houses of the outer map: siding, shingles, shakes, stone and the
    // leaves of hedges, see outer-skins.js.
    const looks=ink.rgb.mul(255).round().mod(2), hedge=is(kind,9)
    const skin=gpuSkins({kind,look:varying(looks.dot(vec3(1,2,4))),base,n,P}), leaf=gpuLeaf({mask:hedge,base,n,P,distance})
    color=mix(mix(color.mul(mix(1,skin.wear,surface)),skin.color,skin.mask),mix(leaf.color,vec3(.85,1,.95).mul(leaf.color.dot(vec3(.25,.60,.15))),night.mul(.6)),hedge)
    bump=mix(mix(bump,skin.bump,skin.mask),leaf.bump,hedge)
    rough=mix(mix(rough,skin.rough,skin.mask),leaf.rough,hedge)
    metallic=mix(metallic,skin.metal,skin.mask)
    // Leaves scatter and shingles are all edges: with the sheen of a smooth
    // surface hedges have white rims against the sun and roofs are pale.
    const sheen=m.setupSpecular
    m.setupSpecular=function() {
      sheen.call(this)
      specularF90.assign(mix(mix(1,.2,skin.mask.mul(step(.1,skin.metal).oneMinus())),.12,hedge))
    }
  }

  const joints=site && edges ? jointLanes(near?.small) : null, joint=joints && drawnJoints(joints,n,sunward).toVar()
  const edge=joints ? joints.distance.sub(joints.shape.x).mul(walked.oneMinus(),jointWorn(joints.shape)).toVar() : edges ? attribute('paverEdge','vec4').mul(65535*.0001) : null
  const slab=gpuPaver({paver,base,n,edge,stone,stoneN,stoneMean,wearMap:u.paverWear?.value})
  if (!outer) {
    // They are poured in one piece and washed by the rain: less dirt than on a slab.
    // Asphalt is grey all through, its grain comes from the relief of the slab.
    const tone=vec3(.2126,.7152,.0722), asphalt=walked.mul(is(tag,0),step(spread,.02),step(palest,.25))
    const worn=slab.color.dot(tone).div(base.dot(tone).max(.001)).sub(1)
    const tar=worn.mul(.42).add(slab.bump.x.add(slab.bump.z).clamp(-.25,.25).mul(.9),1).mul(smoothstep(.11,.21,palest).mul(-.22).add(1))
    slab.color=mix(mix(slab.color,base,walked.mul(.38)),base.mul(tar),asphalt)
  }
  color=mix(color,slab.color,paver)
  if (joint) {
    color=mix(color,base.mul(jointTone),joint.w)
    m.aoNode=jointShade
    m.userData.joints=true
    // Nothing mirrors the sky from the bottom of a joint.
    const gloss=m.setupSpecular
    m.setupSpecular=function() {
      gloss.call(this)
      specularColor.mulAssign(jointGloss)
      specularColorBlended.mulAssign(jointGloss)
      specularF90.mulAssign(jointGloss)
    }
  }
  if (!site && !outer && u.paverWear?.value) {
    const sheet=gpuMetal({metal:max(metal,coated),base,st,T,B,distance})
    color=mix(color,mix(sheet.color,base,smooth.mul(.85)),max(metal,coated))
    bump=bump.add(sheet.bump.mul(smooth.mul(.55).oneMinus()))
    const upright=surface.sub(coated.mul(.5),smooth.mul(.47)).add(metal.mul(.5)).mul(smoothstep(.35,.6,n.y.abs()).oneMinus(),smoothstep(150,290,distance).oneMinus())
    const washed=weatherWall(u.paverWear.value,st,dFdx(st).toVar(),dFdy(st).toVar(),upright,
      smoothstep(50,140,distance).oneMinus(),smoothstep(.35,.5,palest)).toVar()
    color=color.mul(washed)
    // Soffits, within 90 m; timber and metal have their own look.
    color=color.mul(underside(st,max(fwidth(st.x),fwidth(st.y)),surface.mul(cedar.oneMinus(),step(n.y,-.7),smoothstep(50,90,distance).oneMinus())))
    sheen=sheet.dull.add(washed.y.oneMinus().mul(1.5))
    const white=step(.85,ink.r)   // white coats are duller than silver ones
    rough=mix(mix(rough,sheen.add(.44),coated),mix(.40,.60,white),smooth)
    metallic=metallic.add(smooth.mul(mix(.58,.22,white)))
    m.userData.wallFoot=true
  }
  bump=mix(bump,slab.bump,paver)
  if (joint) bump=bump.mul(joint.w.oneMinus()).add(joint.xyz)
  rough=mix(rough,slab.rough,paver)
  let shine=float(.32)
  if (sheen) shine=shine.add(sheen)
  if (near) {
    // In place of the scans, not on top of them.
    const {factor,on,dust,water}=near, own=mix(mix(mix(roughness[0],roughness[1],metal),roughness[2],is(kind,4)),roughness[3],cedar).mul(near.gloss)
    // A scratch in dark paint is as pale as one in light paint: what brightens has a least colour to begin from.
    color=mix(color,base,on)
    color=color.mul(factor.min(1)).add(max(color,vec3(FLOOR)).mul(factor.sub(1).max(0)))
    bump=mix(bump,near.bump,on.min(1))
    const handled=mix(near.gloss,1,on.min(1))
    rough=mix(rough.mul(handled),own,on)
    shine=mix(shine.mul(handled),own,on)
    clear=clear.mul(factor)
    gloss=gloss.mul(near.gloss)
    // Not on lamps that glow, on water or leaves.
    const dry=step(tag,5.5).mul(glass.mul(.6).oneMinus()), soiled=dust.mul(strong.dust,dry).toVar(), wet=water.mul(strong.water,dry).toVar()
    color=mix(color,vec3(...dustColour),soiled.add(wet)).mul(wet.mul(.4).oneMinus())
    rough=rough.add(soiled.add(wet).mul(.5))
    shine=shine.add(soiled.add(wet).mul(.5))
    // No bake knows them, and the field only says how open the sky is above a place. An upright side
    // sees half of it and an underside none: without this every post in the shade was a grey one.
    const open=mix(1,openness(n.y),near.small)
    m.aoNode=joint ? jointShade.mul(open) : open
  }
  if (fields) {
    const px=P.dFdx().toVar(), pz=P.dFdy().toVar(), field=gpuField({kinds:fields,base,P,px,pz})
    color=mix(color,field.color,fields.any)
    bump=mix(bump,field.bump,fields.any)
    rough=mix(rough,field.rough,fields.any)
    // Blades and sand have no skin that mirrors the sky.
    const sky=m.setupSpecular, pitched=blades()
    m.setupSpecular=function() {
      sky.call(this)
      const dull=mix(1,pitched ? smoothstep(6,26,P.sub(cameraPosition).length()).mul(.30).add(.06) : .36,fields.turf.add(fields.sand,fields.soil).min(1))
      specularColor.mulAssign(dull)
      specularColorBlended.mulAssign(dull)
      specularF90.mulAssign(dull)
    }
  }
  const warp=sin(pane.mul(vec2(3.3,1.9)).add(sin(pane.yx.mul(3)).mul(.21)))
  bump=bump.add(T.mul(warp.x).add(B.mul(warp.y)).mul(glass).mul(.004))
  color=mix(color,clear,glass)
  if (outer) color=mix(color,vec3(.008),shop)
  if (panes) {
    color=mix(color,panes.color,panes.mask)
    bump=bump.add(panes.bump)
    metallic=metallic.mul(glass.oneMinus())
    gloss=mix(.113,panes.rough,panes.mask)
    m.setupLightingModel=panes.lighting
  }
  m.colorNode=color
  const normal=n.add(bump).normalize()
  m.normalNode=cameraViewMatrix.mul(vec4(normal,0)).xyz.mul(faceDirection)
  if (outer) {
    // A wall the sun only grazes would shade itself in upright stripes, one
    // for every few texels of the shadow map. Ask for its shadow further out.
    m.receivedShadowPositionNode=positionWorld.add(n.mul(smoothstep(.04,.34,n.dot(sunward)).oneMinus().mul(.11)))
  } else {
    // Paving casts a shadow too, and where it slopes the coarse shadow map of a phone
    // drew it in stripes: ripples on roads and walks. A hand's breadth clears them.
    m.receivedShadowPositionNode=positionWorld.add(n.mul(max(paver,fields.any).mul(.065)))
  }
  m.emissiveNode=emission
  m.roughnessNode=mix(mix(mix(rough,shine,metal),.34,coat),gloss,glass).clamp(.065,1)
  m.metalnessNode=metallic
  if (!outer) reflections?.apply(m,normal,glass,site?water:null,!site,site ? null : {N:n,side:T,up:B,turn,distance,evening,night})
  // With ?fast=1 the shadow shader of such a material leaves its colour out,
  // see gpu-shadow-plain.js.
  m.userData.plainShadow=!source.transparent && !(source.alphaTest>0)
  return m
}

export function gpuArchitecture(reflections) {
  const cache=new Map(), uniforms=new Map()
  const museum=gpuMuseum(reflections,standard), rooms=gpuRooms(reflections,standard)
  return function convert(mesh,material,solid=false) {
    const a=mesh.geometry?.attributes
    const beaty=material.name?.match(/^Beaty (Glass|Proxy|Lamp|Alloy|Bone|Surface)$/)?.[1]
    if (beaty) return museum(material,beaty)
    const room=material.name?.match(/^Room (Glass|Lamp|Alloy|Surface)(?: water| deck)?$/)?.[1]
    if (room) return rooms(material,room)
    if (a?.finish?.itemSize!==4) return null
    // Native unorm16x4 preserves the 0.1 mm scale without widening each
    // distance to a 32-bit integer when the WebGPU backend uploads it.
    if (a?.paverEdge) a.paverEdge.normalized=true
    const site=!!a?.siteRange || material.userData?.surfaceLight==='paving'
    const family=site?'site':'facade'
    // Panes are blended and keep their fade.
    const plain=solid && site && !material.transparent
    const key=[family,material.side,material.transparent,material.opacity,material.depthWrite,!!a?.paverEdge,
      material.userData?.vertexLight===true,material.userData?.outer===true].join(':')+(plain?':solid':'')
    if (!cache.has(key)) {
      if (!uniforms.has(family)) uniforms.set(family,bindings(material))
      const m=campus(material,uniforms.get(family),site,!!a.paverEdge,reflections,material.userData?.outer===true,plain)
      m.name='GPU '+family
      cache.set(key,m)
    }
    return cache.get(key)
  }
}
