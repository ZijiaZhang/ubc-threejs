import * as T from 'three'
import { json, unpack, texture, scan, letGo } from './assets.js'
import { unpackOak } from './oak-codec.js'
import { geometry, plantUsage, sameInstances, staticPlant } from './plant-geometry.js'
import { createLitter } from './oak-floor.js'
import { createRoots } from './oak-roots.js'
import { leafLighting } from './leaf-light.js'
import { curveLowLeaves } from './leaf-curve.js'
import { distantOak } from './oak-distance.js'
import { mobile } from './device.js'
import { features } from './features.js'
import { gpuMode } from './gpu-mode.js'
import { levels as lod } from './lod.js'
import { behindCrest, crest, shadesNobody } from './shore-crest.js'

const source = './trees/red-oak/'
const quality = {
  high: { distance:[0, 58, 142, 282, 780], fade:[0, 5, 10, 18, 22] },
  low:  { distance:[0, 0, 75, 156, 580], fade:[0, 0, 6, 11, 15] },
}
// Preserve the end of the avenue, with a separate tier for trees that
// project to a small part of the phone screen.
const phoneQuality = {
  high: { distance:[0,0,21,48,100,780], fade:[0,0,2,4,9,22] },
  low:  { distance:[0,0,9,26,68,580], fade:[0,0,1,2,7,15] },
}
// Both sun cascades can see most of the avenue. Reuse real branches and
// leaves nearby, then the sun-facing silhouette through the original range.
const shadowQuality = {
  high: { distance:[0,0,8,30,282], fade:[0,0,1,4,18] },
  low:  { distance:[0,0,0,22,156], fade:[0,0,0,3,11] },
}

// All Main Mall trees share the packed geometry. Expand lobed blades by
// the same amount used by the bake, keeping projected crown area stable.
function leafGeometry(g,anchors) {
  const {position,color}=g.attributes
  const p=position.array,c=color.array
  const cells=new Uint8Array(position.count*2)
  if (anchors && anchors.length*4!==p.length) throw Error('Mismatched oak anchors')
  for(let i=0;i<position.count;i+=4) {
    const k=i*3
    const tile=(c[k]+2*c[k+1]+3*c[k+2])%4
    for(let v=i;v<i+4;v++){
      cells[v*2]=tile%2
      cells[v*2+1]=tile>>1
    }
    for(let j=0;j<3;j++){
      const a=k+j,center=.25*(p[a]+p[a+3]+p[a+6]+p[a+9])
      const offset=anchors?anchors[k/4+j]/4096:0
      for(let b=a;b<a+12;b+=3) p[b]=center+(p[b]-center)*1.095+offset
    }
  }
  return g.setAttribute('leafCell',new T.BufferAttribute(cells,2))
}

// Along the avenue the side planes can cut the corners of a tree's
// enclosing box while missing every branch. Build a tighter envelope
// once per shared mesh, before staticPlant releases its CPU arrays.
function oakEnvelope(geometry,leaf) {
  const position=geometry.attributes.position
  const strips=[]
  for(let i=0;i<position.count;i++) {
    const x=position.getX(i), y=position.getY(i), z=position.getZ(i)
    const index=Math.floor((x-geometry.boundingBox.min.x)*8)
    const strip=strips[index]??=new T.Box3()
    // canopyShader blends .21 and .26 m offsets, plus up to .018 m
    // of leaf flutter. Only the centre of the trunk can widen at its foot.
    const pad=!leaf && y<4.3 && x*x+z*z<.65*.65 ? 1.22 : .30
    const lift=.042*(Math.abs(x)+Math.abs(z))+.03
    const {min,max}=strip
    min.set(Math.min(min.x,x-pad),Math.min(min.y,y-lift),Math.min(min.z,z-pad))
    max.set(Math.max(max.x,x+pad),Math.max(max.y,y+lift),Math.max(max.z,z+pad))
  }
  return strips.filter(Boolean)
}

function outsideOak(frustum,strips) {
  // Reject only when every strip lies beyond the SAME plane. A triangle
  // can span multiple strips and cross the view between its vertices.
  planes: for(const {normal:{x,y,z},constant} of frustum.planes) {
    if (constant>=0) continue
    for(const {min,max} of strips) {
      if (constant+x*(x<0?min.x:max.x)+y*(y<0?min.y:max.y)+z*(z<0?min.z:max.z)>=0)
        continue planes
    }
    return true
  }
  return false
}

// The two closest branch densities share the original 35,740 leaves.
// Each threshold has a complementary screen-door fade, also in the sun pass.
function canopyShader(uniforms, leaf, depth) {
  return shader => {
    Object.assign(shader.uniforms,uniforms)
    shader.vertexShader = `
      uniform vec3 walkerEye;
      uniform vec4 boundaries;
      uniform float oakTime;
      varying vec2 oakFade;
    ` + shader.vertexShader.replace('#include <begin_vertex>', `
      #include <begin_vertex>
      vec3 root = instanceMatrix[3].xyz;
      float d = length(walkerEye.xz - root.xz);
      oakFade = vec2(smoothstep(boundaries.x,boundaries.y,d),
                     smoothstep(boundaries.z,boundaries.w,d));
      // Small differences in branch habit, anchored to the planting position.
      // Apply identical deformations across the seams of all mesh sections.
      float phase = dot(root.xz,vec2(.714,1.439));
      float lift = smoothstep(1.8,9.7,position.y);
      ${!leaf ? `
        // Broader bases for the mature avenue trees, tapering into the first fork.
        float stem = (1.-smoothstep(.23,.65,length(position.xz))) * (1.-smoothstep(2.6,4.3,position.y));
        float base = 1.-smoothstep(-.1,1.15,position.y);
        float ridge = sin(5.*atan(position.z,position.x+1e-6)+phase);
        transformed.xz *= 1.+stem*(.34+.10*cos(phase)+base*(.72+.23*ridge));
        ${depth?'':'vColor.rgb *= 1.-.38*base;'}
      ` : ''}
      transformed.xz += vec2(cos(phase),sin(phase*.7))*.21*smoothstep(0.,3.,position.y)*(1.-lift);
      transformed.xz += vec2(sin(position.y*.75+phase), cos(phase*.5))*.26*lift;
      transformed.y += .042*dot(position.xz,vec2(sin(phase),cos(phase))) * (1.-lift);
      ${leaf && !depth ? `
        vec3 p = (instanceMatrix*vec4(position,1.)).xyz;
        float gust = sin(dot(p.xz,vec2(.32,.24))+oakTime*1.53);
        float flicker = sin(p.y*3.1+p.x*1.84+oakTime*3.1);
        float freeTip = 1.-uv.y;
        transformed.xz += vec2(.012,.006)*(gust+.44*flicker)*(.53+lift)*freeTip;
        transformed.y += .005*flicker*freeTip;
      ` : ''}
    `)
    shader.fragmentShader = 'varying vec2 oakFade;\n' + shader.fragmentShader
      .replace('#include <clipping_planes_fragment>', `
        #include <clipping_planes_fragment>
        float mask = fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));
        if (mask >= oakFade.x || mask < oakFade.y) discard;
      `)
    if (!leaf) {
      if (!depth) shader.fragmentShader = shader.fragmentShader.replace('#include <roughnessmap_fragment>', `
        #include <roughnessmap_fragment>
        // Preserve the broader bark fissures and use a second, finer scale
        // for the highlights visible when standing within arm's reach.
        float closeBark = 1.-smoothstep(2.,10.,length(vViewPosition));
        if (closeBark>.001) {
          vec3 pores = texture2D(map,vMapUv*3.19+vec2(.21,.76)).rgb;
          float grain = clamp(dot(pores,vec3(.24,.65,.11))-.19,-.18,.35);
          diffuseColor.rgb *= 1.+grain*.68*closeBark;
          roughnessFactor = clamp(.89-grain*.65*closeBark,.63,.97);
        }
      `)
      return
    }
    shader.vertexShader='attribute vec2 leafCell;\n'+shader.vertexShader.replace('#include <uv_vertex>',`
      #include <uv_vertex>
      vMapUv = .5*(uv + leafCell);
    `)
    shader.fragmentShader = shader.fragmentShader.replace('#include <map_fragment>', depth
      ? 'diffuseColor.a *= texture2D(map,vMapUv,-.35).a;'
      : `
        vec4 leaf=texture2D(map,vMapUv,-.35);
        leaf.rgb /= max(.015,leaf.a);
        diffuseColor *= sRGBTransferEOTF(leaf);
      `)
    if (depth) return
    shader.fragmentShader = leafLighting(shader.fragmentShader,features.plants)
      .replace('#include <lights_fragment_end>', `
        #include <lights_fragment_end>
        reflectedLight.indirectDiffuse *= 1.54;
      `)
  }
}

function oakMaterial(textures, state, leaf, depth, tier) {
  const {bark,relief,foliage}=textures
  const map = leaf ? foliage : bark
  const props = {map, side:T.DoubleSide, alphaTest:leaf ? .38 : 0}
  let m
  if (depth) m=new T.MeshDepthMaterial({...props,depthPacking:T.RGBADepthPacking})
  else if (leaf) {
    // Trace and shade the same side of the thin sheet. The imported vertex
    // normals are biased up to 22 degrees towards the crown exterior.
    m=new T.MeshLambertMaterial({...props,vertexColors:true,normalMap:textures.detail,flatShading:tier>1})
    m.color.setRGB(1.02,1.14,1.01)
  } else {
    m=new T.MeshStandardMaterial({...props,vertexColors:true,roughness:.89,
      normalMap:tier<=1?relief:null,normalScale:new T.Vector2(.85,.85)})
  }
  m.onBeforeCompile=canopyShader(state,leaf,depth)
  m.customProgramCacheKey=()=> 'red-oak-'+(leaf?'canopy':'bark')+(depth?'-shadow':'')
  return m
}

export async function createMallOaks(scene,renderer,camera) {
  // The packed oak archive shares positions between LODs. In the lighter
  // mode retain only the two coarse silhouettes and use leaf colour for
  // transmission, without the vein map or close-range anchor corrections.
  const detailed=features.plants
  const [sites,info,data,anchorData,bark,relief,foliage,detail,crown]=await Promise.all([
    json('./trees/mall.json'),json(source+'oak.json?v=lean'),unpackOak(),
    detailed ? unpack(source+'anchors.bin') : null,
    scan(source+'bark.webp'),detailed ? scan(source+'relief.webp') : null,
    texture(source+'leaf.webp'),detailed ? texture(source+'leaf-detail.webp') : null,
    mobile ? texture('./mobile/trees/red-oak/crown.png') : null,
  ])
  for (const tex of [bark,relief,foliage,detail]) {
    if (!tex) continue
    tex.flipY=false
    const blade=tex===foliage||tex===detail
    tex.wrapS=tex.wrapT=blade?T.ClampToEdgeWrapping:T.RepeatWrapping
    tex.anisotropy=Math.min(blade?8:16,renderer.capabilities.getMaxAnisotropy())
    if (blade) letGo(tex)
  }
  bark.colorSpace=T.SRGBColorSpace
  foliage.premultiplyAlpha=true
  const textures={bark,relief,foliage,detail}
  const radii=new Map()
  const trunks=[]
  const group=new T.Group()
  group.name='Main Mall · Quercus rubra · UE5'
  scene.add(group)
  const time={value:0}
  // Small spatial batches let Three cull offscreen stretches independently,
  // without removing the trees behind the player from mirrors or shadows.
  const batches=new Map()
  const sections=[]
  for (const leaf of [false,true]) {
    const models=leaf?info.foliage:info.branches
    models.forEach((surface,i)=>{
      // The original iOS renderer keeps the 55k branch mesh. Both comparison
      // backends can draw the finer branches already in this archive.
      if (mobile && !gpuMode && !leaf && i===0) return
      const tier=leaf?i+1:i
      if (!detailed && tier<2) return
      const geo=geometry(data,surface)
      // A single invisible level must not pin the whole oak library.
      if (mobile || !detailed) for (const a of [geo.index,...Object.values(geo.attributes)]) {
        if (a.array.buffer===data) a.array=a.array.slice()
      }
      if(leaf) leafGeometry(geo,i===0?new Int16Array(anchorData):null)
      if(leaf && i===0) curveLowLeaves(geo)
      staticPlant(geo)
      const uniforms={walkerEye:{value:camera.position},oakTime:time,boundaries:{value:new T.Vector4()}}
      const material=oakMaterial(textures,uniforms,leaf,false,tier)
      const nearest=detailed ? tier===1 && (leaf||mobile&&!gpuMode) : tier===2
      sections.push({
        leaf,tier,first:nearest ? 0 : tier,last:tier+1,limits:uniforms.boundaries.value,
        strips:mobile ? oakEnvelope(geo,leaf) : null,
        geometry:geo,material,depth:mobile?null:oakMaterial(textures,uniforms,leaf,true,tier),
      })
      if (mobile && tier>=2 && features.shadows) {
        // Reuse the same vertex/index buffers and alpha map. Only the
        // instance transforms and the paired fade thresholds differ.
        const shadow={...uniforms,boundaries:{value:new T.Vector4()}}
        sections.push({
          leaf,tier,first:tier===2 ? 0 : tier-1,last:tier,limits:shadow.boundaries.value,shadowOnly:true,
          geometry:geo,material,depth:oakMaterial(textures,shadow,leaf,true,tier),
        })
      }
    })
  }
  // All mobile tiers have independent storage now. The shared source
  // archive would otherwise overlap the next set of streamed meshes.
  if (mobile) {
    data.transfer?.(0)
    anchorData?.transfer?.(0)
    crown.flipY=false
    crown.premultiplyAlpha=true
    sections.push(distantOak(crown,camera.position,false))
    if (features.shadows) sections.push(distantOak(crown,camera.position,true))
  }
  const oakBounds=new T.Box3(), frustum=new T.Frustum(), clip=new T.Matrix4()
  if (mobile) for (const s of sections) if (!s.card) oakBounds.union(s.geometry.boundingBox)
  function place(roots) {
    for (const [index,height,width,yaw,id] of sites) {
      if (radii.has(index) || index<0 || index*3>=roots.length) throw Error('Duplicate or out-of-range tree index on Main Mall')
      const x=roots[index*3],y=roots[index*3+1],z=roots[index*3+2]
      const v=height/info.height, h=width/info.width
      radii.set(index,.26*h)
      trunks.push({x,y,z,id,radius:.26*h})
      const pose=new T.Matrix4().makeRotationY(yaw).scale(new T.Vector3(h,v,h)).setPosition(x,y,z)
      const brightness=.94+.09*Math.sin(id*1.97)
      const hue=.078*Math.cos(id*4.145)
      const color=new T.Color().setRGB(brightness+hue,brightness,brightness-.76*hue)
      // The phone compacts visible individuals before submitting each LOD.
      // Its separate shadow batches still include off-camera trees.
      const along=.46947*x+.88295*z+36
      const block=mobile ? 0 : Math.floor(along/84)
      if (!batches.has(block)) batches.set(block,{rows:[],levels:[]})
      const bounds=mobile ? oakBounds.clone().applyMatrix4(pose).expandByScalar(1.2) : null
      batches.get(block).rows.push({index,pose,color,x,z,top:y+height,bounds})
    }
    for(const {rows,levels} of batches.values()) {
      for(const s of sections) {
        const m=new T.InstancedMesh(s.geometry,s.material,rows.length)
        if (gpuMode) m.userData.oak={limits:s.limits,eye:camera.position}
        m.name='Red oak '+(s.card?'crown ':s.leaf?'leaves ':'branches ')+s.tier
        if (s.shadowOnly) m.layers.set(1)
        m.castShadow=mobile ? !!s.shadowOnly : s.tier<3
        m.receiveShadow=!s.shadowOnly
        m.visible=false
        if (s.depth) m.customDepthMaterial=s.depth
        m.instanceMatrix.setUsage(plantUsage)
        if (!s.shadowOnly) {
          m.instanceColor=new T.InstancedBufferAttribute(new Float32Array(3*rows.length),3)
          m.instanceColor.setUsage(plantUsage)
        }
        levels.push({m,s,active:[]})
        group.add(m)
      }
    }
  }
  const last=new T.Vector3(Infinity,0,0)
  const localClip=new T.Matrix4()
  const previousClip=new T.Matrix4()
  const sourceID=row=>row.index
  let wasHigh, lastDetail, skyline
  function update(position,high) {
    time.value=performance.now()*.001
    const moved=wasHigh!==high || lastDetail!==lod || skyline!==crest.version || last.distanceToSquared(position)>=(mobile ? .16 : 1)
    if (mobile) {
      camera.updateMatrixWorld()
      clip.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse)
      if (!moved && previousClip.equals(clip)) return false
      previousClip.copy(clip)
      frustum.setFromProjectionMatrix(clip,camera.coordinateSystem,camera.reversedDepth)
    } else if (!moved) return false
    wasHigh=high
    lastDetail=lod
    skyline=crest.version
    if (moved) last.copy(position)
    for(const s of sections) {
      const profiles=s.shadowOnly ? shadowQuality : mobile ? phoneQuality : quality
      const {distance,fade}=lod && !s.shadowOnly ? lod.oakProfile : high?profiles.high:profiles.low
      const a=s.first,b=s.last
      const start=distance[a], end=distance[b]
      s.limits.set(start===0?-2:start-fade[a],start===0?-1:start+fade[a],end-fade[b],end+fade[b])
    }
    for(const {rows,levels} of batches.values()) {
      for(const row of rows) {
        if (moved) {
          row.dist=Math.hypot(row.x-position.x,row.z-position.z)
          row.hidden=behindCrest(row.x,row.z,row.top,9) && shadesNobody(row.x,row.z,9)
        }
        if (mobile) {
          row.visible=frustum.intersectsBox(row.bounds)
          row.tested=false
        }
      }
      for(const {m,s,active} of levels) {
        if (!moved && (s.shadowOnly || s.card)) continue
        active.length=0
        if ((high||gpuMode||s.tier>0) && s.limits.w>0) for(const row of rows) {
          if (row.hidden || mobile && !s.shadowOnly && !s.card && !row.visible) continue
          const margin=mobile ? .45 : 1.5
          if (row.dist<s.limits.x-margin||row.dist>s.limits.w+margin) continue
          if (s.strips) {
            if (!row.tested) {
              row.local??=new T.Frustum()
              row.local.setFromProjectionMatrix(localClip.multiplyMatrices(clip,row.pose),camera.coordinateSystem,camera.reversedDepth)
              row.tested=true
            }
            if (outsideOak(row.local,s.strips)) continue
          }
          active.push(row)
        }
        m.visible=(m.count=active.length)>0
        if (!m.visible || sameInstances(m,active,sourceID)) continue
        for(let i=0;i<m.count;i++) {
          m.setMatrixAt(i,active[i].pose)
          if (m.instanceColor) m.setColorAt(i,active[i].color)
        }
        for(const attr of [m.instanceMatrix,m.instanceColor]) if(attr) {
          attr.clearUpdateRanges()
          attr.addUpdateRange(0,m.count*attr.itemSize)
          attr.needsUpdate=true
        }
        m.computeBoundingSphere()
        m.boundingSphere.radius+=1
      }
    }
    return moved
  }
  const scatter=detailed && createLitter(scene,foliage,trunks)
  const roots=detailed && createRoots(scene,bark,relief,trunks)
  function floor(position,sample) {
    if (!detailed) return
    const changed=roots(position,sample)
    scatter(position,sample)
    return changed
  }
  function prepareBark(point) {
    if (detailed && trunks.some(t=>Math.hypot(point.x-t.x,point.z-t.z)<36))
      return Promise.all([bark.loadOriginal(),relief.loadOriginal()])
  }
  return {place,update,radii,group,trunks,floor,prepareBark}
}
