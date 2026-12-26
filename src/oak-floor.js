import * as T from 'three'
import { dress, offer } from './kinds.js'

// A curled lamina, with the photographed leaf's midrib on the centre fold.
// The shadow is a soft footprint on the tangent plane below it.
function leafSurface(foliage) {
  const geo = new T.PlaneGeometry(1, 1, 2, 5).rotateX(-Math.PI / 2)
  const {position} = geo.attributes
  for (let i = 0; i < position.count; ++i) {
    const x = position.getX(i), z = position.getZ(i)
    position.setY(i, .012 + .105*Math.abs(x) + .30*z*z + .12*x*z)
    position.setX(i, x + .12*z*z)
  }
  geo.computeVertexNormals()
  const mat = new T.MeshStandardMaterial({map:foliage, alphaTest:.45, side:T.DoubleSide, roughness:.82})
  mat.onBeforeCompile = shader => {
    shader.vertexShader=shader.vertexShader.replace('#include <uv_vertex>',`
      #include <uv_vertex>
      float index = mod(float(gl_InstanceID),4.);
      vMapUv = .5*(uv+vec2(mod(index,2.),floor(index*.5)));
    `)
    shader.fragmentShader = shader.fragmentShader.replace('#include <map_fragment>', `
      vec4 sampleLeaf = texture2D(map,vMapUv);
      vec3 natural = sampleLeaf.rgb / max(.02,sampleLeaf.a);
      float veins = dot(natural,vec3(.30,.64,.06));
      diffuseColor *= vec4(veins*veins*4.6 * mix(vec3(1.),natural*2.,.18),sampleLeaf.a);
    `)
  }
  return {geo, mat}
}

// Also under the plants of the beds, in a colour of their own (garden-beds.js).
export function footprint(color = 0x25160d, opacity = .47) {
  const geo = new T.PlaneGeometry(1.4,1.25).rotateX(-Math.PI / 2)
  const mat = new T.MeshBasicMaterial({color, transparent:true, depthWrite:false, opacity})
  mat.onBeforeCompile = shader => {
    shader.vertexShader = 'varying vec2 stain;\n' + shader.vertexShader.replace('#include <begin_vertex>', `
      #include <begin_vertex>
      stain = (uv-vec2(.5,.46))*2.;
    `)
    shader.fragmentShader = 'varying vec2 stain;\n' + shader.fragmentShader.replace('#include <color_fragment>', `
      diffuseColor.a *= 1.-smoothstep(.07,.90,dot(stain,stain));
    `)
  }
  return {geo, mat}
}

export function createLitter(scene, foliage, sites) {
  const active = new Map()
  const leaf = leafSurface(foliage), shadow = footprint()
  // With ?fast=1, see kinds.js. The renderer knows the leaves by their group.
  offer('oak-litter', () => {
    const group = new T.Group()
    group.name = 'Main Mall · fallen leaves'
    for (const {geo,mat} of [leaf,shadow]) {
      const mesh = new T.InstancedMesh(geo,mat,1), lit = mat===leaf.mat
      if (lit) mesh.setColorAt(0,new T.Color())
      group.add(dress(mesh,{name:'Fallen leaves',receives:lit}))
    }
    return [...group.children]
  })
  // Use identical sites on revisiting a tree. Form small windrows at the path
  // edges and leave the busy centre clear. Plant once, independent of the eye.
  function scatter(tree, sample) {
    const {x,y,z,id,radius:r} = tree
    const under = sample(x,z)
    if (!under || Math.abs(under.y-y)>.18) return null
    let seed = Math.imul(id, 2654435761)
    function random() {
      seed = (Math.imul(1664525,seed)+1013904223)>>>0
      return seed / 4294967296
    }
    const poses = [], shades = []
    const up = new T.Vector3(0,1,0), normal = new T.Vector3()
    const angle = new T.Quaternion(), pose = new T.Object3D()
    const tones = [0x917344,0x74532a,0x9a7131,0x958244,0x827349,0x796039,0xa37b48,0x707636,0x606928]
    const a = .88294759, b = .46947156
    const across = a*(x-10.44009164)-b*(z+55.54872128)+79.63
    function deposit(px,pz) {
      const hit = sample(px,pz)
      if (!hit || ![2,5,12,16,17].includes(hit.kind) || Math.abs(hit.y-y)>.85) return
      const {nx,nz} = hit, ny = Math.sqrt(1-nx*nx-nz*nz)
      if (!(ny>.978)) return
      const length = .076+.103*random()
      const grass = hit.surface==='grass'
      const twist = random()*2*Math.PI
      // Reject changes of level such as the edge of a planter or step.
      const dx = .47*length*Math.sin(twist), dz = .47*length*Math.cos(twist)
      for (const s of [-1,1]) {
        const end = sample(px+s*dx,pz+s*dz)
        if (!end || Math.abs(end.y-hit.y+s*(nx*dx+nz*dz)/ny)>.008) return
      }
      pose.position.set(px, hit.y+.0025+(grass ? .006 : 0)+.0015*random(), pz)
      pose.quaternion.setFromUnitVectors(up,normal.set(nx,ny,nz)).multiply(angle.setFromAxisAngle(up,twist))
      pose.scale.set(length*(.5+.22*random()),length*(.55+1.2*random()),length)
      pose.updateMatrix()
      poses.push(pose.matrix.clone())
      shades.push(new T.Color(tones[Math.floor(random()*tones.length)]).multiplyScalar(.68+.57*random()))
    }
    for(let group=0;group<44;group++) {
      const t = 2*Math.PI*random()
      const rad = 1.45*r+.1+random()**2*(3.6+4*r)
      const atVerge = group>=30
      const width = Math.sign(across)*(4.3+(.5-random())*1.35)-across
      const along = (random()-.5)*16
      const cx = x+(atVerge ? a*width+b*along : rad*Math.cos(t))
      const cz = z+(atVerge ? -b*width+a*along : rad*Math.sin(t))
      const count = 1+Math.floor(7*random()**1.6)
      const spread = .11+.62*random()
      for(let i=0;i<count;i++) {
        const px = cx+spread*(random()-.5), pz = cz+spread*(random()-.5)
        if (Math.hypot(px-x,pz-z)>1.3*r) deposit(px,pz)
      }
    }
    if (!poses.length) return null
    const batch = new T.Group()
    batch.name = 'Main Mall · fallen leaves'
    for(const {geo,mat} of [leaf,shadow]) {
      const mesh = new T.InstancedMesh(geo,mat,poses.length)
      mesh.receiveShadow = mat===leaf.mat
      poses.forEach((pose,i)=>{
        mesh.setMatrixAt(i,pose)
        if(mesh.receiveShadow) mesh.setColorAt(i,shades[i])
      })
      batch.add(mesh)
    }
    scene.add(batch)
    return batch
  }
  return function update(position,sample) {
    for (const site of sites) {
      const d = Math.hypot(position.x-site.x,position.z-site.z)
      if (d<60 && !active.has(site) && sample(site.x,site.z)) active.set(site,scatter(site,sample))
      if (d>76 && active.has(site)) {
        const group = active.get(site)
        group?.removeFromParent()
        group?.children.forEach(mesh=>mesh.dispose())
        active.delete(site)
      }
    }
  }
}
