// Leaves, bark, far pictures and the canopy. The same
// light as the campus trees: a leaf lets sun through and has a thin wax gloss.
import * as T from 'three/webgpu'
import {
  Fn, atan, attribute, cameraPosition, cameraProjectionMatrix, cameraViewMatrix, cameraWorldMatrix, dFdx, dFdy, floor, fract, frameId,
  diffuseColor, float, int, interleavedGradientNoise, mix, normalView, normalWorld, positionGeometry, positionView,
  positionViewDirection, positionWorld, screenCoordinate, select, smoothstep, texture, time, uv,
  varying, vec2, vec3, vec4,
} from 'three/tsl'
import { uniform, uniformArray } from './gpu-uniform.js'
import { lanternOnLeaves } from './gpu-street.js'
import { throughAir } from './gpu-air.js'
import { dressed, painted, seasons } from './season.js'
import { air, swayed, windAt } from './wind.js'

const root=attribute('root','vec4'), pose=attribute('pose','vec4'), more=attribute('more','vec4')
const p=positionGeometry, still_=cameraProjectionMatrix.element(2).xy.abs(),
  // The camera trembles by less than a pixel while the picture is averaged over
  // time; then the noise moves too and the dots melt.
  noise=interleavedGradientNoise(screenCoordinate.xy).add(select(still_.x.add(still_.y).greaterThan(0),float(frameId).mod(8).mul(.618034),0)).fract()
const flat=(xz,y)=>vec3(xz.x,y,xz.y)

class LeafLight extends T.PhongLightingModel {
  constructor(leaf,open,skin=leaf,gloss=float(.035),wax=veil) { super(false); this.wax=wax; this.leaf=leaf; this.open=open; this.skin=skin; this.gloss=gloss }
  // The sky in the wax is not in the light of the sun: a sunny leaf is yellow green.
  sunny() { return diffuseColor.rgb.sub(this.wax.mul(this.skin)).max(0).mul(mix(vec3(1),vec3(.91,1.02,.60),this.skin)) }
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
    const wax=D.mul(G).mul(vh.oneMinus().pow(5).mul(.973).add(.027)).mul(front).mul(smoothstep(0,.18,nv)).mul(this.leaf.mul(.8).add(.1)).min(this.gloss) // no leaf turns white against the sun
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
// yellow out of the green, most of all in the shade. Low plants stand under
// trees and houses and see less of the blue: with more of it they turned petrol.
const veil=vec3(.016,.020,.044), lowVeil=vec3(.018,.020,.022)
const CLEAR=.22 // share of a far crown that the fog at the end of the campus leaves alone

// The painted fern, blackberry, salmonberry and salal are bluer than any leaf:
// real ones throw back half as much red as green, and less blue than red.
const LEAFY=[1.42,1.05,.82]

export function woodsSkins({lowTone=[.9,.9,2.2],leaves,cells,spans,leafTones,barkTones,cardTones,seasonRows,sun,state,mobile,nightRange,sheet:leafSheet}) {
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

  // Low plants of the park take the measured leaf colours of its trees (more.w).
  // The colours of a sort: purple plum and green cherry share their leaves.
  const sort=int(more.w.add(.5)), toned=list=>uniformArray(list,'vec4').element(sort).xyz
  // One lone crown against the sky shows what a wood hides: gloss on whole
  // twigs, and twigs seen from their edge as thin lines.
  const alone=varying(uniformArray(leafTones,'vec4').element(sort).w)
  const leafTone=toned(leafTones), barkTone=toned(barkTones), cardTone=toned(cardTones)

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
      const here=windAt(root.xz), gust=still.xz.dot(vec2(.32,.24)).add(air.z.mul(1.4)).add(here.w).sin(), flick=still.y.mul(3.1).add(still.x.mul(1.9)).add(air.z.mul(3.3)).sin()
      m.positionNode=swayed(still,root.xyz,here).add(vec3(.020,.004,.010).mul(gust.add(flick.mul(.45))).mul(leaf.z).mul(wind).mul(here.z.mul(air.x)))
    } else m.positionNode=limit?swayed(still,root.xyz):still
    m.castShadowPositionNode=still
    const g=attribute('normal','vec4').xyz, n=turned(g).div(across)
    m.normalNode=varying(cameraViewMatrix.mul(vec4(n.x,g.y.div(pose.z),n.y,0)).xyz).normalize()
    // Leaves deep in the crown are darker and bluer, the outer ones yellower.
    const each=pose.w.clamp(0,1), dead=select(pose.w.greaterThan(2.5),mix(vec3(1.30,.90,.66),vec3(1.12,1.03,1.65),pose.w.sub(3).clamp(0,1)),select(pose.w.greaterThan(1.5),mix(vec3(.95,.42,.36),vec3(2.5,1,.66),leaf.y.mul(5.3).add(root.w).fract()),vec3(1))), fresh=pose.w.negate().clamp(0,1), ours=uniformArray(leafTones,'vec4').element(sort).w.greaterThan(0), conifer=uv().y.greaterThan(.2502).and(uv().y.lessThan(.4998),ours), deep=low ? leaf.y : select(conifer,leaf.y.mul(.62).add(.22),leaf.y)
    const shade=mix(vec3(.62,.70,.74),vec3(1.08,1.06,1.02),deep).mul(green(each)).mul(mix(vec3(1),vec3(.62,.95,1.02),fresh)).pow(vec3(2.2)).mul(gain).mul(dead)
    // Moss on the north side of every second trunk, as high as a man.
    const moss=select(root.w.mul(5.1).fract().greaterThan(.5),1,0).mul(smoothstep(-.1,.75,n.y.negate().sub(n.x.mul(.25)).add(y.mul(3.1).add(root.w.mul(40)).sin().mul(.35)))).mul(smoothstep(.9,2.6,y).oneMinus())
    const bark=mix(vec3(.72),vec3(1.1),each).mul(mix(.62,1,smoothstep(0,.07,part))).mul(mix(vec3(1),vec3(.46,.74,.22),moss))
    const green_=select(leaf.w.greaterThan(.25),1,0), needle=low ? null : varying(select(conifer,green_,0)), colour=varying(low ? mix(bark,shade.mul(mix(select(uv().y.greaterThan(.5).and(uv().y.lessThan(.75)).and(pose.w.lessThan(1.5)),vec3(...LEAFY),vec3(1)),vec3(...lowTone),more.w)),green_) : mix(bark.mul(barkTone),shade.mul(leafTone),green_)), isLeaf=varying(green_), own=varying(leaf.x)
    // Conifers of the outer map: a card shows sprays of half the size, further away of a third, else a bough reads as one big leaf. Those of cedars hang in strings, whole ones close by.
    const close=limit===L0 || mobile && limit===L1   // the nearest shape there is
    const fine=!low && limit ? needle.greaterThan(.5) : null, fir=uv().x.greaterThan(.5), cell=uv().mul(4), rows_=limit===L2 ? 3 : 2, set_=select(fir,vec2(rows_),close ? vec2(3,1) : vec2(4,2)), many=fine ? select(fine,select(fir,rows_,close ? 1.7 : 3),1) : float(1)
    // Every other column is set half a spray lower, that no rows show. Past the first metres those of firs stand close, and the blurred outline of the one big spray keeps the shape of the bough.
    const loose=vec4(.97,.97,.015,.015), box=limit===L0 ? loose : select(fir,vec4(.66,.93,.20,.05),loose), small=fract(cell).mul(set_)
    const at_=fine ? select(fine,floor(cell).add(fract(vec2(small.x,small.y.add(floor(small.x).mul(close ? select(fir,.5,0) : .5)))).mul(box.xy).add(box.zw)).div(4),uv()) : uv(), keen=fine ? select(fine,set_.mul(limit===L2 ? .60 : limit===L0 ? .36 : .48),vec2(.732)) : 1
    const texel=fine ? texture(leaves,at_).grad(dFdx(uv()).mul(keen),dFdy(uv()).mul(keen)) : texture(leaves).bias(-.45), step_=uv().mul(leafSheet).mul(many)
    const bough=fine && limit!==L0 ? select(fine.and(fir),smoothstep(.16,.40,texture(leaves).level(4.5).a),1) : 1
    // Mip levels thin the leaves out; give the lost cover back.
    const level=dFdx(step_).dot(dFdx(step_)).max(dFdy(step_).dot(dFdy(step_))).log2().mul(.5).clamp(0,5)
    const face=dFdx(positionView).cross(dFdy(positionView)).normalize().dot(positionViewDirection).abs()
    const whole=low ? float(1) : mix(1,smoothstep(.05,.24,face),alone.mul(isLeaf))
    // The heads of cattails are dull brown, no glowing embers against the sun. Fallen leaves may be red.
    let tint=texel.rgb.mul(colour)
    // The foot of a spray lies in the shade of its needles.
    if (!low) tint=tint.mul(mix(1,mix(.70,1.24,fract(at_.y.mul(4)).oneMinus()),needle))
    if (low) { tint=tint.toVar(); tint=mix(tint,vec3(.60,.42,.27).mul(tint.dot(vec3(.35,.5,.15))),smoothstep(1.5,2.4,tint.r.div(tint.g.add(.001))).mul(varying(select(pose.w.greaterThan(1.5).and(pose.w.lessThan(2.5)),0,.85)))) }
    // A card seen from its edge would smear into a streak: its leaves shrink away before. Boughs of conifers lie flat and stay longer.
    const side=dFdx(positionView).cross(dFdy(positionView)).normalize().dot(positionView.normalize()).abs()
    const facing=low ? 1 : mix(1,select(uv().y.lessThan(.25),select(uv().x.mul(2).fract().greaterThan(.5),smoothstep(.20,.62,side),smoothstep(.12,.46,side)),smoothstep(.05,.22,side)),isLeaf)
    m.colorNode=vec4(nightly(tint.add((low ? lowVeil : veil).mul(isLeaf))),texel.a.mul(bough,level.mul(select(uv().y.greaterThan(.75).and(uv().x.lessThan(.5)),.09,low ? .24 : mix(.24,limit===L2 ? .05 : limit===L0 ? .02 : .07,needle))).add(1)).mul(whole.min(facing)))
    if (limit) {
      // Twigs end above the heads of people on a trail, and none hangs in the lens.
      const free=attribute('sunny','vec4').w
      // A bough goes as a whole: its byte says how high it reaches.
      // Its tip that droops below the cut, away from the trunk, ends there: no bare rod over a walk.
      // On a lone tree both end nearly at one height, that no spray is left without its bough.
      const lone=uniformArray(leafTones,'vec4').element(sort).w.greaterThan(.25), chance=leaf.y.mul(7.3).fract()
      const twig=varying(select(leaf.w.greaterThan(.25),leaf.w.mul(2.008).sub(1.008).mul(pose.z).div(more.z).add(select(lone,chance.mul(-.45).sub(.05),chance.mul(-.9).add(.2))),select(leaf.w.greaterThan(.1).and(lone),y.sub(.05),leaf.y.mul(pose.z).div(more.z).min(select(ours.and(at.length().greaterThan(pose.z.div(more.z).mul(.14))),y.sub(.45),1e3)))).sub(free))
      m.maskNode=shown(window_(limit)).and(twig.greaterThan(-.5).or(varying(free).lessThan(.05))).and(noise.lessThan(smoothstep(.35,1.1,positionView.length())))
      m.maskShadowNode=float(1).greaterThan(0)
    }
    if (!limit) m.maskShadowNode=holed(still,isLeaf)
    m.receivedShadowPositionNode=positionWorld.add(toSun.mul(isLeaf.mul(.55)))
    lit(m,baked(part),own)
    if (!low) m.emissiveNode=m.emissiveNode.add(diffuseColor.rgb.mul(lanternOnLeaves(still,vec3(n.x,g.y.div(pose.z),n.y))).mul(own.mul(.65).add(.35)))
    const open_=low ? own.mul(1.25).min(1).pow(.8) : open(part,own,limit===L2 ? .75 : .45)
    m.setupLightingModel=()=>new LeafLight(isLeaf,open_,isLeaf.mul(mix(.9,.3,smoothstep(20,80,positionView.length()))),low ? undefined : mix(.035,.02,alone),low ? lowVeil : veil)
    return m
  }

  const rect=uniformArray(cells,'vec4'), span=uniformArray(spans,'vec4')
  function card(toLight,{pictures,normals,size,ours=false}) {
    const m=new T.MeshLambertNodeMaterial({side:T.DoubleSide,alphaTest:.45})
    m.shadowSide=T.DoubleSide
    const ortho=cameraProjectionMatrix.element(3).w.greaterThan(.5)
    const front=select(ortho,cameraWorldMatrix.element(2).xz,cameraPosition.xz.sub(root.xz)).add(vec2(.00001,0)).normalize()
    const right=vec2(front.y,front.x.negate()), form=sort, box=span.element(form).toVar(), sx=across.sqrt()
    // Back into the tree's own axes, then the nearest of the painted sides.
    const mx=front.x.mul(pose.x).sub(front.y.mul(pose.y)), mz=front.x.mul(pose.y).add(front.y.mul(pose.x))
    const sides=box.w.mod(8), index=atan(mx,mz).mul(sides.div(Math.PI)).add(.5).floor().add(sides.mul(2)).mod(sides.mul(2))
    const back=index.greaterThanEqual(sides), face=select(back,index.sub(sides),index)
    const cell=rect.element(int(box.w.div(8)).mul(4).add(int(face.add(.5)))).toVar()
    const u=select(back,uv().x.oneMinus(),uv().x)
    const coord=varying(cell.xy.add(vec2(u,uv().y).mul(cell.zw.sub(vec2(2/2048,2/1024)).max(0)).add(vec2(1/2048,1/1024))))
    const up=mix(box.y,box.z,p.y).mul(pose.z), out=p.x.mul(box.x).mul(sx)
    const spot=vec3(root.x.add(right.x.mul(out)).add(more.x.mul(up)),root.y.add(up),root.z.add(right.y.mul(out)).add(more.y.mul(up)))
    m.positionNode=spot
    const texel=texture(pictures,coord).bias(-.5), step_=coord.mul(vec2(size[0],size[1]))
    const level=dFdx(step_).dot(dFdx(step_)).max(dFdy(step_).dot(dFdy(step_))).log2().mul(.5).clamp(0,5)
    const own_=green(pose.w).pow(vec3(2.2)).mul(cardTone), colour=varying(own_)
    const worn=ours&&seasons ? dressed(vec3(own_.x.add(uniformArray(seasonRows,'float').element(sort).mul(8)),own_.yz),root.xyz,float(.45)) : null
    const green_=worn&&varying(vec4(worn.green,worn.gold.x)), gold_=worn&&varying(vec3(worn.gold.y,worn.keep,worn.prog.add(p.y.sub(.5).mul(1.6))))
    m.colorNode=vec4(nightly(worn ? painted(texel.rgb,green_.xyz,vec2(green_.w,gold_.x),1/.06,gold_.z.add(coord.x.mul(170).add(coord.y.mul(60)).sin().add(coord.y.mul(150).sub(coord.x.mul(70)).sin()).mul(.6))) : ours ? texel.rgb.mul(colour) : texel.rgb.mul(colour).add(veil.mul(1.25))),worn ? texel.a.mul(level.mul(.22).add(1)).mul(gold_.y) : texel.a.mul(level.mul(.22).add(1)))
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
    // Pictures of campus trees take no light that the trees themselves do not get, or they would change as one comes near.
    if (ours) { m.emissiveNode=vec3(0);m.aoNode=m.aoNode.mul(varying(uniformArray(cardTones,'vec4').element(sort).w)) }
    // A whole crown passes less light than one leaf.
    m.setupLightingModel=()=>ours ? new LeafLight(float(.42),open_,float(.3),undefined,vec3(0)) : new LeafLight(float(.42),open_,float(.3))
    // The crowns still tell apart where the air has taken everything else.
    m.setupFog=(builder,colour)=>{ const clear=vec4(colour).toVar(); return vec4(throughAir(clear.rgb,CLEAR),clear.a) }
    return m
  }

  // The dark inside of the wood behind the far pictures. Never a surface of its own.
  const canopy=new T.MeshLambertNodeMaterial({side:T.DoubleSide})
  {
    // On the shore (shore-woods.js, readCanopy) the number runs from 2 at the rim to 3 inside: there the sheet goes for those who look down on it. Its squares of 8 m ended as
    // a row of teeth on the sand, and the green floor of the slope lay hidden under it.
    const marked=varying(attribute('shade','float')), ours=marked.greaterThan(1.5), shade=select(ours,.35,marked), w=positionWorld
    const eyeward=cameraPosition.sub(w), fall=eyeward.y.div(eyeward.xz.length().max(1)), from=select(ours,smoothstep(.02,.16,fall).oneMinus(),1)
    const mottle=w.xz.mul(.61).add(w.y.mul(.37)).sin(), speck=mottle.x.mul(mottle.y).mul(.5).add(w.x.mul(1.7).add(w.y.mul(2.3)).sin().mul(w.z.mul(1.9).sub(w.y).sin()).mul(.5))
    canopy.colorNode=mix(vec3(.060,.080,.036),vec3(.120,.155,.062),speck.mul(.5).add(.5)).mul(shade.mul(.4).add(.8))
    canopy.maskNode=noise.lessThan(varying(smoothstep(sheet.x,sheet.y,cameraPosition.xz.sub(w.xz).length())).mul(from)).and(ours.not().or(marked.greaterThan(speck.mul(.16).add(2.66)))) // and a ragged rim of a few metres, above the ground
    canopy.normalNode=cameraViewMatrix.transformDirection(vec3(0,1,0)) // seen from inside the wood it is as dark as leaves in shade, not black
    canopy.setupLightingModel=()=>new LeafLight(float(0),float(.2),float(0))
  }
  const near=[plant(L0),plant(L1),plant(L2,{wind:0})], under=[plant(low0,{wind:1.6,low:true}),plant(low1,{wind:0,low:true}),plant(low2,{wind:0,low:true})]
  return {
    plant:k=>near[k],low:k=>under[k],caster:plant(null,{wind:0}),canopy,
    cards:atlas=>({card:card(false,atlas),sunCard:card(true,atlas)}),
    reach([a,b,c],brush,[la,lb,lc],far) {
      // The coarse picture of a phone shows the dots of a crown halfway between two
      // shapes, so few crowns may stand there.
      const u=mobile ? .985 : .975, v=mobile ? 1.015 : 1.025
      if (a) L0.value.set(-2,-1,a*.97,a*1.025)
      a ? L1.value.set(a*.97,a*1.025,b*u,b*v) : L1.value.set(-2,-1,b*u,b*v)
      L2.value.set(b*u,b*v,c*u,c*v)
      Lcard.value.set(c*u,c*v,far*.97,far)
      Lbrush.value.set(brush[0],brush[1],far*.72,far*.80)
      if (la) low0.value.set(-2,-1,la*.82,la*1.05)
      la ? low1.value.set(la*.82,la*1.05,lb*.90,lb*1.05) : low1.value.set(-2,-1,lb*.90,lb*1.05)
      low2.value.set(lb*.90,lb*1.05,lc*.74,lc)
      sheet.value.set(Math.max(46,c*.72),Math.max(64,c*.95))
    },
  }
}
