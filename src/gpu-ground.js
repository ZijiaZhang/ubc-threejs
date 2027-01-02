import { cover } from './beds.js'
import { REACH as COVER, coverOn, hides } from './low-cover-data.js'
import { OPEN, fallen, groundCover, lawn as lawnOf } from './grass-map.js'
import { hasPetals, petalsOnGround, strewnOn } from './season-fx.js'
import { LAYERS, autumnAt, carpet, freshly, lush, wetAt, witherAt, leafAt, leafTint, seasons, greenTint } from './season.js'
import { rough as isRough, bare } from './tier.js'
import { MeshStandardNodeMaterial, PhysicalLightingModel, StorageBufferAttribute } from 'three/webgpu'
import { DEPTH } from './shore.js'
import { shoreOn } from './shore-files.js'
import { seaSurface, seaSilt, shoreFinish, shoreNoise, shorePlace, shoreWay } from './gpu-shore.js'
import { SEA_MIRROR, SEA_CLEAR, SEA_AIR, SEA_FOG, SLABS, PAVERS, GRAVEL, ASPHALT, TRENCH } from './ground.js'
import { airHaze } from './gpu-air.js'
import { darkness } from './street-light.js'
import { garden as gardenLawn, paleRoad, paving, scatter, woodFloor, woodPath } from './gpu-outer-paving.js'
import {
  Fn, If, Loop, Break, exp, materialEnvIntensity, property, attribute, cameraPosition, cameraViewMatrix,
  positionWorld, normalGeometry, normalViewGeometry, faceDirection, time, texture,
  vec2, vec3, ivec2, float, int, mat3, abs, atan, clamp, dot, floor,
  fract, inverseSqrt, length, max, min, mix, output, select, sign, sin, smoothstep, step, varying, vec4, storage, uint,
} from 'three/tsl'
import { uniform } from './gpu-uniform.js'
import { sod, dense } from './sod.js'
// The colour of a mown lawn, for the blades and for the ground between and behind them (local trial).
export const GREEN=[.084,.115,.029], STRAW=[.235,.186,.092]
// For the corners of the blades, whose shader has no Fn round it.
export const cornerNoise=Fn(([p])=>noiseText(p)).setLayout({name:'cornerNoise',type:'float',inputs:[{name:'p',type:'vec2'}]})
// How a lawn is at a place stands in the map of the lawns, grass-map.js; the blades are made from the same.
const query = new URLSearchParams(globalThis.location?.search ?? '')
export const YELLOW = [.150,.140,.046]

// Use the survey's east/north frame and the same grid origins as ground.js.
// The derivatives belong to the continuous surface, before any tile lookup.
const garden = p => vec2(dot(p, vec2(.88294759,.46947156)), dot(p, vec2(-.46947156,.88294759)))
const unGarden = p => vec2(dot(p, vec2(.88294759,-.46947156)), dot(p, vec2(.46947156,.88294759)))
const rotate = p => vec2(dot(p, vec2(.6,-.8)), dot(p, vec2(.8,.6)))
const unRotate = p => vec2(dot(p, vec2(.6,.8)), dot(p, vec2(-.8,.6)))
const between = (x,a,b) => x.greaterThan(a).and(x.lessThan(b))
const slopeOf = scan => scan.xy.mul(2).sub(1)
const fade = (a,b,x) => smoothstep(a,b,x).oneMinus()
// The gradients of a read whose picture has only coarse detail: the short side of the footprint is widened until
// the long one is at most n times as long. Fewer steps along it, never less filtering.
const broaden = (a,b,n) => {
  const la = max(length(a),1e-9), lb = max(length(b),1e-9)
  return [a.mul(max(1,lb.div(la.mul(n)))), b.mul(max(1,la.div(lb.mul(n))))]
}

function hash(p,site=false) {
  const seed = site ? vec3(.1031,.1030,.0973) : vec3(.1031,.11369,.13787)
  const h = fract(p.xyx.mul(seed)).toVar()
  h.addAssign(dot(h,h.yzx.add(site ? 33.33 : 19.19)))
  return fract(h.xx.add(h.yz).mul(h.zy))
}

// ?noise=old: every corner by itself.
const fourAtOnce=query.get('noise')!=='old'
// What ?bench=ground leaves out of a shader while it is being made.
export const probe={}
function noiseText(p,site=false) {
  const cell = floor(p).toVar(), f = fract(p).toVar()
  const t = f.mul(f, vec2(3).sub(f.mul(2))).toVar()
  if (!fourAtOnce) return mix(mix(hash(cell,site).x,hash(cell.add(vec2(1,0)),site).x,t.x),
    mix(hash(cell.add(vec2(0,1)),site).x,hash(cell.add(1),site).x,t.x),t.y)
  // hash(corner).x of the four corners in one go: what two of them share is worked out once.
  const [sx,sy,sz] = site ? [.1031,.1030,.0973] : [.1031,.11369,.13787], K = site ? 33.33 : 19.19
  const xs = vec2(cell.x,cell.x.add(1)).toVar(), a = fract(xs.mul(sx)).toVar(), c = fract(xs.mul(sz)).toVar()
  const b = fract(vec2(cell.y,cell.y.add(1)).mul(sy)).toVar(), sum = a.add(c).toVar(), rest = a.mul(c).add(sum.mul(K)).toVar()
  const row = b=>{
    const d = sum.mul(b).add(rest).add(b.mul(K)).toVar()
    return fract(a.add(b).add(d.mul(2)).mul(c.add(d)))
  }
  const across = mix(row(b.x),row(b.y),t.y).toVar()
  return mix(across.x,across.y,t.x)
}
// A function of the shader with variables of its own: written out at forty places it filled the 8192 bytes that Safari grants one shader,
// and the ground near the outer houses was missing on phones.
const written=[['groundNoise',false],['slabNoise',true]].map(([name,site])=>Fn(([p])=>noiseText(p,site)).setLayout({name,type:'float',inputs:[{name:'p',type:'vec2'}]}))
export const noise=(p,site=false)=>probe.noise ? dot(p,vec2(1e-7)).add(.5) : written[+site](p)

// Individually modelled slabs sit above the terrain grid in Main Mall and
// the library courts. Match weatherPaver in paver-finish.js. The original
// four edge distances survive clipping at the streaming tile boundaries.
export function gpuPaver({paver,base,n,edge,stone,stoneN,stoneMean,wearMap}) {
  const bump = property('vec3','slabRelief'), rough = property('float','slabRoughness')
  const color = Fn(()=>{
    const result = base.toVar()
    const p = positionWorld, g = garden(p.xz.mul(vec2(1,-1)).sub(vec2(10.44009164,55.54872128)))
    const px = p.dFdx().toVar(), py = p.dFdy().toVar()
    const gx = garden(px.xz.mul(vec2(1,-1))), gy = garden(py.xz.mul(vec2(1,-1)))
    const dx = edge?.xz.dFdx().toVar(), dy = edge?.xz.dFdy().toVar()
    // Use the triangle plane, not the smooth normals interpolated across
    // a whole stone from the bevel vertices. Keep the underside double sided.
    const cross = px.cross(py)
    const face = cross.mul(inverseSqrt(max(1e-20,dot(cross,cross))))
    bump.assign(face.mul(faceDirection).sub(n))
    rough.assign(.86)
    If(paver.greaterThan(.5),()=>{
      If(abs(face.y).lessThan(.24),()=>{
        result.mulAssign(vec3(.74,.68,.61))
      }).Else(()=>{
        const pixel = max(length(gx),length(gy))
        const close = fade(.0035,.016,pixel), near = fade(.016,.075,pixel)
        const [bx,by] = broaden(gx,gy,4)
        const wear = wearMap ? texture(wearMap,g.div(5.83)).grad(bx.div(5.83),by.div(5.83)).rgb.toVar() : vec3(0)
        const run = noise(g.mul(.36),true), soil = noise(g.mul(2.57),true)
        const grit = float(.5).toVar(), sand = float(.5).toVar()
        If(near.greaterThan(0),()=>{ grit.assign(mix(.5,noise(g.mul(31.7),true),near)) })
        If(close.greaterThan(0),()=>{ sand.assign(mix(.5,noise(g.mul(168),true),close)) })
        const sediment = smoothstep(.31,.86,wear.g.add(run.sub(.5).mul(.22),soil.sub(.5).mul(.14)))
        const fissure = wear.b.mul(close,soil.mul(.36).add(.79))
        const fine = grit.sub(.5).mul(.39).add(sand.sub(.5).mul(.73))
        const batch = sin(vec2(dot(base,vec3(54,178,39)),dot(base,vec3(132,31,106)))).mul(.5).add(.5)
        const deposit = float(0).toVar(), damage = float(0).toVar()
        const bevel = float(0).toVar(), tilt = vec3(0).toVar()
        if (edge) {
          const size = edge.xz.add(edge.yw), short = min(size.x,size.y)
          const det = dx.x.mul(dy.y).sub(dy.x.mul(dx.y))
          If(short.greaterThan(.028).and(abs(det).greaterThan(1e-12)),()=>{
            const a = px.mul(dy.y).sub(py.mul(dx.y)).mul(sign(det)).normalize()
            const b = py.mul(dx.x).sub(px.mul(dy.x)).mul(sign(det)).normalize()
            const width = clamp(short.mul(.025),.0027,.0044)
            const loss = wear.r.mul(wear.r,clamp(short.mul(.12),.014,.032),batch.x.mul(.64).add(.36),close)
            const aa = max(vec2(.0005),abs(dx).add(abs(dy)).mul(.5))
            const d = max(vec2(0),min(edge.xz,edge.yw).add(fine.mul(.0024)))
            const side = sign(edge.xz.sub(edge.yw))
            const chip = fade(vec2(loss).sub(aa),vec2(loss.add(.002)).add(aa),d)
            // Beyond the edge of the top, on the rounding of a drawn joint, nothing lies.
            const lip = min(edge.xz,edge.yw).div(aa.mul(2)).add(1).saturate(), top = lip.x.mul(lip.y).toVar()
            damage.assign(max(chip.x,chip.y).mul(smoothstep(.0002,.004,loss),top))
            const r = fade(vec2(loss).sub(aa),vec2(loss.add(width)).add(aa),d)
              .mul(smoothstep(vec2(loss.sub(width)).sub(aa),vec2(loss).add(aa),d),
                min(vec2(1),vec2(width).div(aa.mul(2))),close,top)
            bevel.assign(max(r.x,r.y))
            tilt.assign(a.mul(side.x,r.x).add(b.mul(side.y,r.y)).mul(damage.mul(-.09).add(.33)))
            const dust = fade(vec2(loss),vec2(loss.add(.021)).add(aa),d)
            deposit.assign(max(dust.x,dust.y).mul(near,top))
          })
        }

        // Vary the cut of the concrete scan per stone. Remove wall form
        // marks from both channels so they cannot masquerade as joints.
        const uv = rotate(g).mul(.76).add(batch.mul(.8))
        const sx = rotate(gx).mul(.76), sy = rotate(gy).mul(.76)
        // Beyond, only the mean of the scan is left, and only in the roughness.
        const kept = fade(.075,.15,pixel).toVar(), scan = vec3(1).toVar(), detail = vec2(0).toVar()
        if (stone && stoneMean) If(kept.greaterThan(0),()=>{
          scan.assign(texture(stone,uv).grad(sx,sy).rgb.div(vec3(stoneMean.x,stoneMean.y,stoneMean.z)))
        })
        if (stoneN) If(near.greaterThan(0),()=>{ detail.assign(texture(stoneN,uv).grad(sx,sy).rg.sub(.5)) })
        const spacing = vec2(.25,.5)
        const marks = abs(fract(uv.sub(vec2(.014,.211)).div(spacing).add(.5)).sub(.5)).mul(spacing)
        const skin = smoothstep(.004,.022,min(marks.x,marks.y))
        const flake = mix(-.0112,skin.mul(clamp(dot(scan.sub(1),vec3(.31,.52,.17)),-.28,.32)),kept)
        const aggregate = clamp(flake.mul(1.29).add(fine.mul(.74)),-.39,.48)
        const dirt = run.mul(.16).add(soil.mul(.18),sediment.mul(.58),deposit.mul(grit.mul(.26).add(.14))).saturate()
        const damp = max(deposit,damage).mul(smoothstep(.34,.95,sediment.mul(.73).add(soil.mul(.37))))
        result.mulAssign(near.mul(aggregate.add(batch.x.sub(.5).mul(.115))).add(1,soil.sub(.5).mul(.22)))
        result.mulAssign(mix(vec3(1.04,1.075,1.13),vec3(.66,.645,.645),dirt.mul(.55)))
        const exposed = vec3(.112,.098,.084).mul(grit.mul(.37).add(.91,aggregate.mul(1.3)))
        result.assign(mix(result,exposed,damage).mul(vec3(.55,.61,.67).mul(fissure).oneMinus()))
        result.mulAssign(damp.mul(-.26).add(1,bevel.mul(.052)))
        const slope = unGarden(unRotate(detail.mul(skin))).mul(damage.mul(.93).add(1.95),near)
          .add(unGarden(vec2(sand,grit).sub(.5)).mul(.175))
        bump.addAssign(tilt.add(vec3(slope.x,0,slope.y.negate())).mul(faceDirection))
        rough.assign(clamp(aggregate.mul(.24).add(.69,batch.y.sub(.5).mul(.12),deposit.mul(.10),
          damage.mul(.16),fissure.mul(.097),damp.mul(-.24),sediment.mul(-.065),bevel.mul(-.063)),.37,.94))
      })
    })
    if (hasPetals) If(paver.greaterThan(.5).and(abs(face.y).greaterThan(.5)),()=>{result.assign(strewnOn(result,autumnLeaves))})
    return result
  })()
  return {color,bump,rough}
}

// Integrate both lips and the visible bed of the recessed joint over the
// footprint of a pixel. The parallax shift exposes one side of the joint.
function pavingEdges(unit,pitch,footprint,bond,chip,loss,rake) {
  const width = select(bond,.0023,.0032)
  const d = max(vec2(0),min(unit,unit.oneMinus()).mul(pitch).sub(chip))
  const aa = max(vec2(.00055),footprint.mul(.5))
  const resolve = fade(vec2(.21),vec2(.64),footprint.div(pitch))
  const scale = resolve.div(aa.mul(2))
  const cover = max(vec2(0),min(d.add(aa),vec2(width)).sub(max(d.sub(aa),vec2(width.negate())))).mul(scale)
  const shift = rake.mul(select(bond,.005,.0075))
  const at = sign(unit.oneMinus().sub(.5)).mul(d)
  const left = max(at.sub(aa),max(shift,vec2(0)).sub(width))
  const right = min(at.add(aa),min(shift,vec2(0)).add(width))
  const face = max(cover.sub(max(vec2(0),right.sub(left)).mul(scale)),vec2(0))
  const bevel = select(bond,.0032,.0044), edge = width.add(loss)
  const upper = d.add(aa).sub(edge).div(bevel).saturate()
  const lower = abs(d.sub(aa)).sub(edge).div(bevel).saturate()
  const rim = sign(unit.sub(.5)).mul(upper.sub(lower),vec2(2).sub(upper).sub(lower),bevel,.55,scale)
    .add(sign(shift).mul(face,.51))
  const broken = fade(vec2(edge).sub(aa),vec2(edge.add(.003)).add(aa),d).mul(resolve)
  const dust = fade(vec2(edge),vec2(edge.add(width.mul(7))).add(aa),d).mul(resolve)
  const joint = cover.x.oneMinus().mul(cover.y.oneMinus()).oneMinus()
  return {joint, rim, wall:max(face.x,face.y), deposit:max(dust.x,dust.y),
    damage:max(broken.x,broken.y).mul(smoothstep(.0001,.004,loss),joint.oneMinus())}
}

function pave({k,p,dx,dy,maps,crown,g,gx,gy,coarse,medium,age,grain,bank,margin,pixel,closeUp,toEye,eyeLift,
  sample,detail,color,slope,rough}) {
  crown.assign(surveyed(sample,maps,p,dx,dy).a.oneMinus())
  const bond = k.equal(17).and(between(g.x,-83.96,-75.30))
    .and(between(g.y,26.77,104).or(between(g.y,-94.55,-65.60)))
  const walk = k.equal(17).and(between(g.y,27,39.2).and(between(g.x,-75.275,-57.38))
    .or(between(g.y,-65.6,-62.17).and(between(g.x,-82.56,-55.42))))
  // Everywhere else the walks are concrete, poured in bays, see SLABS.
  const inside = ([x0,x1,y0,y1])=>abs(g.sub(vec2((x0+x1)/2,(y0+y1)/2))).lessThan(vec2((x1-x0)/2,(y1-y0)/2)).all()
  const slabs = SLABS.map(inside), pavers = inside(PAVERS).and(k.equal(17)).toVar(), gravel = inside(GRAVEL).and(k.equal(17)).toVar()
  // The terraces before the Nest are plain concrete.
  const terraces = length(p.sub(vec2(258.08,-40.65))).lessThan(29)
  const poured = k.equal(16).or(bond).or(walk).or(slabs.reduce((a,b)=>a.or(b)).and(terraces.not())).not().toVar()
  const pitch = select(bond,vec2(.28,.14),vec2(select(k.equal(16),1.8,select(walk,1.72,select(gravel,2.9,select(poured,1.5,select(pavers,.3,.6)))))))
  const grid = select(bond.or(walk),g,g.sub(vec2(12.25,-17.95))).div(pitch).toVar()
  If(bond,()=>{grid.x.addAssign(floor(grid.y).mul(.5))})
  const tile = floor(grid), unit = fract(grid)
  const pick = hash(tile), batch = hash(tile.add(134))
  const mirror = step(vec2(.5),batch).mul(2).sub(1)
  const local = unit.sub(.5).mul(mirror,pitch).div(pitch.x).add(.5)
  const sx = gx.mul(mirror).div(pitch.x), sy = gy.mul(mirror).div(pitch.x)
  // Beyond some 25 m the finest grain is smaller than half a step of the screen: there only its mean is left.
  const seen = fade(.2,.5,pixel).toVar()
  const face = vec3(0).toVar()
  If(k.equal(16),()=>{
    const uv = local.mul(.812).add(pick)
    color.assign(sample('gritColor',uv,sx.mul(.812),sy.mul(.812)).rgb.mul(vec3(1.04,1.12,1.22)))
    face.assign(detail(2,uv,sx.mul(.812),sy.mul(.812)).rgb)
  }).ElseIf(poured,()=>{
    // The scan of the grit runs on under the joints. Stretched across the walk
    // its relief is the mark of the broom that finished the wet surface.
    const broom = vec2(.35,2.2), tone = vec3(.2619,.2025,.1419).toVar()
    face.assign(vec3(.4999,.4976,.7680))
    If(seen.greaterThan(0),()=>{
      tone.assign(mix(tone,sample('gritColor',g.mul(.541).add(pick),gx.mul(.541),gy.mul(.541)).rgb,seen))
      face.assign(mix(face,detail(2,g.mul(broom).add(pick),gx.mul(broom),gy.mul(broom)).rgb,seen))
    })
    color.assign(mix(vec3(.30,.285,.25),tone.mul(vec3(1.04,1.12,1.22)),.35))
  }).Else(()=>{
    const uv = floor(pick.mul(6)).add(.053,local.mul(.894)).div(6)
    color.assign(sample('pavingColor',uv,sx.mul(.149),sy.mul(.149)).rgb.mul(vec3(1.095,1.16,1.30)))
    face.assign(sample('pavingDetail',uv,sx.mul(.149),sy.mul(.149)).rgb)
  })
  const uv = rotate(g).mul(.242).add(vec2(coarse,medium).mul(.11)).toVar()
  const ax = rotate(gx).mul(.242).toVar(), ay = rotate(gy).mul(.242).toVar()
  const fines = sample('gritColor',uv,ax,ay).g.sub(.199)
  const aggregate = vec3(.4999,.4976,.7680).toVar()
  If(seen.greaterThan(0),()=>{ aggregate.assign(mix(aggregate,detail(2,uv,ax,ay).rgb,seen)) })
  const wearUV = g.div(5.83), wx = gx.div(5.83), wy = gy.div(5.83)
  // Chips and cracks end at a joint: every slab takes its own piece of the scan,
  // which would repeat every 5.83 m. The short bricks keep the one address.
  const shift = select(bond,vec2(0),pick)
  const wear = (layer,offset=vec2(0))=>detail(layer,wearUV.add(shift,offset),wx,wy).a
  const sand = vec3(.5,.5,.769).toVar()
  const loss = float(0).toVar(), fracture = float(0).toVar(), fissure = vec2(0).toVar()
  If(closeUp.greaterThan(0),()=>{
    sand.assign(detail(2,g.mul(.713).add(.27),gx.mul(.713),gy.mul(.713)).rgb)
    const spall = wear(0)
    loss.assign(spall.mul(spall,select(bond,.014,.032),pick.x.mul(.64).add(.36),closeUp))
    fracture.assign(wear(2).mul(closeUp,medium.mul(.5).add(.75)))
    If(fracture.greaterThan(.03),()=>{
      const e = vec2(.001,0)
      fissure.assign(vec2(wear(2,e).sub(wear(2,e.negate())),wear(2,e.yx).sub(wear(2,e.yx.negate())))
        .mul(.24,smoothstep(.03,.33,fracture)))
    })
  })
  const grainSlope = slopeOf(sand).mul(closeUp)
  const pebble = smoothstep(.042,.142,fines.add(sand.z.sub(.769).mul(.35))).mul(closeUp)
  const [bx,by] = broaden(gx,gy,4), [cx,cy] = broaden(gx,gy,2)
  const silt = detail(1,wearUV,bx.div(5.83),by.div(5.83)).a.mul(.6).add(detail(1,rotate(g).div(21.6),rotate(cx).div(21.6),rotate(cy).div(21.6)).a.mul(.4))
  const sediment = smoothstep(.33,.8,silt.add(age.sub(.5).mul(.28)).sub(fines.mul(.27)))
  const rake = garden(toEye).div(max(eyeLift,.12)).mul(closeUp)
  const chip = clamp(fines.mul(-.011).add(grain.sub(.5).mul(.0016),dot(grainSlope,grainSlope).mul(.0012)),-.0012,.0023)
  const {joint,rim,deposit,damage,wall} = pavingEdges(unit,pitch,abs(gx).add(abs(gy)),bond,chip,loss,rake)
  const near = fade(.065,.55,pixel.div(pitch.y))
  const stain = smoothstep(.46,.81,age.add(grain.sub(.5).mul(.21)).sub(fines.mul(.36)))
  const traffic = select(bond,fade(.78,3.85,abs(g.x.add(79.63))),.39)
  const stone = hash(tile.add(vec2(47,-61))).sub(.5).mul(select(poured,.11,1))
  const polish = traffic.mul(deposit.oneMinus(),bank.oneMinus(),
    closeUp.mul(stone.x.mul(.31).add(grain.sub(.5).mul(.22))).add(1))
  const lip = min(1,length(rim).mul(1.5))
  const tracked = smoothstep(.68,.985,margin.add(grain.sub(.5).mul(.16))).mul(sediment.mul(.52).add(.42))
  const damp = max(deposit,damage).mul(smoothstep(.36,.97,stain.mul(.6).add(sediment.mul(.6),bank.mul(.54))))
  const dirt = stain.mul(.5).add(deposit.mul(grain.mul(.29).add(.18)),bank.mul(.55),sediment.mul(.65)).saturate()
  color.mulAssign(batch.x.sub(.5).mul(select(bond,.34,select(poured,.07,.16)),near).add(1,medium.sub(.5).mul(.21),clamp(fines.mul(1.56),-.25,.25)))
  color.mulAssign(vec3(.15,.042,-.072).mul(batch.y.sub(.5).mul(select(poured,.25,1)),near).add(1))
  color.mulAssign(mix(vec3(.965,1,1.055),vec3(.62,.61,.60),dirt.mul(.55,polish.mul(.38).oneMinus())))
  color.mulAssign(select(bond,vec3(.76,.62,.54),vec3(.94)))
  color.mulAssign(pebble.mul(.085).add(1,lip.mul(.065)))
  const exposed = vec3(.104,.094,.082).mul(grain.mul(.36).add(.77,clamp(fines.mul(3),-.43,.72),pebble.mul(.38)))
  color.assign(mix(color,exposed,damage).mul(vec3(.56,.61,.66).mul(fracture).oneMinus()))
  const dust = vec3(.037,.030,.023).mul(grain.mul(.71).add(.67,pebble.mul(.39)))
  color.assign(mix(color,dust,joint).add(exposed.mul(.76).sub(dust).mul(wall)))
  color.mulAssign(damp.mul(.31).oneMinus().mul(mix(vec3(1),vec3(.53,.46,.38),tracked)))
  If(pavers.or(gravel),()=>{
    color.mulAssign(select(gravel,vec3(.33,.345,.35).mul(fines.mul(4.5).add(1).clamp(.35,2.2)),vec3(.44,.45,.45)))
    const seam = min(unit,unit.oneMinus()).mul(pitch), moss = fade(.006,.060,min(seam.x,seam.y).add(medium.sub(.5).mul(.11),grain.sub(.5).mul(.05)))
    color.assign(mix(color,vec3(.046,.060,.017).mul(grain.mul(.7).add(.65)),moss.mul(select(gravel,.62,0))))
  })
  const relief = slopeOf(face).mul(mirror,closeUp.mul(.085).add(.81))
    .add(unRotate(slopeOf(aggregate)).mul(closeUp.mul(.09).add(.34)))
    .mul(joint.mul(.78).oneMinus()).add(grainSlope.mul(joint.mul(.18).add(.22)),stone.mul(.055,near),grainSlope.mul(damage,.58))
  slope.assign(unGarden(relief.mul(polish.mul(.38).add(damp.mul(.52)).oneMinus()).add(rim,fissure)))
  const micro = aggregate.z.sub(.769).mul(.69).add(sand.z.sub(.769).mul(.44)).sub(pebble.mul(.046))
  rough.assign(clamp(face.z.sub(.78).mul(1.21).add(.667,stone.y.mul(.17,near),polish.mul(-.136),
    joint.mul(.132),damp.mul(-.29),fines.mul(.26),damage.mul(.14),fracture.mul(.095),
    sediment.mul(-.095),tracked.mul(.13),closeUp.mul(micro.sub(lip.mul(.093)))),.345,.92))
}

function lawn(surface) {
  const {k,p,dx,dy,age,medium,grain,bank,verge,wood,beach,margin,closeUp,sample,detail,color,slope,rough,state,street} = surface
  const scale = select(k.equal(8),.72,select(k.equal(7),.55,.44))
  const uv = p.mul(scale), alt = rotate(p).mul(.324).add(.317)
  const ax = rotate(dx).mul(.324), ay = rotate(dy).mul(.324)
  const weight = smoothstep(.2,.8,age).mul(.67)
  // Among the tufts one looks down into their shade, not at a photograph of
  // grass: blur the scan there and darken it. Mown lawns have no tufts.
  const tall = beach || street ? null : select(k.equal(5),fade(5,15,length(surface.toEye)).mul(bank.oneMinus()),0).toVar()
  if (tall && state) tall.mulAssign(state.y.add(state.z,state.w).mul(8).saturate().oneMinus())
  const blur = tall ? tall.mul(.4).add(1) : 1
  const blades = mix(sample('grassColor',uv,dx.mul(scale).mul(blur),dy.mul(scale).mul(blur)).rgb,
    sample('grassColor',alt,ax.mul(blur),ay.mul(blur)).rgb,weight)
  const scan = detail(0,uv,dx.mul(scale),dy.mul(scale))
  const tint = select(k.equal(8),vec3(.15,.52,.47),vec3(.263,.56,.246)).toVar()
  If(k.equal(0).or(k.equal(3)),()=>{tint.assign(vec3(.39,.49,.27))})
  If(k.equal(4).or(k.equal(2)),()=>{tint.assign(beach ? vec3(.33,.44,.17) : vec3(.195,.45,.20))})
  if (beach) If(k.equal(5),()=>{tint.assign(vec3(.30,.50,.20))})
  const dry = smoothstep(.44,.82,age.add(grain.mul(.115)))
  const moisture = mix(beach ? vec3(.92,.96,.82) : vec3(.74,.89,.91),beach ? vec3(1.26,1.10,1.12) : vec3(1.64,1.06,1.24),dry)
  const blend = weight.mul(closeUp).toVar()
  const relief = slopeOf(scan).toVar(), dull = scan.z.toVar()
  If(blend.greaterThan(0),()=>{
    const altScan = detail(0,alt,ax,ay).toVar()
    const gain = inverseSqrt(blend.mul(2,blend.oneMinus()).oneMinus())
    relief.assign(mix(relief,unRotate(slopeOf(altScan)),blend).mul(gain))
    dull.assign(mix(dull,altScan.z,blend))
  })
  slope.assign(relief.mul(closeUp.mul(.16).add(.55)))
  rough.assign(mix(.89,dull,closeUp.mul(.22).add(.46)))
  const thatch = smoothstep(.055,.23,blades.r.sub(blades.g)).mul(dry,closeUp)
  tint.mulAssign(mix(vec3(1),vec3(1.27,.96,.92),thatch))
  const shade = closeUp.mul(.14,fade(.065,.2,blades.g)).oneMinus()
  color.assign(mix(blades.mul(tint,moisture,shade,grain.mul(.35).add(.82)),vec3(.071,.042,.019),bank.mul(.71)))
  if (sod && !beach && !street) {
    const turf = select(k.equal(5),bank.oneMinus(),0).toVar(), away = length(surface.toEye)
    surface.scan0 = blades.toVar()
    If(turf.greaterThan(0),()=>{
      const light = blades.dot(vec3(.3,.6,.1)).div(.251).clamp(.45,1.9)
      const pace = noise(p.mul(.83).add(41)), lawn1 = vec3(...GREEN).mul(mix(1,light,closeUp.mul(.35).add(.55)),pace.mul(.30).add(1.0),grain.mul(.24).add(.88))
      color.assign(mix(color,lawn1,turf))
      // Between the blades it is dark. Where they thin out the ground takes over.
      if (!bare()) color.mulAssign(mix(1,.52,fade(6,26,away).mul(turf,dense ? 1 : .35)))
    })
    turfCover.assign(turf)
  } else if (tall) color.mulAssign(mix(vec3(1),vec3(.83,.85,.77),tall))
  // The lawns of the homes. The campus has no state and stays as it is.
  if (state) {
    if (street) {
      gardenLawn({hash,noise},surface,blades,state)
      color.assign(mix(color,vec3(.082,.060,.040).mul(grain.mul(.5).add(.7)),smoothstep(.52,1,bank.mul(1.25).add(medium.sub(.5).mul(.25))).mul(.8)))
    } else If(k.equal(0).or(k.equal(3)).or(k.equal(5)).and(state.y.add(state.z,state.w).greaterThan(0)),()=>{
      const ours=smoothstep(0,.14,state.y.add(state.z,state.w)).mul(select(surface.p.x.lessThan(480).and(surface.p.y.lessThan(640)),smoothstep(0,.04,state.z).max(smoothstep(.34,.50,state.y)),1)), lawn0=color.toVar(), rough0=rough.toVar(), slope0=slope.toVar()
      gardenLawn({hash,noise},surface,blades,state)
      color.assign(mix(lawn0,color,ours))
      rough.assign(mix(rough0,rough,ours))
      slope.assign(mix(slope0,slope,ours))
      woodFloor({hash,noise},surface,state)
    })
  }
  if (street) return
  if (beach) {
    // By the sea the grass dries out in patches of a few metres.
    const tuft = shoreNoise(p.mul(2.3).add(13)).toVar(), straw = smoothstep(.42,.62,shoreNoise(p.mul(.19).add(31)).mul(.46).add(shoreNoise(p.mul(.61).add(7)).mul(.28),tuft.mul(.26)))
    color.assign(mix(color,vec3(.172,.145,.068).mul(blades.g.mul(4.6).add(.45),grain.mul(.30).add(.70,tuft.mul(.32))),straw.mul(.62)))
    // Between the logs and the path of the wide beach a quarter is sand, dark with soil.
    const bald = smoothstep(1850,1950,p.x).mul(smoothstep(.54,.70,shoreNoise(p.mul(.8).add(3)).mul(.5).add(tuft.mul(.5),grain.sub(.5).mul(.10))))
    color.assign(mix(color,varying(shorePlace(positionWorld.xz.mul(vec2(1,-1)))).mul(vec3(.68,.61,.50),grain.mul(.3).add(.72)),bald.mul(.74)))
    // Grit that feet and wheels carry from the path into the grass.
    const spill = smoothstep(.56,.70,verge.mul(.86).add(grain.sub(.5).mul(.42),medium.sub(.5).mul(.30))).toVar()
    If(spill.greaterThan(0),()=>{
      // It has the colour of the path at the edge; under closed crowns it is soil.
      const rim = smoothstep(.42,.74,verge).toVar()
      const loose = vec3(.86,.98,1.10).mul(age.mul(.5).add(.70)), path = vec3(1.06,1.28,1.64).mul(age.mul(.28).add(.88,bank.mul(-.23,rim.oneMinus())))
      const grit = sample('gritColor',p.div(1.51),dx.div(1.51),dy.div(1.51)).rgb.mul(
        mix(mix(loose,path,rim),vec3(.40,.31,.23).mul(age.mul(.5).add(.75)),wood))
      color.assign(mix(color,grit,spill.mul(.88)))
      slope.mulAssign(spill.mul(-.6).add(1))
      rough.assign(mix(rough,.92,spill))
    })
  } else If(margin.greaterThan(0),()=>{
    const earth = sample('mulchColor',p.mul(.94),dx.mul(.94),dy.mul(.94)).rgb
    const bark = sample('mulchDetail',p.mul(.94),dx.mul(.94),dy.mul(.94)).rgb
    const grit = smoothstep(.085,.251,earth.r)
    const cut = margin.add(grain.sub(.5).mul(.34),medium.sub(.5).mul(.20),grit.sub(.5).mul(-.17))
    const scuff = smoothstep(.2,.78,margin).mul(grain.mul(.56).add(.23))
    const soil = smoothstep(.63,.98,cut).mul(smoothstep(.08,.68,margin))
    const occlusion = smoothstep(.74,1,margin).mul(grain.mul(-.23).add(.44))
    const roots = mix(vec3(.026,.015,.008),earth.mul(vec3(.64,.68,.58)),.84)
    color.mulAssign(mix(vec3(1),vec3(1.15,.87,.73),scuff))
    color.assign(mix(color,roots,soil).mul(occlusion.oneMinus()))
    slope.assign(mix(slope,slopeOf(bark).mul(.81),soil))
    rough.assign(mix(rough,grit.mul(.13).add(.81),soil))
  })
  // Dry grass, bare soil and fallen leaves on the knoll before the Nest and in the oak grove beside it (local trial).
  if (!beach) {
    const knoll=fade(24,27,length(p.sub(vec2(253,-43)))).toVar(), grove=fade(.9,1.05,length(p.sub(vec2(192,32)).div(vec2(38,46)))).toVar()
    If(knoll.add(grove).greaterThan(0),()=>{
      const wide=noise(p.mul(.21).add(5)), mid=noise(p.mul(.9).add(17)), fine=noise(p.mul(4.7).add(3)), rot=noise(p.mul(17))
      const trunks=[[245.1,-49.3],[243.8,-32],[241,-37.8],[246.4,-52.5]].map(q=>length(p.sub(vec2(...q))))
      const near=trunks.reduce((a,b)=>a.min(b))
      const under=fade(3,9,near).mul(knoll).max(grove.mul(.8)).toVar()
      const straw=smoothstep(.40,.68,wide.mul(.5).add(mid.mul(.32),fine.mul(.18),smoothstep(86.6,88.6,positionWorld.y).mul(.10))).mul(knoll.mul(.78).max(grove.mul(.42)))
      color.assign(mix(color,vec3(.150,.122,.060).mul(blades.g.mul(4.2).add(.5),rot.mul(.4).add(.8)),straw))
      const bare=fade(.5,2.9,near.add(mid.mul(1.6)).sub(.5)).mul(knoll).max(smoothstep(.50,.66,wide.mul(.55).add(mid.mul(.3),fine.mul(.15))).mul(grove)).toVar()
      const earth=sample('mulchColor',p.mul(.94),dx.mul(.94),dy.mul(.94)).rgb.mul(vec3(1.05,.92,.80))
      color.assign(mix(color,earth.mul(fine.mul(.4).add(.8)),bare.mul(.82)))
      const leaf=smoothstep(.66,.74,rot.mul(.62).add(fine.mul(.38))).mul(under,mid.mul(.7).add(.3))
      color.assign(mix(color,mix(vec3(.17,.095,.040),vec3(.24,.17,.075),mid),leaf.mul(.75)))
      color.mulAssign(under.mul(-.10).add(1))
    })
  }
}

// The same sparse set of two-metre cells excludes grass around Main Mall's
// oaks. Follow overflow entries to blend the soil underneath adjacent trees.
function oakSoil({k,p,g,dx,dy,toEye,grain,medium,sample,color,slope,rough},plot,rect) {
  const tile = floor(g.mul(.5)).sub(rect.xy)
  const inside = tile.x.greaterThanEqual(0).and(tile.y.greaterThanEqual(0))
    .and(tile.x.lessThan(rect.z)).and(tile.y.lessThan(rect.w))
  const near = fade(19,31,length(toEye))
  If(k.lessThanEqual(7).and(inside).and(near.greaterThan(0)),()=>{
    const tree = plot.load(ivec2(tile)).toVar()
    If(tree.z.greaterThan(0),()=>{
      const uv = p.mul(.74), ax = dx.mul(.74), ay = dy.mul(.74)
      const chips = vec3(0).toVar(), fleck = float(-1).toVar()
      const cover = float(0).toVar(), contact = float(0).toVar()
      Loop(tree.z.greaterThan(0),()=>{
        const delta = p.sub(tree.xy), d = length(delta)
        If(d.lessThan(2.1),()=>{
          If(fleck.lessThan(0),()=>{
            chips.assign(sample('mulchColor',uv,ax,ay).rgb)
            fleck.assign(smoothstep(.145,.238,chips.r.add(grain.sub(.5).mul(.04))))
          })
          const phase = dot(tree.xy,vec2(.714,-1.439))
          const angle = atan(delta.y,delta.x.add(.000001))
          const bend = sin(angle.mul(3).sub(phase))
          const a = max(0,sin(angle.mul(5).add(phase,bend.mul(.87))))
          const flare = a.mul(a,a)
          const gap = d.sub(tree.z).div(tree.z.mul(.7).add(.22))
          const edge = gap.add(bend.mul(-.14),flare.mul(-.38),grain.sub(.5).mul(.48),
            medium.sub(.5).mul(.22),sin(angle.mul(7).add(phase)).mul(.10))
          const mask = fade(.31,1.24,edge.sub(fleck.mul(.25)))
          cover.assign(max(cover,mask.mul(fade(1.78,2.1,d))))
          contact.assign(max(contact,fade(-.08,.54,gap.sub(flare.mul(.13)).add(grain.sub(.5).mul(.10)))))
        })
        If(tree.w.equal(0),()=>{Break()})
        const row = floor(tree.w.div(rect.z))
        tree.assign(plot.load(ivec2(tree.w.sub(row.mul(rect.z)),row)))
      })
      const amount = cover.mul(near)
      const scan = sample('mulchDetail',uv,ax,ay)
      const soil = chips.mul(mix(vec3(.46,.55,.63),vec3(.97,.85,.71),fleck),
        medium.mul(.23).add(.89),contact.mul(.38).oneMinus())
      color.assign(mix(color,soil,amount))
      rough.assign(mix(rough,clamp(scan.z.sub(.88).mul(.37).add(.93,contact.mul(-.09)),.72,.96),amount))
      slope.assign(mix(slope,slopeOf(scan).mul(.78),amount))
    })
  })
}

// The map of the roads. Its alpha is one minus the crowns of the trees above.
function surveyed(sample,maps,p,dx,dy) {
  const m = vec2(1,-1).div(4096), {width,height} = maps.roadMasks.value.image
  const border = vec2(.5/width,.5/height)
  return sample('roadMasks',clamp(p.mul(m).add(.25),border,border.oneMinus()),dx.mul(m),dy.mul(m),0)
}

// Leaves lie under the crowns, most of them along the edges where nobody walks,
// and there the walks are green with moss. It takes a tree: open ground has none.
function litter(surface) {
  const {k,p,coarse,medium,grain,bank,edge,pixel,color,rough,crown} = surface
  If(crown.greaterThan(.03),()=>{
    const walk = select(k.equal(12).or(k.equal(16)).or(k.equal(17)),1,0)
    const moss = smoothstep(.62,.90,crown.mul(.6).add(bank.mul(.4),coarse.sub(.5).mul(.5))).mul(walk,.6).toVar()
    color.assign(mix(color,vec3(.058,.076,.026).mul(grain.mul(.72).add(.62)),moss))
    rough.assign(mix(rough,.93,moss))
    const chance = crown.mul(fade(.10,.70,edge).mul(.30).add(mix(.015,.05,walk)),fade(.025,.05,pixel)).toVar()
    If(chance.greaterThan(.004),()=>{
      scatter(hash,surface,p,[.118,.087],chance,smoothstep(.25,.65,medium.mul(.6).add(coarse.mul(.4))),pixel)
    })
  })
}

// What the trees have dropped in autumn, on lawns, walks and roads alike: three layers of leaves, and from afar their colour. Few lie where people walk and drive.
export function autumnLeaves({k,p,dx,dy,color,rough,edge}) {
  const time_=autumnAt(positionWorld.xz).toVar()
  If(time_.greaterThan(.02),()=>{
    const lies=fallen(p).toVar(), road_=k.equal(11).or(k.greaterThanEqual(13).and(k.notEqual(16)).and(k.notEqual(17))), walk=k.equal(12).or(k.equal(16)).or(k.equal(17))
    const swept=mix(1,.5,smoothstep(.2,2.2,edge)), much=carpet(lies.a,time_,p).mul(select(road_,swept.mul(.34),select(walk,swept.mul(.70),1))).toVar()
    If(much.greaterThan(.004),()=>{
      const tint=freshly(lies.rgb).toVar(), small=length(dx).max(length(dy)), sharp=fade(.03,.10,small).toVar()
      for (const layer of LAYERS) {
        const {on,die}=leafAt(p,layer)
        color.assign(mix(color,leafTint(tint,die),on.mul(select(die.x.lessThan(much.mul(.95)),1,0)).mul(sharp)))
      }
      const all=much.mul(.40)
      color.assign(mix(color,tint.mul(vec3(.90,.74,.62)),all.mul(sharp.oneMinus())))
      rough.assign(mix(rough,.85,all))
    })
  })
}

// The asphalt of the campus is grey with age, not black: in the air photo of 2025
// it has two thirds of the light of concrete. Every few metres it is another grey,
// and trenches were cut, filled with newer asphalt and sealed along their edge.
function aged(p,g,medium,grain,pixel) {
  const size = vec2(...TRENCH), q = g.div(size), cell = floor(q), r = hash(cell.add(211)).toVar(), s = hash(cell.add(53)).toVar()
  const box = abs(fract(q).sub(.5).sub(s.sub(.5).mul(.4)).mul(size)).sub(vec2(s.y.mul(4.6).add(.8),fract(r.y.mul(31)).mul(1.5).add(.55)))
  const d = max(box.x,box.y).add(medium.sub(.5).mul(.07),grain.sub(.5).mul(.03)), aa = pixel.max(.006), on = step(r.x,.38)
  const inside = on.mul(fade(aa.negate(),aa,d)), tar = on.mul(fade(float(.016),aa.add(.016),abs(d)),min(1,float(.03).div(aa)))
  return noise(p.div(27)).mul(.36).add(.82,noise(p.div(9)).sub(.5).mul(.16))
    .mul(ASPHALT,inside.mul(fract(r.x.mul(47)).mul(.30).sub(.32)).add(1),tar.mul(-.5).add(1))
}

function road({k,p,dx,dy,gx,gy,coarse,medium,grain,age,bank,pixel,closeUp,sample,detail,color,slope,rough,maps,state,street,beach,crown}) {
  const uv = p.add(vec2(coarse,medium).mul(.128)).div(2.1)
  const tone = sample('asphaltColor',uv,dx.div(2.1),dy.div(2.1)).rgb
  const scan = detail(1,uv,dx.div(2.1),dy.div(2.1))
  const alt = rotate(p).mul(.337).add(.127)
  const ax = rotate(dx).mul(.337), ay = rotate(dy).mul(.337)
  const altTone = sample('asphaltColor',alt,ax,ay).rgb, altScan = detail(1,alt,ax,ay)
  const scale = vec2(1,-1).div(24), wear = surveyed(sample,maps,p,dx,dy)
  const repair = sample('roadMasks',garden(p).mul(scale).add(vec2(.2,.6)),gx.mul(scale),gy.mul(scale),1)
  const patch = repair.rg.mul(wear.g.mul(.67).add(.33))
  const speckle = fade(.003,.012,pixel).toVar(), chip = float(.5).toVar()
  If(speckle.greaterThan(0),()=>{ chip.assign(mix(.5,noise(p.mul(113.7)),speckle)) })
  const blend = smoothstep(.18,.8,age.add(grain.sub(.5).mul(.21)))
  const gain = inverseSqrt(blend.mul(2,blend.oneMinus()).oneMinus())
  const asphalt = dot(mix(tone,altTone,blend),vec3(.22,.70,.08))
  const stone = clamp(asphalt.sub(.085).mul(1.83,gain).add(.076,chip.sub(.5).mul(.061)),.016,.24)
  const exposed = smoothstep(.098,.158,stone).mul(closeUp)
  const pits = fade(.033,.074,stone).mul(smoothstep(.32,.76,age.add(bank.mul(.23))))
  const low = fade(.24,.48,repair.b).mul(wear.g)
  const shade = dot(patch,vec2(.29,.52)).add(bank.mul(.19),low.mul(.26),pits.mul(.12)).oneMinus()
  color.assign(vec3(.975,1,1.04).mul(stone,wear.r.mul(.86).add(.46,age.mul(.31)),max(.23,shade)))
  slope.assign(mix(slopeOf(scan),unRotate(slopeOf(altScan)),blend).mul(gain,closeUp.mul(.10).add(.98,pits.mul(-.34))))
  rough.assign(clamp(mix(scan.z,altScan.z,blend).sub(.66).mul(1.17).add(.62,wear.r.sub(.4).mul(.17),
    grain.sub(.5).mul(.091),patch.r.mul(-.11),low.mul(-.21),pits.mul(-.12),exposed.mul(-.064)),.37,.9))
  if (state && !street) paleRoad({color,medium,coarse,rough},state)
  // The old roads in the woods are grey already, see paleRoad().
  if (!street && !beach) {
    const old = aged(p,garden(p.sub(vec2(10.44009164,55.54872128))),medium,grain,pixel).toVar()
    crown.assign(wear.a.oneMinus())
    color.mulAssign(state ? mix(old,1,smoothstep(.14,.40,state.y).mul(fade(.012,.05,state.z))) : old)
  }
  If(k.greaterThanEqual(21),()=>{
    const paint = select(k.equal(22),vec3(.61,.379,.068),select(k.equal(23),vec3(.057,.162,.316),vec3(.58,.568,.52)))
    const scuff = smoothstep(.73,.94,grain.add(wear.b.sub(.32).mul(.27),chip.sub(.5).mul(.29)))
    const loss = wear.b.mul(.21).add(.06,scuff.mul(.73),patch.g.mul(.71)).saturate()
    color.assign(mix(paint.mul(medium.mul(.19).add(.86)),color,loss))
    slope.mulAssign(.72)
    rough.assign(mix(.69,rough,loss))
  })
}

// Ivy, periwinkle and other low green at the foot of the beds (local trial): two layers of leaves over the dark
// between them; from afar their mean colour.
const green = ({medium,grain},ground) => smoothstep(.30,.62,ground.x.add(medium.sub(.5).mul(.42)).add(grain.sub(.5).mul(.12))).mul(smoothstep(.05,.3,ground.x)).toVar()
function leafy({p,dx,dy,sample,pixel,medium,grain,color,slope,rough},ground,much=green({medium,grain},ground)) {
  // Beds of our data that are mown grass in truth (see grass-map.js: dry patches begin at .3).
  If(ground.w.lessThan(.15).and(much.lessThan(1)),()=>{
    color.assign(mix(sample('grassColor',p.mul(.44),dx.mul(.44),dy.mul(.44)).rgb.mul(vec3(.32,.56,.246),grain.mul(.35).add(.9)),vec3(.071,.045,.020),smoothstep(.62,.8,medium).mul(.35)))
    const burnt=smoothstep(.05,.14,ground.z).mul(smoothstep(.24,.34,ground.z).oneMinus(),smoothstep(.70,.80,ground.y)).mul(smoothstep(.22,.6,medium.mul(.6).add(grain.mul(.4))).mul(.35).add(.65))   // fix/homes: lawn dead in August
    color.assign(mix(color,vec3(.172,.112,.050).mul(color.g.mul(7).add(.30),grain.mul(.55).add(.72),medium.mul(.3).add(.85)),burnt))
    slope.assign(slope.mul(.5))
  })

  If(much.greaterThan(.01),()=>{
    const near=fade(.004,.018,pixel).toVar(), tone=vec3(.040,.058,.015).mul(grain.mul(.5).add(.75)).mul(medium.mul(.5).add(.75))
    const top=vec3(.022,.029,.010).mul(grain.mul(.8).add(.6)).toVar(), tilt=vec2(0).toVar()
    If(near.greaterThan(0),()=>{
    for (const [size,turn,shade] of [[15,.4,.55],[21,1.9,.78],[17.7,2.7,.92],[27,.9,1.05]]) {
      const c=Math.cos(turn), n=Math.sin(turn), q=vec2(p.x.mul(c).add(p.y.mul(n)),p.y.mul(c).sub(p.x.mul(n))).mul(size), id=floor(q), a=hash(id.add(size)), at=q.sub(id).sub(.5).sub(a.sub(.5).mul(.46)), there=step(.42,a.x.mul(7.13).add(a.y.mul(3.7)).fract())
      const w=a.x.mul(6.28), along=at.x.mul(w.cos()).add(at.y.mul(w.sin())), side=at.y.mul(w.cos()).sub(at.x.mul(w.sin())), d=length(vec2(along.mul(1.05),side.mul(1.32)))
      const on=fade(.28,.34,d.add(abs(sin(atan(side,along).mul(2.5))).mul(.10),a.y.mul(.08))).mul(there), vein=fade(.01,.045,abs(side)).mul(.35)
      top.assign(mix(top,mix(vec3(.046,.074,.019),vec3(.082,.066,.028),step(.86,a.x)).mul(shade,a.y.mul(.8).add(.6),vein.mul(.5).add(1)),on))
      tilt.assign(mix(tilt,a.sub(.5).mul(.9).add(at.mul(.7)),on))
    }
    })
    color.assign(mix(color,seasons ? mix(tone,top,near).mul(greenTint(positionWorld.xz)) : mix(tone,top,near),much))
    slope.assign(mix(slope,tilt.mul(near),much))
    rough.assign(mix(rough,.94,much))
  })
}
// Lawns that are dry and thin, and bare soil in the shade of big trees, as far as street view shows them (local trial).
function worn({p,k,dx,dy,grain,medium,coarse,sample,closeUp,color,toEye,scan},ground) {
  const early=sod ? null : ground()
  If(sod ? k.equal(5) : early.y.add(early.z).greaterThan(.02),()=>{
    const at=early ?? ground(), dry=at.y, bare=at.z
    if (sod) {
      const fine=float(.5).toVar(), under=color.g.div(GREEN[1]).toVar(), {state,stand}=lawnOf(p,at)
      {const wet=wetAt(positionWorld.xz).toVar();state.assign(vec4(state.xyz.mul(wet),state.w));if (seasons) {const w=witherAt(positionWorld.xz).toVar();state.x.assign(state.x.add(w).min(.92));state.y.assign(state.y.add(w.mul(.8)).min(1))}color.mulAssign(lush(positionWorld.xz))}
      If(closeUp.greaterThan(0),()=>{fine.assign(mix(.5,noise(p.mul(23)),closeUp))})
      // The scan is one of a dry lawn: dead leaf and stalks. Where ours is dry it may show its own colours.
      const dead=scan.rgb.mul(vec3(.60,.64,.66)).mul(fine.mul(.4).add(.8))
      color.assign(mix(color,vec3(...YELLOW).mul(under),state.y.mul(.62)))
      color.assign(mix(color,vec3(.060,.104,.027).mul(under),state.w.mul(.7)))
      color.assign(mix(color,mix(vec3(...STRAW).mul(under.pow(1.2).min(1.8)),dead,closeUp.mul(.5).add(.25)),state.x.mul(.88)))
      // Dead leaf and soil show between the blades where they stand apart.
      color.assign(mix(color,vec3(.100,.082,.045).mul(fine.mul(1.5).add(.25)),stand.x.mul(OPEN).mul(closeUp.mul(.30).add(.08))))
      // Grass grows up to most trunks. Only a small worn ring stays bare, of a dull brown; and where the drought is worst.
      If(bare.greaterThan(.2).or(state.z.greaterThan(0)),()=>{
        const patch=noise(p.mul(.9).add(9)).mul(.5).add(medium.mul(.25),fine.mul(.25))
        const soil=smoothstep(.45,.95,bare.add(patch.sub(.5).mul(.5))).max(state.z.mul(smoothstep(.35,.75,noise(p.mul(7.7).add(3)).mul(.6).add(fine.mul(.4)))).mul(.8)).toVar()
        If(soil.greaterThan(0),()=>{
          const earth=sample('mulchColor',p.mul(.94),dx.mul(.94),dy.mul(.94)).rgb.dot(vec3(.3,.6,.1))
          color.assign(mix(color,vec3(.092,.070,.048).mul(earth.mul(7).add(.35).min(1.8)),soil.mul(.75)))
        })
      })
      // Leaves: single ones near, a warmer lawn where they are smaller than a pixel.
      const leaves=fallen(p).toVar(), place=p.mul(8.3).floor(), die=hash(place.add(37)).toVar(), way=die.z.mul(6.28), off=p.mul(8.3).fract().sub(vec2(die.y,die.z).mul(.4).add(.3))
      const lies=smoothstep(.75,1.05,length(vec2(off.x.mul(way.cos()).add(off.y.mul(way.sin())).mul(2.7),off.y.mul(way.cos()).sub(off.x.mul(way.sin())).mul(4.6)))).oneMinus()
      const sharp=isRough()?float(0):fade(.02,.07,length(dx).max(length(dy)))      // at Low no grass hides them: red discs
      color.assign(mix(color,leaves.rgb.mul(die.y.mul(.7).add(.6)),lies.mul(select(die.x.lessThan(leaves.a.mul(.24)),1,0)).mul(sharp).add(leaves.a.mul(.045).mul(sharp.oneMinus())).min(1)))
      // Beyond the last modelled flower: specks, then no more than a paler lawn.
      const far=fade(.012,.05,length(dx).max(length(dy))).mul(smoothstep(8,16,length(toEye))).toVar()
      If(far.greaterThan(0),()=>{
        const cell=p.mul(6.5).floor().toVar(), one=hash(cell), spot=length(p.mul(6.5).fract().sub(vec2(one.x,one.y).mul(.6).add(.2)))
        const speck=smoothstep(.10,.16,spot).oneMinus().mul(far).toVar()
        If(speck.greaterThan(0),()=>{
          const field=stand.zw, kind=hash(cell.add(17)).x
          color.assign(mix(color,vec3(.62,.63,.60),speck.mul(select(kind.lessThan(field.x.mul(.20)),1,0))))
          color.assign(mix(color,vec3(.60,.42,.03),speck.mul(select(kind.greaterThan(field.y.mul(-.07).add(1)),1,0))))
        })
      })
    } else {
    const patch=noise(p.mul(.33).add(9)).mul(.45).add(medium.mul(.35),grain.mul(.20)), fine=noise(p.mul(23)).mul(closeUp).add(closeUp.oneMinus().mul(.5))
    const straw=smoothstep(dry.oneMinus().mul(.75).add(.05),dry.oneMinus().mul(.75).add(.42),patch).mul(dry.mul(.6).add(.4)).mul(smoothstep(0,.08,dry))
    color.assign(mix(color,vec3(.205,.172,.078).mul(color.g.mul(2.6).add(.62),fine.mul(.5).add(.75)),straw.mul(.72)))
    const soil=smoothstep(bare.oneMinus().mul(.8).add(.06),bare.oneMinus().mul(.8).add(.24),patch.mul(.75).add(fine.mul(.25))).mul(smoothstep(0,.1,bare))
    const earth=sample('mulchColor',p.mul(.94),dx.mul(.94),dy.mul(.94)).rgb.mul(vec3(.80,.80,.80))
    color.assign(mix(color,earth.mul(fine.mul(.4).add(.8)),soil.mul(.85)))
    }
  })
}
// How much of the pixel is grass: a lawn has no skin that mirrors the sky.
const turfCover = property('float','turfCover')
function groundNode(source,{grassMargin:hasMargin,shade:hasShade}) {
  const { textures, oakUniforms, shore:beach, street } = source.groundInputs
  const maps = Object.fromEntries(Object.entries(textures).map(([id,t])=>[id,texture(t.value,vec2(0))]))
  const plot = oakUniforms?.oakPlot.value && texture(oakUniforms.oakPlot.value,ivec2(0))
  const rect = plot && uniform(oakUniforms.oakRect.value)
  // The reliefs of the beach, and what the ground itself leaves of the sun.
  const reliefs = beach && texture(beach.value,vec2(0))
  const shade = beach && hasShade ? varying(attribute('shade','vec4').xy) : vec2(1,.5)
  const sample = (name,uv,dx,dy,layer) => {
    if (probe.reads) return vec4(vec3(.2).add(dot(uv,vec2(1e-7))),1)
    if (probe.round) [dx,dy]=broaden(dx,dy,probe.round)
    const tex = maps[name].sample(uv).grad(dx,dy)
    return layer == null ? tex : tex.depth(layer)
  }
  const detail = (layer,uv,dx,dy)=>sample('surfaceDetail',uv,dx,dy,layer)
  // The terrain has all the pictures a WebGPU shader may have, so the small map is a buffer, one number a cell.
  const ground = ()=>groundCover(positionWorld.xz)
  const mat = new MeshStandardNodeMaterial({
    side:source.side, polygonOffset:source.polygonOffset,
    polygonOffsetFactor:source.polygonOffsetFactor, polygonOffsetUnits:source.polygonOffsetUnits,
  })
  mat.name = hasMargin ? 'Campus terrain' : 'Campus terrain base'
  const rough = property('float','surveyRoughness')
  const offset = property('vec3','surveyRelief')
  // How much of the pixel is a sheet of water.
  const sea = property('float','seaCover')
  mat.colorNode = Fn(builder=>{
    const finish = attribute('finish','vec2')
    const k = int(finish.x.add(.5)), verge = finish.y.div(255)
    const near = hasMargin && attribute('grassMargin','float')
    const p = positionWorld.xz.mul(vec2(1,-1)).toVar()
    const toEye = cameraPosition.xz.mul(vec2(1,-1)).sub(p)
    const eyeLift = cameraPosition.y.sub(positionWorld.y)
    const axes = vec3(p,positionWorld.y)
    const xGrad = axes.dFdx().toVar(), yGrad = axes.dFdy().toVar()
    const dx = xGrad.xy, dy = yGrad.xy
    const pixel = max(length(dx),length(dy))
    const closeUp = fade(.0028,.014,pixel)
    const g = garden(p.sub(vec2(10.44009164,55.54872128)))
    const gx = garden(dx), gy = garden(dy)
    const coarse = noise(g.mul(.219)), medium = noise(rotate(g).mul(1.153))
    const age = coarse.mul(.60).add(medium.mul(.40))
    const fineness = fade(.035,.22,pixel).toVar(), grain = float(.5).toVar()
    If(fineness.greaterThan(0),()=>{ grain.assign(mix(.5,noise(g.mul(9.481)),fineness)) })
    const bank = verge.toVar(), margin = (hasMargin ? near.saturate() : float(0)).toVar(), edge = float(9).toVar()
    if (!beach && !street) {
      // The mark of the edges is one or nought for every corner of the survey, so
      // it runs across whole triangles. Its slope gives the metres to the edge
      // itself: dirt lies there in a narrow band. Lawns and walks have the measured
      // distance, see lawn-edge.js. A face with all its corners on edges tells
      // nothing about the ground between them.
      const measured = hasMargin && k.lessThanEqual(8).and(k.notEqual(1)).and(k.notEqual(6)).or(k.equal(12)).or(k.equal(16)).or(k.equal(17))
      const away = (hasMargin ? select(measured,near.oneMinus().mul(.2),verge.oneMinus()) : verge.oneMinus()).toVar()
      const ax = away.dFdx(), ay = away.dFdy(), det = max(abs(dx.x.mul(dy.y).sub(dx.y.mul(dy.x))),1e-9)
      const rise = length(vec2(ax.mul(dy.y).sub(ay.mul(dx.y)),ay.mul(dx.x).sub(ax.mul(dy.x)))).div(det).toVar()
      const metres = away.div(max(rise,1e-4)), level = rise.lessThan(.02)
      edge.assign(select(level,select(away.lessThan(.03),.3,9),hasMargin ? select(measured,away,metres) : metres))
      const soft = pixel.min(1).mul(.5), reach = medium.mul(.32).add(.10,grain.mul(.12))
      bank.assign(fade(float(.04).sub(soft),reach.add(soft),edge).mul(reach.div(reach.add(soft))))
      if (hasMargin) margin.assign(select(level,0,margin))
    }
    bank.mulAssign(grain.mul(.68).add(.27))
    const color = vec3(0).toVar(), slope = vec2(0).toVar(), up = float(0).toVar()
    rough.assign(.88)
    sea.assign(0)
    turfCover.assign(0)
    const water = {p,dx,dy,pixel,coarse,medium,grain,age,t:time}
    // Height of the ground or of the sea bed. The sheet itself lies at 0.
    const zones = beach && attribute('shore','vec4')
    const height = beach && select(k.equal(19),zones.x.mul(-DEPTH),positionWorld.y).toVar()
    const hx = height && height.dFdx().toVar(), hy = height && height.dFdy().toVar()
    // Four bytes round the new houses only: see outer-paving.js.
    const state = !beach && builder.hasGeometryAttribute('state') ? attribute('state','vec4').toVar() : null
    const surface = { k,p,dx,dy,g,gx,gy,coarse,medium,age,grain,bank,verge,edge,wood:beach && zones.x,beach,margin,pixel,closeUp,state,street,
      toEye,eyeLift,sample,detail,color,slope,rough,maps,crown:float(0).toVar() }
    // The slope of the smooth normals, on the sea that of its bed: the faces break at every edge.
    const rise = beach && varying(vec2(normalGeometry.x.negate(),normalGeometry.z).div(max(normalGeometry.y,.2)))
    const way = beach && shoreWay(water,height,rise)
    // Three.js can only start a chain with If. Keep the beach as its first link.
    const chain = beach ? If(k.equal(9).or(k.equal(19)),()=>{
      const land = select(k.equal(9),1,0).toVar(), relief = (layer,uv,ux,uy)=>reliefs.sample(uv).depth(layer).grad(ux,uy)
      shoreFinish({noise:shoreNoise,gusts:noise,hash,detail,sample,relief},water,
        {h:height,dh:vec2(hx,hy),slope:rise,way,zones:zones.yzw,forest:zones.x.mul(land).toVar(),trail:verge.mul(land.mul(2).sub(1)).toVar(),
          cavity:shade.y,place:varying(shorePlace(positionWorld.xz.mul(vec2(1,-1)))),view:vec3(toEye,eyeLift)},
        {color,rough,slope,water:sea,foam:float(0).toVar()})
    }) : null
    // The strip has lawn, gravel and asphalt besides the beach: a shorter shader.
    let kinds = chain
    // Eyes see little colour at night.
    const moonlit = c=>mix(c,vec3(.85,1,.95).mul(c.dot(vec3(.25,.60,.15))),select(k.lessThan(9),state.y.add(state.z).mul(9).min(1),0).mul(uniform(0).onRenderUpdate(()=>darkness.value),.6))
    const when = (test,run)=>{ kinds = kinds ? kinds.ElseIf(test,run) : If(test,run) }
    if (street) {
      // Asphalt and grass come from the scans of the campus.
      If(k.lessThanEqual(8).or(k.equal(39)),()=>lawn(surface))
        .ElseIf(k.equal(30).or(k.equal(33)).or(k.equal(43)),()=>road({...surface,k:int(11)}))
      If(k.greaterThanEqual(30),()=>paving({hash,noise,sample,detail},surface,k,attribute('way','vec2'),verge,state))
      offset.assign(vec3(slope.x,0,slope.y.negate()))
      return moonlit(color)
    }
    if (!beach) when(k.equal(1).or(k.equal(6)),()=>{
      const foot = cover ? ground() : null, all = foot ? green(surface,foot) : float(0)
      // Real leaves stand here near the eye (low-cover.js): the picture of them comes only where they end, and the soil between them lies in their shade.
      const bareSoil = coverOn ? smoothstep(...COVER,length(vec3(toEye,eyeLift))).oneMinus().toVar() : float(0), much = hides ? all.mul(bareSoil.oneMinus()).toVar() : all
      If(much.lessThan(1),()=>{
        const uv = p.div(2.13), ax = dx.div(2.13), ay = dy.div(2.13)
        const chip = sample('mulchDetail',uv,ax,ay)
        color.assign(sample('mulchColor',uv,ax,ay).rgb.mul(vec3(.49,.65,.63),age.mul(.48).add(.68,bank.mul(-.18))))
        slope.assign(slopeOf(chip).mul(.76))
        rough.assign(min(.95,chip.z))
        if (coverOn) color.mulAssign(mix(1,.42,all.mul(1.7).min(1).mul(bareSoil)))
      })
      if (state) If(k.equal(1),()=>woodFloor({hash,noise},surface,state))
      if (foot) leafy(surface,foot,much)
    })
    when(k.lessThanEqual(8),()=>{
      lawn(surface)
      surface.scan = surface.scan0
      if (cover && !beach) worn(surface,ground)
      if (plot) oakSoil(surface,plot,rect)
    })
    if (!beach) when(k.equal(12).or(k.equal(16)).or(k.equal(17)),()=>{
      pave(surface)
    })
    if (shoreOn && !beach) when(k.equal(19),()=>{
      sea.assign(1)
      const open = seaSurface({gusts:noise,detail},water,seaSilt(p),toEye.div(max(eyeLift,.05)),float(1))
      color.assign(open.body); slope.assign(open.tilt); rough.assign(open.rough)
    })
    when(k.equal(11).or(k.greaterThanEqual(13).and(k.lessThanEqual(15))).or(k.greaterThanEqual(21)),()=>{
      road(surface)
    })
    if (!beach && hasMargin) when(k.equal(20).and(near.greaterThan(.99)),()=>{
      const east = abs(dx.x).add(abs(dy.x)).greaterThan(abs(dx.y).add(abs(dy.y)))
      const uv = vec2(select(east,p.x,p.y),positionWorld.y).mul(.68)
      const sx = vec2(select(east,dx.x,dx.y),xGrad.z).mul(.68)
      const sy = vec2(select(east,dy.x,dy.y),yGrad.z).mul(.68)
      const lower = smoothstep(.08,1,verge.add(grain.sub(.5).mul(.22)))
      color.assign(sample('gritColor',uv,sx,sy).rgb.mul(mix(vec3(1.16,1.11,1.08),vec3(.53,.44,.29),lower),medium.mul(.32).add(.82)))
      rough.assign(lower.mul(.17).add(.72))
      up.assign(fade(0,.52,verge).mul(2.18).add(.29))
    })
    if (!beach) when(shoreOn ? k.equal(18) : k.equal(18).or(k.equal(19)),()=>{
      const open=k.equal(19), scale=shoreOn ? 2.1 : select(open,.68,2.1), either=(a,b)=>shoreOn ? b : select(open,a,b)
      const q=g.mul(scale), t=time.mul(either(1,.78))
      const phase=vec2(dot(q,vec2(2.18,1.06)),dot(q,vec2(3.14,-2.81)))
        .sub(t.mul(vec2(3.93,5.23))).add(vec2(coarse,medium).mul(2.5))
      const footprint=pixel.mul(scale)
      const wave=sin(phase).mul(fade(vec2(.12,.055),vec2(.68,.38),vec2(footprint)))
      const swell=vec2(.90,.438).mul(wave.x).add(vec2(.56,-.50).mul(wave.y))
      const small=fade(.016,.15,footprint).toVar(), chop=vec2(0).toVar()
      If(small.greaterThan(0),()=>{
        const a=detail(2,q.mul(.24).add(vec2(-.087,.019).mul(t)),gx.mul(scale,.24),gy.mul(scale,.24)).xy
        const b=detail(2,rotate(q).mul(.61).add(vec2(.023,-.142).mul(t)),
          rotate(gx).mul(scale,.61),rotate(gy).mul(scale,.61)).xy
        chop.assign(a.sub(.5).add(unRotate(b.sub(.5)).mul(.61)).mul(small,either(.165,.098)))
      })
      slope.assign(unGarden(swell.mul(either(.043,.017)).add(chop)))
      color.assign(mix(either(vec3(.009,.046,.072),vec3(.012,.057,.056)),either(vec3(.025,.103,.12),vec3(.052,.118,.084)),age.mul(.52).add(.19)))
      rough.assign(small.oneMinus().mul(.082).add(either(.147,.105)))
    })
    kinds.Else(()=>{
      const uv = p.div(1.51), ax = dx.div(1.51), ay = dy.div(1.51)
      // Along the beaches a pale grey gravel lies on the paths.
      const tint = beach ? vec3(1.06,1.28,1.64) : select(k.equal(9),vec3(1.82,1.84,1.66),vec3(.84,.78,.66))
      color.assign(sample('gritColor',uv,ax,ay).rgb.mul(tint,age.mul(.28).add(.88,bank.mul(-.23)),select(k.equal(20),.48,1)))
      slope.assign(slopeOf(detail(2,uv,ax,ay)).mul(.63))
      if (cover && !beach) leafy(surface,ground())
      if (state) woodPath({hash,noise},surface,state)
    })
    if (!beach) litter(surface)
    if (!beach && cover && seasons) autumnLeaves(surface)
    if (!beach && hasPetals) petalsOnGround(surface)
    if (state) color.assign(moonlit(color))
    offset.assign(vec3(slope.x,up,slope.y.negate()))
    return color
  })()
  mat.roughnessNode = rough
  if (source.groundInputs.far) {
    // Not vertexNode: the fog would then read its distance from the moved depth.
    mat.setupVertex = builder => {
      const clip = MeshStandardNodeMaterial.prototype.setupVertex.call(mat,builder)
      return vec4(clip.xy,clip.w,clip.w)
    }
    mat.depthWrite = false
  }
  // The sea is a level sheet. Ignore the shading of the bed under it.
  const sheet = mat3(cameraViewMatrix).mul(vec3(0,1,0))
  mat.normalNode = (shoreOn ? mix(normalViewGeometry.mul(faceDirection),sheet,sea) : normalViewGeometry.mul(faceDirection)).add(mat3(cameraViewMatrix).mul(offset)).normalize()
  // Water mirrors 2 % head on, not 4 %, and as bright a sky as the one above.
  if (shoreOn) mat.setupLightingModel = () => new (class extends PhysicalLightingModel {
    // Cliffs and gullies keep the sun off themselves: traced for every vertex.
    direct(input,builder) {
      super.direct(beach && hasShade ? {...input,lightColor:input.lightColor.mul(shade.x)} : input,builder)
    }
    indirect(builder) {
      super.indirect(builder)
      const light = builder.context.reflectedLight
      light.directSpecular.mulAssign(sea.mul(-.45).add(1))
      if (sod) {
        light.directSpecular.mulAssign(mix(1,.12,turfCover))
        light.indirectSpecular.mulAssign(mix(1,.35,turfCover))
        light.directDiffuse.mulAssign(mix(vec3(1),vec3(.85,1.05,1),turfCover))
      }
      light.indirectSpecular.mulAssign(sea.mul(+SEA_MIRROR,smoothstep(.06,.15,materialEnvIntensity)).add(1))
    }
  })()
  if (shoreOn) mat.setupFog = function(builder,plain) {
    const fogged = MeshStandardNodeMaterial.prototype.setupFog.call(this,builder,plain)
    if (fogged===plain) return plain
    // The sea has its own air: it goes on where the fog of the land ends.
    const far = length(cameraPosition.sub(positionWorld)), [from,to] = SEA_FOG.split(',').map(Number)
    const open = mix(output.rgb,airHaze,exp(far.mul(-SEA_AIR)).mul(-SEA_CLEAR).add(1).mul(smoothstep(from,to,far)))
    return vec4(mix(fogged.rgb,open,sea),plain.a)
  }
  return mat
}

export function gpuGround() {
  const cache = new WeakMap()
  return function convert(mesh, material) {
    const attrs = mesh.geometry?.attributes
    if (attrs?.finish?.itemSize !== 2 || !material?.groundInputs) return null
    if (!cache.has(material)) cache.set(material,groundNode(material,attrs))
    return cache.get(material)
  }
}
