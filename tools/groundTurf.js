import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { mobile } from '../src/device.js'
import { gpuMode } from '../src/gpu-mode.js'
import { levels } from '../src/lod.js'
import { dryGrass } from '../src/shore-reliefs.js'
import { note } from '../src/frame-notes.js'
import { dress, offer } from '../src/kinds.js'
import { keeps, shelve, shelved, unshelve, forget } from '../src/film-shelf.js'

const MARGIN = 11 // Walking distance between ground updates plus a small reserve.

// Add sparse patches with coarse geometry over the entire lawn. Layer the
// full nursery tufts over those near the viewer. Each row of a layer lists
// [number of blades to add, last visible metre in high and low quality].
const patches = [
  { cell: 16, roots: [24, 16], layers: [
    [[7, 108, 64], [4, 78, 46], [4, 56, 34]],
  ] },
  { cell: 8, roots: [16, 12], layers: [
    [[15, 48, 30]],
    [[6, 32, 21], [8, 22, 15]],
  ] },
  { cell: 4, roots: [16, 14], layers: [
    [[15, 20, 16]],
    [[8, 15, 11], [15, 11, 8]],
    [[8, 9, 7], [14, 7, 5.5], [26, 5.6, 4.6]],
  ] },
]

function grassMaterial() {
  const clock = { value: 0 }
  const material = new THREE.MeshLambertMaterial({
    side: THREE.DoubleSide, vertexColors: true,
  })
  material.userData.surfaceLight = true
  material.onBeforeRender = () => { clock.value = performance.now() * 0.001 }
  material.onBeforeCompile = shader => {
    shader.uniforms.breezeTime = clock
    shader.vertexShader = `
      uniform float breezeTime;
      varying vec2 vBlade;
      attribute float reach;
      attribute vec2 spread;
    ` + shader.vertexShader.replace('#include <begin_vertex>', `
      vec3 root = instanceMatrix[3].xyz;
      float d = distance(root.xz, cameraPosition.xz);
      float endRadius = reach * (0.88 + 0.12 * fract(dot(root.xz, vec2(5.412, 7.831))));
      float fade = 1.0 - smoothstep(endRadius * 0.66, endRadius, d);
      float tip = smoothstep(0.0, 0.056, position.y);
      float moisture = sin(dot(root.xz, vec2(1.47, 0.86)) + sin(root.z * 2.34));
      float gust = 0.53 + 0.38 * sin(breezeTime * 1.78 - dot(root.xz, vec2(0.83, 0.42)))
                        + 0.19 * sin(breezeTime * 3.26 - root.x * 2.4 + root.z + moisture);
      vec3 transformed = position;
      // Project the same world wind onto the yawed, slope-aligned local axes.
      vec3 wind = vec3(0.86, 0.0, 0.51);
      vec2 bend = vec2(dot(wind, instanceMatrix[0].xyz), dot(wind, instanceMatrix[2].xyz));
      transformed.xz += 0.009 * tip * tip * gust * bend * (1.0 - smoothstep(9.0, 34.0, d));
      // Widen thin edges as they become subpixel and damp the tip contrast.
      // Collapse all vertices at the root before the draw range is shortened.
      transformed.xz += spread * clamp((d - 6.0) * 0.00034, 0.0, 0.022);
      transformed.xz *= smoothstep(0.0, 0.42, fade);
      transformed.y = (position.y + 0.008) * fade - 0.008;
      vColor.rgb *= vec3(1.10 + 0.27 * moisture, 1.08 - 0.06 * moisture, 0.92);
      // The numbers and the light are those of gpu-plants.js: near tufts are dark
      // at the foot and light at the tips, far ones have the colour of the ground.
      float far = smoothstep(4.0, 14.0, d);
      vColor.rgb *= mix(mix(0.62, 0.94, far), mix(1.25, 1.06, far), tip);
      vColor.rgb *= 1.04 + 0.24 * sin(dot(root.xz, vec2(23.7, 41.3)));
      vColor.rgb = mix(vColor.rgb, vec3(0.112, 0.135, 0.032), 0.85 * smoothstep(5.0, 40.0, d));
      vBlade = vec2(1.0, tip) * (1.0 - smoothstep(14.0, 40.0, d));
    `)
    // The nursery's vertex normals face the sky on both sides of each blade.
    shader.fragmentShader = shader.fragmentShader.replace('#include <normal_fragment_begin>',
      '#include <normal_fragment_begin>\nnormal *= faceDirection;')
      .replace('#include <lights_lambert_pars_fragment>', THREE.ShaderChunk.lights_lambert_pars_fragment.replace(
        'vec3 irradiance = dotNL * directLight.color;', `
          float forwardLight = pow4(saturate(-dot(geometryViewDir, directLight.direction)));
          vec3 irradiance = directLight.color * vec3(.85, 1.05, 1.) * (dotNL + 0.12 * vBlade.x * pow2(1.0 - dotNL)
            + vec3(0.7, 1.2, 0.4) * 0.2 * vBlade.y * forwardLight);
        `))
      // No skyShare here: in this renderer the shade on blade and scan differ less.
      .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\nreflectedLight.indirectDiffuse *= vec3(1.04, 1.12, 1.23);')
    shader.fragmentShader = 'varying vec2 vBlade;\n' + shader.fragmentShader
  }
  return material
}

function makePatch(nursery, { cell, roots, layers }, quality) {
  const cuts = []
  let count = 0
  const parts = layers.map((steps, layer) => {
    // The nursery exports independent single-triangle blades in Outer and
    // curved, three-triangle blades with a midrib pair in Middle and Near.
    const name = ['Outer', 'Middle', 'Near'][layer]
    const part = nursery.getObjectByName(name).geometry.clone()
    const stride = layer === 0 ? 3 : 5
    const position = part.attributes.position
    const reach = new Float32Array(position.count)
    const spread = new Float32Array(position.count * 2)
    let cursor = 0
    for (const step of steps) {
      const radius = step[1 + quality]
      const end = cursor + stride * step[0]
      reach.fill(radius, cursor, end)
      for (; cursor < end; cursor += stride) {
        for (let i = cursor; i < cursor + stride - 1; i += 2) {
          const dx = position.getX(i) - position.getX(i + 1)
          const dz = position.getZ(i) - position.getZ(i + 1)
          const scale = (i === cursor ? 1 : 0.6) / Math.max(1e-5, Math.hypot(dx, dz))
          spread[2*i] = dx * scale
          spread[2*i+1] = dz * scale
          spread[2*i+2] = -dx * scale
          spread[2*i+3] = -dz * scale
        }
      }
      count += step[0] * (layer === 0 ? 3 : 9)
      cuts.push({ radius, count })
    }
    part.setAttribute('reach', new THREE.BufferAttribute(reach, 1))
    part.setAttribute('spread', new THREE.BufferAttribute(spread, 2))
    return part
  })
  const geometry = mergeGeometries(parts)
  // The sparser patches only use the first few blades of the final layer.
  if (count < geometry.index.count) {
    geometry.setIndex(new THREE.BufferAttribute(geometry.index.array.slice(0, count), 1))
  }
  // Reduce the number of subpixel tufts, retaining every near blade and
  // the original distance fade of each of the three density layers.
  const side = mobile && !gpuMode && cell>4 ? Math.round(roots[quality]*(cell===16 ? .66 : .8)) : roots[quality]
  // Reserve space in the nearest layer only. The edge tufts share the
  // same nursery blades, materials, draw calls and angle-dependent LOD.
  const fringe = cell === 4 ? (quality ? 34 : 45) : 0
  return { geometry, cuts, cell, side, fringe, poses: new Float32Array((side * side + fringe * fringe) * 16) }
}

export async function createTurf(scene) {
  const nursery = await new GLTFLoader().loadAsync('./ground/Fescue.glb')
  const patchesByQuality = [0, 1].map(q => patches.map(p => makePatch(nursery.scene, p, q)))
  const material = grassMaterial()
  // With ?fast=1, see kinds.js: tufts with a tint of their own and without.
  offer('lawn', () => [false, true].map(tinted => {
    const mesh = new THREE.InstancedMesh(patchesByQuality[0][0].geometry, material, 1)
    if (tinted) mesh.setColorAt(0, new THREE.Color())
    return dress(mesh, { name:'Lawn' })
  }))
  const cells = new Map()
  const up = new THREE.Vector3(0, 1, 0)
  const normal = new THREE.Vector3()
  const bounds = new THREE.Box3()
  const yaw = new THREE.Quaternion()
  const pose = new THREE.Object3D()
  let pending

  function plant(cx, cz, { geometry, cuts, cell, side, fringe, poses }, sample, growth) {
    // Use the same seed on each visit, independent of which tiles loaded first.
    let seed = Math.imul(cx, 73856093) ^ Math.imul(cz, 19349663) ^ Math.imul(cell, 83492791)
    const random = () => ((seed = Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296
    bounds.makeEmpty()
    let count = 0, border = false, beach = false, garden = 0
    function place(x,z,hit,ny,span,height,turn) {
      pose.scale.set(span, height, span)
      pose.position.set(x, hit.y, z)
      pose.quaternion.setFromUnitVectors(up, normal.set(hit.nx, ny, hit.nz))
        .multiply(yaw.setFromAxisAngle(up, turn * Math.PI * 2))
      pose.updateMatrix()
      pose.matrix.toArray(poses, count++ * 16)
      bounds.expandByPoint(pose.position)
    }
    for (let i = 0; i < side * side; i++) {
      const x = (cx + (i % side + random()) / side) * cell
      const z = (cz + (Math.floor(i / side) + random()) / side) * cell
      const hit = sample(x, z)
      if (hit?.kind !== 5) continue
      // Only the shore and the outer streets answer with this order; the verges there have grass of their own colour.
      if (hit.order === -1 && !hit.street) beach = true
      if (hit.edgeDistance < .20) border = true
      // The authored verge signal can extend metres into a long survey
      // triangle. Use the measured margin for the near tufts on those faces.
      const edge = fringe && hit.edgeDistance != null ? Math.max(0, 1 - hit.edgeDistance / .20) : hit.verge
      if (edge > .8) continue
      const { nx, nz } = hit
      const ny = Math.sqrt(Math.max(0, 1 - nx * nx - nz * nz))
      if (ny < 0.79) continue
      // A narrow, slightly taller fringe before the cut edge of each path.
      const width = (1 - edge) * (0.9 + 0.32 * random())
      const height = (1 + 1.25 * edge - 2.5 * edge * edge) * (0.77 + 0.49 * random())
      const turn = random()
      // Use the existing random sample so planting a tree leaves every
      // tuft outside its root zone in exactly the same place.
      const density = growth?.(x, z) ?? 1
      if ((turn * 23) % 1 >= density) continue
      const span = width * (.40 + .60 * density)
      place(x,z,hit,ny,span,height * (.56 + .44 * density),turn)
      if (growth?.mown) garden = Math.max(garden, growth.mown(x,z))
    }
    // Keep the mown lawn's seed sequence intact. A second, finer scatter
    // follows the lowered soil, leaving intermittent bare patches by the lip.
    if (border && fringe) {
      seed = Math.imul(cx, 19062227) ^ Math.imul(cz, 38441773) ^ 0x9aba125d
      for (let i = 0; i < fringe * fringe; i++) {
        const x = (cx + (i % fringe + random()) / fringe) * cell
        const z = (cz + (Math.floor(i / fringe) + random()) / fringe) * cell
        const hit = sample(x,z)
        if (hit?.kind !== 5 || !(hit.edgeDistance < .174)) continue
        const d = hit.edgeDistance
        const patch = .53 + .31 * Math.sin(x * 4.87 + z * 3.73)
          + .16 * Math.sin(15.64 * x - 9.85 * z)
        const inner = .055 - .049 * patch
        if (d < inner || random() > (.12 + .98 * patch) * (growth?.(x,z) ?? 1)) continue
        const ny = Math.sqrt(Math.max(0, 1 - hit.nx * hit.nx - hit.nz * hit.nz))
        if (ny < .79) continue
        // Let the tips of a few clumps break the otherwise ruler-straight silhouette.
        const span = Math.min(.84, d * 6 + .34 * patch) * (.71 + .35 * random())
        const height = (.78 + .54 * random()) * (.80 + .60 * patch)
        place(x,z,hit,ny,span,height,random())
      }
    }
    if (!count) return null
    const mesh = new THREE.InstancedMesh(geometry, material, count)
    mesh.instanceMatrix.array.set(poses.subarray(0, count * 16))
    mesh.name = 'Lawn'
    mesh.matrixAutoUpdate = false
    mesh.receiveShadow = true
    mesh.boundingSphere = bounds.getBoundingSphere(new THREE.Sphere())
    mesh.boundingSphere.radius += 0.26
    const { min, max } = bounds.clone()
    const box=mobile && bounds.clone().expandByScalar(.26)
    if (mobile) mesh.intersectsFrustum=frustum=>frustum.intersectsBox(box)
    // The first cut also defines the streaming radius. Keep it fixed, and
    // scale the remaining cuts exactly as the TSL vertex shader does.
    const coverage = cuts[0].radius
    function select(camera) {
      // The low-resolution window probe sees the continuous grass scan.
      // Avoid rasterizing subpixel blades in all six faces of the cube.
      if (camera.parent?.type === 'CubeCamera') {
        return 0
      }
      const eye = camera.matrixWorld.elements
      const dx = Math.max(0, min.x - eye[12], eye[12] - max.x)
      const dz = Math.max(0, min.z - eye[14], eye[14] - max.z)
      const d2 = dx * dx + dz * dz
      let indices = 0
      for (const cut of cuts) {
        const radius = gpuMode && cut.radius < coverage ? Math.min(coverage, cut.radius * levels.grassScale) : cut.radius
        if (d2 >= radius * radius) break
        indices = cut.count
      }
      return indices
    }
    // A prefix of a row-major grid would leave strips of bare ground.
    // Shuffle once, deterministically, without moving a single blade.
    if (gpuMode && cell>4) {
      const matrices=mesh.instanceMatrix.array
      for (let i=count-1;i>0;i--) {
        const j=Math.floor(random()*(i+1))
        for (let k=0;k<16;k++) {
          const value=matrices[16*i+k]
          matrices[16*i+k]=matrices[16*j+k]
          matrices[16*j+k]=value
        }
      }
    }
    // On the dry patches of the beach lawn the blades are straw as well, or
    // they stand on it like black pins in the shade.
    if (beach || garden) {
      const matrices=mesh.instanceMatrix.array, tint=new Float32Array(3*count)
      for (let i=0;i<count;i++) {
        const x=matrices[16*i+12], z=matrices[16*i+14], straw=dryGrass(x,-z)
        // The few tufts of a mown lawn have its pale green, dark ones look like pins.
        const lawn=beach || !garden ? 0 : growth.mown(x,z), dry=beach ? .85*straw : lawn*(.25+.5*straw)
        tint.set([1+1.25*lawn+2.3*dry,1+.85*lawn+1.2*dry,1+.70*lawn+2.5*dry],3*i)
      }
      mesh.instanceColor=new THREE.InstancedBufferAttribute(tint,3)
    }
    const budget=mobile && !gpuMode && {select,count,cuts,cell,limit:Infinity,box}
    if (budget) mesh.userData.turf=budget
    if (gpuMode) mesh.userData.turf={select,count,cuts,cell}
    const density = gpuMode && mobile && cell > 4 ? (cell === 16 ? .44 : .64) : 1
    mesh.onBeforeRender = (_, __, camera) => {
      const indices = Math.min(select(camera),budget ? budget.limit : Infinity)
      // A nested prefix of the shuffled grid keeps the same tufts when
      // changing density. Near tufts and the verge always use all roots.
      let instances = count
      const scale = levels?.grassScale??1
      if (density < 1 && scale < 1.6) {
        const fraction = scale <= 1 ? density * scale : density + (1 - density) * (scale - 1) / .6
        instances = Math.ceil(count * fraction)
      }
      mesh.count = indices ? instances : 0
      geometry.setDrawRange(0, indices)
    }
    mesh.onAfterRender = () => { mesh.count = count }
    scene.add(mesh)
    return mesh
  }

  function clear(keep) {
    clearTimeout(pending)
    if (!keep) forget('lawn/')
    for (const [key, mesh] of cells) {
      if (keep?.has(key)) continue
      mesh?.removeFromParent()
      if (keep && keeps()) shelve('lawn/' + key, mesh, () => mesh?.dispose(), mesh)
      else mesh?.dispose()
      cells.delete(key)
    }
  }

  // sliced: a terrain cell arrived during a walk. Then the patches inside their
  // visible radius are planted in short slices too, nearest first, where they
  // otherwise all come in the frame of the cell (?fast=1, see terrain-cells.js).
  function update(x, z, sample, high = true, growth, ready, sliced = false) {
    const quality = high ? 0 : 1
    const next = new Set()
    const queue = []
    for (const patch of patchesByQuality[quality]) {
      const { cell, cuts } = patch
      const radius = cuts[0].radius + MARGIN
      for (let i = Math.floor((x - radius) / cell); i <= Math.floor((x + radius) / cell); i++) {
        for (let j = Math.floor((z - radius) / cell); j <= Math.floor((z + radius) / cell); j++) {
          const dx = Math.max(0, Math.abs((i + 0.5) * cell - x) - cell / 2)
          const dz = Math.max(0, Math.abs((j + 0.5) * cell - z) - cell / 2)
          const d = Math.hypot(dx, dz) - cuts[0].radius
          if (d > MARGIN) continue
          const key = quality + ':' + cell + ':' + i + ':' + j
          next.add(key)
          // Wait for every triangle crossing the patch before committing
          // its seeded pattern. A partial patch must not be cached as empty.
          if (!cells.has(key) && shelved('lawn/' + key)) {
            const mesh = unshelve('lawn/' + key)
            cells.set(key, mesh)
            if (mesh) scene.add(mesh)
          }
          if (!cells.has(key) && (!ready || ready(i * cell, j * cell, cell))) {
            queue.push({ i, j, key, d, patch })
          }
        }
      }
    }
    clear(next)
    // After a jump, fill the visible disk before painting. During a walk only
    // the outer reserve needs replenishing, spread over short idle slices.
    queue.sort((a, b) => b.d - a.d)
    function grow() {
      const since = performance.now(), deadline = since + 1.5
      while (queue.length) {
        const { i, j, key, d, patch } = queue.pop()
        cells.set(key, plant(i, j, patch, sample, growth))
        if ((sliced || d > 0) && performance.now() > deadline) break
      }
      if (queue.length) pending = setTimeout(grow, 0)
      note('lawn', since)
    }
    grow()
  }

  // For a film: patches of which the camera sees no blade cost nothing in its picture.
  function fit(camera) {
    for (const mesh of cells.values()) if (mesh) mesh.visible = !camera || mesh.userData.turf.select(camera) > 0
  }

  return { update, clear, fit }
}
