import * as THREE from 'three';
import { geometry, json, unpack, finishMap } from './assets.js';
import { createFountain } from './fountain.js';

// Each mesh contains its world-space coordinates, sRGB swatch and finish family.
// Two of the facade scans also cover the smaller concrete slabs and cedar slats.
async function siteMaterial(renderer, reflection, fountain) {
  async function texture(name) {
    return { value:await finishMap(renderer,name) };
  }
  const [stone, wood, stoneN, woodN, mean] = await Promise.all([
    texture('base0'), texture('base2'), texture('normal0'), texture('normal2'),
    json('./finishes/scans.json')
  ]);
  const now = { value:0 };
  const material = new THREE.MeshStandardMaterial({ side:THREE.DoubleSide, roughness:.78 });
  material.userData.surfaceLight = true;
  material.onBeforeRender = () => { now.value = performance.now()*.001; };
  material.onBeforeCompile = shader => {
    Object.assign(shader.uniforms, fountain.uniforms, {
      stone, wood, stoneN, woodN, seconds:now,
      stoneMean:{value:new THREE.Vector3(...mean[0])}, woodMean:{value:new THREE.Vector3(...mean[2])},
      siteProbe:reflection?.map ?? {value:null}, probeReady:reflection?.ready ?? {value:0}
    });
    const vary = 'varying vec4 vSurface; varying vec3 vSite; varying vec3 vPlane; varying float vSiteRange; uniform float seconds;\n';
    shader.vertexShader = vary + 'attribute vec4 finish; attribute float siteRange;\n' + shader.vertexShader.replace(
      '#include <begin_vertex>', `
      #include <begin_vertex>
      vSite = position;
      vPlane = normal;
      vSiteRange = siteRange*2.;
      vSurface = vec4(pow(finish.rgb,vec3(2.2)),finish.a*255.);
      if (vSurface.w > 6.5 && vSurface.w < 7.5) {
        // Retain the surveyed nozzle positions and move only the water.
        float phase = dot(position, vec3(3.9,9.7,6.4)) - seconds*10.;
        transformed.y += .012*sin(phase);
        transformed.xz += .006*vec2(sin(phase*.73),cos(phase*.91));
      }
      `);
    shader.fragmentShader = vary + `
      uniform sampler2D stone, wood, stoneN, woodN;
      uniform vec3 stoneMean, woodMean;
      uniform samplerCube siteProbe;
      uniform float probeReady;
      uniform sampler2D basinMap;
      uniform mat4 basinView;
      uniform float basinHeight, basinWeight;
      vec2 fountainRing(vec2 delta, float phase) {
        float radius = length(delta);
        float angle = radius*28.5 - seconds*8.2 + phase;
        return delta/max(.05,radius) * (.036*cos(angle)+.014*cos(angle*1.74)) *
               (1.-smoothstep(.12,1.95,radius));
      }
      ` + shader.fragmentShader.replace('#include <clipping_planes_fragment>', `
      #include <clipping_planes_fragment>
      // Each tile is an additive layer. Fade only its outermost sliver in
      // horizontal metres, so the whole 96 m cell never blinks in at once.
      float outer = smoothstep(vSiteRange*.88,vSiteRange,length(vSite.xz-cameraPosition.xz));
      if (outer>0.) {
        float coverage = fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));
        if (coverage<outer) discard;
      }
      `).replace('#include <normal_fragment_maps>', `
      int finishId = int(round(vSurface.w));
      diffuseColor.rgb = vSurface.rgb;
      bool inBasin = finishId==6 && abs(vSite.y-basinHeight)<.015 &&
                     all(lessThan(abs(vSite.xz-vec2(29.68,-45.45)),vec2(5.5,6.2)));
      if (finishId == 6) {
        // Short wind ripples in metres, projected into the camera's normal basis.
        vec2 p = vSite.xz;
        float wave = dot(p,vec2(9.4,4.9))-seconds*4.1;
        float chop = dot(p,vec2(-7.8,22.7))-seconds*6.8+.35*sin(wave);
        vec2 slope = vec2(.016,.008)*cos(wave) + vec2(-.004,.012)*cos(chop);
        if (inBasin) {
          // Concentric ripples originate at the measured jet centres.
          slope = slope*.59 + fountainRing(p-vec2(30.842,-43.122),.4)
                            + fountainRing(p-vec2(29.631,-45.400),1.7)
                            + fountainRing(p-vec2(28.410,-47.696),3.2);
          normal = mix(mat3(viewMatrix)*vec3(0.,1.,0.),normal,.16);
        }
        normal = normalize(normal+mat3(viewMatrix)*vec3(slope.x,0.,slope.y));
        roughnessFactor = .085;
        diffuseColor.rgb *= .7;
      } else if (finishId == 7) {
        float foam = .5+.5*sin(dot(vSite,vec3(13.2,48.,19.))+seconds*25.);
        diffuseColor.rgb = mix(vec3(.09,.18,.21),vec3(.69,.82,.84),foam);
        roughnessFactor = .12+.15*foam;
      } else if (finishId == 2 || finishId == 1) {
        metalnessFactor = finishId == 2 ? .57 : .25;
        roughnessFactor = finishId == 2 ? .34 : .16;
      } else if (finishId == 0 || finishId == 4 || finishId == 5 || finishId == 9) {
        vec3 N = normalize(vPlane);
        vec3 T = abs(N.y) > .85 ? vec3(1.,0.,0.) : normalize(vec3(N.z,0.,-N.x));
        vec3 B = normalize(cross(N,T));
        bool cedar = finishId == 5;
        vec2 uv = vec2(dot(T,vSite),dot(B,vSite))/(cedar ? 1.64 : 2.18);
        vec3 albedo = cedar ? texture2D(wood,uv).rgb/woodMean : texture2D(stone,uv).rgb/stoneMean;
        vec2 bump = (cedar ? texture2D(woodN,uv).rg : texture2D(stoneN,uv).rg)-.5;
        if (finishId == 9) {
          // Paving joints, bevels and individual stone tones are in the mesh.
          // Sample the finer aggregate separately from broad drying marks.
          vec2 fine = vec2(-uv.y,uv.x)*3.37;
          albedo = mix(albedo,texture2D(stone,fine).rgb/stoneMean,.42);
          bump += .61*(texture2D(stoneN,fine).gr-.5)*vec2(1.,-1.);
        }
        float mask = (1.-smoothstep(32.,134.,length(vViewPosition))) * (finishId == 0 ? .23 : .61);
        diffuseColor.rgb *= mix(vec3(1.),clamp(albedo,.28,2.3),mask);
        normal = normalize(normal+mat3(viewMatrix)*(T*bump.x+B*bump.y)*mask);
        roughnessFactor = cedar ? .55 : .77;
      }
      `).replace('#include <opaque_fragment>', `
      if (finishId == 6) {
        vec3 V = normalize(vViewPosition);
        vec3 R = transformDirectionByInverseViewMatrix(reflect(-V,normal),viewMatrix);
        float grazing = clamp(1.-abs(dot(V,normal)),0.,1.);
        if (probeReady > .5) {
          outgoingLight = mix(outgoingLight,textureLod(siteProbe,R,1.).rgb,.11+.73*pow(grazing,4.));
        }
        if (inBasin && basinWeight>0.) {
          // Project a world point through the previous reflected view. Bending
          // the ray in world space keeps distortion aligned when looking down.
          vec3 smoothRay = reflect(normalize(vSite-cameraPosition),vec3(0.,1.,0.));
          vec3 displaced = vec3(vSite.x,basinHeight,vSite.z)
                         + (R-smoothRay)*length(vViewPosition)*.60;
          vec4 q = basinView * vec4(displaced,1.);
          vec2 uv = .5+.5*q.xy/max(.001,q.w);
          vec2 edge = min(uv,1.-uv);
          float fade = smoothstep(.0,.055,min(edge.x,edge.y));
          vec3 mirrored = textureLod(basinMap,uv,.7).rgb;
          float fresnel = .021+.979*pow(grazing,5.);
          vec3 surface = mix(totalDiffuse,mirrored,fresnel) + reflectedLight.directSpecular;
          outgoingLight = mix(outgoingLight,surface,fade*basinWeight);
        }
      }
      #include <opaque_fragment>`);
  };
  return material;
}

function distance(tile, x, z) {
  return Math.hypot(Math.max(0,tile.left-x,x-tile.right),Math.max(0,tile.top-z,z-tile.bottom));
}

// The export separates large faces, fittings and tiny bevels. Most street
// furniture occupies light tiles. Reserve the shorter end of each band for
// dense planting and individually modelled pavers, without dropping a tier.
const highRange = [366,212,118], highReduction = [0,70,58];
const lowRange = [226,120,64], lowReduction = [0,36,28];
const retain = [28,18,14];
const lead = 10; // The walker requests another batch every 8 metres.

function rangeFor(tile,high) {
  const {tier,density} = tile;
  const metres = high ? highRange[tier]-highReduction[tier]*density
                      : lowRange[tier]-lowReduction[tier]*density;
  return 2*Math.round(metres*.5);
}

function configure(tile,high) {
  const {mesh,tier,d} = tile;
  // Keep the detail bands inside the useful depth range of the sun atlas.
  mesh.castShadow = tier===0 ? d<180 : tier===1 && d<(high ? 116 : 78);
  if (tile.high===high) return;
  tile.high = high;
  tile.metres = rangeFor(tile,high);
  const range = mesh.geometry.attributes.siteRange;
  range.array.fill(tile.metres/2);
  range.needsUpdate = true;
}

function siteMesh(data,tile,material) {
  const g = geometry(data);
  const p = g.attributes.position;
  // XZ bounds are known. A single linear pass over elevations avoids two
  // full bounding-volume scans during the first rendered frame of a tile.
  let low=Infinity, high=-Infinity;
  for (let i=1; i<p.array.length; i+=3) {
    low=Math.min(low,p.array[i]); high=Math.max(high,p.array[i]);
  }
  g.boundingBox = new THREE.Box3(new THREE.Vector3(tile.left,low,tile.top),
                                new THREE.Vector3(tile.right,high,tile.bottom));
  g.boundingSphere = g.boundingBox.getBoundingSphere(new THREE.Sphere());
  g.setAttribute('siteRange',new THREE.BufferAttribute(new Uint8Array(p.count),1));
  const mesh = new THREE.Mesh(g,material);
  mesh.name = tile.url;
  mesh.receiveShadow = true;
  mesh.matrixAutoUpdate = false;
  return mesh;
}

// Bin just the meshes around the walker. Fine bevels and individual leaves
// never participate in collisions. Faces are shared by the rendering buffers.
function localSurfaces(tile) {
  if (tile.cells) return tile.cells;
  const {attributes,index} = tile.mesh.geometry;
  const p = attributes.position.array, ink = attributes.finish.array, idx = index.array;
  const cells = new Map();
  for (let i=0; i<idx.length; i+=3) {
    const a = 3*idx[i], b = 3*idx[i+1], c = 3*idx[i+2];
    const kind = ink[idx[i]*4+3];
    if (kind >= 7) continue;
    const x0 = Math.floor(Math.min(p[a],p[b],p[c])-.21);
    const x1 = Math.floor(Math.max(p[a],p[b],p[c])+.21);
    const z0 = Math.floor(Math.min(p[a+2],p[b+2],p[c+2])-.21);
    const z1 = Math.floor(Math.max(p[a+2],p[b+2],p[c+2])+.21);
    for (let x=x0; x<=x1; x++) {
      for (let z=z0; z<=z1; z++) {
        const key = x+8192*z;
        let entries = cells.get(key);
        if (!entries) cells.set(key, entries=[]);
        entries.push(i);
      }
    }
  }
  tile.cells = {cells,p,ink,idx};
  return tile.cells;
}

function collisions(active) {
  const tri = new THREE.Triangle(), point = new THREE.Vector3(), hit = new THREE.Vector3();
  function query(x,z,y,block) {
    let floor = y;
    const key = Math.floor(x) + 8192*Math.floor(z);
    for (const tile of active) {
      if (tile.tier===2 || distance(tile,x,z)>.22) continue;
      const {cells,p,ink,idx} = localSurfaces(tile);
      const entries = cells.get(key);
      if (!entries) continue;
      for (let j=0; j<entries.length; j++) {
        const i = entries[j], a = 3*idx[i], b = 3*idx[i+1], c = 3*idx[i+2];
        if (Math.max(p[a+1],p[b+1],p[c+1]) < (y ?? -Infinity)-.25) continue;
        const water = ink[idx[i]*4+3] === 6;
        if (!block || water) {
          if (!block && water) continue;
          const dx=x-p[a], dz=z-p[a+2], bx=p[b]-p[a], bz=p[b+2]-p[a+2];
          const cx=p[c]-p[a], cz=p[c+2]-p[a+2], det=bx*cz-bz*cx;
          if (Math.abs(det)<1e-8) continue;
          const u=(dx*cz-dz*cx)/det, v=(dz*bx-dx*bz)/det;
          if (u<0 || v<0 || u+v>1) continue;
          const height=p[a+1]+u*(p[b+1]-p[a+1])+v*(p[c+1]-p[a+1]);
          if (block) {
            if (height < y+1.65) return true;
          } else if ((floor==null || height>floor) && (y==null || height<=y+.31)) {
            floor=height;
          }
        } else {
          if (Math.max(p[a+1],p[b+1],p[c+1])<y+.32 || Math.min(p[a+1],p[b+1],p[c+1])>y+1.77) continue;
          tri.a.fromArray(p,a); tri.b.fromArray(p,b); tri.c.fromArray(p,c);
          // Four overlapping spheres from the knees to the head permit a
          // step up a kerb while still stopping on seats and tubular rails.
          for (let h=.51; h<1.58; h+=.35) {
            point.set(x,y+h,z);
            if (tri.closestPointToPoint(point,hit).distanceToSquared(point)<.19*.19) return true;
          }
        }
      }
    }
    return block ? false : floor;
  }
  return {
    floor:(x,z,y) => query(x,z,y,false),
    blocked:(x,z,y) => query(x,z,y,true)
  };
}

export async function createProps(scene,renderer,reflection) {
  const fountain = createFountain(scene,renderer);
  const [rows, material] = await Promise.all([
    json('./props/index.json'), siteMaterial(renderer,reflection,fountain)
  ]);
  const tiles = rows.map(([tier,i,j,left,top,right,bottom,count]) => ({
    tier, left, top, right, bottom, url:'./props/'+tier+'_'+i+'_'+j+'.bin',
    density:THREE.MathUtils.smoothstep(count,10000,65000)
  }));
  const resident = new Set(), nearby = new Set();
  function reflect(camera,high,gold) {
    // A prefetched or retained tile can sit entirely beyond the last visible
    // fragment. Don't upload it or submit its triangles for the mirror, cube
    // probe or main camera until at least one corner is within range.
    const {x,z} = camera.position;
    for (const tile of resident) {
      const dx = Math.max(0,tile.left-x,x-tile.right);
      const dz = Math.max(0,tile.top-z,z-tile.bottom);
      tile.mesh.visible = dx*dx+dz*dz <= tile.metres*tile.metres;
    }
    fountain.reflect(camera,high,gold);
  }
  let generation = 0, lastX=Infinity, lastZ=Infinity;
  async function update({x,z},high) {
    const current = ++generation;
    const walking = Math.hypot(lastX-x,lastZ-z)<24;
    lastX=x; lastZ=z;
    const queue = [];
    let changed = false;
    for (const tile of tiles) {
      const d = tile.d = distance(tile,x,z);
      const range = rangeFor(tile,high);
      if (tile.mesh && d>32) {
        nearby.delete(tile);
        tile.cells=null;
      }
      if (tile.mesh) {
        if (d > range+lead+retain[tile.tier]) {
          scene.remove(tile.mesh);
          tile.mesh.geometry.dispose();
          tile.mesh = null;
          tile.high = undefined;
          resident.delete(tile);
          changed = true;
        } else {
          if (tile.tier!==2 && d<=32) nearby.add(tile);
          configure(tile,high);
        }
      } else if (d <= range+lead) {
        queue.push(tile);
      }
    }
    queue.sort((a,b) => a.d-b.d || a.tier-b.tier);
    async function worker() {
      while (current===generation && queue.length) {
        const tile = queue.shift();
        const data = await unpack(tile.url);
        if (current!==generation) return;
        tile.mesh = siteMesh(data,tile,material);
        configure(tile,high);
        scene.add(tile.mesh);
        resident.add(tile);
        if (tile.tier!==2 && tile.d<=32) nearby.add(tile);
        changed = true;
      }
    }
    // Spread incoming uploads while walking. Cold starts and map jumps run
    // behind the loading screen and can use the full decode queue.
    await Promise.all(Array.from({length:walking ? 2 : 6},worker));
    return changed;
  }
  return {update, reflect, ...collisions(nearby)};
}
