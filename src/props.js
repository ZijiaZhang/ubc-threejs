import * as THREE from 'three';
import { registerAtlas } from './atlas-uv.js';
import { currentTiles } from './light-version.js';
import { mapReceivers } from './receiver-light.js';
import { paverEdges, paverWear } from './paver-edges.js';
import { jointLanes, jointShader, paverShader } from './paver-finish.js';
import { reflectionShader } from './reflections.js';
import { geometry, json, unpack, unpackMesh, promoteMesh, urgentMesh, finishMap, inView, staticUpload } from './assets.js';
import { mobile } from './device.js';
import { mended, filmed, flying } from './film-mode.js';
import { packPositions, decodePosition } from './position-pack.js';
import { features, bakedReflections } from './features.js';
import { levels } from './lod.js';
import { fast, tilePairs, solidTiles } from './fast.js';
import { gpuMode } from './gpu-mode.js';
import { note, notes } from './frame-notes.js';
import { pace, gate } from './arrival.js';
import { keeps, shelve, shelved, unshelve, lanes } from './film-shelf.js';
import { offer, standIn } from './kinds.js';
import { createFountain } from './fountain.js';
import { fountainJets, removeFountainSpray } from './fountain-jets.js';
import { tagEntrances, entranceLight } from './entrances.js';
import { boxwoodMap } from './boxwood-map.js';
import { siteSurfaceMap, poolShader } from './pool-surface.js';
import { plantSurfaces, shootMaterial, updateShoots } from './hedges.js';
import { nightGlazing, separatePanels } from './glazing.js';
import { roundCrowns } from './round-crowns.js';
import { foldGroundcover } from './groundcover.js';
import { settleSedgewick } from './sedgewick-grade.js';
import { campusFlag, removeStaticFlag } from './campus-flag.js';
import { createSmallThings } from './small-things.js';
import { sheet, sheetShader } from './small-sheet.js';
import { crossings } from './crossing.js';
import opened from './open-ground.json' with {type:'json'};
import pits from './step-pits.json' with {type:'json'};

// Each mesh contains its world-space coordinates, sRGB swatch and finish family.
// Two of the facade scans also cover the smaller concrete slabs and cedar slats.
async function siteMaterial(renderer, reflection, fountain) {
  async function texture(name) {
    return { value:await finishMap(renderer,name) };
  }
  const [stone, wood, stoneN, woodN, mean, wear] = await Promise.all([
    texture('base0'), texture('base2'), texture('normal0'), texture('normal2'),
    json('./finishes/scans.json'), paverWear(renderer)
  ]);
  const now = { value:0 }, siteDetail = {value:siteSurfaceMap(boxwoodMap())};
  const material = new THREE.MeshStandardMaterial({ side:THREE.DoubleSide, roughness:.78 });
  material.userData.surfaceLight = 'paving';
  material.userData.atlasLight = true;
  material.defaultAttributeValues = {paverEdge:[0,0,0,0],positionBits:[0],siteFrom:[0]};
  material.onBeforeRender = () => { now.value = performance.now()*.001; };
  const steady=new THREE.Vector2(0,1);
  material.onBeforeCompile = function(shader) {
    Object.assign(shader.uniforms, fountain.uniforms, {
      siteFade:{value:this.userData.fade ?? steady}, smallSheet:sheet.map, smallShare:sheet.share,
      stone, wood, stoneN, woodN, paverWear:{value:wear}, seconds:now, siteDetail, evening:reflection.evening,
      stoneMean:{value:new THREE.Vector3(...mean[0])}, woodMean:{value:new THREE.Vector3(...mean[2])},
      ...reflection.uniforms
    });
    const vary = 'varying vec4 vSurface, vPaverEdge, vJoint; varying vec3 vSite; varying vec3 vPlane; varying vec2 vSiteRange; uniform float seconds;\n';
    shader.vertexShader = vary + jointLanes + 'attribute vec4 finish, paverEdge; attribute float siteRange, siteFrom;\n' + shader.vertexShader.replace(
      '#include <begin_vertex>', `
      #include <begin_vertex>
      vSite = transformed;
      #ifdef SMALL_THING
      vPaverEdge = paverEdge*.0001;
      vJoint = vec4(0.);
      #else
      jointLanes(paverEdge,vPaverEdge,vJoint);
      #endif
      vPlane = normal;
      vSiteRange = vec2(siteRange,siteFrom)*2.;
      vSurface = vec4(pow(finish.rgb,vec3(2.2)),finish.a*255.);
      if (vSurface.w > 6.5 && vSurface.w < 7.5) {
        // Retain the surveyed nozzle positions and move only the water.
        float phase = dot(transformed, vec3(3.9,9.7,6.4)) - seconds*10.;
        transformed.y += .012*sin(phase);
        transformed.xz += .006*vec2(sin(phase*.73),cos(phase*.91));
      }
      `);
    decodePosition(shader);
    shader.fragmentShader = vary + `
      uniform sampler2D stone, wood, stoneN, woodN;
      uniform highp sampler2DArray siteDetail;
      uniform float evening;
      uniform vec2 siteFade;
      ${entranceLight}
      ${nightGlazing}
      uniform vec3 stoneMean, woodMean;
      ${reflectionShader}
      ${paverShader}
      ${jointShader}
      // The copy of this material for small-things.js. A computer has no place left for one more texture,
      // so that copy does without water and hedges, and this one without the shared picture.
      #ifdef SMALL_THING
      ${sheetShader}
      #endif
      ${bakedReflections?'':'uniform sampler2D basinMap; uniform mat4 basinView;'}
      uniform float basinHeight, basinWeight;
      ${poolShader}
      ` + shader.fragmentShader.replace('#include <clipping_planes_fragment>', `
      #include <clipping_planes_fragment>
      // Each tile is an additive layer. Fade only its outermost sliver in
      // horizontal metres, so the whole 96 m cell never blinks in at once.
      // A stand-in fades in where the layer it stands for fades out.
      // siteFade: two levels of a small thing share the pixels, see small-things.js.
      float metres = length(vSite.xz-cameraPosition.xz);
      float outer = max(siteFade.x,smoothstep(vSiteRange.x*.88,vSiteRange.x,metres));
      float inner = vSiteRange.y>0. ? smoothstep(vSiteRange.y*.88,vSiteRange.y,metres) : 1.;
      if (outer>0. || inner<1. || siteFade.y<0.) {
        float coverage = fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));
        if ((coverage<outer)==(siteFade.y>0.) || coverage>=inner) discard;
      }
      #ifdef SMALL_THING
      // Of a small thing the four numbers are its place on the shared picture, see small-sheet.js.
      vec4 smallAt = vPaverEdge*10000., slabEdge = vec4(0.);
      vec2 smallUv = vec2(smallAt.x+smallAt.z,smallAt.y)/16384., smallDu = dFdx(smallUv), smallDv = dFdy(smallUv);
      vec3 sitePx = dFdx(vSite), sitePy = dFdy(vSite);
      if (smallHole(vSite,smallAt,smallUv,smallDu,smallDv)) discard;
      #else
      vec4 slabEdge = vPaverEdge;
      #endif
      `).replace('#include <normal_fragment_maps>', `
      int tag = int(round(vSurface.w));
      int finishId = tag & 15;
      int plant = (tag >> 4) & 3;
      diffuseColor.rgb = vSurface.rgb;
      bool walked = (tag==0 || tag==4) && normalize(vPlane).y>.9 && isPoured(vSurface.rgb);
      bool inBasin = finishId==6 && abs(vSite.y-basinHeight)<.015 &&
                     all(lessThan(abs(vSite.xz-vec2(29.68,-45.45)),vec2(5.5,6.2)));
      if (plant == 1) {
        #ifndef SMALL_THING
        // Scale the leaf relief in metres on the top and both flanks.
        vec3 axis = abs(vPlane);
        vec3 T = axis.x > max(axis.y,axis.z) ? vec3(0.,0.,1.) : vec3(1.,0.,0.);
        vec3 B = axis.y >= max(axis.x,axis.z) ? vec3(0.,0.,1.) : vec3(0.,1.,0.);
        vec2 uv = vec2(dot(vSite,T),dot(vSite,B))/.64;
        vec4 leaf = texture(siteDetail,vec3(uv,0.));
        float growth = leaf.a;
        vec2 slope = (leaf.rg*2.-1.)*.84;
        vec3 bend = mat3(viewMatrix)*(T*slope.x+B*slope.y);
        normal = normalize(normal+bend-normal*dot(bend,normal));
        diffuseColor.rgb *= mix(vec3(.66,.83,.82),vec3(1.17,1.04,.73),growth)*leaf.b*1.67;
        roughnessFactor = .66-.19*growth;
        #endif
      } else if (plant == 2) {
        roughnessFactor = .54;
      } else if (plant == 3) {
        vec2 dirt=vSite.xz*1.64;
        vec3 fleck=texture2D(wood,dirt).rgb/woodMean;
        diffuseColor.rgb *= clamp(fleck,.5,1.6);
        vec2 slope=texture2D(woodN,dirt).rg-.5;
        normal=normalize(normal+mat3(viewMatrix)*vec3(slope.x,0.,slope.y));
        roughnessFactor=.96;
      } else if (finishId == 6) {
        #ifndef SMALL_THING
        vec2 slope;
        poolSurface(vSite,inBasin,cameraPosition-vSite,diffuseColor.rgb,slope,roughnessFactor);
        if (inBasin) normal = mat3(viewMatrix)*vec3(0.,1.,0.);
        normal = normalize(normal+mat3(viewMatrix)*vec3(slope.x,0.,slope.y));
        metalnessFactor = 0.;
        #endif
      } else if (finishId == 7) {
        #ifndef SMALL_THING
        vec2 spray=currentAt(spillUv(vSite)*.56+vec2(.017,-.042)*seconds,1.).rg;
        float foam = smoothstep(-.42,.42,spray.x+spray.y);
        diffuseColor.rgb = mix(vec3(.09,.18,.21),vec3(.69,.82,.84),foam);
        roughnessFactor = .12+.15*foam;
        #endif
      } else if (finishId == 1) {
        // A clear guard has two exposed surfaces. Opaque spandrels and the
        // windows use the underlying finish and a recessed room projection.
        bool clearPane = (tag & 128) != 0;
        roughnessFactor = clearPane ? .072 : .136;
        metalnessFactor = clearPane ? 0. : .13;
        if (clearPane) diffuseColor.rgb = vec3(.033,.073,.08);
        else if (abs(vPlane.y)<.20 && length(vViewPosition)<90.) {
          vec3 V = normalize(cameraPosition-vSite);
          vec3 T = normalize(vec3(vPlane.z,0.,-vPlane.x));
          vec3 rear = vSite - V * (1.85/max(.18,abs(dot(V,vPlane))));
          float shade = smoothstep(-.4,.6,sin(dot(T,rear)*1.63+.22*sin(rear.y*3.6)));
          float fade = 1.-smoothstep(50.,90.,length(vViewPosition));
          diffuseColor.rgb *= mix(1.,.40+.32*shade,fade);
        }
      } else if (finishId == 2) {
        metalnessFactor = .57;
        roughnessFactor = .34;
      } else if (finishId == 9 || finishId == 11 || walked) {
        weatherPaver(vSite,walked || vJoint.w>2. ? vec4(0.) : slabEdge-vJoint.x,stone,stoneN,stoneMean,diffuseColor.rgb,normal,roughnessFactor);
        if (walked) pouredPaving(vSurface.rgb,finishId==0,normal,diffuseColor.rgb);
      } else if (finishId == 0 || finishId == 4 || finishId == 5) {
        vec3 N = normalize(vPlane);
        vec3 T = abs(N.y) > .85 ? vec3(1.,0.,0.) : normalize(vec3(N.z,0.,-N.x));
        vec3 B = normalize(cross(N,T));
        bool cedar = finishId == 5;
        vec2 uv = vec2(dot(T,vSite),dot(B,vSite))/(cedar ? 1.64 : 2.18);
        vec3 albedo = cedar ? texture2D(wood,uv).rgb/woodMean : texture2D(stone,uv).rgb/stoneMean;
        vec2 bump = (cedar ? texture2D(woodN,uv).rg : texture2D(stoneN,uv).rg)-.5;
        float mask = (1.-smoothstep(32.,134.,length(vViewPosition))) * (finishId == 0 ? .23 : .61);
        #ifdef SMALL_THING
        if (finishId != 4) mask = 0.;
        #endif
        diffuseColor.rgb *= mix(vec3(1.),clamp(albedo,.28,2.3),mask);
        normal = normalize(normal+mat3(viewMatrix)*(T*bump.x+B*bump.y)*mask);
        roughnessFactor = cedar ? .55 : .77;
      }
      #ifdef SMALL_THING
      if (tag<16) smallFinish(vSite,sitePx,sitePy,normalize(vPlane),smallAt,smallUv,smallDu,smallDv,finishId,vSurface.rgb,paverWear,diffuseColor.rgb,normal,roughnessFactor);
      #else
      if (vJoint.x>0.) {
        vec3 tone;
        vec3 toSun=vec3(0.,1.,0.);
        #if NUM_DIR_LIGHTS > 0
          toSun=inverseTransformDirection(directionalLights[0].direction,viewMatrix);
        #endif
        vec4 joint=drawnJoint(vSite,vPaverEdge,vJoint,normalize(vPlane),toSun,tone);
        diffuseColor.rgb=mix(diffuseColor.rgb,vSurface.rgb*tone,joint.w);
        vec3 plane=mat3(viewMatrix)*normalize(vPlane)*(gl_FrontFacing ? 1. : -1.);
        normal=normalize(mix(normal,plane,joint.w)+mat3(viewMatrix)*joint.xyz);
      }
      #endif
      `).replace('#include <lights_physical_fragment>', `
      #include <lights_physical_fragment>
      material.specularColor*=jointGloss;
      material.specularColorBlended*=jointGloss;
      material.specularF90*=jointGloss;
      `).replace('#include <opaque_fragment>', `
      if (evening>0. && tag<64)
        outgoingLight += evening*diffuseColor.rgb*entranceSpill(vSite,(vec4(normal,0.)*viewMatrix).xyz);
      if (plant == 3) {
        outgoingLight += diffuseColor.rgb*vec3(.24,.21,.16)*(1.-.97*afterDark);
      } else if (plant != 0) {
        outgoingLight += diffuseColor.rgb * vec3(.21,.24,.16)*(1.-.97*afterDark);
      } else if (tag == 64) {
        outgoingLight += evening * vec3(2.4,1.44,.65);
      } else if (finishId == 1) {
        vec3 V = normalize(vViewPosition);
        vec3 R = transformDirectionByInverseViewMatrix(reflect(-V,normal),viewMatrix);
        float fresnel = pow(clamp(1.-abs(dot(V,normal)),0.,1.),4.);
        if (afterDark>.5 && (tag & 64)==0) {
          outgoingLight += nightGlass(vSite,normalize(vPlane),normalize(cameraPosition-vSite),
                                      length(vViewPosition),(tag & 128)!=0);
        }
        vec3 reflected;
        if (afterDark>.5)
          reflected = mix(vec3(.003,.005,.008),vec3(.015,.032,.07),smoothstep(-.18,.14,R.y));
        else reflected = mix(vec3(.065,.055,.043),mix(vec3(.30,.46,.70),vec3(.58,.36,.21),
                             evening),smoothstep(-.16,.23,R.y));
        reflected=localEnvironment(R,9.5*roughnessFactor,reflected);
        outgoingLight = mix(outgoingLight,reflected,.18+.54*fresnel);
        if ((tag & 128) != 0) diffuseColor.a = mix(opacity,.85,fresnel);
      } else if (finishId == 6) {
        vec3 V = normalize(vViewPosition);
        vec3 R = transformDirectionByInverseViewMatrix(reflect(-V,normal),viewMatrix);
        float grazing = clamp(1.-abs(dot(V,normal)),0.,1.);
        float fresnel=.0204+.9796*pow(grazing,5.);
        // Water's F0 is about half the standard material's dielectric F0.
        vec3 sunGlint=reflectedLight.directSpecular*.51;
        outgoingLight=totalDiffuse+sunGlint+reflectedLight.indirectSpecular*.51;
        if (!inBasin && hasReflection>0. && ${features.water?'true':'false'}) {
          vec3 reflected=localEnvironment(R,1.32,vec3(0.));
          outgoingLight=mix(outgoingLight,totalDiffuse*(1.-fresnel)+sunGlint,hasReflection)+reflected*fresnel;
        }
        #ifndef SMALL_THING
        if (inBasin && basinWeight>0.) {
          ${bakedReflections ? `
          // Keep the measured ripples, view direction and Fresnel term.
          // Approximate the nearby facade with a 30 m radius around the
          // bake origin. Sky rays remain parallel across the entire basin.
          vec3 offset = vec3(vSite.x-29.683,0.,vSite.z+45.451);
          vec3 ray = normalize(vec3(R.x,max(R.y,.01),R.z) +
                               offset*((1.-smoothstep(.15,.65,R.y))/30.));
          vec3 mirrored = panoramaRadiance(ray,1.28);
          float fade = 1.;
          ` : `
          // Project a world point through the previous reflected view. Bending
          // the ray in world space keeps distortion aligned when looking down.
          vec3 smoothRay = reflect(normalize(vSite-cameraPosition),vec3(0.,1.,0.));
          vec3 displaced = vec3(vSite.x,basinHeight,vSite.z)
                         + (R-smoothRay)*length(vViewPosition)*.60;
          vec4 q = basinView * vec4(displaced,1.);
          vec2 uv = .5+.5*q.xy/max(.001,q.w);
          vec2 edge = min(uv,1.-uv);
          float fade = smoothstep(.0,.055,min(edge.x,edge.y));
          vec3 mirrored = textureLod(basinMap,uv,1.11).rgb;
          `}
          vec3 surface = mix(totalDiffuse,mirrored,fresnel) + sunGlint;
          outgoingLight = mix(outgoingLight,surface,fade*basinWeight);
        }
        #endif
      }
      #include <opaque_fragment>`);
  };
  // Building courtyard pools reuse the same program, probe and wave map.
  reflection.siteMaterial = material;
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
const rangeKeys = ['structure','fittings','bevel'];
const retain = [28,18,14];
const lead = 10; // The walker requests another batch every 8 metres.
// The first frame covers a full turn, every collision surface near the
// walker and the complete 16 m fallback search when entering a destination.
// Tier 2 has no collision or shadow faces. At Buck Fountain an 18 m disk
// of these bevels alone expands to 49 MiB, mostly behind the camera.
const initial = mobile ? [22,17,3] : [32,26,18];
const walkRadius=17, fittingBytes=24*1024*1024;
// The new steps, rails, walls and paving (`solid` in createProps) carry a
// visitor alone, so they are fetched well before he is there.
const ring=tile=>tile.far ? -1 : tile.solid ? 40 : initial[tile.tier];

function rangeFor(tile,high) {
  const {tier,density} = tile;
  const span = (high ? highRange : lowRange)[tier];
  const reduction = (high ? highReduction : lowReduction)[tier];
  const metres = levels ? levels[rangeKeys[tier]]*(1-reduction/span*density)
                        : span-reduction*density;
  return 2*Math.round(metres*.5);
}

// From where the stand-ins of a square are seen: from the end of the layer they
// stand for, of its densest tile there. Without that layer from 40 metres on.
const farFrom=(parent,high)=>parent.under.reduce((m,p)=>Math.min(m,rangeFor(p,high)),Infinity);

function casts(parent,high) {
  const {tier,d}=parent;
  if (parent.far) return false;
  return tier===0 ? d<180 : tier===1 && d<(high ? 116 : 78);
}

// Test a caster swept down the light ray, not just the box at its source.
// All six camera half-spaces must admit a common travel distance. A post
// behind the walker can cast a long shadow into view late in the day.
export function projects(box,planes,sun,reach) {
  const {min,max}=box;
  let start=0,end=reach;
  for (let i=0;i<6;i++) {
    const plane=planes[i], n=plane.normal;
    const gap=plane.constant+1.6+n.x*(n.x>0?max.x:min.x)+
      n.y*(n.y>0?max.y:min.y)+n.z*(n.z>0?max.z:min.z);
    const rate=n.dot(sun);
    if (rate>0) end=Math.min(end,gap/rate);
    else if (rate<0) start=Math.max(start,gap/rate);
    else if (gap<0) return false;
    if (end<start) return false;
  }
  return true;
}

// Build the bounds before position packing or GPU upload. Keep neither
// source array reachable from the long-lived culling callbacks.
function shadowRuns(g,opaque,from=0) {
  const pos=g.attributes.position.array, indices=g.index.array, runs=[];
  const step=3*512, point=new THREE.Vector3();
  for (let start=from;start<opaque;start+=step) {
    const end=Math.min(opaque,start+step), bounds=new THREE.Box3();
    for (let k=start;k<end;k++) bounds.expandByPoint(point.fromArray(pos,3*indices[k]));
    runs.push({start,end,bounds});
  }
  return runs;
}

// The part of the walker's view that samples each of the two sun cascades.
export function sunSlices(shadow) {
  const close=new THREE.Frustum(), far=new THREE.Frustum();
  const projection=new THREE.Matrix4();
  function fit(camera) {
    camera.updateMatrixWorld();
    projection.copy(camera.projectionMatrix);
    // Allow the full cached 0.07-radian head turn, plus a small margin.
    for (const i of [0,5]) {
      const f=projection.elements[i];
      projection.elements[i]=1/Math.tan(Math.atan(1/f)+.08);
    }
    close.setFromProjectionMatrix(projection.multiply(camera.matrixWorldInverse),camera.coordinateSystem,camera.reversedDepth);
    far.copy(close);
    const a=camera.near,b=Math.min(camera.far,shadow.camera.far);
    const split=(a+b)*.25+Math.sqrt(a*b)*.5;
    // Keep the complete 10% blend shared by the two SunLight cascades.
    close.planes[4].constant+=split-camera.far;
    far.planes[4].constant+=b-camera.far;
    far.planes[5].constant+=a-(split-.1*(split-a));
  }
  return {close,far,fit};
}

function mobilePropViews(sun) {
  const slices=sun && sunSlices(sun.shadow), eye=new THREE.Vector3();
  function fit(camera) {
    if (!sun?.castShadow) return;
    eye.copy(camera.position);
    slices.fit(camera);
  }

  function attach(mesh,tile,opaque) {
    const g=mesh.geometry, box=g.boundingBox;
    mesh.intersectsFrustum=frustum=>frustum.intersectsBox(box);
    // Film only: the triangles of a court that lie behind the clear panes, see
    // courtLast(), are not among the first `opaque` and cast all the same.
    const behind=tile.court && tile.cut!=null && opaque<g.index.count ? g.index.count-tile.cut : 0;
    opaque-=behind;
    if (!sun?.castShadow || tile.tier===2 || !opaque) return;
    // A street tile can span 96 m. Keep the existing index order, UVs
    // and geometry. Only its opaque runs participate in the depth pass.
    const runs=shadowRuns(g,opaque);
    if (behind) runs.push(...shadowRuns(g,g.index.count,g.index.count-behind));
    if (!Array.isArray(mesh.material)) {
      mesh.material=[mesh.material];
      g.addGroup(0,opaque,0);
    }
    const main=g.groups, groups=[], pool=[];
    const nearFrustum=sun.shadow.getFrustum(0),farFrustum=sun.shadow.getFrustum(1);
    mesh.intersectsFrustum=frustum=>{
      g.groups=main;
      if (!frustum.intersectsBox(box)) return false;
      const outer=frustum===farFrustum;
      if (!outer && frustum!==nearFrustum) return true;
      const planes=(outer?slices.far:slices.close).planes, dir=sun.position;
      const fine=tile.tier===1;
      const limit=fine ? (tile.high?38:28) : 180;
      groups.length=0;
      let last;
      for (const {start,end,bounds} of runs) {
        const {min,max}=bounds;
        const height=max.y-box.min.y;
        // Low fittings contribute to the close cascade. Keep tall fixtures
        // in both and allow their projected extent to reach the near view.
        if (outer && fine && height<5.5) continue;
        // Sweep down to two metres below this tile's lowest vertex, not
        // the bottom of the individual run (which can be a lamp head).
        const reach=(height+2)/Math.max(.1,dir.y);
        const dx=Math.max(0,min.x-eye.x,eye.x-max.x), dz=Math.max(0,min.z-eye.z,eye.z-max.z);
        const range=fine && height>=5.5 ? Math.min(limit+reach,tile.high?116:78) : limit;
        if (dx*dx+dz*dz>range*range || !projects(bounds,planes,dir,reach)) continue;
        if (last && last.start+last.count===start) last.count=end-last.start;
        else {
          last=pool[groups.length]??={materialIndex:0};
          last.start=start;
          last.count=end-start;
          groups.push(last);
        }
      }
      if (!groups.length) return false;
      // r187 reads the groups immediately after its frustum test. Keep
      // the main render list's group objects untouched while casting.
      g.groups=groups;
      return true;
    };
    mesh.onAfterShadow=(_renderer,_mesh,_camera,_light,geometry,_material,group)=>{
      if (group===groups[groups.length-1]) geometry.groups=main;
    };
  }
  // The same test for the casters of small-things.js, a square of the map at
  // once. Low ones are only in the near half of the map.
  function square(mesh,box,tall) {
    if (!sun?.castShadow) return;
    const nearFrustum=sun.shadow.getFrustum(0),farFrustum=sun.shadow.getFrustum(1);
    mesh.intersectsFrustum=frustum=>{
      if (!frustum.intersectsBox(box)) return false;
      const outer=frustum===farFrustum;
      if (!outer && frustum!==nearFrustum) return true;
      const dir=sun.position;
      return (tall || !outer) && projects(box,(outer?slices.far:slices.close).planes,dir,(box.max.y-box.min.y+2)/Math.max(.1,dir.y));
    };
  }
  // Whether the sun's map, as it was last drawn, holds any part of this tile:
  // the very test of the two shadow passes, asked outside of them.
  function casting(mesh) {
    if (!sun?.castShadow || !mesh.castShadow) return false;
    const {shadow}=sun, g=mesh.geometry, kept=g.groups;
    try {
      return mesh.intersectsFrustum(shadow.getFrustum(0)) ||
        (shadow.getCamera(1).layers.mask!==0 && mesh.intersectsFrustum(shadow.getFrustum(1)));
    } finally {g.groups=kept;}
  }
  return {fit,attach,casting,square};
}

function configure(tile,high) {
  const {mesh,parent} = tile;
  // Keep the detail bands inside the useful depth range of the sun atlas.
  mesh.castShadow = casts(parent,high);
  if (tile.far && mesh.userData.siteFrom!==parent.from) {
    mesh.userData.siteFrom = parent.from;
    const from = mesh.geometry.attributes.siteFrom;
    if (from) {
      from.array.fill(parent.from/2);
      from.needsUpdate = true;
    }
  }
  if (tile.high===high && tile.metres===parent.metres) return;
  tile.high = high;
  tile.metres = parent.metres;
  const range = mesh.geometry.attributes.siteRange;
  range.array.fill(parent.metres/2);
  range.needsUpdate = true;
}

// A build that is written in steps, run to its end in one go.
function whole(steps) {
  let step = steps.next();
  while (!step.done) step = steps.next();
  return step.value;
}

// Small things and leaves went out of the tiles after the light was baked
// (tools/lod-small/pack.mjs, tools/campus/fewer/pack.py). The light map still counts
// their corners: one bit for each corner of the tile it was made for, from [all, how
// many stay, how many went, how many stay, ...]. v3 of the light was baked on the
// thinned tiles themselves and needs none of it, see light-version.js. A tile that
// changes after v3 needs a list of its own.
function thinned([count,...runs]) {
  const removed = new Uint8Array(Math.ceil(count/8));
  for (let k=0,i=0; k<runs.length; k+=2) {
    i += runs[k];
    for (const end=i+runs[k+1]; i<end; i++) removed[i>>3] |= 1<<(i&7);
  }
  return removed;
}

// The passes over a tile's corners, with a place to rest between them. Only
// arrive() below rests there (?fast=1); everyone else runs them in one go.
function* siteSteps(data,tile,options) {
  const g = geometry(data);
  if (options) {
    const thin = currentTiles ? null : tile.thin;
    options.count = thin?.[0] ?? g.attributes.position.count;
    options.light = currentTiles ? null : g.userData.joints?.light;
    if (thin?.length>1) options.removed = thinned(thin);
  }
  // Paving intervals refer to original exported vertices. Apply them before
  // removing old spray, cloth and crown vertices from the same packet.
  const ranges=tile.paving;
  const ink=g.attributes.finish;
  if (ranges && ranges[0]===ink.count) {
    for (let j=1,v=0;j<ranges.length;j+=2) {
      v+=ranges[j];
      const end=v+ranges[j+1];
      for (;v<end;v++) ink.array[4*v+3]=11;
    }
  }
  yield;
  if (tile.far) {
    // Nothing of what follows is in a file of stand-ins.
    const p=g.attributes.position;
    g.boundingBox=new THREE.Box3().setFromBufferAttribute(p).expandByScalar(.02);
    g.boundingSphere=g.boundingBox.getBoundingSphere(new THREE.Sphere());
    for (const name of gpuMode ? ['siteRange'] : ['siteRange','siteFrom']) g.setAttribute(name,new THREE.BufferAttribute(new Uint8Array(p.count),1));
    staticUpload(g);
    return {g,clear:0,shrubs:[],movable:false};
  }
  const sprayRemoved=removeFountainSpray(g,tile);
  const flagRemoved=removeStaticFlag(g,tile);
  if (tile.left<1866 && tile.right>1841 && tile.top<2226 && tile.bottom>2220) foldGroundcover(g);
  roundCrowns(g,options && (map=>{
    // Keep one bit per original corner, not the entire temporary Int32 map.
    const removed = options.removed ??= new Uint8Array(Math.ceil(options.count/8));
    for (let i=0,j=0; i<options.count; i++) {
      const bit = 1<<(i&7);
      if (!(removed[i>>3]&bit) && map[j++]<0) removed[i>>3] |= bit;
    }
  }),flagRemoved || sprayRemoved);
  if (options?.removed) g.userData.crownStart ??= g.attributes.position.count;
  yield;
  const shrubs=plantSurfaces(g);
  yield;
  paverEdges(g);
  yield;
  mapReceivers(g,tile);
  const clear = tagEntrances(g) ? separatePanels(g) : 0;
  yield;
  const movable=tile.tier===2 && tile.left < -46 && tile.right > -62 && tile.top < -21 && tile.bottom > -48;
  if (movable) settleSedgewick(g);
  const p = g.attributes.position;
  if (mobile && !movable) {
    // These positions are already in world space. Include jet animation.
    g.boundingBox=new THREE.Box3().setFromBufferAttribute(p).expandByScalar(.02);
  } else {
    let low=Infinity, high=-Infinity;
    for (let i=1; i<p.array.length; i+=3) {
      low=Math.min(low,p.array[i]); high=Math.max(high,p.array[i]);
    }
    g.boundingBox = new THREE.Box3(new THREE.Vector3(tile.left,low,tile.top),
                                  new THREE.Vector3(tile.right,high,tile.bottom));
  }
  g.boundingSphere = g.boundingBox.getBoundingSphere(new THREE.Sphere());
  g.setAttribute('siteRange',new THREE.BufferAttribute(new Uint8Array(p.count),1));
  if (!movable) staticUpload(g);
  return {g,clear,shrubs,movable};
}
const siteGeometry=(data,tile,options)=>whole(siteSteps(data,tile,options));

function* siteParts(data,tile,material,pane,views) {
  tile.displayOnly=mobile && tile.tier!==2 && !tile.solid && !tile.far && tile.d>walkRadius;
  const options = {
    restore:async()=>siteGeometry(await unpackMesh(tile.url,2),tile).g,
    changed:()=>{ if (!mobile) tile.cells=null; }
  };
  const {g,clear,shrubs,movable} = yield* siteSteps(data,tile,options);
  // With ?fast=1: the box of these was measured from their own corners, see
  // siteSteps, so reflect() can tell when all of a tile is near.
  if (tilePairs) tile.exact=!movable && !tile.far;
  yield;
  if (mobile) {
    if (!tile.displayOnly && tile.tier!==2 && !tile.far) tile.collision=walkFaces(g);
    tile.cost=g.index.array.byteLength;
    for (const a of Object.values(g.attributes)) tile.cost+=a.array.byteLength;
    // Film only, see keep(): where the court begins in a tile that is kept
    // back until the court is whole,
    if (tile.court) tile.cut=movable ? null : courtLast(g,tile.court,clear);
  }
  // and how much of it lies behind the clear panes.
  const cut=tile.court ? tile.cut : null, behind=clear && cut!=null ? g.index.count-cut : 0;
  const mesh = new THREE.Mesh(g,clear ? [material,pane] : material);
  if (clear) {
    const opaque = g.index.count-clear-behind;
    if (opaque) g.addGroup(0,opaque,0);
    g.addGroup(opaque,clear,1);
    if (behind) g.addGroup(cut,behind,0);
    // The mobile caster ranges already stop before the first clear pane.
    if (!views || movable || !opaque) {
      mesh.onBeforeShadow = () => g.setDrawRange(0,opaque);
      mesh.onAfterShadow = () => g.setDrawRange(0,Infinity);
    }
  }
  mesh.name = tile.url;
  mesh.userData.shrubs=shrubs;
  yield;
  if (views && !movable) views.attach(mesh,tile,g.index.count-clear);
  if (!tile.far) registerAtlas(mesh,tile.url.slice(2,tile.url.indexOf('.bin')),options);
  if (mobile && !movable) packPositions(mesh);
  mesh.receiveShadow = true;
  mesh.matrixAutoUpdate = false;
  return mesh;
}
export const siteMesh=(data,tile,material,pane,views)=>whole(siteParts(data,tile,material,pane,views));

// The demo film keeps a court of loose pavers back until all its files are
// there, see keep() in createProps. The triangles that lie wholly inside the
// court go to the end of the tile's list, behind its clear panes, so that a
// draw range can leave them out of the picture and of the sun's map alike.
// Returns where they begin, or null when the tile has none or nothing else.
function courtLast(g,inside,clear) {
  const p=g.attributes.position.array, index=g.index.array, opaque=index.length-clear;
  const within=new Uint8Array(p.length/3);
  for (let v=0;v<within.length;v++) within[v]=inside(p[3*v],p[3*v+1],p[3*v+2]) ? 1 : 0;
  const last=[];
  for (let i=0;i<opaque;i+=3) {
    const a=index[i], b=index[i+1], c=index[i+2];
    if (within[a] && within[b] && within[c]) last.push(a,b,c);
  }
  if (!last.length || last.length===opaque) return null;
  let kept=0;
  for (let i=0;i<opaque;i+=3) {
    const a=index[i], b=index[i+1], c=index[i+2];
    if (within[a] && within[b] && within[c]) continue;
    index[kept]=a; index[kept+1]=b; index[kept+2]=c;
    kept+=3;
  }
  index.copyWithin(kept,opaque);
  index.set(last,kept+clear);
  return kept+clear;
}

// iOS discards display-only arrays on upload. Preserve the exact XYZs and
// finish tag of each collision face in source order, independent of later
// lighting seams. Two passes avoid temporary copies of the entire tile.
function walkFaces(g) {
  const {position,finish}=g.attributes;
  const src=position.array, ink=finish.array, idx=g.index.array;
  function collect(p,tags) {
    let n=0;
    for (let i=0;i<idx.length;i+=3) {
      const tag=ink[idx[i]*4+3], kind=tag&15;
      if (kind>=7 && kind!==11) continue;
      if (p) {
        tags[n]=tag;
        for (let j=0;j<3;j++) {
          const a=idx[i+j]*3, b=n*9+j*3;
          p[b]=src[a]; p[b+1]=src[a+1]; p[b+2]=src[a+2];
        }
      }
      n++;
    }
    return n;
  }
  const n=collect(), p=new Float32Array(n*9), tags=new Uint8Array(n);
  collect(p,tags);
  return {p,tags};
}

// Bin just the meshes around the walker. Desktop shares render buffers.
function localSurfaces(tile) {
  if (tile.cells) return tile.cells;
  const {collision,mesh} = tile, {attributes,index} = mesh?.geometry ?? {};
  const p = collision?.p ?? attributes.position.array;
  const ink = collision?.tags ?? attributes.finish.array, idx = collision ? null : index.array;
  const length=idx ? idx.length : p.length/3;
  const cells = new Map();
  for (let i=0; i<length; i+=3) {
    const a = idx ? 3*idx[i] : 3*i, b = idx ? 3*idx[i+1] : a+3, c = idx ? 3*idx[i+2] : a+6;
    const kind = idx ? ink[idx[i]*4+3]&15 : 0;
    if (kind >= 7 && kind !== 11) continue;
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
  // y is the ground below. Treads and decks can stand far above it, so a
  // visitor already on them also reaches surfaces from their own height.
  // Planting never carries anyone up, and low leaves do not catch the feet.
  function query(x,z,y,block,previous,solid) {
    let floor = y;
    const reach = previous==null ? y : Math.max(previous,y ?? -Infinity);
    const key = Math.floor(x) + 8192*Math.floor(z);
    for (const tile of active) {
      if (tile.tier===2 || solid && !tile.solid || distance(tile,x,z)>.22) continue;
      const {cells,p,ink,idx} = localSurfaces(tile);
      const entries = cells.get(key);
      if (!entries) continue;
      for (let j=0; j<entries.length; j++) {
        const i = entries[j], a = idx ? 3*idx[i] : 3*i, b = idx ? 3*idx[i+1] : a+3, c = idx ? 3*idx[i+2] : a+6;
        if (Math.max(p[a+1],p[b+1],p[c+1]) < (y ?? -Infinity)-.25) continue;
        const tag = idx ? ink[idx[i]*4+3] : ink[i/3], water = tag===6, plant = tag>>4&3;
        if (!block || water) {
          if (!block && water) continue;
          const dx=x-p[a], dz=z-p[a+2], bx=p[b]-p[a], bz=p[b+2]-p[a+2];
          const cx=p[c]-p[a], cz=p[c+2]-p[a+2], det=bx*cz-bz*cx;
          if (Math.abs(det)<1e-8) continue;
          const u=(dx*cz-dz*cx)/det, v=(dz*bx-dx*bz)/det;
          if (u<0 || v<0 || u+v>1) continue;
          const height=p[a+1]+u*(p[b+1]-p[a+1])+v*(p[c+1]-p[a+1]);
          if (block) {
            // A boardwalk or bridge stands clear above its water.
            if (height < y+1.65 && height > y-.02) return true;
          } else if ((floor==null || height>floor) && (reach==null || height<=(plant ? y ?? reach : reach)+.31)) {
            floor=height;
          }
        } else {
          if (Math.max(p[a+1],p[b+1],p[c+1])<y+(plant===2 ? .65 : .32) || Math.min(p[a+1],p[b+1],p[c+1])>y+1.77) continue;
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
    floor:(x,z,y,previous) => query(x,z,y,false,previous),
    blocked:(x,z,y) => query(x,z,y,true),
    // Is this height below new steps or paving, in the ground dug out for them?
    buried:(x,z,y) => query(x,z,y,false,Infinity,true)>y+.31
  };
}


// The three vertex layouts a tile can have, by the names of shader-kinds.json.
const plainTile={position:'f32x3',finish:'u8x4n',normal:'i8x3n',siteRange:'u8x1'}
const layouts={plain:plainTile,paver:{...plainTile,paverEdge:'u16x4'},receiver:{...plainTile,paverEdge:'u16x4',receiverUV:'u16x3n'}}

export async function createProps(scene,renderer,reflection,attach) {
  const views=mobile ? mobilePropViews(scene.children.find(o=>o.isSunLight)) : null;
  const shoots=shootMaterial();
  attach(shoots);
  const fountain = createFountain(scene,renderer);
  const updateJets = fountainJets(scene);
  const updateFlag = campusFlag(scene);
  const [rows, cells, heights, material, paving, thin] = await Promise.all([
    json('./props/index.json?v=level4'), json('./props/cells/index.json?v=level4'), json('./props/cells/heights.json?v=level4'),
    siteMaterial(renderer,reflection,fountain),
    unpack('./props/paving.bin?v=things').then(buffer=>JSON.parse(new TextDecoder().decode(buffer))),
    // Without it only the baked light of those tiles is missing.
    unpack('./props/thinned.bin?v=level4').then(buffer=>JSON.parse(new TextDecoder().decode(buffer))).then(list=>{
      if (!list.gaps) throw new Error('An older form of the list');
      return list;
    }).catch(error=>{
      console.warn('No list of thinned tiles',error);
      return {tiles:{}};
    })
  ]);
  const pane = material.clone();
  pane.onBeforeCompile = material.onBeforeCompile;
  pane.defaultAttributeValues = material.defaultAttributeValues;
  pane.transparent = true;
  pane.opacity = .105;
  pane.depthWrite = false;
  pane.forceSinglePass = true;
  // For copies made later: attach() wraps the function above.
  material.plainCompile = material.onBeforeCompile;
  // A streamed tile can be reflected before the next scene-wide bind.
  attach(material);
  attach(pane);
  offer('site',kind=>layouts[kind] && [standIn('Street '+kind,material,layouts[kind],{casts:true,lit:true})]);
  // A clear pane draws nothing into the shadow map, see onBeforeShadow in
  // siteParts(), but three.js asks for its pipeline there all the same.
  offer('site-pane',kind=>layouts[kind] && [standIn('Street pane '+kind,pane,layouts[kind],{casts:true,lit:true})]);
  offer('shoots',()=>[standIn('Clipped shrub shoots',shoots,{position:'f32x3',color:'f32x3',normal:'f32x3'},{instances:true,colors:true})]);
  // The parent fixes the fade distance and streaming envelope. Mobile
  // drawing and shadowing can further reject individual portions inside it.
  let heightIndex=0;
  // Omit fine packets before creating either the initial or streaming
  // queue. Only tiers 0 and 1 contribute collision faces or height entries.
  const selected = features.fittings ? rows : rows.filter(([tier])=>tier!==2);
  const parents = selected.map(([tier,i,j,left,top,right,bottom,count]) => {
    const key = tier+'_'+i+'_'+j;
    // The steps, rails, walls and paving built with the ground of 2025
    // (tools/ground25). The ground below them was dug out, up to eight metres
    // deep, so these files alone carry a visitor there. They keep their
    // walking faces for as long as they are here, however far away they
    // arrived: 37 bytes a triangle, a few MiB on a phone.
    const solid = tier!==2 && i>=900 && i<950;
    // Stand-ins (tools/lod/things.py): large leaves, plain paving and bars in
    // place of what layer 1 (980) and layer 2 (981) no longer show from where
    // those end. Seen from afar only, so nobody walks on them, they stop
    // nobody and cast no shadow.
    const far = tier===0 && i>=980 && i<990 ? i-979 : 0;
    const parent = {tier,left,top,right,bottom,far,density:far ? 0 : THREE.MathUtils.smoothstep(count,10000,65000)};
    const parts = cells[key] ?? [[left,top,right,bottom]];
    parent.parts = parts.flatMap(([left,top,right,bottom],id) => {
      const short=cells[key] ? key+'_'+id : key, span=tier===2 ? 0 : heights[heightIndex++];
      const name='props/'+(cells[key] ? 'cells/'+short : short), without=thin.tiles[short];
      // A part whose things all went to small-things.js. The others keep their numbers.
      if (right===left) return [];
      return {
      tier,left,top,right,bottom,parent,name,solid,far,span,
      // The packer splits at triangle quantiles. Estimate before the
      // first download, then replace with the actual attribute bytes.
      cost:Math.ceil(count/parts.length)*64,
      paving:paving[short], thin:without,
      url:'./'+name+'.bin?v=street'+(opened.tiles[name] ? '-'+opened.tiles[name] : '')+(without ? '-'+thin.version : '')
    }});
    return parent;
  });
  if (heightIndex!==heights.length) throw new Error('Prop tiles do not match the shadow height data');
  for (const parent of parents) if (parent.far) {
    const {left,top,right,bottom}=parent;
    parent.under = parents.filter(p=>p.tier===parent.far && !p.far && p.left<right && p.right>left && p.top<bottom && p.bottom>top);
    if (!parent.under.length) parent.under=null;
  }
  const resident = new Set(), nearby = new Set();
  const small = createSmallThings(scene,{material,pane,attach,casters:views?.square,nearby});
  const carries = tile=>tile.tier!==2 && !tile.far && !tile.displayOnly && (tile.solid || tile.d<=32);
  // Where such a file is still on its way there is only the dug out ground,
  // and whoever walked on would end up under the steps. walk.js waits in
  // front of it, and the file goes to the front of the line. step-pits.json
  // has the squares of a metre where the ground lies more than a step too
  // low, in rows of z, first x, x behind the last.
  const pitted = parents.flatMap(parent=>parent.parts).filter(tile=>pits[tile.name.slice(6)]);
  const inPit = (rows,x,z,beside)=>{
    for (let i=0;i<rows.length;i+=3) {
      if (z>rows[i]-beside && z<rows[i]+1+beside && x>rows[i+1]-beside && x<rows[i+2]+beside) return true;
    }
    return false;
  };
  function awaited(x,z) {
    let missing=false;
    for (const tile of pitted) {
      if (nearby.has(tile) || distance(tile,x,z)>1.5 || !inPit(pits[tile.name.slice(6)],x,z,.35)) continue;
      hurry(tile);
      missing=true;
    }
    return missing;
  }
  function reflect(camera,high,gold,defer,warm=false) {
    small.frame(camera,warm);
    crossings(camera,warm);
    updateJets(camera,warm);
    updateFlag(camera,warm);
    // A prefetched or retained tile can sit entirely beyond the last visible
    // fragment. Don't upload it or submit its triangles for the mirror, cube
    // probe or main camera until at least one corner is within range.
    if (views && renderer.shadowMap.needsUpdate) views.fit(camera);
    const {x,z} = camera.position;
    const solid=solidTiles();
    for (const {parent,mesh,exact} of resident) {
      const box=mobile ? mesh.geometry.boundingBox : null;
      const dx = box ? Math.max(0,box.min.x-x,x-box.max.x) : Math.max(0,parent.left-x,x-parent.right);
      const dz = box ? Math.max(0,box.min.z-z,z-box.max.z) : Math.max(0,parent.top-z,z-parent.bottom);
      mesh.visible = dx*dx+dz*dz <= parent.metres*parent.metres;
      if (parent.far && mesh.visible) {
        const {min,max}=mesh.geometry.boundingBox;
        mesh.visible=Math.hypot(Math.max(x-min.x,max.x-x),Math.max(z-min.z,max.z-z))>=.88*parent.from;
      }
      if (tilePairs && exact) {
        // The fade of gpu-architecture.js discards nothing nearer than 88 % of
        // the reach it reads from siteRange. A tile whose farthest corner is
        // nearer than that takes the material without the discard. A metre is
        // left out, and two more before a tile changes over, so it does not
        // go back and forth. With live mirrors every tile keeps its fade.
        const reach=2*(mesh.geometry.attributes.siteRange?.array?.[0] || 256);
        const fx=Math.max(x-box.min.x,box.max.x-x), fz=Math.max(z-box.min.z,box.max.z-z);
        const limit=.88*reach-(mesh.userData.solidSite ? 1 : 3);
        mesh.userData.solidSite=solid && limit>0 && fx*fx+fz*fz<=limit*limit;
      }
      if (mesh.userData.shrubs.length) updateShoots(mesh,camera.position,shoots);
    }
    return fountain.reflect?.(camera,high,gold,defer);
  }

  let generation=0, quality, updating=false, dirty=false;
  // With ?fast=1: did a tile that came or went since the last scan change the
  // sun's map? Computers have no test for it and answer yes, as before.
  let cast=false, shaded=false;
  const casting=tile=>!views || views.casting(tile.mesh);
  const targets=[], queue=[];
  function unload(tile) {
    nearby.delete(tile);
    resident.delete(tile);
    const {mesh,high,collision,displayOnly}=tile;
    scene.remove(mesh);
    const drop=()=>{
      for (const child of mesh.children) child.dispose();
      mesh.geometry.dispose();
      mesh.dispose();
    };
    // Not a tile that goes because it has nothing to stand on: it comes again whole.
    if (keeps() && !displayOnly) shelve(tile,{mesh,high,collision,displayOnly},drop,mesh);
    else drop();
    tile.mesh=tile.high=tile.cells=tile.collision=null;
    if (tile.court) settle();
  }

  function load(tile,priority) {
    if (!tile.pending && shelved(tile)) {
      Object.assign(tile,unshelve(tile));
      configure(tile,quality);
      scene.add(tile.mesh);
      resident.add(tile);
      if (carries(tile)) nearby.add(tile);
      return Promise.resolve(true);
    }
    if (tile.pending) {
      // Promote a queued prefetch if a teleport now needs it for collision.
      // The shared request and its error are handled by the original promise.
      if (priority<tile.rank) promoteMesh(tile.url,priority);
      tile.rank=Math.min(tile.rank,priority);
      return tile.pending;
    }
    tile.rank=priority;
    tile.pending = unpackMesh(tile.url,priority).then(fast ? data=>arrive(tile,data) : data=>{
      // Another update may have teleported or changed quality during I/O.
      if (!tile.parent.wanted) return false;
      const since=performance.now();
      tile.mesh=siteMesh(data,tile,material,pane,views);
      configure(tile,quality);
      scene.add(tile.mesh);
      resident.add(tile);
      if (tile.court) settle();
      if (mobile) tile.lastSeen=performance.now();
      if (carries(tile)) nearby.add(tile);
      tile.retryAt=0;
      note('tile',since);
      return true;
    }).finally(()=>{tile.pending=null;});
    return tile.pending;
  }

  // With ?fast=1: the same tile by the same steps. During a walk they are spread
  // over the gaps between pictures, and the mesh joins the scene once a shader
  // for it exists, see arrival.js. Until then the tile counts as on its way.
  async function arrive(tile,data) {
    if (!tile.parent.wanted) return false;
    const work=pace('tile'), parts=siteParts(data,tile,material,pane,views);
    try {
      let step;
      do {
        await work.turn();
        step=parts.next();
      } while (!step.done);
      const mesh=step.value, shaders=gate(mesh,{casts:casts(tile.parent,quality),lit:true});
      if (shaders) await work.hold(shaders);
      await work.join();
      // A jump or another quality since the first test above.
      if (!tile.parent.wanted) {
        mesh.geometry.dispose();
        tile.collision=null;
        return false;
      }
      tile.mesh=mesh;
      configure(tile,quality);
      scene.add(tile.mesh);
      resident.add(tile);
      if (mobile) tile.lastSeen=performance.now();
      if (carries(tile)) nearby.add(tile);
      tile.retryAt=0;
      return true;
    } finally {work.end();}
  }

  // The files of the new steps are small, and nothing else carries or stops
  // anybody there: they wait behind no building. One that fails is asked for
  // again after a while, and does not end the walk: a visitor waits in front
  // of it, see awaited(). He may have come far since the last request for the
  // area, which decides what is wanted.
  function hurry(tile) {
    if (tile.retryAt>performance.now()) return null;
    tile.parent.wanted=true;
    tile.hurried ??= load(tile,0).then(added=>{
      if (added) dirty=true;
      if (fast && added && tile.mesh && casting(tile)) cast=true;
      return added;
    },error=>{
      console.warn('Could not load the steps. Retrying later.',tile.url,error);
      tile.retryAt=performance.now()+15000;
    }).finally(()=>{ tile.hurried=null; });
    urgentMesh(tile.url);
    return tile.hurried;
  }

  async function update({x,z},high) {
    const things = small.update({x,z},high);
    const current = ++generation;
    quality=high;
    updating=true;
    at={x,z};
    // The demo film has the camera: nobody stands on the ground. In its
    // flight nobody walks under it either (film-mode.js).
    const film=filmed(), aloft=flying();
    targets.length=queue.length=0;
    const first=[];
    let changed = false;
    for (const parent of parents) {
      parent.d = distance(parent,x,z);
      parent.metres = rangeFor(parent,high);
      if (parent.far) parent.from = parent.under ? farFrom(parent,high) : 40;
      parent.wanted = parent.d<=parent.metres+lead || !!kept && parent.parts.some(tile=>tile.kept);
      const evict = mobile ? !parent.wanted : parent.d>parent.metres+lead+retain[parent.tier];
      for (const tile of parent.parts) {
        if (!parent.wanted && !tile.mesh) continue;
        tile.d = distance(tile,x,z);
        if (parent.wanted) targets.push(tile);
        // Rehydrate an approaching tile before exposing it to collisions.
        // The initial ring below always includes this radius for tiers 0/1.
        if (tile.mesh && tile.displayOnly && tile.d<=walkRadius && !film) {
          unload(tile);
          changed=true;
        }
        if (!tile.mesh) {
          if (tile.d<=ring(tile) && !aloft) first.push(tile);
          continue;
        }
        if (tile.d>32) tile.cells=null;
        if (!tile.solid && (tile.d>32 || tile.displayOnly) || evict) {
          nearby.delete(tile);
          tile.cells=null;
          if (tile.collision) {
            tile.collision=null;
            tile.displayOnly=true;
          }
        } else if (tile.tier!==2 && !tile.far) nearby.add(tile);
        if (evict) {
          unload(tile);
          changed = true;
        } else configure(tile,high);
      }
    }
    // With a film or ?fast=1 the large tile goes before the fittings that stand
    // on it: 200 to 300 kB that no longer wait behind nearer packets of plants.
    // The new steps and their rails go before both, see hurry().
    const nearer=mended() ? (a,b) => a.tier-b.tier || a.d-b.d : (a,b) => a.d-b.d || a.tier-b.tier;
    first.sort((a,b) => b.solid-a.solid || nearer(a,b));
    if (kept) fetchKept();
    async function worker() {
      while (current===generation && first.length) {
        const tile=first.shift();
        // It may have come meanwhile, for the view. Loaded twice, the first
        // mesh would stay in the scene for good.
        if (!tile.mesh && await (tile.solid ? hurry(tile) : load(tile,0))) changed=true;
        // It came from afar, without faces to walk on, and he is near by now.
        if (tile.mesh && tile.displayOnly && tile.d<=walkRadius && !film && current===generation) {
          unload(tile);
          await load(tile,0);
          changed=true;
        }
      }
    }
    try {
      await Promise.all([things,...Array.from({length:Math.min(mobile ? 2 : lanes(5),first.length)},worker)]);
      return changed;
    } finally {
      if (current===generation) updating=false;
    }
  }

  // The camera can turn faster than the network. Only hand a few jobs to
  // the shared loader at once and replace all unstarted work on each tick.
  let running=0;
  function pump() {
    while (!updating && queue.length && running<(mobile ? 2 : lanes(queue[0].priority===1 ? 4 : 2))) {
      const tile=queue.shift();
      running++;
      load(tile,tile.priority).then(added=>{
        if (added) dirty=true;
        if (fast && added && tile.mesh && casting(tile)) cast=true;
      },error=>{
        if (!tile.retryAt) console.warn('Could not load the prop tile. Retrying later.',tile.url,error);
        tile.retryAt=performance.now()+15000;
        notes.again++;
      }).finally(()=>{
        running--;
        // Re-evaluate the mobile budget after uploads instead of draining
        // a whole queue of previously unseen, unpriced meshes in one frame.
        if (!mobile) pump();
      });
    }
  }

  function stream(camera,high,turning) {
    let changed=dirty;
    dirty=false;
    shaded=cast;
    cast=false;
    if (small.casting()) changed=shaded=true;
    if (updating || quality!==high) return changed;
    const {x,z}=camera.position;
    const sun=scene.children.find(o=>o.isSunLight && o.castShadow)?.position;
    const now=performance.now();
    queue.length=0;
    const fittings=[];
    let remaining=fittingBytes;
    for (const tile of targets) {
      if (tile.pending) {
        if (mobile && tile.tier>0) remaining-=tile.cost;
        continue;
      }
      // Film only, see keep(): a named tile stays whatever the view shows.
      if (tile.kept) {
        if (mobile && tile.tier>0) remaining-=tile.cost;
        if (tile.mesh) tile.lastSeen=now;
        continue;
      }
      if ((!mobile && tile.mesh) || tile.retryAt>now) continue;
      const d=distance(tile,x,z);
      const {left,top,right,bottom,tier,parent}=tile, close=ring(tile);
      const front=d<=parent.metres && inView(camera,left,top,right,bottom);
      let shadow=false;
      if (!front && sun && casts(parent,high)) {
        // Sweep the bounds down the current sunlight direction. Allow for
        // changing grade and suspended fittings beyond the measured span.
        const reach=(tile.span+5)/Math.max(.1,sun.y);
        const dx=-reach*sun.x, dz=-reach*sun.z;
        shadow=inView(camera,left+Math.min(0,dx),top+Math.min(0,dz),
          right+Math.max(0,dx),bottom+Math.max(0,dz),2);
      }
      // Retain the approach to a turn, nearby collision shapes and anything
      // projecting a shadow into the frame. Discard old views on iOS even
      // if the player spins in place and never crosses the next 8 m ring.
      const fine=mobile && tier===2;
      const wanted=front || shadow || d<=close+(fine?0:4) ||
        (d<=parent.metres+lead && inView(camera,left,top,right,bottom,fine?1:4));
      if (mobile && tier>0 && wanted) {
        tile.priority=front || shadow ? 1 : 2;
        tile.score=d+(front?0:shadow?15:35)+(tier===2?6:0);
        // Never compete with collision tiles or remove a close detail
        // because another direction was visible in the previous frame.
        if (d>close && tile.d>close) {
          if (tile.mesh || !turning) fittings.push(tile);
          continue;
        }
        remaining-=tile.cost;
      }
      if (mobile && tile.mesh) {
        if (wanted) tile.lastSeen=now;
        else if (now-tile.lastSeen>600) {
          if (fast && casting(tile)) shaded=true;
          unload(tile);
          changed=true;
        }
        else if (tier>0) remaining-=tile.cost;
        continue;
      }
      if (!wanted || (turning && tier>0 && d>close+8)) continue;
      tile.priority=front || shadow ? 1 : 2;
      // Bring in silhouettes across the view alongside the closest fittings.
      tile.score=tier===0 ? .18*d : tier===1 ? .58*d+4 : d+8;
      queue.push(tile);
    }
    // Tier 0 silhouettes are independent. Fit finer hardware and individual
    // pavers by their decoded cost, retained across evictions.
    if (mobile) {
      fittings.sort((a,b)=>a.score-b.score);
      for (const tile of fittings) {
        if (remaining<tile.cost) {
          if (tile.mesh) {
            if (fast && casting(tile)) shaded=true;
            unload(tile);
            changed=true;
          }
          continue;
        }
        remaining-=tile.cost;
        if (tile.mesh) tile.lastSeen=now;
        else queue.push(tile);
      }
    }
    queue.sort((a,b)=>a.priority-b.priority || a.score-b.score);
    pump();
    if (kept) fetchKept();
    return changed;
  }
  // Film only (main.js keepStreet, film-shots.js). The export sorts the
  // triangles of a tile by their size into three files, and the top of one
  // loose paver is several triangles: its large ones come with the structure,
  // the small ones with the fittings, which a phone has only when they are
  // near and inside its allowance. A court of such pavers with half its files
  // is a field of shards over a dark bed. The film names the files of the one
  // court its camera crosses:
  // - the large tiles among them are fetched at once, wherever the camera is,
  //   and stay;
  // - with `fittings` so are the others, and they count in the allowance of
  //   stream() like any fittings;
  // - on a phone the part of them that is the court (inside(x,y,z)) is drawn
  //   only when every named file is there, see courtLast(). Until then the
  //   ground below shows its own painted paving.
  // keep() without names gives all of it back to the walk's own rules.
  let kept=null, at=null;
  function settle() {
    const whole=!kept || kept.every(tile=>tile.mesh);
    for (const tile of kept ?? [])
      if (tile.mesh && tile.cut!=null) tile.mesh.geometry.setDrawRange(0,whole ? Infinity : tile.cut);
  }
  function fetchKept() {
    // Every scan, whichever way a tile came in: the court follows what is there.
    settle();
    if (!at || quality===undefined) return;
    const now=performance.now();
    for (const tile of kept) {
      if (!tile.kept || tile.mesh || tile.pending || tile.retryAt>now) continue;
      tile.parent.wanted=true;
      // Far from the visitor it is drawn only, like any tile that the view brings.
      tile.d=distance(tile,at.x,at.z);
      // The small pieces come one after the other at the loader's pace for what is
      // not underfoot: six of them unpacked in a row would be seen as a stall.
      load(tile,tile.tier ? 1 : 0).then(added=>{ if (added) dirty=true; },()=>{ tile.retryAt=performance.now()+15000; });
    }
  }
  function keep(names,fittings=false,inside=null) {
    const named=new Set(names ?? []);
    for (const tile of kept ?? []) {
      if (named.has(tile.name)) continue;
      if (tile.mesh && tile.cut!=null) tile.mesh.geometry.setDrawRange(0,Infinity);
      tile.kept=false;
      tile.court=null;
      delete tile.cut;
    }
    kept=named.size ? parents.flatMap(parent=>parent.parts.filter(tile=>named.has(tile.name))) : null;
    for (const tile of kept ?? []) {
      tile.court=mobile ? inside : null;
      tile.kept=tile.tier===0 || fittings;
      // Here already, with its court somewhere in its list: it comes again.
      if (tile.court && tile.mesh && tile.cut===undefined) unload(tile);
      if (tile.kept && !targets.includes(tile)) targets.push(tile);
    }
    settle();
    if (kept) fetchKept();
  }
  // Film only (ahead.js): the addresses of what the walk will ask for around
  // these points of the film's rail, the named files first, then in the order
  // of the points: the tiles and fittings inside the rings of update().
  function along(points,names=[]) {
    const named=new Set(names), found=[];
    for (const parent of parents) for (const tile of parent.parts) {
      if (tile.mesh || tile.pending || tile.tier===2) continue;
      const order=named.has(tile.name) ? -1 : points.findIndex(p=>distance(tile,p.x,p.z)<=initial[tile.tier]);
      if (order>=0 || named.has(tile.name)) found.push({url:tile.url,order});
    }
    return found.sort((a,b)=>a.order-b.order).map(row=>row.url);
  }

  // For a film that has all of its way ready before it begins: the names of the
  // files whose surfaces and fittings come this near to these points.
  const names=points=>parents.flatMap(parent=>parent.parts.filter(tile=>!tile.far && tile.tier<2 &&
    points.some(p=>distance(tile,p.x,p.z)<=initial[tile.tier])).map(tile=>tile.name));

  // For the film: the mesh of a file by its name, once it is there.
  const mesh=name=>{
    for (const tile of resident) if (tile.name===name) return tile.mesh;
    return null;
  };
  return {update, stream, reflect, keep, along, names, mesh, awaited, small, shaded:()=>shaded, ...collisions(nearby)};
}
