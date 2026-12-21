import * as THREE from 'three'
import { mobile } from './device.js'
import { createTurf } from '../tools/groundTurf.js'
import { json, texture, refine, scan as layered } from './assets.js'
import { terrainCells } from './terrain-cells.js'
import { createFallback } from './terrain-fallback.js'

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

export async function createGround(scene, renderer) {
  const oaks = oakBeds()
  const surface = groundMaterial(renderer, oaks.uniforms)
  const [rows, material, turf, fallback] = await Promise.all([
    json('./ground/cells/index.json?v=cairn'), surface, createTurf(scene), createFallback(scene, surface),
  ])
  const { update, sample, stream, lawn } = terrainCells(scene, rows, material, fallback, turf, oaks.growth)
  function setOaks(sites) {
    oaks.set(sites)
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
      else if (k===11 || k===13 || k===14 || k===15 || k>=21) surfaces.add('asphalt')
      else {
        if (k===12 || k===17) surfaces.add('paving')
        surfaces.add('grit')
      }
    }
    return Promise.all([...surfaces].map(id=>material.near(id,priority)))
  }
  async function around(point, high) {
    await update(point,high)
    await materials(point,2,1,0)
  }
  return { update:around, sample, stream, setOaks, prepareScans:point=>materials(point,18,3,2) }
}

async function groundMaterial(renderer, oakUniforms) {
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
  for (const id of ['paving', 'grass', 'mulch', 'grit', 'asphalt']) {
    jobs.push(scan(id + 'Color', id + '.jpg', true), scan(id + 'Detail', id + '-detail.jpg'))
  }
  jobs.push(scan('roadCondition', 'Condition.png', false, true))
  jobs.push(scan('roadRepairs', 'Repairs.png', false, true))
  await Promise.all(jobs)

  // Reserve samplers for tree roots and streetlights on 16-unit GPUs.
  // Batch three equal-format detail maps as independent layers, retaining
  // full resolution, repeat wrapping and separate mip chains.
  const layers = [textures.grassDetail.value, textures.asphaltDetail.value, textures.gritDetail.value]
  function combine(layers) {
    const {width, height} = layers[0].image
    const layer = 4 * width * height
    const pixels = new Uint8Array(layer * layers.length)
    const canvas = document.createElement('canvas')
    canvas.width = width
    canvas.height = height
    const ctx = canvas.getContext('2d', { willReadFrequently:true })
    // DataArrayTexture is uploaded without the TextureLoader Y flip.
    ctx.setTransform(1, 0, 0, -1, 0, height)
    layers.forEach(({image}, i) => {
      if (image.width !== width || image.height !== height) throw Error('地表细节层尺寸不一致')
      ctx.drawImage(image, 0, 0)
      pixels.set(ctx.getImageData(0, 0, width, height).data, i * layer)
    })
    // Release the temporary canvas backing store before uploading the array.
    canvas.width = canvas.height = 0
    const detail = new THREE.DataArrayTexture(pixels,width,height,layers.length)
    detail.wrapS = detail.wrapT = THREE.RepeatWrapping
    detail.anisotropy = Math.min(16, renderer.capabilities.getMaxAnisotropy())
    detail.minFilter = THREE.LinearMipmapLinearFilter
    detail.magFilter = THREE.LinearFilter
    detail.generateMipmaps = true
    detail.needsUpdate = true
    return detail
  }
  const detail=combine(layers)
  original.grassDetail=original.asphaltDetail=original.gritDetail=refine(async priority=>{
    // On iOS all final layers are the 512 px mips already combined above.
    if (mobile) return
    const maps=await Promise.all(['grass','asphalt','grit'].map(id=>texture('./ground/'+id+'-detail.jpg',priority)))
    const next=combine(maps)
    textures.surfaceDetail.value.dispose()
    textures.surfaceDetail.value=next
  })
  delete textures.grassDetail
  delete textures.gritDetail
  delete textures.asphaltDetail
  textures.surfaceDetail = { value:detail }

  const time = { value: 0 }
  const material = new THREE.MeshStandardMaterial({ side: THREE.DoubleSide })
  material.near=(id,priority)=>Promise.all([original[id+'Color'](priority),original[id+'Detail'](priority)])
  material.userData.surfaceLight = true
  material.onBeforeRender = () => { time.value = performance.now() * .001 }
  material.onBeforeCompile = shader => {
    Object.assign(shader.uniforms, textures, oakUniforms, { waterTime: time })
    shader.vertexShader = `
      attribute vec2 finish;
      varying vec4 vGround;
    ` + shader.vertexShader.replace('#include <begin_vertex>', `
      #include <begin_vertex>
      vGround = vec4(position.x, -position.z, finish);
    `)
    shader.fragmentShader = groundShader + shader.fragmentShader.replace(
      '#include <normal_fragment_maps>', `
      #include <normal_fragment_maps>
      vec2 slope = vec2(0.);
      groundFinish(diffuseColor.rgb, roughnessFactor, slope);
      normal = normalize(normal + mat3(viewMatrix) * vec3(slope.x, 0., -slope.y));
    `)
  }
  return material
}

// East/north metres in the project's Garden frame. Transform derivatives
// before selecting an individual stone, so crossing a seam keeps the correct
// mip level even in a grazing view. Detail scans hold GL normal XY + roughness.
const groundShader = /* glsl */ `
varying vec4 vGround;
uniform sampler2D grassColor, mulchColor, mulchDetail;
uniform highp sampler2DArray surfaceDetail;
uniform sampler2D pavingColor, pavingDetail, gritColor;
uniform sampler2D asphaltColor, roadRepairs, roadCondition;
uniform float waterTime;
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
float pavingEdges(vec2 unit, vec2 pitch, vec2 footprint, float width, float chip,
                  out vec2 rim, out float deposit) {
  vec2 d = max(vec2(0.), min(unit, 1. - unit) * pitch - chip);
  vec2 aa = max(vec2(.00055), footprint * .50);
  vec2 resolve = 1. - smoothstep(vec2(.21), vec2(.64), footprint / pitch);
  vec2 cover = max(vec2(0.), min(d + aa, vec2(width)) - max(d - aa, vec2(-width)));
  cover *= resolve / (2. * aa);
  float bevel = width * 1.84;
  vec2 upper = clamp((d + aa - width) / bevel, 0., 1.);
  vec2 lower = clamp((abs(d - aa) - width) / bevel, 0., 1.);
  // Integrated curved lip, steep at the recessed joint and tangent to the
  // face at the top. A broad pixel spanning both sides cancels their tilt.
  rim = sign(unit - .5) * (upper - lower) * (2. - upper - lower)
      * (bevel * .48) * resolve / (2. * aa);
  vec2 dust = (1. - smoothstep(vec2(width), vec2(width * 7.) + aa, d)) * resolve;
  deposit = max(dust.x, dust.y);
  return 1. - (1. - cover.x) * (1. - cover.y);
}

void groundFinish(out vec3 albedo, out float finishRoughness, out vec2 slope) {
  int k = int(vGround.z + .5);
  float verge = vGround.w / 255.;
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
  float bank = verge * (.27 + grain * .68);
  slope = vec2(0.);
  finishRoughness = .88;

  if (k == 1 || k == 6) {
    vec2 uv = p / 2.13;
    vec3 detail = textureGrad(mulchDetail, uv, dx / 2.13, dy / 2.13).rgb;
    albedo = textureGrad(mulchColor, uv, dx / 2.13, dy / 2.13).rgb;
    albedo *= vec3(.49, .65, .63) * (.68 + .48 * age - .18 * bank);
    slope = (detail.xy * 2. - 1.) * .76;
    finishRoughness = min(.95, detail.z);
  } else if (k <= 8) {
    float scale = (k == 8 ? .72 : k == 7 ? .55 : .44);
    vec2 uv = p * scale;
    vec2 alt = rotateUV * p * .324 + .317;
    float weight = smoothstep(.2, .8, age) * .67;
    vec3 t = textureGrad(grassColor, uv, dx * scale, dy * scale).rgb;
    vec3 b = textureGrad(grassColor, alt, rotateUV * dx * .324, rotateUV * dy * .324).rgb;
    vec3 detail = textureGrad(surfaceDetail, vec3(uv,0.), dx * scale, dy * scale).rgb;
    vec3 tint = k == 8 ? vec3(.15, .52, .47) : vec3(.263, .56, .246);
    if (k == 0 || k == 3) tint = vec3(.39, .49, .27);
    if (k == 4 || k == 2) tint = vec3(.195, .45, .20);
    float dry = smoothstep(.44, .82, age + .115 * grain);
    vec3 moisture = mix(vec3(.74, .89, .91), vec3(1.64, 1.06, 1.24), dry);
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
    slope = bladeSlope * (.55 + .16 * closeUp);
    finishRoughness = mix(.89, bladeRoughness, .46 + .22 * closeUp);
    if (k <= 7) oakSoil(p, g, dx, dy, grain, medium, albedo, finishRoughness, slope);
  } else if (k == 12 || k == 16 || k == 17) {
    // Main Mall's half-bond walk and larger crosswalk panel modules.
    bool bond = k == 17 && g.x > -83.96 && g.x < -75.30 &&
      ((g.y > 26.77 && g.y < 104.) || (g.y > -94.55 && g.y < -65.60));
    bool walk = k == 17 && ((g.y > 27. && g.y < 39.2 && g.x > -75.275 && g.x < -57.38)
      || (g.y > -65.60 && g.y < -62.17 && g.x > -82.56 && g.x < -55.42));
    vec2 pitch = bond ? vec2(.28, .14) : vec2(k == 16 ? 1.8 : walk ? 1.72 : .6);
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
    float deposit;
    float chip = clamp(fines * -.011 + .0016 * (grain - .5)
        + .0012 * dot(grainSlope, grainSlope), -.0012, .0023);
    float joint = pavingEdges(unit, pitch, abs(gx) + abs(gy), bond ? .0023 : .0032, chip, rim, deposit);
    float nearView = 1. - smoothstep(.065, .55, pixel / pitch.y);
    float stain = smoothstep(.46, .81, age + .21 * (grain-.5) - .36 * fines);
    float traffic = bond ? 1. - smoothstep(.78, 3.85, abs(g.x + 79.63)) : .39;
    vec2 stone = groundHash(floor(grid) + vec2(47., -61.)) - .5;
    float polishedFace = traffic * (1. - deposit) * (1. - bank);
    float polish = polishedFace * (1. + closeUp * (.31 * stone.x + .22 * (grain - .5)));
    float lip = min(1., length(rim) * 1.5);
    // Dampness is confined to the spots where silt collects in the joint.
    float damp = deposit * smoothstep(.42, .94, stain + bank * .61);
    float dirt = clamp(.54*stain + deposit*(.07 + .31*grain) + .64*bank, 0., 1.);
    albedo *= 1. + (batch.x-.5) * .27 * nearView + .21*(medium-.5) + clamp(fines*1.45, -.22, .23);
    albedo *= mix(vec3(1.), vec3(.49,.43,.36), dirt * (1. - .38*polish));
    albedo *= bond ? vec3(.76,.62,.54) : vec3(.94);
    albedo *= 1. + .085 * pebble + .065 * lip;
    albedo = mix(albedo, vec3(.046,.038,.028) * (.65 + .71*grain + .39*pebble), joint);
    albedo *= 1. - .29*damp;
    vec2 relief = (detail.xy * 2. - 1.) * mirror * (.81 + .085*closeUp)
                + transpose(rotateUV) * grit * (.34 + .09*closeUp);
    relief = relief * (1. - .78 * joint) + grainSlope * (.22 + .18 * joint);
    relief += .055 * stone * nearView;
    slope = transpose(garden) * (relief * (1. - .38*polish - .52*damp) + rim);
    float microRough = .69*(aggregate.z-.769) + .44*(sand.z-.769) - .046*pebble;
    finishRoughness = clamp(.667 + 1.21*(detail.z-.78) + .17*stone.y*nearView
      - .136*polish + .132*joint - .29*damp + .26*fines
      + closeUp * (microRough - .093 * lip), .345, .92);
  } else if (k == 11 || k == 13 || k == 14 || k == 15 || k >= 21) {
    vec2 uv = (p + vec2(coarse, medium)*.128) / 2.1;
    vec3 tone = textureGrad(asphaltColor, uv, dx/2.1, dy/2.1).rgb;
    vec3 detail = textureGrad(surfaceDetail, vec3(uv,1.), dx/2.1, dy/2.1).rgb;
    vec2 alt = rotateUV * p * .337 + .127;
    vec2 ax = rotateUV * dx * .337, ay = rotateUV * dy * .337;
    vec3 altTone = textureGrad(asphaltColor, alt, ax, ay).rgb;
    vec3 altDetail = textureGrad(surfaceDetail, vec3(alt,1.), ax, ay).rgb;
    vec2 m = vec2(1.,-1.) / 4096.;
    vec3 wear = textureGrad(roadCondition, p*m+.25, dx*m, dy*m).rgb;
    vec2 scale = vec2(1.,-1.) / 24.;
    vec3 repair = textureGrad(roadRepairs, (garden*p)*scale+vec2(.2,.6),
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
    if (k >= 21) {
      vec3 paint = k == 22 ? vec3(.61,.379,.068) : k == 23 ? vec3(.057,.162,.316) : vec3(.58,.568,.52);
      float scuff = smoothstep(.73, .94, grain + .27*(wear.b-.32) + .29*(chip-.5));
      float loss = clamp(.06 + .21*wear.b + .73*scuff + .71*patchMask.g, 0., 1.);
      albedo = mix(paint * (.86 + .19*medium), albedo, loss);
      slope *= .72;
      finishRoughness = mix(.69, finishRoughness, loss);
    }
  } else if (k == 18 || k == 19) {
    // Ponds and open water reflect the same HDR sky as the glazing.
    vec2 uv = p * .57;
    vec2 roll = textureGrad(surfaceDetail, vec3(uv + waterTime * vec2(.021, .014),2.), dx*.57, dy*.57).xy;
    vec2 wind = textureGrad(surfaceDetail, vec3(uv * .63 - waterTime * vec2(.013, .018),2.), dx*.36, dy*.36).xy;
    slope = (roll + wind - 1.) * .13 + sin(p * 2. + waterTime) * .021;
    albedo = k == 18 ? vec3(.024,.081,.076) : vec3(.014,.058,.084);
    finishRoughness = .16;
  } else {
    vec3 detail = textureGrad(surfaceDetail, vec3(p/1.51,2.), dx/1.51, dy/1.51).rgb;
    albedo = textureGrad(gritColor, p/1.51, dx/1.51, dy/1.51).rgb;
    albedo *= k == 9 ? vec3(1.82,1.84,1.66) : vec3(.84,.78,.66);
    albedo *= .88 + age*.28 - .23*bank;
    slope = (detail.xy * 2. - 1.) * .63;
    if (k == 20) albedo *= .48;
  }
}
`
