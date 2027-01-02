import { inGarden } from './nitobe-area.js'
import * as THREE from 'three'
import { mobile } from './device.js'
import { bare } from './tier.js'
import { grassMaps } from './grass-map.js'
import { leavesInTheAir } from './season-air.js'
import { standOn } from './season-fx.js'
import { smallTextures } from './detail-size.js'
import { features } from './features.js'
import { fast } from './fast.js'
import { onceUploaded } from './gpu-release.js'
import { paverWear } from './paver-edges.js'
import { createTurf } from '../tools/groundTurf.js'
import { json, texture, refine, scan as layered } from './assets.js'
import { terrainCells } from './terrain-cells.js'
import { createFallback } from './terrain-fallback.js'
import { shoreGround } from './shore-ground.js'
import { coastDistance, farSea } from './far-sea.js'
import { shoreReliefs } from './shore-reliefs.js'
import { shoreOn } from './shore-files.js'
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
// of the Mall, its crossing with the road there, a court of Buchanan and the way
// from Marine Drive to the Museum of Anthropology.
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
  [-117.35,-89.75,343.25,368.45],
]

// Small grey-brown pavers, .3 m (way from Marine Drive to the museums), and dark washed
// gravel in large bays with moss in the joints (court of Lasserre), after street view.
export const PAVERS = [-117.35,-89.75,343.25,368.45]
export const GRAVEL = [-159.3,-117.7,123.3,155.9]

// How much lighter the asphalt of the campus is than its scan.
export const ASPHALT = 1.65
// One place for a filled trench every so many metres along the Garden axes.
export const TRENCH = [21, 13]

export async function createGround(scene, renderer) {
  // Lawns round the homes are mown: 1 on the campus, see outer-ground.js.
  let mown = () => 1
  const oaks = oakBeds()
  grassMaps(renderer)
  leavesInTheAir(scene)
  const surface = groundMaterial(renderer, oaks.uniforms)
  const [rows, material, turf, fallback] = await Promise.all([
    json('./ground/cells/index.json?v=level5'), surface,
    features.grass && !bare() ? createTurf(scene, renderer, oaks.uniforms) : {clear(){},update(){}},
    createFallback(scene, surface),
  ])
  const beach = shoreOn ? shoreMaterial(material) : null, strip = beach && shoreGround(scene, beach)
  const plain = {position:'f32x3',normal:'i8x3n',finish:'u8x2'}, cell = {...plain,grassMargin:'f32x1'}, seen = mobile ? {also:2} : {}
  offer('terrain', kind => [standIn('Ground '+kind, material, kind==='state' ? {...cell,state:'u8x4n'} : cell, {lit:true,...seen})])
  if (beach) offer('shore-ground', () => [standIn('Shore ground', beach, {...plain,shore:'u8x4n',bakedLight:'u8x4n',shade:'u8x4n'})])
  if (shoreOn) farSea(scene, material)
  const growth = (x,z)=>inGarden(x,z)?0:oaks.growth(x,z)*mown(x,z)
  growth.mown = (x,z)=>1-mown(x,z)
  const { update, sample, stream, lawn, hold, layer, states:dress, lawnFor } = terrainCells(scene, rows, material, fallback, turf, growth, strip)
  standOn(sample, renderer)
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
  return { update:around, regrow:lawn, sample, stream, hold, setOaks, shore:strip, material, layer, states, lawnFor, prepareScans:point=>materials(point,18,3,2) }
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
  jobs.push(scan('roadCondition', 'Condition.png', false, true),scan('roadRepairs', 'Repairs.png', false, true),
    scan('crowns', 'Crowns.webp', false, true),...paired.map(id=>scan(id+'Detail',id+'-detail.jpg')))
  let wear
  jobs.push(paverWear(renderer).then(map=>{wear=map}))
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
    detail.userData.whole = !sharp      // a mask of the roads, see pack-pictures.js
    // These packed layers are immutable on phones. They never receive the
    // dynamic page updates used by the nearby lighting arrays.
    // With ?fast=1 computers let them go too, and no function made in here
    // keeps the pixels of all layers beside the texture.
    if (fast) onceUploaded(detail)
    else if (mobile) detail.onUpdate=()=>{ detail.image.data=null }
    detail.needsUpdate = true
    return detail
  }
  // The crowns come from the list of the trees.
  textures.roadMasks = {value:combine([textures.roadCondition.value,textures.roadRepairs.value],textures.crowns.value)}
  delete textures.crowns
  delete textures.roadCondition
  delete textures.roadRepairs
  const detail=combine(paired.map(id=>textures[id+'Detail'].value))
  original.grassDetail=original.asphaltDetail=original.gritDetail=refine(async priority=>{
    // The small layers are the 512 px mips already combined above.
    if (smallTextures) return
    const maps=await Promise.all(['grass','asphalt','grit'].map(id=>texture('./ground/'+id+'-detail.jpg',priority)))
    const next=combine(maps)
    textures.surfaceDetail.value.dispose()
    // Node materials bind a texture object directly.
    // Promote its image without invalidating that binding.
    detail.image=next.image
    detail.needsUpdate=true
  })
  delete textures.grassDetail
  delete textures.gritDetail
  delete textures.asphaltDetail
  textures.surfaceDetail = { value:detail }

  const time = { value: 0 }
  const material = new THREE.MeshStandardMaterial({ side: THREE.DoubleSide })
  // Keep live references so the materials see the same promoted scans.
  material.groundInputs = { textures, oakUniforms }
  if (shoreOn) material.reliefs = shoreReliefs(renderer)
  material.near=(id,priority)=>Promise.all([original[id+'Color'](priority),original[id+'Detail'](priority)])
  material.userData.surfaceLight = true
  material.onBeforeRender = () => { time.value = performance.now() * .001 }
  return material
}

// The same ground for meshes with the 'shore' attribute. Only a beach in
// view compiles and pays for the longer shader.
export function shoreMaterial(material) {
  const beach = material.clone()
  beach.groundInputs = {...material.groundInputs, shore:material.reliefs.uniform}
  beach.onBeforeRender = material.onBeforeRender
  beach.near = material.near
  // Light comes with every vertex: the strip has no page in the light maps.
  beach.userData = {vertexLight:true}
  return beach
}

// The same ground once more for the streets of the homes, with their own light
// in the corners. Mulch, water and the walks of the campus are left out.
export function streetMaterial(material) {
  const street = material.clone()
  street.groundInputs = {...material.groundInputs, street:true}
  street.onBeforeRender = material.onBeforeRender
  street.near = material.near
  street.userData = {vertexLight:true}
  street.side = THREE.FrontSide
  street.polygonOffset = true
  street.polygonOffsetFactor = -1
  street.polygonOffsetUnits = -4
  return street
}


