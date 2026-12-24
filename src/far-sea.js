import * as T from 'three'

// The sea beyond the streamed tiles, out to the far shore. It has the material
// of the sea on the map, so there is no seam where the tiles end. Every vertex
// is moved to the far plane: anything on the campus is in front of it, and
// the 900 m limit of the camera does not cut it.
// Outline: the coast of ubcv_water.geojson, simplified, then an arc. The log
// breakwater west of Wreck Beach (x -438..-1006, z 657..1395) is left out.
const coast = [
  [4547,5240],[3950,4990],[3110,4676],[2716,4475],[2300,4330],[2600,4250],[2753,3671],[2627,3578],
  [2274,3264],[1887,2952],[1492,2748],[990,2326],[448,2027],[90,1744],[26,1594],[-5,1407],[-129,1268],
  [-209,1144],[-251,981],[-438,657],[-520,640],[-595,495],[-698,360],[-796,236],[-869,251],[-888,208],[-799,196],
  [-793,34],[-729,-92],[-621,-440],[-456,-550],[-224,-798],[45,-998],[266,-1280],[526,-1395],[708,-1446],
  [892,-1450],[1190,-1379],[1370,-1355],[1497,-1404],[1943,-1318],[2315,-1260],[2711,-1186],[3066,-962],
  [3765,-1060],[4134,-819],[4548,-644],
]
const RADIUS = 11000
// Colour of the air over the water, set by shoreAir() in far-shore.js.
export const seaHaze = new T.Color(0xb8d1dd)

// Metres from a place to the shore line of Point Grey.
const POINT = coast.slice(7,41)
export function coastDistance(x,z) {
  let best = Infinity
  for (let i=1; i<POINT.length; i++) {
    const [ax,az]=POINT[i-1], [bx,bz]=POINT[i], u=bx-ax, v=bz-az
    const t = Math.min(1,Math.max(0,((x-ax)*u+(z-az)*v)/(u*u+v*v)))
    best = Math.min(best,Math.hypot(x-ax-t*u,z-az-t*v))
  }
  return best
}

export function farSea(scene, material) {
  const outline = coast.map(([x,z]) => new T.Vector2(x,z))
  // Close it over the north, west and south, seen from the point.
  for (let a=-8; a>=-300; a-=6) outline.push(new T.Vector2(RADIUS*Math.cos(a*Math.PI/180), 700+RADIUS*Math.sin(a*Math.PI/180)))
  const index = T.ShapeUtils.triangulateShape(outline,[]).flat()
  const n = outline.length, xyz = new Float32Array(3*n), normal = new Int8Array(3*n), finish = new Uint8Array(2*n)
  outline.forEach((p,i) => { xyz.set([p.x,0,p.y],3*i); normal[3*i+1]=127; finish[2*i]=19 })
  const geometry = new T.BufferGeometry()
  geometry.setAttribute('position',new T.BufferAttribute(xyz,3))
  geometry.setAttribute('normal',new T.BufferAttribute(normal,3,true))
  geometry.setAttribute('finish',new T.BufferAttribute(finish,2))
  geometry.setIndex(index)
  const surface = material.clone()
  surface.groundInputs = {...material.groundInputs,far:true}
  surface.onBeforeRender = material.onBeforeRender
  surface.defaultAttributeValues = {grassMargin:[0]}
  surface.depthWrite = false
  surface.side = T.DoubleSide
  // Taken now: the light modules wrap both materials later, each for itself.
  const compile = material.onBeforeCompile
  surface.onBeforeCompile = function(shader,renderer) {
    compile.call(this,shader,renderer)
    shader.vertexShader = shader.vertexShader.replace('#include <project_vertex>',
      '#include <project_vertex>\n gl_Position.z = gl_Position.w;')
  }
  surface.customProgramCacheKey = () => 'far-sea'
  const mesh = new T.Mesh(geometry,surface)
  mesh.name = 'Open sea'
  mesh.frustumCulled = false
  mesh.matrixAutoUpdate = false
  // After the campus, before the ridges of horizon.js.
  mesh.renderOrder = 900
  scene.add(mesh)
  return mesh
}
