// Leaves, bark, far pictures and the canopy for the node renderers. The same
// light as the campus trees: a leaf lets sun through and has a thin wax gloss.
import * as T from 'three/webgpu'
import {
  Fn, atan, attribute, cameraPosition, cameraProjectionMatrix, cameraViewMatrix, cameraWorldMatrix, dFdx, dFdy, frameId,
  diffuseColor, float, int, interleavedGradientNoise, mix, normalView, normalWorld, positionGeometry, positionView,
  positionViewDirection, positionWorld, screenCoordinate, select, smoothstep, texture, time, uniform, uniformArray, uv,
  varying, vec2, vec3, vec4,
} from 'three/tsl'

const root=attribute('root','vec4'), pose=attribute('pose','vec4'), more=attribute('more','vec4')
const p=positionGeometry, still_=cameraProjectionMatrix.element(2).xy.abs(),
  // The camera trembles by less than a pixel while the picture is averaged over
  // time; then the noise moves too and the dots melt.
  noise=interleavedGradientNoise(screenCoordinate.xy).add(select(still_.x.add(still_.y).greaterThan(0),float(frameId).mod(8).mul(.618034),0)).fract()
const flat=(xz,y)=>vec3(xz.x,y,xz.y)

class LeafLight extends T.PhongLightingModel {
  constructor(leaf,open,skin=leaf) { super(false); this.leaf=leaf; this.open=open; this.skin=skin }
  // The sky in the wax is not in the light of the sun: a sunny leaf is yellow green.
  sunny() { return diffuseColor.rgb.sub(veil.mul(this.skin)).max(0).mul(mix(vec3(1),vec3(.91,1.02,.60),this.skin)) }
  through() {
    const c=this.sunny()
    return c.mul(vec3(.60,.70,.36)).mul(mix(.8,1.15,smoothstep(.02,.22,c.g))).min(vec3(.14,.23,.075)).mul(this.leaf)
  }
  direct({lightDirection:L,lightColor,reflectedLight}) {
    const V=positionViewDirection, N=normalView
    const nl=N.dot(L), front=nl.saturate(), nv=N.dot(V).saturate()
    const forward=V.dot(L).negate().saturate().pow4()
    const through=this.through().mul(nl.negate().mul(.75).add(.25).max(0)).mul(forward.mul(.7).add(.82))
    const half=L.add(V), H=half.div(half.dot(half).max(.000001).sqrt()), nh=N.dot(H).saturate(), vh=V.dot(H).saturate()
    const a2=smoothstep(3,34,positionView.length()).mul(.10).add(.57).pow4()
    const D=a2.div(a2.sub(1).mul(nh.mul(nh)).add(1).pow2())
    const smith=q=>a2.add(a2.oneMinus().mul(q.mul(q))).sqrt()
    const G=float(.5).div(front.mul(smith(nv)).add(nv.mul(smith(front))).max(.0001))
    const wax=D.mul(G).mul(vh.oneMinus().pow(5).mul(.973).add(.027)).mul(front).mul(smoothstep(0,.18,nv)).mul(this.leaf.mul(.8).add(.1)).min(.035) // no leaf turns white against the sun
      // Far leaves hide each other's gloss: a crown against the light stays dark.
      .mul(smoothstep(30,150,positionView.length()).mul(-.8).add(1))
    reflectedLight.directDiffuse.addAssign(this.sunny().mul(front).mul(.973).add(through).add(wax).mul(lightColor).mul(this.open).mul(1/Math.PI))
  }
  indirect(builder) {
    const {irradiance,ambientOcclusion,reflectedLight}=builder.context
    const hemi=builder.lightsNode.getLightNodes(builder).find(node=>node.light?.isHemisphereLight)
    let light=diffuseColor.rgb.mul(irradiance)
    if (hemi) {
      const back=mix(hemi.colorNode,hemi.groundColorNode,normalWorld.dot(hemi.lightDirectionNode).mul(.5).add(.5))
      light=light.add(this.through().mul(back))
    }
    reflectedLight.indirectDiffuse.addAssign(light.mul(ambientOcclusion).mul(1.12/Math.PI))
  }
}

// The wax of a leaf mirrors the sky from every side: this takes the harsh
// yellow out of the green, most of all in the shade.
const veil=vec3(.016,.020,.044)
const CLEAR=.22 // share of a far crown that no haze covers

export function woodsSkins({leaves,pictures,normals,cells,spans,sun,state,mobile,nightRange,size}) {
  // Light that came off ground, sea and other trees, per time of day.
  const bounce=uniform(new T.Color()).onRenderUpdate((_,self)=>{
    const c=self.value.copy(sun.color).multiplyScalar(sun.intensity*(sun.userData.night ? nightRange : 1)/Math.PI)
    return state.baked===false ? c.setRGB(0,0,0) : c
  })
  // At night eyes see little colour, and the sky keeps a crown from going black.
  const moon=uniform(0).onRenderUpdate(()=>sun.userData.night ? 1 : 0)
  const nightly=c=>mix(c,vec3(.85,1,.95).mul(c.dot(vec3(.25,.60,.15))),moon.mul(.6))
  const L0=uniform(new T.Vector4()), L1=uniform(new T.Vector4()), L2=uniform(new T.Vector4()), Lcard=uniform(new T.Vector4()), Lbrush=uniform(new T.Vector4())
  const low0=uniform(new T.Vector4()), low1=uniform(new T.Vector4()), low2=uniform(new T.Vector4()), sheet=uniform(new T.Vector2())
  const shadowed=uniform(new T.Vector2(140,230)).onRenderUpdate((_,self)=>{ const f=sun.shadow?.camera?.far ?? 230; return self.value.set(f*.62,f*.97) })
  const toSun=uniform(new T.Vector3()).onRenderUpdate((_,self)=>self.value.copy(sun.position).normalize())
  const distance=cameraPosition.xz.sub(root.xz).length()
  // in: x to y, out: z to w. Both neighbours share one noise, so nothing doubles.
  const window_=limit=>varying(vec2(smoothstep(limit.x,limit.y,distance),smoothstep(limit.z,limit.w,distance)))
  const shown=fade=>noise.lessThan(fade.x).and(noise.greaterThanEqual(fade.y))
  function baked(part) {
    const a=attribute('low','vec4'), b=attribute('mid','vec4'), c=attribute('top','vec4')
    return varying(mix(mix(a,b,part.sub(.30).div(.32).saturate()),c,part.sub(.62).div(.30).saturate()))
  }
  // Past the shadow map the traced share of the sun takes over; between the
  // leaves of one crown their own depth stands for what no map can resolve.
  function open(part,own,depth,traced=false) {
    const s=attribute('sunny','vec4'), share=varying(mix(mix(s.x,s.y,part.sub(.30).div(.32).saturate()),s.z,part.sub(.62).div(.30).saturate()))
    const beyond=traced ? float(1) : smoothstep(shadowed.x,shadowed.y,positionView.z.negate())
    return mix(1,share.mul(1.15).min(1),beyond).mul(mix(1,own.mul(1.25).min(1).pow(.8),depth))
  }
  function lit(m,light,own) {
    // Eyes open up under the trees. The page has no such eyes outdoors, so
    // the deep shade keeps more sky than was traced.
    m.aoNode=light.a.pow(.62).mul(own.mul(.60).add(.40)).mul(1.35)
    m.emissiveNode=diffuseColor.rgb.mul(light.rgb).mul(own.mul(.65).add(.35)).mul(bounce).mul(1.1).add(vec3(.0024,.0037,.0033).mul(moon).mul(own.add(.25)))
  }
  // No two trees have the same green: lighter and darker ones, bluer and
  // yellower ones, and one broadleaf in eight is olive.
  const green=tone=>{
    const olive=select(root.w.mul(7.3).fract().greaterThan(.875).and(more.w.lessThan(3.5)),1,0)
    return mix(vec3(.94,1,1.07),vec3(1.06,1.01,.94),root.w.mul(3.7).fract()).mul(mix(.84,1.13,tone)).mul(mix(vec3(1),vec3(1.05,1.02,.86),olive))
  }
  const across=pose.xy.dot(pose.xy)
  const turned=v=>vec2(v.x.mul(pose.x).add(v.z.mul(pose.y)),v.z.mul(pose.x).sub(v.x.mul(pose.y)))

  // Sun flecks: holes across the sun that go through every crown behind each
  // other, a tenth of the area, from a hand to more than a metre wide.
  function holed(place,leafy) {
    const U=toSun.cross(vec3(0,1,0)).normalize(), V=U.cross(toSun), q=varying(vec2(place.dot(U),place.dot(V))), x=q.x, y=q.y
    const hole=x.mul(2.1).add(y.mul(.83).add(.6).sin().mul(1.7)).sin().mul(y.mul(2.4).add(x.mul(.71).sin().mul(1.9)).sin())
      .add(x.mul(6.3).add(y.mul(2.1)).add(y.mul(1.9).sin().mul(2)).sin().mul(y.mul(5.7).sub(x.mul(1.3)).add(x.mul(2.7).sin().mul(1.4)).sin()).mul(.45))
      .add(x.mul(.23).add(y.mul(.17).sin().mul(1.3)).sin().mul(y.mul(.29).add(x.mul(.13).sin().mul(1.1)).sin()).mul(.40))
    return leafy ? hole.lessThan(.72).or(leafy.lessThan(.5)) : hole.lessThan(.72)
  }
  function plant(limit,{gain=1,wind=1,low=false}={}) {
    const m=new T.MeshLambertNodeMaterial({side:T.DoubleSide,alphaTest:.45})
    m.shadowSide=T.DoubleSide
    const leaf=attribute('leaf','vec4'), part=p.y.mul(more.z), y=p.y.mul(pose.z)
    const at=turned(p).add(more.xy.mul(y))
    // Low plants keep the slope of the ground there in the place of the sun.
    const slope=attribute('sunny','vec4'), rise=low ? y.add(at.dot(slope.xy)) : y
    const still=vec3(root.x.add(at.x),root.y.add(rise),root.z.add(at.y))
    if (wind) {
      const gust=still.xz.dot(vec2(.32,.24)).add(time.mul(1.4)).sin(), flick=still.y.mul(3.1).add(still.x.mul(1.9)).add(time.mul(3.3)).sin()
      m.positionNode=still.add(vec3(.020,.004,.010).mul(gust.add(flick.mul(.45))).mul(leaf.z).mul(wind))
    } else m.positionNode=still
    m.castShadowPositionNode=still
    const g=attribute('normal','vec4').xyz, n=turned(g).div(across)
    m.normalNode=varying(cameraViewMatrix.mul(vec4(n.x,g.y.div(pose.z),n.y,0)).xyz).normalize()
    // Leaves deep in the crown are darker and bluer, the outer ones yellower.
    const each=pose.w.clamp(0,1), dead=select(pose.w.greaterThan(2.5),mix(vec3(1.30,.90,.66),vec3(1.12,1.03,1.65),pose.w.sub(3).clamp(0,1)),select(pose.w.greaterThan(1.5),mix(vec3(.95,.42,.36),vec3(2.5,1,.66),leaf.y.mul(5.3).add(root.w).fract()),vec3(1))), fresh=pose.w.negate().clamp(0,1), deep=leaf.y
    const shade=mix(vec3(.62,.70,.74),vec3(1.08,1.06,1.02),deep).mul(green(each)).mul(mix(vec3(1),vec3(.62,.95,1.02),fresh)).pow(vec3(2.2)).mul(gain).mul(dead)
    // Moss on the north side of every second trunk, as high as a man.
    const moss=select(root.w.mul(5.1).fract().greaterThan(.5),1,0).mul(smoothstep(-.1,.75,n.y.negate().sub(n.x.mul(.25)).add(y.mul(3.1).add(root.w.mul(40)).sin().mul(.35)))).mul(smoothstep(.9,2.6,y).oneMinus())
    const bark=mix(vec3(.72),vec3(1.1),each).mul(mix(.62,1,smoothstep(0,.07,part))).mul(mix(vec3(1),vec3(.46,.74,.22),moss))
    const green_=select(leaf.w.greaterThan(.25),1,0), colour=varying(mix(bark,shade,green_)), isLeaf=varying(green_), own=varying(leaf.x)
    const texel=texture(leaves).bias(-.45), step_=uv().mul(size[0])
    // Mip levels thin the leaves out; give the lost cover back.
    const level=dFdx(step_).dot(dFdx(step_)).max(dFdy(step_).dot(dFdy(step_))).log2().mul(.5).clamp(0,5)
    // The heads of cattails are dull brown, no glowing embers against the sun. Fallen leaves may be red.
    let tint=texel.rgb.mul(colour)
    if (low) { tint=tint.toVar(); tint=mix(tint,vec3(.60,.42,.27).mul(tint.dot(vec3(.35,.5,.15))),smoothstep(1.5,2.4,tint.r.div(tint.g.add(.001))).mul(varying(select(pose.w.greaterThan(1.5).and(pose.w.lessThan(2.5)),0,.85)))) }
    // A card seen from its edge would smear into a streak: its leaves shrink away before. Boughs of conifers lie flat and stay longer.
    const side=dFdx(positionView).cross(dFdy(positionView)).normalize().dot(positionView.normalize()).abs()
    const facing=low ? 1 : mix(1,select(uv().y.lessThan(.25),select(uv().x.mul(2).fract().greaterThan(.5),smoothstep(.20,.62,side),smoothstep(.12,.46,side)),smoothstep(.05,.22,side)),isLeaf)
    m.colorNode=vec4(nightly(tint.add(veil.mul(isLeaf))),texel.a.mul(level.mul(select(uv().y.greaterThan(.75).and(uv().x.lessThan(.5)),.09,.24)).add(1)).mul(facing))
    if (limit) {
      // Twigs end above the heads of people on a trail, and none hangs in the lens.
      const free=attribute('sunny','vec4').w
      // A bough goes as a whole: its byte says how high it reaches.
      const twig=varying(select(leaf.w.greaterThan(.25),leaf.w.mul(2.008).sub(1.008).mul(pose.z).div(more.z).add(.2).sub(leaf.y.mul(7.3).fract().mul(.9)),leaf.y.mul(pose.z).div(more.z)).sub(free))
      m.maskNode=shown(window_(limit)).and(twig.greaterThan(-.5).or(varying(free).lessThan(.05))).and(noise.lessThan(smoothstep(.35,1.1,positionView.length())))
      m.maskShadowNode=float(1).greaterThan(0)
    }
    if (!limit) m.maskShadowNode=holed(still,isLeaf)
    m.receivedShadowPositionNode=positionWorld.add(toSun.mul(isLeaf.mul(.55)))
    lit(m,baked(part),own)
    const open_=low ? own.mul(1.25).min(1).pow(.8) : open(part,own,limit===L2 ? .75 : .45)
    m.setupLightingModel=()=>new LeafLight(isLeaf,open_,isLeaf.mul(mix(.9,.3,smoothstep(20,80,positionView.length()))))
    return m
  }

  const rect=uniformArray(cells,'vec4'), span=uniformArray(spans,'vec4')
  function card(toLight) {
    const m=new T.MeshLambertNodeMaterial({side:T.DoubleSide,alphaTest:.45})
    m.shadowSide=T.DoubleSide
    const ortho=cameraProjectionMatrix.element(3).w.greaterThan(.5)
    const front=select(ortho,cameraWorldMatrix.element(2).xz,cameraPosition.xz.sub(root.xz)).add(vec2(.00001,0)).normalize()
    const right=vec2(front.y,front.x.negate()), form=int(more.w.add(.5)), box=span.element(form).toVar(), sx=across.sqrt()
    // Back into the tree's own axes, then the nearest of the painted sides.
    const mx=front.x.mul(pose.x).sub(front.y.mul(pose.y)), mz=front.x.mul(pose.y).add(front.y.mul(pose.x))
    const sides=box.w, index=atan(mx,mz).mul(sides.div(Math.PI)).add(.5).floor().add(sides.mul(2)).mod(sides.mul(2))
    const back=index.greaterThanEqual(sides), face=select(back,index.sub(sides),index)
    const cell=rect.element(form.mul(4).add(int(face.add(.5)))).toVar()
    const u=select(back,uv().x.oneMinus(),uv().x)
    const coord=varying(cell.xy.add(vec2(u,uv().y).mul(cell.zw.sub(vec2(2/2048,2/1024)).max(0)).add(vec2(1/2048,1/1024))))
    const up=mix(box.y,box.z,p.y).mul(pose.z), out=p.x.mul(box.x).mul(sx)
    const spot=vec3(root.x.add(right.x.mul(out)).add(more.x.mul(up)),root.y.add(up),root.z.add(right.y.mul(out)).add(more.y.mul(up)))
    m.positionNode=spot
    const texel=texture(pictures,coord).bias(-.5), step_=coord.mul(vec2(size[0],size[1]))
    const level=dFdx(step_).dot(dFdx(step_)).max(dFdy(step_).dot(dFdy(step_))).log2().mul(.5).clamp(0,5)
    const colour=varying(green(pose.w).pow(vec3(2.2)))
    m.colorNode=vec4(nightly(texel.rgb.mul(colour).add(veil.mul(1.25))),texel.a.mul(level.mul(.22).add(1)))
    if (toLight) { m.maskShadowNode=holed(spot); return m }
    const limit=select(form.equal(int(spans.length-1)),Lbrush,Lcard)
    m.maskNode=shown(window_(limit))
    const bump=texture(normals,coord), nx=bump.x.mul(2).sub(1).mul(varying(select(back,-1,1))), ny=bump.y.mul(2).sub(1)
    const nz=nx.mul(nx).add(ny.mul(ny)).oneMinus().max(.04).sqrt(), f=varying(front), side=varying(right)
    m.normalNode=cameraViewMatrix.mul(vec4(side.x.mul(nx).add(f.x.mul(nz)),ny,side.y.mul(nx).add(f.y.mul(nz)),0)).xyz.normalize()
    // Shadows fall on the crown and not on the flat picture: every leaf stands
    // where its painted relief puts it, so that no straight edge crosses a tree.
    const wide=varying(sx.mul(box.x)), relief=nz.mul(bump.z).mul(1.05).add(.05)
    // and no crown lies in the shadow of its own picture that faces the sun.
    const place=vec3(f.x.mul(relief).add(side.x.mul(nx).mul(.3)),ny.mul(.35),f.y.mul(relief).add(side.y.mul(nx).mul(.3))).mul(wide)
    const low=toSun.xz.length().max(.2), behind=varying(vec2(right.x.mul(out),right.y.mul(out))).add(place.xz).dot(toSun.xz.div(low)).negate().max(0)
    m.receivedShadowPositionNode=positionWorld.add(toSun.mul(behind.add(2.2).div(low))).add(place)
    const part=up.mul(more.z).div(pose.z), open_=open(part,bump.z,.85,mobile)
    lit(m,baked(part),bump.z)
    // A whole crown passes less light than one leaf.
    m.setupLightingModel=()=>new LeafLight(float(.42),open_,float(.3))
    // The crowns still tell apart where the air has taken everything else.
    m.setupFog=(builder,colour)=>{
      const clear=vec4(colour).toVar(), air=T.MeshLambertNodeMaterial.prototype.setupFog.call(m,builder,clear)
      return vec4(mix(air.rgb,clear.rgb,CLEAR),air.a)
    }
    return m
  }

  // The dark inside of the wood behind the far pictures. Never a surface of its own.
  const canopy=new T.MeshLambertNodeMaterial({side:T.DoubleSide})
  {
    const shade=varying(attribute('shade','float')), w=positionWorld
    const mottle=w.xz.mul(.61).add(w.y.mul(.37)).sin(), speck=mottle.x.mul(mottle.y).mul(.5).add(w.x.mul(1.7).add(w.y.mul(2.3)).sin().mul(w.z.mul(1.9).sub(w.y).sin()).mul(.5))
    canopy.colorNode=mix(vec3(.060,.080,.036),vec3(.120,.155,.062),speck.mul(.5).add(.5)).mul(shade.mul(.4).add(.8))
    canopy.maskNode=noise.lessThan(varying(smoothstep(sheet.x,sheet.y,cameraPosition.xz.sub(w.xz).length())))
    canopy.normalNode=cameraViewMatrix.transformDirection(vec3(0,1,0)) // seen from inside the wood it is as dark as leaves in shade, not black
    canopy.setupLightingModel=()=>new LeafLight(float(0),float(.2),float(0))
  }
  const near=[plant(L0),plant(L1),plant(L2,{wind:0})], under=[plant(low0,{wind:1.6,low:true}),plant(low1,{wind:0,low:true}),plant(low2,{wind:0,low:true})]
  return {
    plant:k=>near[k],low:k=>under[k],caster:plant(null,{wind:0}),card:card(false),sunCard:card(true),canopy,
    reach([a,b,c],brush,[la,lb,lc],far) {
      if (a) L0.value.set(-2,-1,a*.97,a*1.025)
      a ? L1.value.set(a*.97,a*1.025,b*.975,b*1.025) : L1.value.set(-2,-1,b*.975,b*1.025)
      L2.value.set(b*.975,b*1.025,c*.975,c*1.025)
      Lcard.value.set(c*.975,c*1.025,far*.97,far)
      Lbrush.value.set(brush[0],brush[1],far*.72,far*.80)
      if (la) low0.value.set(-2,-1,la*.82,la*1.05)
      la ? low1.value.set(la*.82,la*1.05,lb*.90,lb*1.05) : low1.value.set(-2,-1,lb*.90,lb*1.05)
      low2.value.set(lb*.90,lb*1.05,lc*.74,lc)
      sheet.value.set(Math.max(46,c*.72),Math.max(64,c*.95))
    },
  }
}
