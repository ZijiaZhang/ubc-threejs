import * as THREE from 'three'
import { mobile } from './device.js'
import { smallTextures } from './detail-size.js'
import { features } from './features.js'
import { fast } from './fast.js'
import { onceUploaded } from './gpu-release.js'
import { paverWear } from './paver-edges.js'
import { createTurf } from '../tools/groundTurf.js'
import { json, texture, gpuTexture, refine, scan as layered } from './assets.js'
import { terrainCells } from './terrain-cells.js'
import { createFallback } from './terrain-fallback.js'
import { shoreGround } from './shore-ground.js'
import { coastDistance, farSea, seaHaze } from './far-sea.js'
import { noiseMap, noiseShader, shoreReliefs } from './shore-reliefs.js'
import { DEPTH, placeShader, seaShader, shoreShader } from './shore.js'
import { shoreOn } from './shore-files.js'
import { outerOn } from './outer-files.js'
import { darkness } from './street-light.js'
import { gardenShader, leafShader, pavingShader } from './outer-paving.js'
import { offer, standIn } from './kinds.js'

// The avenue widens and curves at its south end. Index actual trunks in
// two-metre squares in the Garden frame, with a 2.1 m root-zone overlap.
// A texel holds (east, north, radius, next). Sparse cells need one fetch,
// while closely spaced trunks share a chain with no fixed neighbour limit.
function oakBeds() {
  const rect = new THREE.Vector4(0, 0, 0, 0)
  const plot = { value: null }
  const along = (x, z) => -.46947156 * (x - 10.44009164) - .88294759 * (z + 55.54872128)
  const across = (x, z) => .88294759 * (x - 10.44009164) - .46947156 * (z + 55.54872128)

  function set(sites) {
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity
    let entries = 0
    const trees = sites.map(({ x, z, radius }) => {
      const u = across(x, z), v = along(x, z)
      const i0 = Math.floor((u - 2.1) / 2), i1 = Math.floor((u + 2.1) / 2)
      const j0 = Math.floor((v - 2.1) / 2), j1 = Math.floor((v + 2.1) / 2)
      minX = Math.min(minX, i0)
      minY = Math.min(minY, j0)
      maxX = Math.max(maxX, i1)
      maxY = Math.max(maxY, j1)
      entries += (i1 - i0 + 1) * (j1 - j0 + 1)
      return { x, z, radius, i0, i1, j0, j1 }
    })
    if (!trees.length) minX = minY = maxX = maxY = 0
    const width = maxX - minX + 1, height = maxY - minY + 1
    const data = new Float32Array(4 * width * (height + Math.ceil(entries / width)))
    let next = width * height
    for (const { x, z, radius, i0, i1, j0, j1 } of trees) {
      for (let j = j0; j <= j1; j++) {
        for (let i = i0; i <= i1; i++) {
          const start = 4 * (i - minX + (j - minY) * width)
          if (data[start + 2]) {
            // Move the old head into the overflow rows, including its link.
            data.copyWithin(4 * next, start, start + 4)
            data[start + 3] = next++
          }
          data[start] = x
          data[start + 1] = -z
          data[start + 2] = radius
        }
      }
    }
    rect.set(minX, minY, width, height)
    const rows = Math.ceil(next / width)
    plot.value?.dispose()
    plot.value = new THREE.DataTexture(data.subarray(0, 4 * width * rows),
      width, rows, THREE.RGBAFormat, THREE.FloatType)
    plot.value.needsUpdate = true
  }

  function growth(x, z) {
    const i = Math.floor(across(x, z) / 2) - rect.x
    const j = Math.floor(along(x, z) / 2) - rect.y
    if (i < 0 || j < 0 || i >= rect.z || j >= rect.w) return 1
    const data = plot.value.image.data
    let at = 4 * (j * rect.z + i), density = 1
    while (data[at + 2] > 0) {
      const dx = x - data[at], dy = -z - data[at + 1]
      const d2 = dx * dx + dy * dy
      if (d2 < 2.1 * 2.1) {
        const r = data[at + 2], gap = Math.sqrt(d2) - r
        if (gap < .12) return 0
        const angle = Math.atan2(dy, dx), phase = data[at] * .714 - data[at + 1] * 1.439
        const bend = Math.sin(3 * angle - phase)
        const flare = Math.max(0, Math.sin(5 * angle + phase + .87 * bend)) ** 3
        const edge = gap / (.22 + .7 * r) - .14 * bend - .38 * flare
        density = Math.min(density, THREE.MathUtils.smoothstep(edge, .30, 1.28))
      }
      if (!data[at + 3]) break
      at = 4 * data[at + 3]
    }
    return density
  }

  return { set, growth, uniforms: { oakRect: { value: rect }, oakPlot: plot } }
}

// Reflected sky on the sea relative to the dimmed sky light of the campus,
// and how much of the sea shows through the fog that hides the streaming edge.
export const SEA_MIRROR = '.85', SEA_CLEAR = '.84', SEA_AIR = '.00006', SEA_FOG = '48., 1500.'

// Where the walks really are laid with small slabs, on the air photo of 2025:
// west, east, south and north end in metres of the Garden frame. In this order
// both walks of Main Mall, the two halves of Memorial Road, the court before the
// library and the one with the steps beside it, the row south of it and its
// crossing with the Mall, University Boulevard and the square of its fountain,
// East Mall, the square before the Nest, the flagpole and its road, the south end
// of the Mall, its crossing with the road there and a court of Buchanan.
// They end past the edge of the walk, in the grass, or where the paving goes on, on
// a joint: 12.25+.6n and -17.95+.6n, every 3 m also a joint of the poured bays.
export const SLABS = [
  [-93.35,-84.35,-905.95,207.05], [-72.95,-64.55,-905.95,207.05],
  [-212.15,-62.75,51.05,93.05], [-96.35,108.25,63.65,90.05], [-92.75,-50.75,-65.95,27.65],
  [-51.95,-37.55,-57.55,-19.75], [-151.55,108.25,-101.95,-95.95],
  [-104.75,-64.55,-107.95,-92.95], [-262.55,108.25,-274.75,-266.35],
  [-262.55,108.25,-293.95,-284.95], [-100.55,-58.55,-299.95,-260.95],
  [95.05,108.25,-305.95,90.05], [107.65,177.85,-305.95,-140.95],
  [-111.95,-50.15,207.05,267.05], [-50.75,116.05,243.65,258.05],
  [-92.75,-64.55,-905.95,-889.75], [-92.75,-64.55,-827.35,-809.95],
  [-16.55,18.25,121.85,198.05],
]

// How much lighter the asphalt of the campus is than its scan.
export const ASPHALT = 1.65
// One place for a filled trench every so many metres along the Garden axes.
export const TRENCH = [21, 13]

export async function createGround(scene, renderer) {
  // Lawns round the homes are mown: 1 on the campus, see outer-ground.js.
  let mown = () => 1
  const oaks = oakBeds()
  const surface = groundMaterial(renderer, oaks.uniforms)
  const [rows, material, turf, fallback] = await Promise.all([
    json('./ground/cells/index.json?v=level5'), surface,
    features.grass ? createTurf(scene) : {clear(){},update(){}},
    createFallback(scene, surface),
  ])
  const beach = shoreOn ? shoreMaterial(material) : null, strip = beach && shoreGround(scene, beach)
  const plain = {position:'f32x3',normal:'i8x3n',finish:'u8x2'}, cell = {...plain,grassMargin:'f32x1'}, seen = mobile ? {also:2} : {}
  offer('terrain', kind => [standIn('Ground '+kind, material, kind==='state' ? {...cell,state:'u8x4n'} : cell, {lit:true,...seen})])
  if (beach) offer('shore-ground', () => [standIn('Shore ground', beach, {...plain,shore:'u8x4n',bakedLight:'u8x4n',shade:'u8x4n'})])
  if (shoreOn) farSea(scene, material)
  const growth = (x,z)=>oaks.growth(x,z)*mown(x,z)
  growth.mown = (x,z)=>1-mown(x,z)
  const { update, sample, stream, lawn, hold, layer, states:dress, lawnFor } = terrainCells(scene, rows, material, fallback, turf, growth, strip)
  function setOaks(sites) {
    oaks.set(sites)
    turf.clear()
    lawn()
  }
  function states(fill,thin) {
    mown = thin
    dress(fill)
    turf.clear()
    lawn()
  }
  function materials(point,radius,step,priority) {
    // Don't wait on the road scans when the walker starts on a footpath.
    // Inspect the actual terrain, including the adjoining surface at curbs.
    const surfaces=new Set()
    for (let i=-radius;i<=radius;i+=step) for (let j=-radius;j<=radius;j+=step) {
      const k=sample(point.x+i,point.z+j)?.kind
      if (k==null || k===1 || k===6) continue
      if (k<=8) surfaces.add('grass')
      else if (k>=30) {
        surfaces.add(k===30 || k===33 || k===43 ? 'asphalt' : 'grit')
        if (k===39) surfaces.add('grass')
      }
      else if (k===11 || k===13 || k===14 || k===15 || k>=21) surfaces.add('asphalt')
      else {
        if (k===12 || k===17) surfaces.add('paving')
        surfaces.add('grit')
      }
    }
    return Promise.all([...surfaces].map(id=>material.near(id,priority)))
  }
  async function around(point, high) {
    // The reliefs of the beach are only fetched by those who come near it. A
    // lost file leaves the sand smooth and is asked for again later.
    const reach = shoreOn ? coastDistance(point.x,point.z) : Infinity
    const relief = reach<900 && material.reliefs.load(reach<160 ? 0 : 2)
      .catch(error=>console.warn('The sand stays smooth',error))
    await update(point,high)
    await Promise.all([materials(point,2,1,0),reach<160 && relief])
  }
  return { update:around, sample, stream, hold, setOaks, shore:strip, material, layer, states, lawnFor, prepareScans:point=>materials(point,18,3,2) }
}

export async function groundMaterial(renderer, oakUniforms) {
  const original = {}
  const textures = {}
  const jobs = []
  async function scan(id, file, color = false, mask = false) {
    const hardscape = /^(paving|grit|asphalt|grass)/.test(id)
    const paired=id==='grassDetail'||id==='asphaltDetail'||id==='gritDetail'
    const url='./ground/'+file
    const tex = paired ? await texture('./mips/'+file+'.png') :
      hardscape ? await layered(url) : await texture(url)
    if (tex.loadOriginal) original[id]=tex.loadOriginal
    tex.anisotropy = mask ? 1 : Math.min(hardscape ? 16 : 8, renderer.capabilities.getMaxAnisotropy())
    if (id !== 'roadCondition') tex.wrapS = tex.wrapT = THREE.RepeatWrapping
    if (color) tex.colorSpace = THREE.SRGBColorSpace
    if (mask) tex.flipY = false
    textures[id] = { value: tex }
  }
  const paired=['grass','asphalt','grit']
  for (const id of ['paving', 'mulch', ...paired]) {
    jobs.push(scan(id + 'Color', id + '.jpg', true))
    if (!paired.includes(id)) jobs.push(scan(id + 'Detail', id + '-detail.jpg'))
  }
  let wear
  async function group(name,loadSources) {
    const packed=await gpuTexture(name)
    if (!packed) return loadSources()
    packed.wrapS=packed.wrapT=THREE.RepeatWrapping
    if (name==='surfaceDetail') packed.anisotropy=Math.min(16,renderer.capabilities.getMaxAnisotropy())
    textures[name]={value:packed}
  }
  jobs.push(group('roadMasks',()=>Promise.all([
    scan('roadCondition', 'Condition.png', false, true),scan('roadRepairs', 'Repairs.png', false, true),
    scan('crowns', 'Crowns.webp', false, true)
  ])))
  jobs.push(group('surfaceDetail',async()=>{
    const [map]=await Promise.all([paverWear(renderer),...paired.map(id=>scan(id+'Detail',id+'-detail.jpg'))])
    // A 2D-only ASTC implementation still needs a canvas-readable wear mask.
    wear=map.isCompressedTexture ? await texture('./ground/PaverWear.png',0,true) : map
  }))
  await Promise.all(jobs)

  // The road masks and detail scans each share a sampler, leaving one
  // texture unit for surface illumination on devices with 16 samplers.
  function combine(layers,spare=wear,sharp=spare===wear) {
    const {width, height} = layers[0].image
    const layer = 4 * width * height
    const pixels = new Uint8Array(layer * layers.length)
    const canvas = document.createElement('canvas')
    canvas.width = width
    canvas.height = height
    const ctx = canvas.getContext('2d', { willReadFrequently:true })
    // DataArrayTexture is uploaded without the TextureLoader Y flip.
    ctx.setTransform(1, 0, 0, -1, 0, height)
    // Keep all original detail RGB values and reuse the three spare alpha
    // lanes. The mask follows the same mip chain without another sampler.
    ctx.drawImage(spare.image, 0, 0, width, height)
    const damage = ctx.getImageData(0, 0, width, height).data
    layers.forEach(({image}, i) => {
      if (image.width !== width || image.height !== height) throw Error('Ground detail layer dimensions do not match')
      ctx.drawImage(image, 0, 0)
      pixels.set(ctx.getImageData(0, 0, width, height).data, i * layer)
      for (let c = 0, a = i * layer + 3; c < layer; c += 4, a += 4)
        pixels[a] = damage[c + i]
    })
    // Release the temporary canvas backing store before uploading the array.
    canvas.width = canvas.height = 0
    const detail = new THREE.DataArrayTexture(pixels,width,height,layers.length)
    detail.wrapS = detail.wrapT = THREE.RepeatWrapping
    detail.anisotropy = sharp ? Math.min(16, renderer.capabilities.getMaxAnisotropy()) : 1
    detail.minFilter = THREE.LinearMipmapLinearFilter
    detail.magFilter = THREE.LinearFilter
    detail.generateMipmaps = true
    // These packed layers are immutable on phones. They never receive the
    // dynamic page updates used by the nearby lighting arrays.
    // With ?fast=1 computers let them go too, and no function made in here
    // keeps the pixels of all layers beside the texture.
    if (fast) onceUploaded(detail)
    else if (mobile) detail.onUpdate=()=>{ detail.image.data=null }
    detail.needsUpdate = true
    return detail
  }
  // The crowns come from the list of the trees. The compressed maps of phones with
  // WebGL are without them: one in the alpha lane means no tree.
  textures.roadMasks ??= {value:combine([textures.roadCondition.value,textures.roadRepairs.value],textures.crowns.value)}
  delete textures.crowns
  delete textures.roadCondition
  delete textures.roadRepairs
  const detail=textures.surfaceDetail?.value ?? combine(paired.map(id=>textures[id+'Detail'].value))
  original.grassDetail=original.asphaltDetail=original.gritDetail=refine(async priority=>{
    // The small layers are the 512 px mips already combined above.
    if (smallTextures) return
    const maps=await Promise.all(['grass','asphalt','grit'].map(id=>texture('./ground/'+id+'-detail.jpg',priority)))
    const next=combine(maps)
    textures.surfaceDetail.value.dispose()
    // Node materials bind a texture object directly, including on the
    // WebGL backend. Promote its image without invalidating that binding.
    if (renderer.isWebGPURenderer) {
      detail.image=next.image
      detail.needsUpdate=true
    } else textures.surfaceDetail.value=next
  })
  delete textures.grassDetail
  delete textures.gritDetail
  delete textures.asphaltDetail
  textures.surfaceDetail = { value:detail }

  const time = { value: 0 }
  const material = new THREE.MeshStandardMaterial({ side: THREE.DoubleSide })
  // Keep live references so both renderers see the same promoted scans.
  material.groundInputs = { textures, oakUniforms }
  if (shoreOn) material.reliefs = shoreReliefs(renderer)
  material.near=(id,priority)=>Promise.all([original[id+'Color'](priority),original[id+'Detail'](priority)])
  // The coarsest survey mesh has no surveyed grass-edge strip.
  // Nor has the campus the state of a garden: see outer-paving.js. WebGL keeps
  // such a constant for the whole context and three.js sets it only while it
  // builds the vertex state of a mesh, so any other material may leave its own
  // there. Zeros therefore mean the campus, and the shader fills in the rest.
  material.defaultAttributeValues = { grassMargin:[0], state:[0,0,0,0] }
  material.userData.surfaceLight = true
  material.onBeforeRender = () => { time.value = performance.now() * .001 }
  material.onBeforeCompile = function(shader) {
    const beach = this.groundInputs?.shore, street = !!this.groundInputs?.street, garden = outerOn && !beach
    Object.assign(shader.uniforms, textures, oakUniforms, { waterTime: time })
    if (garden) shader.uniforms.moonlit = darkness
    if (beach) Object.assign(shader.uniforms,{shoreReliefs:beach,shoreNoiseMap:{value:noiseMap}})
    if (shoreOn) shader.uniforms.seaHaze = {value:seaHaze}
    shader.vertexShader = `
      ${beach ? `attribute vec4 shore, shade; varying vec4 vShore; varying vec3 vPlace; varying vec4 vShade;${placeShader}` : ''}
      ${garden ? 'attribute vec4 state; varying vec4 vState;' : ''}
      ${street ? 'attribute vec2 way; varying vec2 vWay;' : ''}
      attribute vec2 finish;
      attribute float grassMargin;
      varying float vMargin;
      varying vec4 vGround;
    ` + shader.vertexShader.replace('#include <begin_vertex>', `
      #include <begin_vertex>
      vGround = vec4(position.x, -position.z, finish);
      vMargin = grassMargin;
      ${garden ? 'vState = state.x > 0. ? state : vec4(1.,0.,0.,0.);' : ''}
      ${street ? 'vWay = way;' : ''}
      ${beach ? 'vShore = shore; vShade = vec4(shade.xy,vec2(-normal.x,normal.z)/max(normal.y,.2)); vPlace = shorePlace(vGround.xy);' : ''}
    `)
    shader.fragmentShader = groundShader(beach,street,garden) + shader.fragmentShader.replace(
      '#include <normal_fragment_maps>', `
      #include <normal_fragment_maps>
      vec2 slope = vec2(0.);
      groundFinish(diffuseColor.rgb, roughnessFactor, slope, dot(vViewPosition,viewMatrix[1].xyz));
      // The narrow dressed arris above the lawn catches sky light, even
      // when the exposed vertical return faces away from the sun.
      float up = 0.;
      if (int(vGround.z + .5) == 20 && vMargin > .99) {
        up = .29 + 2.18 * (1. - smoothstep(.0, .52, vGround.w / 255.));
      }
      // The sea is a level sheet. Ignore the shading of the bed under it.
      if (seaCover > 0.) normal = normalize(mix(normal, viewMatrix[1].xyz, seaCover));
      normal = normalize(normal + mat3(viewMatrix) * vec3(slope.x, up, -slope.y));
    `).replace('#include <lights_fragment_end>', `
      ${beach ? `// Cliffs and gullies keep the sun off themselves: traced for every vertex.
      reflectedLight.directDiffuse *= vShade.x;
      reflectedLight.directSpecular *= vShade.x;` : ''}
      #include <lights_fragment_end>
    `).replace('#include <aomap_fragment>', `
      #include <aomap_fragment>
      ${garden && !street ? `// The new houses and hedges take some of the sky away.
      reflectedLight.indirectDiffuse *= vState.x;
      reflectedLight.indirectSpecular *= vState.x;` : ''}
      // Water mirrors 2 % head on, not 4 %, and as bright a sky as the one above.
      reflectedLight.directSpecular *= 1. - .45*seaCover;
      #ifdef USE_ENVMAP
        // At night the sky in the reflections is already as bright as the real one.
        reflectedLight.indirectSpecular *= 1. + ${SEA_MIRROR}*seaCover*smoothstep(.06,.15,envMapIntensity);
      #endif
    `).replace('#include <fog_fragment>', !shoreOn ? '#include <fog_fragment>' : `
      // The sea has its own air: it goes on where the fog of the land ends.
      vec3 openSea = mix(gl_FragColor.rgb, airHaze(), (1.-${SEA_CLEAR}*exp(-${SEA_AIR}*length(vViewPosition)))*smoothstep(${SEA_FOG},length(vViewPosition)));
      #include <fog_fragment>
      gl_FragColor.rgb = mix(gl_FragColor.rgb, openSea, seaCover);
    `)
  }
  // irradiance.js wraps the function above when the light arrives. A copy made
  // later is wrapped by itself, so it must start from the plain one.
  material.plainCompile = material.onBeforeCompile
  return material
}

// The same ground for meshes with the 'shore' attribute. Only a beach in
// view compiles and pays for the longer shader.
export function shoreMaterial(material) {
  const beach = material.clone()
  beach.groundInputs = {...material.groundInputs, shore:material.reliefs.uniform}
  beach.onBeforeCompile = material.plainCompile
  beach.onBeforeRender = material.onBeforeRender
  beach.near = material.near
  beach.defaultAttributeValues = {grassMargin:[0],shade:[1,.5,0,0]}
  // Light comes with every vertex: the strip has no page in the light maps.
  beach.userData = {vertexLight:true}
  beach.customProgramCacheKey = () => 'shore'
  return beach
}

// The same ground once more for the streets of the homes, with their own light
// in the corners. Mulch, water and the walks of the campus are left out.
export function streetMaterial(material) {
  const street = material.clone()
  street.groundInputs = {...material.groundInputs, street:true}
  street.onBeforeCompile = material.plainCompile
  street.onBeforeRender = material.onBeforeRender
  street.near = material.near
  street.defaultAttributeValues = {grassMargin:[0],state:[0,0,0,0],way:[0,0]}
  street.userData = {vertexLight:true}
  street.customProgramCacheKey = () => 'street'
  street.side = THREE.FrontSide
  street.polygonOffset = true
  street.polygonOffsetFactor = -1
  street.polygonOffsetUnits = -4
  return street
}

const onSlabs = SLABS.map(([x0,x1,y0,y1]) => `all(lessThan(abs(g-vec2(${((x0+x1)/2).toFixed(3)},${((y0+y1)/2).toFixed(3)})),vec2(${((x1-x0)/2).toFixed(3)},${((y1-y0)/2).toFixed(3)})))`).join(' || ')

// East/north metres in the project's Garden frame. Transform derivatives
// before selecting an individual stone, so crossing a seam keeps the correct
// mip level even in a grazing view. Detail scans hold GL normal XY + roughness.
const groundShader = (beach,street,garden) => /* glsl */ `
varying vec4 vGround;
${garden ? 'varying vec4 vState; uniform float moonlit;' : ''}
${street ? 'varying vec2 vWay;' : ''}
varying float vMargin;
uniform sampler2D grassColor, mulchColor, mulchDetail;
uniform highp sampler2DArray surfaceDetail, roadMasks;
uniform sampler2D pavingColor, pavingDetail, gritColor;
uniform sampler2D asphaltColor;
uniform float waterTime;
${beach ? 'varying vec4 vShore; varying vec3 vPlace; varying vec4 vShade;' : ''}
// How much of the pixel is a sheet of water.
float seaCover = 0.;
${shoreOn ? 'uniform vec3 seaHaze;' : ''}
uniform vec4 oakRect;
uniform highp sampler2D oakPlot;

vec2 groundHash(vec2 point) {
  vec3 h = fract(point.xyx * vec3(.1031, .11369, .13787));
  h += dot(h, h.yzx + 19.19);
  return fract((h.xx + h.yz) * h.zy);
}
float groundNoise(vec2 p) {
  vec2 cell = floor(p);
  vec2 f = fract(p);
  f = f * f * (3. - 2. * f);
  return mix(mix(groundHash(cell).x, groundHash(cell + vec2(1.,0.)).x, f.x),
             mix(groundHash(cell + vec2(0.,1.)).x, groundHash(cell + 1.).x, f.x), f.y);
}

${shoreOn ? seaShader : ''}
${beach ? noiseShader+shoreShader(mobile) : ''}
${beach ? '' : leafShader}${garden ? gardenShader : ''}
// The map of the roads. Its alpha is one minus the crowns of the trees above.
vec4 surveyed(vec2 p, vec2 dx, vec2 dy) {
  vec2 m = vec2(1.,-1.) / 4096., border = .5 / vec2(textureSize(roadMasks,0).xy);
  return textureGrad(roadMasks, vec3(clamp(p*m+.25,border,1.-border),0.), dx*m, dy*m);
}
${street ? pavingShader : ''}
${beach || street ? '' : `// Older and newer asphalt with sealed trenches, see gpu-ground.js.
float aged(vec2 p, vec2 g, float medium, float grain, float pixel) {
  const vec2 size = vec2(${TRENCH.map(x=>x.toFixed(1)).join(',')});
  vec2 cell = floor(g/size), r = groundHash(cell+211.), s = groundHash(cell+53.);
  vec2 box = abs((fract(g/size)-.5-(s-.5)*.4)*size) - vec2(.8+4.6*s.y, .55+1.5*fract(31.*r.y));
  float d = max(box.x,box.y) + .07*(medium-.5) + .03*(grain-.5), aa = max(pixel,.006), on = step(r.x,.38);
  float inside = on*(1.-smoothstep(-aa,aa,d)), tar = on*(1.-smoothstep(.016,.016+aa,abs(d)))*min(1.,.03/aa);
  return ${ASPHALT.toFixed(3)}*(.82+.36*groundNoise(p/27.)+.16*(groundNoise(p/9.)-.5))
    * (1.+inside*(.30*fract(47.*r.x)-.32)) * (1.-.5*tar);
}
// Leaves lie under the crowns, most of them along the edges where nobody walks,
// and there the walks are green with moss. It takes a tree: open ground has none.
void litter(int k, vec2 p, float coarse, float medium, float grain, float bank, float edge, float pixel, float crown,
    inout vec3 albedo, inout float rough) {
  if (crown <= .03) return;
  float walk = k == 12 || k == 16 || k == 17 ? 1. : 0., t, u;
  float moss = .6*walk*smoothstep(.62,.90,crown*.6+bank*.4+(coarse-.5)*.5);
  albedo = mix(albedo, vec3(.058,.076,.026)*(.62+.72*grain), moss);
  rough = mix(rough,.93,moss);
  float chance = crown*(.30*(1.-smoothstep(.10,.70,edge))+mix(.015,.05,walk))*(1.-smoothstep(.025,.05,pixel));
  if (chance <= .004) return;
  chance *= smoothstep(.25,.65,medium*.6+coarse*.4);
  float a = fallen(p,.118,chance,pixel,t), b = fallen(p*mat2(.8,.6,-.6,.8)+3.7,.087,chance*.8,pixel,u);
  albedo = mix(albedo,leafColour(t)*(.8+.4*grain),a);
  albedo = mix(albedo,leafColour(u)*(.8+.4*grain),b);
}
// Match the fescue exclusions, then break up the boundary at the scale of
// individual tufts and wood fragments. Keep contact shading close to bark.
void oakSoil(vec2 p, vec2 g, vec2 dx, vec2 dy, float grain, float medium,
             inout vec3 albedo, inout float rough, inout vec2 slope) {
  vec2 tile = floor(g * .5) - oakRect.xy;
  if (any(lessThan(tile, vec2(0.))) || any(greaterThanEqual(tile, oakRect.zw))) return;
  float nearEye = 1. - smoothstep(19., 31., distance(cameraPosition.xz * vec2(1., -1.), p));
  if (nearEye <= 0.) return;
  vec4 tree = texelFetch(oakPlot, ivec2(tile), 0);
  if (tree.z <= 0.) return;

  // World-locked chips cross overlapping beds without a UV discontinuity.
  // Take the union of their coverage, so two roots never double the shade.
  vec2 uv = p * .74;
  vec3 chips = textureGrad(mulchColor, uv, dx * .74, dy * .74).rgb;
  float fleck = smoothstep(.145, .238, chips.r + .04 * (grain - .5));
  float cover = 0., contact = 0.;
  while (tree.z > 0.) {
    vec2 delta = p - tree.xy;
    float d = length(delta);
    if (d < 2.1) {
      float phase = dot(tree.xy, vec2(.714, -1.439));
      float angle = atan(delta.y, delta.x + 1e-6);
      float bend = sin(3. * angle - phase);
      float flare = max(0., sin(5. * angle + phase + .87 * bend));
      flare *= flare * flare;
      float gap = (d - tree.z) / (.22 + .7 * tree.z);
      float edge = gap - .14 * bend - .38 * flare;
      edge += .48 * (grain - .5) + .22 * (medium - .5) + .10 * sin(7. * angle + phase);
      float mask = 1. - smoothstep(.31, 1.24, edge - .25 * fleck);
      cover = max(cover, mask * (1. - smoothstep(1.78, 2.1, d)));
      contact = max(contact, 1. - smoothstep(-.08, .54, gap - .13 * flare + .10 * (grain - .5)));
    }
    if (tree.w == 0.) break;
    int next = int(tree.w), stride = int(oakRect.z);
    tree = texelFetch(oakPlot, ivec2(next % stride, next / stride), 0);
  }
  if (cover <= 0.) return;
  cover *= nearEye;
  vec3 detail = textureGrad(mulchDetail, uv, dx * .74, dy * .74).rgb;
  vec3 soil = chips * mix(vec3(.46, .55, .63), vec3(.97, .85, .71), fleck);
  soil *= (.89 + .23 * medium) * (1. - .38 * contact);
  albedo = mix(albedo, soil, cover);
  rough = mix(rough, clamp(.93 + .37 * (detail.z - .88) - .09 * contact, .72, .96), cover);
  slope = mix(slope, (detail.xy * 2. - 1.) * .78, cover);
}

// Integrate the recessed joint and both faces of the chamfer over a pixel.
// Keep the two course directions independent at a shallow viewing angle.
float pavingEdges(vec2 unit, vec2 pitch, vec2 footprint, bool bond, float chip,
                  float loss, vec2 rake, out vec2 rim, out float deposit,
                  out float damage, out float wall) {
  float width = bond ? .0023 : .0032;
  vec2 d = max(vec2(0.), min(unit, 1. - unit) * pitch - chip);
  vec2 aa = max(vec2(.00055), footprint * .50);
  vec2 resolve = 1. - smoothstep(vec2(.21), vec2(.64), footprint / pitch);
  vec2 cover = max(vec2(0.), min(d + aa, vec2(width)) - max(d - aa, vec2(-width)));
  cover *= resolve / (2. * aa);
  // Only the visible part of the recessed floor shifts with parallax.
  // Integrate the intersection of the top slot with its projected bed;
  // the rest is the exposed vertical lip facing the observer.
  vec2 shift = rake * (bond ? .005 : .0075);
  vec2 at = sign(.5 - unit) * d;
  vec2 l = max(at - aa, max(shift, vec2(0.)) - width);
  vec2 r = min(at + aa, min(shift, vec2(0.)) + width);
  vec2 throat = max(vec2(0.), r - l) * resolve / (2. * aa);
  vec2 face = max(cover - throat, vec2(0.));
  wall = max(face.x, face.y);
  float bevel = bond ? .0032 : .0044;
  float edge = width + loss;
  vec2 upper = clamp((d + aa - edge) / bevel, 0., 1.);
  vec2 lower = clamp((abs(d - aa) - edge) / bevel, 0., 1.);
  // Integrated curved lip, steep at the recessed joint and tangent to the
  // face at the top. A broad pixel spanning both sides cancels their tilt.
  rim = sign(unit - .5) * (upper - lower) * (2. - upper - lower)
      * (bevel * .55) * resolve / (2. * aa) + .51 * sign(shift) * face;
  vec2 broken = (1. - smoothstep(vec2(edge) - aa, vec2(edge + .003) + aa, d)) * resolve;
  damage = max(broken.x, broken.y) * smoothstep(.0001, .004, loss);
  vec2 dust = (1. - smoothstep(vec2(edge), vec2(edge + width * 7.) + aa, d)) * resolve;
  deposit = max(dust.x, dust.y);
  return 1. - (1. - cover.x) * (1. - cover.y);
}

`}void groundFinish(out vec3 albedo, out float finishRoughness, out vec2 slope, float eyeLift) {
  int k = int(vGround.z + .5);
  float verge = vGround.w / 255.;
  // Interpolate the signed 20 cm verge field before clipping it. Clamping at
  // vertices would stretch the border across large triangles in the lawn.
  float margin = clamp(vMargin, 0., 1.);
  vec2 dh = vec2(dFdx(eyeLift),dFdy(eyeLift));
  vec2 p = vGround.xy;
  vec2 dx = dFdx(p), dy = dFdy(p);
  float pixel = max(length(dx), length(dy));
  float closeUp = 1. - smoothstep(.0028, .014, pixel);
  const mat2 garden = mat2(.88294759, -.46947156, .46947156, .88294759);
  const mat2 rotateUV = mat2(.6, .8, -.8, .6);
  vec2 g = garden * (p - vec2(10.44009164, 55.54872128));
  float coarse = groundNoise(g * .219);
  float medium = groundNoise(rotateUV * g * 1.153);
  float age = coarse * .60 + medium * .40;
  float grain = mix(.5, groundNoise(g * 9.481), 1. - smoothstep(.035, .22, pixel));
  float bank = verge, edge = 9., crown = 0.;
${beach || street ? '' : `  // The mark of the edges is one or nought for every corner of the survey, so
  // it runs across whole triangles. Its slope gives the metres to the edge
  // itself: dirt lies there in a narrow band. Lawns and walks have the measured
  // distance, see lawn-edge.js; the coarse mesh has none, its margin is nought.
  // A face with all its corners on edges tells nothing about the ground between.
  bool measured = vMargin != 0. && (k <= 8 && k != 1 && k != 6 || k == 12 || k == 16 || k == 17);
  float away = measured ? .2 * (1. - vMargin) : 1. - verge;
  vec2 turn = vec2(dFdx(away), dFdy(away));
  float rise = length(vec2(turn.x*dy.y - turn.y*dx.y, turn.y*dx.x - turn.x*dy.x)) / max(abs(dx.x*dy.y - dx.y*dy.x), 1e-9);
  edge = rise < .02 ? (away < .03 ? .3 : 9.) : measured ? away : away / max(rise, 1e-4);
  float soft = .5 * min(1., pixel), reach = .10 + .32*medium + .12*grain;
  bank = (1. - smoothstep(.04 - soft, reach + soft, edge)) * reach / (reach + soft);
  if (rise < .02 && k != 20) margin = 0.;
`}  bank *= .27 + grain * .68;
  slope = vec2(0.);
  finishRoughness = .88;
${beach ? `
  // Height of the ground or of the sea bed. The sheet itself lies at 0.
  float bedHeight = k == 19 ? -${DEPTH.toFixed(1)}*vShore.x : cameraPosition.y - eyeLift;
  vec2 bh = vec2(dFdx(bedHeight), dFdy(bedHeight));
  if (k == 9 || k == 19) {
    float foam;
    bool land = k == 9;
    // The slope of the smooth normals, on the sea that of its bed: the faces break at every edge.
    shoreFinish(p, bedHeight, bh, vShade.zw, vShore.yzw, land ? vShore.x : 0., land ? verge : -verge, vShade.y, vPlace,
      vec3(cameraPosition.xz*vec2(1.,-1.)-p, eyeLift), dx, dy, pixel,
      coarse, medium, grain, age, waterTime, albedo, finishRoughness, slope, foam, seaCover);
    seaCover *= 1.-foam;
    return;
  }` : ''}

${street ? `  int kind = k;
  // Asphalt and grass come from the scans of the campus.
  if (k == 30 || k == 33 || k == 43) k = 11;
  else if (k == 39) k = 5;
  else if (k > 30) k = 10;
` : ''}${beach || street ? '' : `  if (k == 1 || k == 6) {
    vec2 uv = p / 2.13;
    vec3 detail = textureGrad(mulchDetail, uv, dx / 2.13, dy / 2.13).rgb;
    albedo = textureGrad(mulchColor, uv, dx / 2.13, dy / 2.13).rgb;
    albedo *= vec3(.49, .65, .63) * (.68 + .48 * age - .18 * bank);
    slope = (detail.xy * 2. - 1.) * .76;
    finishRoughness = min(.95, detail.z);
${garden ? '    if (k == 1) albedo = woodFloor(albedo,vState,p,coarse,medium,grain,pixel);\n' : ''}  } else
`}  if (k <= 8) {
    float scale = (k == 8 ? .72 : k == 7 ? .55 : .44);
    vec2 uv = p * scale;
    vec2 alt = rotateUV * p * .324 + .317;
    float weight = smoothstep(.2, .8, age) * .67;
    // Among the tufts one looks down into their shade, not at a photograph of
    // grass: blur the scan there and darken it. Mown lawns have no tufts.
    float tall = ${beach || street ? '0.' : `k == 5 ? (1. - smoothstep(5., 15., distance(cameraPosition.xz * vec2(1., -1.), p))) * (1. - bank)${garden ? ' * (1. - clamp(8. * (vState.y + vState.z + vState.w), 0., 1.))' : ''} : 0.`};
    float blur = 1. + .4 * tall;
    vec3 t = textureGrad(grassColor, uv, dx * scale * blur, dy * scale * blur).rgb;
    vec3 b = textureGrad(grassColor, alt, rotateUV * dx * .324 * blur, rotateUV * dy * .324 * blur).rgb;
    vec3 detail = textureGrad(surfaceDetail, vec3(uv,0.), dx * scale, dy * scale).rgb;
    vec3 tint = k == 8 ? vec3(.15, .52, .47) : vec3(.263, .56, .246);
    if (k == 0 || k == 3) tint = vec3(.39, .49, .27);
    if (k == 4 || k == 2) tint = ${beach ? 'vec3(.33, .44, .17)' : 'vec3(.195, .45, .20)'};
${beach ? '    if (k == 5) tint = vec3(.30, .50, .20);\n' : ''}    float dry = smoothstep(.44, .82, age + .115 * grain);
    vec3 moisture = mix(${beach ? 'vec3(.92, .96, .82)' : 'vec3(.74, .89, .91)'}, ${beach ? 'vec3(1.26, 1.10, 1.12)' : 'vec3(1.64, 1.06, 1.24)'}, dry);
    vec3 blades = mix(t, b, weight);
    vec2 bladeSlope = detail.xy * 2. - 1.;
    float bladeRoughness = detail.z;
    if (closeUp > 0.) {
      // Match the alternate scan's normals to its rotated leaf shapes.
      vec3 altDetail = textureGrad(surfaceDetail, vec3(alt,0.), rotateUV * dx * .324, rotateUV * dy * .324).rgb;
      vec2 altSlope = transpose(rotateUV) * (altDetail.xy * 2. - 1.);
      float blend = weight * closeUp;
      bladeSlope = mix(bladeSlope, altSlope, blend) * inversesqrt(1. - 2.*blend*(1.-blend));
      bladeRoughness = mix(bladeRoughness, altDetail.z, blend);
      float thatch = smoothstep(.055, .23, blades.r - blades.g) * dry;
      tint *= mix(vec3(1.), vec3(1.27, .96, .92), thatch * closeUp);
      blades *= 1. - .14 * closeUp * (1. - smoothstep(.065, .20, blades.g));
    }
    albedo = blades * tint * moisture * (.82 + grain * .35);
    albedo = mix(albedo, vec3(.071, .042, .019), bank * .71);
    albedo *= mix(vec3(1.), vec3(.83, .85, .77), tall);
    slope = bladeSlope * (.55 + .16 * closeUp);
    finishRoughness = mix(.89, bladeRoughness, .46 + .22 * closeUp);
${beach ? `    // By the sea the grass dries out in patches of a few metres.
    float tuft = shoreNoise(p*2.3+13.), straw = smoothstep(.42,.62,.46*shoreNoise(p*.19+31.)+.28*shoreNoise(p*.61+7.)+.26*tuft);
    albedo = mix(albedo,vec3(.172,.145,.068)*(.45+4.6*blades.g)*(.70+.30*grain+.32*tuft),.62*straw);
    // Between the logs and the path of the wide beach a quarter is sand, dark with soil.
    float bald = smoothstep(1850.,1950.,p.x)*smoothstep(.54,.70,.5*shoreNoise(p*.8+3.)+.5*tuft+.10*(grain-.5));
    albedo = mix(albedo,vPlace*vec3(.68,.61,.50)*(.72+.3*grain),.74*bald);
    // Grit that feet and wheels carry from the path into the grass.
    float spill = smoothstep(.56,.70,verge*.86+.42*(grain-.5)+.30*(medium-.5));
    if (spill > 0.) {
      // It has the colour of the path at the edge; under closed crowns it is soil.
      vec3 grit = textureGrad(gritColor, p/1.51, dx/1.51, dy/1.51).rgb;
      float rim = smoothstep(.42,.74,verge);
      grit *= mix(mix(vec3(.86,.98,1.10)*(.70+.5*age),vec3(1.06,1.28,1.64)*(.88+.28*age-.23*bank*(1.-rim)),rim),vec3(.40,.31,.23)*(.75+.5*age),vShore.x);
      albedo = mix(albedo,grit,spill*.88);
      slope *= 1.-.6*spill;
      finishRoughness = mix(finishRoughness,.92,spill);
    }` : `    if (margin > 0.) {
      // A narrow, uneven scar left by shoes and edging tools. The compressed
      // soil is darkest directly beneath the stone and breaks up into thatch.
      vec2 rootUV = p * .94;
      vec3 earth = textureGrad(mulchColor, rootUV, dx*.94, dy*.94).rgb;
      vec3 bark = textureGrad(mulchDetail, rootUV, dx*.94, dy*.94).rgb;
      float grit = smoothstep(.085, .251, earth.r);
      float cut = margin + .34*(grain-.5) + .20*(medium-.5) - .17*(grit-.5);
      float scuff = smoothstep(.20,.78,margin) * (.23 + .56*grain);
      float soil = smoothstep(.63,.98,cut) * smoothstep(.08,.68,margin);
      float occlusion = smoothstep(.74,1.,margin) * (.44 - .23*grain);
      vec3 roots = mix(vec3(.026,.015,.008),earth*vec3(.64,.68,.58),.84);
      albedo *= mix(vec3(1.),vec3(1.15,.87,.73),scuff);
      albedo = mix(albedo,roots,soil) * (1. - occlusion);
      slope = mix(slope, (bark.xy*2.-1.)*.81,soil);
      finishRoughness = mix(finishRoughness,.81+.13*grit,soil);
    }`}
${garden ? `    // The lawns of the homes. The campus has no state and stays as it is.
${street ? '    gardenLawn(blades,vState,p,coarse,medium,grain,pixel,closeUp,albedo,finishRoughness,slope);' : `    if ((k == 0 || k == 3 || k == 5) && vState.y+vState.z+vState.w > 0.) {
      // Along Wesbrook Mall no litter and little green is the grey of the road that reaches beyond its curb: such grass is still the campus's.
      float ours = smoothstep(0.,.14,vState.y+vState.z+vState.w)*(p.x < 480. && p.y < 640. ? max(smoothstep(0.,.04,vState.z),smoothstep(.34,.50,vState.y)) : 1.), rough0 = finishRoughness;
      vec3 lawn0 = albedo;
      vec2 slope0 = slope;
      gardenLawn(blades,vState,p,coarse,medium,grain,pixel,closeUp,albedo,finishRoughness,slope);
      albedo = mix(lawn0,albedo,ours);
      finishRoughness = mix(rough0,finishRoughness,ours);
      slope = mix(slope0,slope,ours);
      albedo = woodFloor(albedo,vState,p,coarse,medium,grain,pixel);
    }`}
${street ? '    albedo = mix(albedo,vec3(.082,.060,.040)*(.7+.5*grain),smoothstep(.52,1.,bank*1.25+.25*(medium-.5))*.8);' : ''}` : ''}
${beach || street ? '' : `    if (k <= 7) oakSoil(p, g, dx, dy, grain, medium, albedo, finishRoughness, slope);`}
${beach || street ? '' : `  } else if (k == 12 || k == 16 || k == 17) {
    // Main Mall's half-bond walk and larger crosswalk panel modules.
    bool bond = k == 17 && g.x > -83.96 && g.x < -75.30 &&
      ((g.y > 26.77 && g.y < 104.) || (g.y > -94.55 && g.y < -65.60));
    bool walk = k == 17 && ((g.y > 27. && g.y < 39.2 && g.x > -75.275 && g.x < -57.38)
      || (g.y > -65.60 && g.y < -62.17 && g.x > -82.56 && g.x < -55.42));
    // Everywhere else the walks are concrete, poured in bays, see SLABS.
    crown = 1. - surveyed(p, dx, dy).a;
    bool poured = k != 16 && !bond && !walk && !(${onSlabs});
    vec2 pitch = bond ? vec2(.28, .14) : vec2(k == 16 ? 1.8 : walk ? 1.72 : poured ? 1.5 : .6);
    vec2 grid = (bond || walk ? g : g - vec2(12.25, -17.95)) / pitch;
    if (bond) grid.x += .5 * floor(grid.y);
    vec2 unit = fract(grid);
    vec2 pick = groundHash(floor(grid));
    vec2 batch = groundHash(floor(grid) + 134.);
    vec2 mirror = step(vec2(.5), batch) * 2. - 1.;
    vec2 gx = garden * dx, gy = garden * dy;
    // Crop a half-height strip for the 2:1 bricks. Keep the aggregate
    // isotropic and mirror the matching normal components with the scan.
    vec2 local = (unit - .5) * mirror * pitch / pitch.x + .5;
    vec2 sx = gx * mirror / pitch.x, sy = gy * mirror / pitch.x;
    vec3 detail;
    if (k == 16) {
      vec2 uv = local * .812 + pick;
      albedo = textureGrad(gritColor, uv, sx * .812, sy * .812).rgb * vec3(1.04, 1.12, 1.22);
      detail = textureGrad(surfaceDetail, vec3(uv,2.), sx * .812, sy * .812).rgb;
    } else if (poured) {
      // The scan of the grit runs on under the joints. Stretched across the walk
      // its relief is the mark of the broom that finished the wet surface.
      const vec2 broom = vec2(.35, 2.2);
      albedo = mix(vec3(.30,.285,.25), textureGrad(gritColor, g*.541+pick, gx*.541, gy*.541).rgb * vec3(1.04, 1.12, 1.22), .35);
      detail = textureGrad(surfaceDetail, vec3(g*broom+pick,2.), gx*broom, gy*broom).rgb;
    } else {
      vec2 uv = (floor(pick * 6.) + .053 + .894 * local) / 6.;
      albedo = textureGrad(pavingColor, uv, sx * .149, sy * .149).rgb * vec3(1.095, 1.16, 1.30);
      detail = textureGrad(pavingDetail, uv, sx * .149, sy * .149).rgb;
    }
    // Continuous coarser grit breaks up the finite set of atlas stones.
    vec2 uv = rotateUV * g * .242 + .11 * vec2(coarse, medium);
    vec2 ax = rotateUV * gx * .242, ay = rotateUV * gy * .242;
    float fines = textureGrad(gritColor, uv, ax, ay).g - .199;
    vec3 aggregate = textureGrad(surfaceDetail, vec3(uv,2.), ax, ay).rgb;
    vec2 grit = aggregate.xy * 2. - 1.;
    // Loose grains use a second physical scale, fixed in world space
    // across the brick seams. Only sample them while they resolve.
    vec3 sand = vec3(.5, .5, .769);
    if (closeUp > 0.) {
      sand = textureGrad(surfaceDetail, vec3(g * .713 + .27,2.), gx * .713, gy * .713).rgb;
    }
    vec2 grainSlope = (sand.xy * 2. - 1.) * closeUp;
    float pebble = smoothstep(.042, .142, fines + .35 * (sand.z - .769)) * closeUp;
    vec2 rim;
    float deposit, damage, wall;
    // UV in surveyed metres, independent of the 36 scan variants. Blend
    // the periodic field with larger-scale noise for local variation.
    vec2 wearUV = g / 5.83, wx = gx / 5.83, wy = gy / 5.83;
    // Chips and cracks end at a joint: every slab takes its own piece of the scan,
    // which would repeat every 5.83 m. The short bricks keep the one address.
    float silt = .6 * textureGrad(surfaceDetail, vec3(wearUV,1.), wx, wy).a
               + .4 * textureGrad(surfaceDetail, vec3(rotateUV * g / 21.6,1.), rotateUV * gx / 21.6, rotateUV * gy / 21.6).a;
    if (!bond) wearUV += pick;
    float fracture = 0., loss = 0.;
    vec2 fissure = vec2(0.);
    if (closeUp > 0.) {
      float spall = textureGrad(surfaceDetail, vec3(wearUV,0.), wx, wy).a;
      loss = spall * spall * (bond ? .014 : .032) * (.36 + .64*pick.x) * closeUp;
      float gap = textureGrad(surfaceDetail, vec3(wearUV,2.), wx, wy).a;
      fracture = gap * closeUp * (.75 + .5 * medium);
      if (fracture > .03) {
        vec2 e = vec2(.001,0.);
        fissure.x = textureGrad(surfaceDetail, vec3(wearUV+e,2.), wx, wy).a
                  - textureGrad(surfaceDetail, vec3(wearUV-e,2.), wx, wy).a;
        fissure.y = textureGrad(surfaceDetail, vec3(wearUV+e.yx,2.), wx, wy).a
                  - textureGrad(surfaceDetail, vec3(wearUV-e.yx,2.), wx, wy).a;
        fissure *= .24 * smoothstep(.03, .33, fracture);
      }
    }
    float sediment = smoothstep(.33, .80, silt + .28 * (age - .5) - .27*fines);
    vec2 rake = garden * (cameraPosition.xz * vec2(1., -1.) - p) / max(eyeLift, .12);
    float chip = clamp(fines * -.011 + .0016 * (grain - .5)
        + .0012 * dot(grainSlope, grainSlope), -.0012, .0023);
    float joint = pavingEdges(unit, pitch, abs(gx) + abs(gy), bond, chip, loss,
                              rake * closeUp, rim, deposit, damage, wall);
    damage *= 1. - joint;
    float nearView = 1. - smoothstep(.065, .55, pixel / pitch.y);
    float stain = smoothstep(.46, .81, age + .21 * (grain-.5) - .36 * fines);
    float traffic = bond ? 1. - smoothstep(.78, 3.85, abs(g.x + 79.63)) : .39;
    vec2 stone = (groundHash(floor(grid) + vec2(47., -61.)) - .5) * (poured ? .11 : 1.);
    float polishedFace = traffic * (1. - deposit) * (1. - bank);
    float polish = polishedFace * (1. + closeUp * (.31 * stone.x + .22 * (grain - .5)));
    float lip = min(1., length(rim) * 1.5);
    // Dampness is confined to the spots where silt collects in the joint.
    float tracked = smoothstep(.68,.985,margin + .16*(grain-.5)) * (.42 + .52*sediment);
    float damp = max(deposit,damage) * smoothstep(.36, .97, .6*stain + .6*sediment + bank*.54);
    float dirt = clamp(.5*stain + deposit*(.18 + .29*grain) + .55*bank + .65*sediment, 0., 1.);
    albedo *= 1. + (batch.x-.5) * (bond ? .34 : poured ? .07 : .16) * nearView + .21*(medium-.5) + clamp(fines*1.56, -.25, .25);
    albedo *= 1. + vec3(.15,.042,-.072) * (batch.y - .5) * (poured ? .25 : 1.) * nearView;
    albedo *= mix(vec3(1.), vec3(.49,.43,.36), dirt * (1. - .38*polish));
    albedo *= bond ? vec3(.76,.62,.54) : vec3(.94);
    albedo *= 1. + .085 * pebble + .065 * lip;
    vec3 exposed = vec3(.104,.094,.082) * (.77 + .36*grain + clamp(3.*fines,-.43,.72) + .38*pebble);
    albedo = mix(albedo, exposed, damage);
    albedo *= 1. - vec3(.56,.61,.66) * fracture;
    vec3 dust = vec3(.037,.030,.023) * (.67 + .71*grain + .39*pebble);
    albedo = mix(albedo, dust, joint) + (exposed*.76-dust) * wall;
    albedo *= 1. - .31*damp;
    albedo *= mix(vec3(1.), vec3(.53,.46,.38), tracked);
    vec2 relief = (detail.xy * 2. - 1.) * mirror * (.81 + .085*closeUp)
                + transpose(rotateUV) * grit * (.34 + .09*closeUp);
    relief = relief * (1. - .78 * joint) + grainSlope * (.22 + .18 * joint);
    relief += .055 * stone * nearView + grainSlope * damage * .58;
    slope = transpose(garden) * (relief * (1. - .38*polish - .52*damp) + rim + fissure);
    float microRough = .69*(aggregate.z-.769) + .44*(sand.z-.769) - .046*pebble;
    finishRoughness = clamp(.667 + 1.21*(detail.z-.78) + .17*stone.y*nearView
      - .136*polish + .132*joint - .29*damp + .26*fines
      + .14*damage + .095*fracture - .095*sediment + .13*tracked
      + closeUp * (microRough - .093 * lip), .345, .92);
`}  } else if (k == 11 || k == 13 || k == 14 || k == 15 || k >= 21) {
    vec2 uv = (p + vec2(coarse, medium)*.128) / 2.1;
    vec3 tone = textureGrad(asphaltColor, uv, dx/2.1, dy/2.1).rgb;
    vec3 detail = textureGrad(surfaceDetail, vec3(uv,1.), dx/2.1, dy/2.1).rgb;
    vec2 alt = rotateUV * p * .337 + .127;
    vec2 ax = rotateUV * dx * .337, ay = rotateUV * dy * .337;
    vec3 altTone = textureGrad(asphaltColor, alt, ax, ay).rgb;
    vec3 altDetail = textureGrad(surfaceDetail, vec3(alt,1.), ax, ay).rgb;
    // The survey is clamped, while the repair detail repeats every 24 m.
    vec4 wear = surveyed(p, dx, dy);
    vec2 scale = vec2(1.,-1.) / 24.;
    vec3 repair = textureGrad(roadMasks,vec3((garden*p)*scale+vec2(.2,.6),1.),
      (garden*dx)*scale, (garden*dy)*scale).rgb;
    vec2 patchMask = repair.rg * (.33 + .67 * wear.g);
    float chip = mix(.5, groundNoise(p*113.7), 1.-smoothstep(.003,.012,pixel));
    float blend = smoothstep(.18, .8, age + .21*(grain-.5));
    float gain = inversesqrt(1. - 2.*blend*(1.-blend));
    float asphalt = dot(mix(tone, altTone, blend), vec3(.22,.70,.08));
    float stone = clamp(.076 + (asphalt-.085) * 1.83 * gain + .061 * (chip-.5), .016, .24);
    float exposed = smoothstep(.098, .158, stone) * closeUp;
    float pits = (1. - smoothstep(.033, .074, stone)) * smoothstep(.32, .76, age + .23*bank);
    float low = (1. - smoothstep(.24, .48, repair.b)) * wear.g;
    albedo = vec3(.975, 1., 1.04) * stone * (.46 + wear.r * .86 + age * .31);
    albedo *= max(.23, 1. - dot(patchMask, vec2(.29,.52)) - .19 * bank - .26*low - .12*pits);
    vec2 altSlope = transpose(rotateUV) * (altDetail.xy * 2. - 1.);
    slope = mix(detail.xy * 2. - 1., altSlope, blend) * gain * (.98 + .10*closeUp - .34*pits);
    finishRoughness = clamp(.62 + 1.17*(mix(detail.z, altDetail.z, blend)-.66)
      + .17*(wear.r-.4) + .091*(grain-.5) - .11*patchMask.r - .21*low - .12*pits - .064*exposed, .37, .9);
${garden && !street && !beach ? `    // The big roads in the woods are old and grey: mown grass without any litter on the map marks them.
    if (vState.y > 0.) albedo = paleRoad(albedo,vState,medium,coarse,finishRoughness);
` : ''}${street || beach ? '' : `    // The asphalt of the campus is grey with age, not black, see aged() of gpu-ground.js.
    float old = aged(p, g, medium, grain, pixel);
    crown = 1. - wear.a;
    albedo *= ${garden ? 'mix(old,1.,smoothstep(.14,.40,vState.y)*(1.-smoothstep(.012,.05,vState.z)))' : 'old'};
`}    if (k >= 21) {
      vec3 paint = k == 22 ? vec3(.61,.379,.068) : k == 23 ? vec3(.057,.162,.316) : vec3(.58,.568,.52);
      float scuff = smoothstep(.73, .94, grain + .27*(wear.b-.32) + .29*(chip-.5));
      float loss = clamp(.06 + .21*wear.b + .73*scuff + .71*patchMask.g, 0., 1.);
      albedo = mix(paint * (.86 + .19*medium), albedo, loss);
      slope *= .72;
      finishRoughness = mix(.69, finishRoughness, loss);
    }
${beach || street ? '' : `  } else if (k == 20 && margin > .99) {
    // Vertical return of a paved edge. Use height instead of plan area to
    // preserve the stone grain on the cut face. Verge marks depth down it.
    bool east = abs(dx.x) + abs(dy.x) > abs(dx.y) + abs(dy.y);
    vec2 uv = vec2(east ? p.x : p.y, cameraPosition.y - eyeLift) * .68;
    vec2 sx = vec2(east ? dx.x : dx.y, -dh.x) * .68;
    vec2 sy = vec2(east ? dy.x : dy.y, -dh.y) * .68;
    vec3 side = textureGrad(gritColor,uv,sx,sy).rgb;
    float lower = smoothstep(.08, 1., verge + .22*(grain-.5));
    albedo = side * mix(vec3(1.16,1.11,1.08),vec3(.53,.44,.29),lower) * (.82+.32*medium);
    finishRoughness = .72 + .17*lower;
`}${beach || street ? '' : shoreOn ? `  } else if (k == 19) {
    seaCover = 1.;
    vec2 rake = (cameraPosition.xz*vec2(1.,-1.)-p)/max(eyeLift,.05);
    albedo = seaSurface(p,dx,dy,pixel,coarse,medium,seaSilt(p),waterTime,rake,1.,slope,finishRoughness);
  } else if (k == 18) {
    // Short, sheltered ripples on ponds. Filter unresolved waves into
    // roughness at grazing angles.
    vec2 gx = garden * dx, gy = garden * dy;
    vec2 q = g * 2.1;
    float t = waterTime * .78;
    vec2 phase = vec2(dot(q,vec2(2.18,1.06)),dot(q,vec2(3.14,-2.81)))
      - t*vec2(3.93,5.23) + vec2(coarse,medium)*2.5;
    vec2 wave = sin(phase) * (1.-smoothstep(vec2(.12,.055),vec2(.68,.38),vec2(pixel*2.1)));
    vec2 swell = vec2(.90,.438)*wave.x + vec2(.56,-.50)*wave.y;
    vec2 a = textureGrad(surfaceDetail,vec3(q*.24+vec2(-.087,.019)*t,2.),gx*(2.1*.24),gy*(2.1*.24)).xy;
    vec2 b = textureGrad(surfaceDetail,vec3(rotateUV*q*.61+vec2(.023,-.142)*t,2.),
                         rotateUV*gx*(2.1*.61),rotateUV*gy*(2.1*.61)).xy;
    float small = 1.-smoothstep(.016,.15,pixel*2.1);
    slope = transpose(garden)*(swell*.017 + ((a-.5)+transpose(rotateUV)*(b-.5)*.61)*small*.098);
    albedo = mix(vec3(.012,.057,.056), vec3(.052,.118,.084), .19+.52*age);
    finishRoughness = .105 + .082*(1.-small);
` : `  } else if (k == 18 || k == 19) {
    // Short, sheltered ripples on ponds. A longer swell and crossing chop
    // offshore. Filter unresolved waves into roughness at grazing angles.
    bool sea = k == 19;
    vec2 gx = garden * dx, gy = garden * dy;
    float scale = sea ? .68 : 2.1;
    vec2 q = g * scale;
    float t = waterTime * (sea ? 1. : .78);
    vec2 phase = vec2(dot(q,vec2(2.18,1.06)),dot(q,vec2(3.14,-2.81)))
      - t*vec2(3.93,5.23) + vec2(coarse,medium)*2.5;
    vec2 wave = sin(phase) * (1.-smoothstep(vec2(.12,.055),vec2(.68,.38),vec2(pixel*scale)));
    vec2 swell = vec2(.90,.438)*wave.x + vec2(.56,-.50)*wave.y;
    vec2 a = textureGrad(surfaceDetail,vec3(q*.24+vec2(-.087,.019)*t,2.),gx*(scale*.24),gy*(scale*.24)).xy;
    vec2 b = textureGrad(surfaceDetail,vec3(rotateUV*q*.61+vec2(.023,-.142)*t,2.),
                         rotateUV*gx*(scale*.61),rotateUV*gy*(scale*.61)).xy;
    float small = 1.-smoothstep(.016,.15,pixel*scale);
    slope = transpose(garden)*(swell*(sea ? .043 : .017)
      + ((a-.5)+transpose(rotateUV)*(b-.5)*.61)*small*(sea ? .165 : .098));
    albedo = mix(sea ? vec3(.009,.046,.072) : vec3(.012,.057,.056),
                 sea ? vec3(.025,.103,.12) : vec3(.052,.118,.084),.19+.52*age);
    finishRoughness = (sea ? .147 : .105) + .082*(1.-small);
`}  } else {
    vec3 detail = textureGrad(surfaceDetail, vec3(p/1.51,2.), dx/1.51, dy/1.51).rgb;
    albedo = textureGrad(gritColor, p/1.51, dx/1.51, dy/1.51).rgb;
    albedo *= ${beach ? `vec3(1.06,1.28,1.64)` : `k == 9 ? vec3(1.82,1.84,1.66) : vec3(.84,.78,.66)`};
    albedo *= .88 + age*.28 - .23*bank;
    slope = (detail.xy * 2. - 1.) * .63;
    if (k == 20) albedo *= .48;
${garden && !street && !beach ? '    albedo = woodPath(albedo,vState,p,coarse,medium,grain,pixel,finishRoughness);\n' : ''}  }
${beach || street ? '' : '  litter(k,p,coarse,medium,grain,bank,edge,pixel,crown,albedo,finishRoughness);'}
${street ? '  if (kind >= 30) paving(kind,vWay,p,verge,vState,dx,dy,coarse,medium,grain,pixel,closeUp,albedo,finishRoughness,slope);' : ''}
${garden ? '  if (k < 9) albedo = mix(albedo,vec3(.85,1.,.95)*dot(albedo,vec3(.25,.60,.15)),.6*moonlit*min(1.,9.*(vState.y+vState.z)));' : ''}
}
`
