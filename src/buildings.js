import { spanOf } from './far-view.js'
import { looks, peeked } from './next-view.js'
import * as T from 'three';
import { registerAtlas } from './atlas-uv.js';
import { paverEdges, paverWear } from './paver-edges.js';
import { json, roomFile, unpack, unpackMesh, promote, promoteMesh, geometry as decode, finishMap, inView, staticUpload, refine } from './assets.js';
import { mobile } from './device.js';
import { features } from './features.js';
import { note } from './frame-notes.js';
import { gate, part } from './arrival.js';
import { beside } from './beside.js';
import { keeps, shelve, unshelve, shelved, lanes } from './film-shelf.js';
import { createCrossing } from './crossing.js';
import { projects, sunSlices } from './props.js';
import { levels } from './lod.js';
import { behindCrest, shadesNobody } from './shore-crest.js';
import { separatePanels, setAside } from './glazing.js';
import { buildingWater } from './building-water.js';
import openGlazing from './open-glazing.json' with {type:'json'};
import roomCodes from './rooms.json' with {type:'json'};
import windowFinishes from './window-finishes.json' with {type:'json'};
import { offer, standIn } from './kinds.js';
import { lightVersion } from './light-version.js';

const finishes = './finishes/';
const structures = './buildings/';
// A shell of which corners moved after the bake names its own coordinates in the light (atlas-source.js): the wall above the porch
// of Irving K. Barber (t/wall.py). To be taken out with the next bake, which knows the new corners.
const ownLight = lightVersion===5 ? {VBL10080:{name:'wall',files:8}} : {};
// Houses whose windows were moved after the bake (fix/halls): their pages still hold the shade of the old ones. To be taken out with the next bake.
const staleLight = lightVersion===5 ? new Set(['TPR2','TPR3','TPR6']) : new Set();
// Walking always takes priority over optional facade upgrades.
const mobileTriangles = 180000, entranceRadius = 34;
const mobileFacadeRadius = 68;
function facadeBudget() {
  if (!mobile || !levels) return mobileTriangles;
  // Keep the default near 240k. Even at full range a dense block should
  // not make every facade resident, or displace the entrance geometry.
  const metres=levels.facade;
  return Math.round(metres<=mobileFacadeRadius
    ? T.MathUtils.mapLinear(metres,entranceRadius,mobileFacadeRadius,mobileTriangles,240000)
    : T.MathUtils.mapLinear(metres,mobileFacadeRadius,300,240000,600000));
}
const skylineRadius = 275, skylineGrace = 1600, mobilePacketBytes = 8*1024*1024;

function scans(name, renderer) {
  return Promise.all([0,1,2,3].map(i=>finishMap(renderer,name+i)));
}

// Masonry and granite scans have matching 256 px previews and matching
// full-resolution scans. Share one texture unit without coupling downloads:
// either material can upgrade independently when first seen close up.
function pairedScans(a,b) {
  const maps=[a,b], uniform={value:null};
  function upload(changed) {
    const size=Math.max(a.image.width,b.image.width);
    const replace=uniform.value?.image.width!==size;
    if (replace) {
      uniform.value?.dispose();
      const tex=new T.DataArrayTexture(new Uint8Array(8*size*size),size,size,2);
      tex.colorSpace=a.colorSpace;
      tex.wrapS=tex.wrapT=T.RepeatWrapping;
      tex.minFilter=T.LinearMipmapLinearFilter;
      tex.magFilter=T.LinearFilter;
      tex.generateMipmaps=true;
      tex.anisotropy=a.anisotropy;
      uniform.value=tex;
    }
    const tex=uniform.value;
    const canvas=document.createElement('canvas');
    canvas.width=canvas.height=size;
    const ctx=canvas.getContext('2d',{willReadFrequently:true});
    ctx.setTransform(1,0,0,-1,0,size);
    for (let i=0;i<2;i++) {
      if (!replace && changed!==i) continue;
      // Match TextureLoader's Y flip. A pending preview is temporarily
      // enlarged to the common array size, then replaced at native size.
      ctx.drawImage(maps[i].image,0,0,size,size);
      tex.image.data.set(ctx.getImageData(0,0,size,size).data,i*4*size*size);
      tex.addLayerUpdate(i);
    }
    canvas.width=canvas.height=0;
    tex.needsUpdate=true;
  }
  upload();
  maps.forEach((map,i)=>{
    const original=map.loadOriginal;
    map.loadOriginal=refine(async priority=>{
      await original(priority);
      // At the size of the pair already: read out beside the walk, 16 ms at a time.
      const tex=uniform.value, size=tex.image.width;
      if (size===map.image.width && Math.max(a.image.width,b.image.width)===size) try {
        const done=await beside('scan',{image:await createImageBitmap(map.image),size});
        if (done) return await part('house',()=>{
          if (uniform.value!==tex) return upload(i);
          tex.image.data.set(done,i*4*size*size);
          tex.addLayerUpdate(i);
          tex.needsUpdate=true;
        });
      } catch {}
      upload(i);
    });
  });
  return uniform;
}

// Coordinates stay in metres across the separate wings of a building.
// The fourth byte selects glass, metal, roof, masonry, timber, granite or, in
// 12 and 13, single stones with a rough or a dressed face.
async function facade(renderer, reflection) {
  const [base, normal, means, wear] = await Promise.all([
    scans('base', renderer), scans('normal', renderer), json(finishes + 'scans.json'), paverWear(renderer)
  ]);
  const paired=pairedScans(normal[1],normal[3]);
  // Leave one more sampler free for reflections and the PCF depth texture
  // in the shared TSL material.
  const colors=pairedScans(base[1],base[3]);
  const material = new T.MeshStandardMaterial({ side:T.DoubleSide, roughness:.79 });
  material.userData.atlasLight = true;
  material.userData.wallFoot = true;
  // What the wall material of gpu-architecture.js is made of.
  material.inputs = () => ({
    paverWear:{value:wear}, pairedColors:colors,
    albedoScans:{value:base}, detailScans:{value:[normal[0],normal[2]]}, pairedScans:paired,
    averages:{value:means.map(c => new T.Vector3(...c))},
    evening:reflection.evening, nightMode:reflection.night ?? {value:0},
  });
  return material;
}

// The export preserves split normals and triangle pairs. Only mark complete,
// free-standing rectangular panes. Leave glass rails, fanlights, roofs and
// curtain walls spanning several storeys alone. A room keeps its light as
// tiles stream in and out. No extra GPU attribute or texture is required.
export function markWindows(g, origin, count=g.index.count) {
  const ids = g.index.array, {position,finish,normal} = g.attributes;
  const p = position.array, f = finish.array;
  const uses = new Uint8Array(position.count);
  for (let i=0;i<count;i++) uses[ids[i]]++;
  for (let i=0;i+5<count;i+=3) {
    const a=ids[i], b=ids[i+1], c=ids[i+2], d=ids[i+5];
    if (f[4*a+3]!==1 || ids[i+3]!==a || ids[i+4]!==c ||
        uses[a]!==2 || uses[c]!==2 || uses[b]!==1 || uses[d]!==1 || normal.array[3*a+1]!==0) continue;
    const h = p[3*c+1]-p[3*a+1];
    // Koerner's reading rooms have 4.55 m lights behind the fritted screen.
    // Allow these taller single-storey panes at night, leaving dusk unchanged.
    if (Math.abs(h)<1.14 || Math.abs(h)>4.62) continue;
    const tall = Math.abs(h)>4.5;
    const near = p[3*b+1]===p[3*a+1] ? d : b, far = near===b ? d : b;
    if (p[3*a]!==p[3*near] || p[3*a+2]!==p[3*near+2] || p[3*near+1]!==p[3*c+1] ||
        p[3*c]!==p[3*far] || p[3*c+2]!==p[3*far+2] || p[3*far+1]!==p[3*a+1]) continue;
    const width2 = (p[3*c]-p[3*a])**2+(p[3*c+2]-p[3*a+2])**2;
    if (width2<.42**2 || width2>4.8**2) continue;
    // Group neighbouring panes in the same bay. Seed from absolute metres,
    // independent of draw order, camera position and the current time.
    const x=Math.floor((origin[0]+.5*(p[3*c]+p[3*a]))/4.6);
    const y=Math.floor((origin[1]+.5*(p[3*c+1]+p[3*a+1]))/2.65);
    const z=Math.floor((origin[2]+.5*(p[3*c+2]+p[3*a+2]))/4.6);
    let seed=Math.imul(x,73856093)^Math.imul(y,19349663)^Math.imul(z,83492791);
    seed = Math.imul(seed^(seed>>>16),0x45d9f3b);
    // Dusk keeps its original subset. At night every complete pane has
    // a room, including the tall reading-room lights at Koerner.
    const atDusk = !tall && (seed&3)===0;
    if (tall) seed = Math.imul(seed^(seed>>>15),0x45d9f3b);
    // A low nibble of 1 is an evening pane, 2 is night only. Both use the
    // upper nibble for seven lamp presets and interpolated sill-to-head height.
    const code=(atDusk ? 17 : 18)+32*((seed>>>2)%7);
    f[4*a+3]=f[4*far+3]=code+(h<0 ? 16 : 0);
    f[4*c+3]=f[4*near+3]=code+(h<0 ? 0 : 16);
    i+=3;
  }
}

// Three authored glazing materials were packed as plaster or metal. Keep
// their daytime BRDF, and use the diffuse glass treatment only at night.
const channelGlass = new Map(Object.entries(windowFinishes.channel).map(([code,hex])=>[code,parseInt(hex,16)]));
export function markChannelGlass(g,code) {
  const key = channelGlass.get(code);
  if (!key) return;
  const f = g.attributes.finish.array;
  const ink = new DataView(f.buffer,f.byteOffset,f.byteLength);
  for (let j=0;j<f.length;j+=4) if (ink.getUint32(j)===key) f[j+3] |= 8;
}

// These entrance slabs belong to the shell, not the site export. The
// original material swatches are unique per building on upward faces.
const pavingInk = {
  VBL10066:[0x898c8e00], VBL10080:[0x9a989400], VBL10110:[0x8b8c8d00],
  VBL10148:[0x91897e00,0x69575000,0x6b615a00], VBL10342:[0x8f8f8d00],
  VBL10079:[0x807e7a00], VBL10098:[0x807e7a00], VBL10121:[0x807e7a00],
  VBL10122:[0x807e7a00], VBL10215:[0x807e7a00],
};
function entrancePaving(g, uid) {
  const keys=pavingInk[uid];
  if (!keys) return;
  const f=g.attributes.finish.array;
  const ink=new DataView(f.buffer,f.byteOffset,f.byteLength);
  for(let i=0;i<f.length;i+=4) if (keys.includes(ink.getUint32(i))) f[i+3]=11;
  paverEdges(g);
}

// The brick courses of these houses are modelled: height of one, and the foot of the
// first in the house's own metres. The shader adds the upright joints between them.
// 2: the palest brown of the house is plaster.
const courses = Object.fromEntries(Object.entries(windowFinishes.courses).map(([code,[pitch,foot,kind=1]])=>[code,new T.Vector3(pitch,foot,kind)]));

function meshFor(row, buffer, material, full, siteMaterial) {
  const geometry = decode(buffer);
  const marks = full && row.room?.slice();
  // Separate genuine see-through sheets from simulated rooms at both LODs.
  let opaque = geometry.index.count, counts;
  if (row.panes) {
    counts = row.glazing?.map(group => 3*group[full ? 1 : 2]) ?? [];
    opaque -= counts.reduce((a,b)=>a+b,0);
    if (row.clear) {
      // Ranges are half-open triangle numbers for this exact LOD. Keep
      // Koerner's pre-separated frit sheets ahead of the new clear group.
      const count = separatePanels(geometry,row.clear,opaque,row.ranges?.[full ? 0 : 1],marks || undefined);
      counts.push(count);
      opaque -= count;
    }
  }
  const water=buildingWater(geometry,row,opaque,siteMaterial,marks || undefined);
  if (water) opaque-=water.geometry.attributes.position.count;
  if (row.panes) {
    geometry.addGroup(0,opaque,0);
    let offset = opaque;
    counts.forEach((count,i)=>{
      if (count) geometry.addGroup(offset,count,i+1);
      offset += count;
    });
    material = [material,...row.panes];
  }
  // The exporter retains pane pairs on distant meshes, so the same room
  // stays lit when switching to the proxy or turning on a mobile device.
  markChannelGlass(geometry,row.code);
  markWindows(geometry,row.origin,opaque);
  if (full) entrancePaving(geometry,row.uid);
  // The panes and walls that openRoom takes away once the interior is there.
  if (full && row.room) {
    if (3*row.room.length===geometry.index.count) geometry.userData.shell=setAside(geometry,marks);
    else console.warn('Keeping the windows of',row.code,'closed. The room was made for another shell.');
  }
  geometry.boundingBox = row.box.clone();
  geometry.boundingSphere = row.box.getBoundingSphere(new T.Sphere());
  staticUpload(geometry);
  const mesh = new T.Mesh(geometry, material);
  if (mobile) {
    mesh.layers.enable(2);
    mesh.intersectsFrustum=row.intersects;
  }
  mesh.name = row.code;
  if (courses[row.code]) mesh.userData.course = courses[row.code];
  mesh.position.fromArray(row.origin);
  mesh.castShadow = mesh.receiveShadow = true;
  if (water) {
    // Keep the pool hidden while the parent becomes a shadow-only proxy.
    water.layers=mesh.layers;
    mesh.add(water);
  }
  if (row.panes) {
    // The depth pass otherwise turns the entire greenhouse roof opaque.
    // Only the frames and solids should shadow the benches and plants.
    let visible;
    mesh.onBeforeShadow = ()=>{
      visible=geometry.drawRange.count;
      const [start,kept,all]=geometry.userData.casting ?? [0,opaque,opaque];
      geometry.setDrawRange(start,visible===geometry.userData.shell ? kept : all);
    };
    mesh.onAfterShadow = ()=>geometry.setDrawRange(0,visible);
  }
  mesh.matrixAutoUpdate = false;
  mesh.updateMatrix();
  return mesh;
}

// A single facade can occupy over 20 MiB. On iOS keep only triangles
// eligible for the walking patch after the render buffers are uploaded.
// Count first to avoid a second large scratch array. Local coordinates are
// already Float32, so the world-space additions retain their original precision.
const minStepArea=.008;
function stairPositions(mesh) {
  const {index,attributes:{position,normal}}=mesh.geometry;
  const {x:ox,z:oz}=mesh.position;
  function collect(out) {
    let size=0;
    for (let i=0;i<index.count;i+=3) {
      const a=index.array[i], b=index.array[i+1], c=index.array[i+2];
      if (normal.getY(a)<.65) continue;
      const ax=position.getX(a)+ox,bx=position.getX(b)+ox,cx=position.getX(c)+ox;
      const az=position.getZ(a)+oz,bz=position.getZ(b)+oz,cz=position.getZ(c)+oz;
      if (Math.abs((bx-ax)*(cz-az)-(bz-az)*(cx-ax))<minStepArea) continue;
      if (out) for (let j=0;j<3;j++) {
        const k=index.array[i+j]*3;
        for (let t=0;t<3;t++) out[size+3*j+t]=position.array[k+t];
      }
      size+=9;
    }
    return size;
  }
  const positions=new Float32Array(collect());
  collect(positions);
  return new T.BufferAttribute(positions,3);
}

// Some entrance stairs and plazas belong to the building bank. Keep a
// small patch of upward-facing triangles around the walker's current feet,
// those within four metres of their height.
function stairPatch(rows,x,z,level) {
  const patch = [];
  for (const {mesh,world,full,treads} of rows) {
    if (!mesh || !full || x<world.min.x-3 || x>world.max.x+3 || z<world.min.z-3 || z>world.max.z+3) continue;
    const {index,attributes} = mesh.geometry;
    const position=treads??attributes.position, count=treads?treads.count:index.count;
    const ox=mesh.position.x, oy=mesh.position.y, oz=mesh.position.z;
    for (let i=0;i<count;i+=3) {
      const a=treads?i:index.array[i], b=treads?i+1:index.array[i+1], c=treads?i+2:index.array[i+2];
      if ((!treads && attributes.normal.getY(a)<.65) || Math.abs(position.getY(a)+oy-level)>4) continue;
      const ax=position.getX(a)+ox,bx=position.getX(b)+ox,cx=position.getX(c)+ox;
      if (Math.min(ax,bx,cx)>x+3 || Math.max(ax,bx,cx)<x-3) continue;
      const az=position.getZ(a)+oz,bz=position.getZ(b)+oz,cz=position.getZ(c)+oz;
      if (Math.min(az,bz,cz)>z+3 || Math.max(az,bz,cz)<z-3) continue;
      const det=(bx-ax)*(cz-az)-(bz-az)*(cx-ax);
      if (Math.abs(det)<minStepArea) continue;
      const ay=position.getY(a)+oy;
      patch.push([ax,az,ay,bx-ax,bz-az,position.getY(b)+oy-ay,cx-ax,cz-az,position.getY(c)+oy-ay,det]);
    }
  }
  return {x,z,level,patch};
}

const shellLayout={position:'f32x3',finish:'u8x4n',normal:'i8x3n'};

export async function createBuildings(scene, renderer, reflection, camera) {
  const [rows, material, walls, blocks] = await Promise.all([
    json(structures+'index.json?v=level5'), facade(renderer,reflection), json(finishes+'walls.json'),
    json(structures+'horizon/index.json?v=level5'),
  ]);
  // Houses of the outer map wear the same skin and some of their own, lit per
  // vertex. The clone is made before irradiance.js binds the original, or it
  // would get its light twice.
  const outerMaterial=material.clone();
  outerMaterial.inputs=material.inputs;
  outerMaterial.userData={vertexLight:true,outer:true};
  if (reflection.walls) reflection.wallRows=rows;
  // A single decompressed packet can exceed 5 MiB. Keep outstanding
  // transfers shared independently of the completed packet cache.
  const cache=new Map(), transfers=new Map();
  let cacheBytes=0;
  // The far versions of tools/lod/buildings.mjs. Give the two tables above and
  // the packets a new name together: the table holds the places in the packets.
  const horizon=key=>structures+'horizon/'+key+'.bin?v=level5';
  const shell=row=>structures+row.uid+'.bin?v=level5';
  const windows=row=>roomCodes[row.code]===row.uid ? roomFile(row.code.toLowerCase()+'/shell.bin') : null;
  async function silhouette(row,priority) {
    const [key,start,end]=blocks[row.uid];
    const hit=cache.get(key);
    if (hit) {
      cache.delete(key);
      cache.set(key,hit);
      return hit.slice(start,end);
    }
    let pending=transfers.get(key);
    if (!pending) {
      pending=unpack(horizon(key),priority)
        .then(buffer=>{
          cache.set(key,buffer);
          cacheBytes+=buffer.byteLength;
          while (cache.size>(mobile ? 4 : 24) || (mobile && cacheBytes>mobilePacketBytes)) {
            const oldest=cache.keys().next().value;
            cacheBytes-=cache.get(oldest).byteLength;
            cache.delete(oldest);
          }
          return buffer;
        }).finally(()=>transfers.delete(key));
      transfers.set(key,pending);
    } else promote(horizon(key),priority);
    return (await pending).slice(start,end);
  }
  // A building casts into a cascade when its box, swept down the light to
  // the ground, meets the part of the view that samples it. A fixed triangle
  // budget dropped the very building in front of a low sun, depending on
  // where the walker stood and looked.
  const light=features.shadows && scene.children.find(o=>o.isSunLight), sun=light?.shadow;
  const near=sun?.getFrustum(0), far=sun?.getFrustum(1);
  const slices=sun && sunSlices(sun), above=new T.Frustum();
  function shades(row,slice,view) {
    const {min,max}=row.world, dir=light.position;
    // The ground can fall away from the foot of the building, so follow the
    // shadow three metres below its base or the walker's feet.
    const low=Math.min(min.y,view.position.y-1.7)-3;
    return projects(row.world,slice.planes,dir,(max.y-low)/Math.max(.1,dir.y));
  }
  if (sun) {
    const fitCascades=sun.updateMatrices;
    sun.updateMatrices=function(source,view) {
      fitCascades.call(this,source,view);
      if (!view) return;
      slices.fit(view);
      const dir=source.position, camera=this.getCamera(0);
      const ceiling=dir.dot(camera.position)-camera.near, distant=this.getCamera(1).layers.isEnabled(0);
      let lift=0;
      for (const row of rows) {
        // On a phone the far version throws the shadow of a near facade, and
        // some of its faces lie a hand before the wall they stand for. Moved
        // down the light its shadow falls where it fell, but not on that wall.
        // Not while one still sees it go, see crossing.js.
        if (row.shadowMesh && !crossing.has(row.shadowMesh)) {
          row.shadowMesh.position.fromArray(row.origin).addScaledVector(dir,-.3);
          row.shadowMesh.updateMatrix();
          row.shadowMesh.updateMatrixWorld();
        }
        row.casting=row.mesh ? shades(row,slices.close,view)+2*(distant && shades(row,slices.far,view)) : 0;
        if (!row.casting) continue;
        const {min,max}=row.world;
        lift=Math.max(lift,dir.x*(dir.x>0?max.x:min.x)+dir.y*max.y+dir.z*(dir.z>0?max.z:min.z)-ceiling);
      }
      // SunLight starts one shadow range up the light. At sunset a tower
      // beyond that still shades the view, so start above its roof.
      if (!lift) return;
      for (let i=0;i<2;i++) {
        const cascade=this.getCamera(i);
        cascade.position.addScaledVector(dir,lift+1);
        cascade.far+=lift+1;
        cascade.updateProjectionMatrix();
        cascade.updateMatrixWorld();
        // Phones keep culling trees and fittings against the lower box.
        this._updateMatrix(cascade,this.getMatrix(i),mobile ? above : this.getFrustum(i),this.getViewport(i));
      }
    };
  }
  const panes = new Map();
  for (const row of rows) {
    row.box = new T.Box3(new T.Vector3().fromArray(row.bounds),new T.Vector3().fromArray(row.bounds,3));
    row.world = row.box.clone().translate(new T.Vector3(...row.origin));
    if (mobile) row.intersects=frustum=>{
      // The sun has already chosen. Cull the main view and each mirror
      // against the same tight world bounds independently of one another.
      if (sun && frustum===near) return !!(row.casting&1);
      if (sun && frustum===far) return !!(row.casting&2);
      return frustum.intersectsBox(row.world);
    };
    // Limit each swatch to its surveyed building. Several opaque spandrels
    // share the exact colour of the laminated stair guards elsewhere.
    const clear = openGlazing[row.code];
    if (row.glazing || clear) {
      const opacities = row.glazing?.map(([opacity])=>opacity) ?? [];
      if (clear) {
        row.clear = new Set(clear.colours.map(hex=>parseInt(hex,16)));
        row.ranges = clear.ranges && [clear.ranges[0],row.farPanes ?? clear.ranges[1]];
        opacities.push(clear.opacity);
      }
      row.panes = opacities.map(opacity=>{
        if (panes.has(opacity)) return panes.get(opacity);
        const pane = material.clone();
        pane.inputs = material.inputs;
        pane.transparent = true;
        pane.depthWrite = false;
        pane.opacity = opacity;
        panes.set(opacity,pane);
        return pane;
      });
    }
    const chart = walls.faces[row.uid];
    if (chart || courses[row.code]) {
      // Only the chart transforms and the brick courses vary by building. Share the
      // shader and textures, and keep the proxy mesh on the campus field at long range.
      row.lit = material.clone();
      row.lit.inputs = material.inputs;
      row.lit.userData.barber = row.code==='IBLC';
      row.lit.userData.course = courses[row.code];
      if (chart) row.lit.userData.facadeLight = chart.map(rect=>new T.Vector4(...rect));
    }
  }
  const seen=mobile ? {also:2} : {};
  offer('facade',kind=>{
    const layout=kind==='paver' ? {...shellLayout,paverEdge:'u16x4'} : shellLayout;
    const list=[standIn('Facade '+kind,material,layout,{casts:true,lit:true,...seen})];
    // The silhouette that throws the shadow of a full facade, see place().
    if (mobile && features.shadows && kind!=='paver') list.push(standIn('Facade shadow',material,layout,{casts:true,receives:false,layer:1}));
    // The largest houses (the library, more corners than atlas-uv.js gives light to on a phone) stay without its coordinates and
    // need shaders of their own. They were made in the walk: 1.5 s on an iPhone at the first visit.
    if (mobile) for (const [name,m] of [['Facade bare '+kind,material],...(kind==='paver' ? [] : [...panes]).map(([opacity,pane])=>['Pane bare '+opacity,pane])]) {
      const bare=standIn(name,m,layout,{casts:true,...seen});
      bare.userData.bare=true;
      list.push(bare);
    }
    return list;
  });
  // They share one shader, but three.js writes its text for each material.
  offer('pane',()=>[...panes].map(([opacity,pane])=>standIn('Pane '+opacity,pane,shellLayout,{casts:true,lit:true,...seen})));
  offer('outer-house',()=>[standIn('Outer house',outerMaterial,{position:'f32x3',normal:'i8x4n',finish:'u8x4n',bakedLight:'u8x4n'},{casts:true})]);
  const crossing = await createCrossing(scene);
  function disposeMesh(mesh) {
    crossing.end(mesh);
    scene.remove(mesh);
    const drop=()=>mesh.traverse(part=>{
      part.geometry.dispose();
      part.dispose();
    });
    // The near and the far version of a house may be wanted again, see film-shelf.js.
    if (keeps() && mesh.userData.version) shelve(mesh.userData.version,mesh,drop,mesh);
    else drop();
  }
  const versionOf=(row,full)=>'house/'+row.uid+(full ? '/near' : '/far');
  function remove(row) {
    if (row.shadowMesh) {
      disposeMesh(row.shadowMesh);
      row.shadowMesh=null;
    }
    if (row.mesh) {
      disposeMesh(row.mesh);
      row.mesh = null;
      row.treads = null;
    }
  }
  let stairs, dirty=false, running=0;
  const wanted=[];
  function visible(view,row) {
    const {min,max}=row.world;
    return inView(view,min.x,min.z,max.x,max.z,18);
  }
  function selectMobile(view,now,turning,initial=false,jump=false) {
    let left=facadeBudget();
    const radius=levels?.facade ?? mobileFacadeRadius;
    const candidates=[];
    for (const row of wanted) {
      row.front=visible(view,row);
      row.fullTarget=row.d<entranceRadius;
      if (row.fullTarget) {
        // Keep stair collision available even behind the eye.
        left-=row.triangles;
        continue;
      }
      const resident=row.mesh && row.full;
      // Keep the existing skyline mesh instead of upgrading distant walls
      // during each turn. Leave the resident shell a short exit margin.
      if (!features.facades || row.d>radius*(row.reach ?? 1)+(resident ? 15 : 0)) continue;
      if (row.front) {
        row.lastSeen=now;
        if (turning) row.visibleSince=null;
        else row.visibleSince??=now;
        if (!initial && !resident && (turning || now-row.visibleSince<240)) continue;
      } else {
        row.visibleSince=null;
        if (initial || !resident || now-row.lastSeen>850) continue;
      }
      candidates.push(row);
    }
    // Spend spare capacity on the last view only after the visible rows.
    // A stable order keeps the same selection as individual downloads land.
    candidates.sort((a,b)=>b.front-a.front || a.d-b.d);
    for (const row of candidates) {
      if (row.triangles>left) continue;
      row.fullTarget=true;
      left-=row.triangles;
    }
    // A quick look away should reuse the skyline. At a new destination,
    // release hidden proxies before decoding the next set. Never touch a
    // pending replacement, an entrance, or a full shell (handled above).
    for (const row of wanted) {
      if (row.front || row.d<=skylineRadius || row.shades && !jump) {
        row.hiddenSince=null;
        continue;
      }
      if (jump) row.hiddenSince=now-skylineGrace;
      row.hiddenSince??=now;
      if (!row.mesh || row.pending || row.full || row.fullTarget || now-row.hiddenSince<skylineGrace) continue;
      remove(row);
      dirty=true;
    }
  }
  async function fullBuffer(row,priority) {
    const [buffer,marks]=await Promise.all([
      unpackMesh(shell(row),priority),
      windows(row) && !row.room
        ? unpack(windows(row),priority).catch(error=>{
          console.warn('Keeping the windows of',row.code,'closed',error);
        }) : null,
    ]);
    if (marks) row.room=new Uint8Array(marks);
    return buffer;
  }
  async function fetchRow(row,full,priority) {
    if (row.mesh && row.full===full) return;
    if (row.pending) {
      // The view asked for it, and now the area around the visitor waits for
      // it: from the back of the line to the front. The next request for the
      // area begins only when this one ends.
      promoteMesh(shell(row),priority);
      for (const url of [windows(row),horizon(blocks[row.uid][0])]) promote(url,priority);
      await row.pending;
      if (!row.wanted || row.mesh && row.full===row.fullTarget) return;
    }
    if (!row.wanted || (full && !row.fullTarget)) return;
    // Downgrading restores the exact mesh that cast the shadows. Its
    // window groups, packed positions and material bindings are still live.
    if (!full && row.shadowMesh && !row.fullTarget) {
      const proxy=row.shadowMesh, old=row.mesh;
      crossing.end(old);
      row.shadowMesh=row.mesh=row.treads=null;
      proxy.position.fromArray(row.origin);
      proxy.updateMatrix();
      proxy.layers.set(0);
      proxy.layers.enable(2);
      proxy.castShadow=proxy.receiveShadow=true;
      proxy.name=row.code;
      row.mesh=proxy;
      row.full=false;
      crossing.begin(old,proxy,row.world,()=>disposeMesh(old));
      stairs=null;
      dirty=true;
      return;
    }
    const useProxy=mobile && features.shadows && full && row.triangles>5000 && row.proxy<row.triangles;
    if (shelved(versionOf(row,full))) return place(unshelve(versionOf(row,full)),null,true);
    const task=full ? fullBuffer(row,priority) : silhouette(row,priority);
    const extra=useProxy && !row.mesh ? silhouette(row,priority).catch(error=>{
      // Missing shadow data should not prevent walking into the building.
      console.warn('Could not load the building shadow proxy',row.code,error);
    }) : null;
    row.pending=Promise.all([task,extra]).then(([buffer,shadowBuffer])=>{
      const stale=()=>!row.wanted || full&&!row.fullTarget || !full&&row.mesh&&row.fullTarget;
      if (stale()) return;
      const since=performance.now();
      const mesh=meshFor(row,buffer,full && row.lit ? row.lit : material,full,reflection.siteMaterial);
      note('house',since);
      // With ?fast=1 the building changes once the shaders of the new mesh are
      // there, see arrival.js. Until then it stands as it stood.
      const shaders=gate(mesh,{lit:full});
      if (shaders) return shaders.then(()=>{
        if (stale()) mesh.geometry.dispose();
        else place(mesh,shadowBuffer);
      });
      place(mesh,shadowBuffer);
    }).finally(()=>{row.pending=null;});
    function place(mesh,shadowBuffer,again=false) {
      const since=performance.now(), old=row.mesh;
      mesh.userData.version=versionOf(row,full);
      if (again) mesh.visible=true;
      if (old) crossing.end(old);
      row.mesh=row.treads=null;
      let proxy=useProxy ? old : null; // Keep the existing silhouette on the GPU.
      if (!proxy && shadowBuffer) {
        proxy=meshFor(row,shadowBuffer,material,false,reflection.siteMaterial);
        scene.add(proxy);
      }
      remove(row);
      const shadowOnly=()=>{
        proxy.layers.set(1);
        proxy.name=row.code+' shadow';
        proxy.receiveShadow=false;
        // The sun's map once more, now that it may be moved down the light.
        dirty=true;
      };
      if (proxy) {
        if (!old) shadowOnly();
        row.shadowMesh=proxy;
        mesh.castShadow=false;
      }
      if (full) {
        if (mobile) row.treads=stairPositions(mesh);
        // A UV seam may need the original arrays after upload. Repeat
        // the same panel sorting and paving tags only for that operation.
        // Not for the houses with modelled courses: their pages are greener than
        // the light behind them, and a wall of which one page was there and the
        // next was not stood in two bricks with a hard line between them.
        if (!courses[row.code] && !staleLight.has(row.code) && !row.fresh && !again) registerAtlas(mesh,'buildings/'+row.uid,{
          light:ownLight[row.uid],
          restore:async()=>meshFor(row,await fullBuffer(row,2),row.lit??material,true,reflection.siteMaterial).geometry
        });
      }
      row.mesh=mesh;
      row.full=full;
      scene.add(mesh);
      if (old) crossing.begin(old,mesh,row.world,proxy ? shadowOnly : ()=>disposeMesh(old));
      stairs=null;
      dirty=true;
      note('house',since);
    }
    return row.pending;
  }
  const lens = {position:null, rotation:{y:0}, projectionMatrix:camera.projectionMatrix};
  let ahead=[];
  return {
    outerMaterial,
    // For the film: the detailed shell of a house, once it is there.
    shell(uid) {
      const row=rows.find(r=>r.uid===uid);
      return row?.full ? row.mesh : null;
    },
    step(x,z,base,previous) {
      const level = previous ?? base;
      if (level == null) return;
      // An arrival asks at the same spot for a deck and for the ground far
      // below it.
      if (!stairs || Math.abs(stairs.x-x)>2.95 || Math.abs(stairs.z-z)>2.95 || Math.abs(stairs.level-level)>3)
        stairs=stairPatch(rows,x,z,level);
      let result = base ?? -Infinity;
      for (const [ax,az,ay,u,v,h,s,t,k,det] of stairs.patch) {
        const p=((x-ax)*t-(z-az)*s)/det, q=((z-az)*u-(x-ax)*v)/det;
        if (p<0 || q<0 || p+q>1) continue;
        const y=ay+p*h+q*k;
        // Never offer a rise that walk.js refuses. It would hold the visitor
        // in place, since every point nearby returns the same ledge.
        if (y>result && y<level+.36 && y>=level-.55) result=y;
      }
      if (Number.isFinite(result)) return result;
    },
    // Take the painted windows off a detailed shell, or put them back.
    // Returns whether the shell now shows the room behind it.
    // On a phone, shade casts the sun's shadows meanwhile instead of the
    // coarse shell, whose windows are walls.
    openRoom(uid,open,shade) {
      const row=rows.find(r=>r.uid===uid);
      const g=row?.full && row.mesh?.geometry, kept=g && g.userData.shell;
      if (row?.shadowMesh) row.shadowMesh.castShadow=!(kept && open && shade);
      if (!kept) return false;
      if (shade) shade.intersectsFrustum=row.intersects;
      g.setDrawRange(0,open ? kept : g.userData.dry ?? Infinity);
      return open;
    },
    // Film only: points the camera comes to next. Houses there count as near.
    aim(points) { ahead=points ?? []; },
    async update(position, high) {
      const immediate=[];
      const radius=levels?.facade ?? (high ? 300 : 155);
      const jump=mobile && lens.position && Math.hypot(position.x-lens.position.x,position.z-lens.position.z)>=24;
      lens.position=position;
      lens.rotation.y=position.yaw;
      wanted.length=0;
      for (const row of rows) {
        const { min, max } = row.world;
        const away=p=>Math.hypot(Math.max(0,min.x-p.x,p.x-max.x),Math.max(0,min.z-p.z,p.z-max.z));
        const d = row.d = ahead.reduce((least,p)=>Math.min(least,away(p)),away(position));
        row.wanted=d <= spanOf(high,780,590) + (row.mesh ? 60 : 0);
        if (!row.wanted) {
          if (row.mesh) {remove(row); stairs=null; dirty=true;}
          continue;
        }
        // iOS selects again on each turn. Only desktop decides here, so its
        // preset range cannot restrict a longer mobile facade selection.
        if (!mobile) {
          row.fullTarget=features.facades ? d < radius*(row.reach ?? 1) + (row.full && row.mesh ? 35 : 0)
                                         : d < entranceRadius;
          if (row.mesh && row.full===row.fullTarget) continue;
        }
        wanted.push(row);
      }
      if (mobile || !features.facades) {
        if (mobile) selectMobile(lens,performance.now(),false,true,jump);
        // Release the old destination before decoding the new one. Keep
        // its silhouette visible even when the two walking disks overlap.
        const old=wanted.filter(row=>row.mesh && row.full && !row.fullTarget);
        await Promise.all(old.map(row=>fetchRow(row,false,0)));
      }
      for (const row of wanted) {
        if (row.mesh && row.full===row.fullTarget) continue;
        const d=row.d, front=mobile ? row.front : visible(lens,row);
        // Start iOS on the skyline proxy outside the walkable entrance
        // radius. Upgrade the visible facades after the first frame.
        const full=row.fullTarget && (mobile ? d<entranceRadius : d<76 || (front && d<128));
        if (full || (!row.mesh && (front || d<180))) immediate.push({row,full});
      }
      immediate.sort((a,b)=>a.row.d-b.row.d);
      await Promise.all(immediate.map(({row,full})=>fetchRow(row,full,0)));
    },
    stream(view,distant,turning) {
      const now=performance.now();
      const batch=[];
      // A tower behind the walker can still shade the ground ahead.
      if (sun) slices.fit(view);
      for (const row of wanted) row.shades=sun && row.d>skylineRadius
        && (shades(row,slices.close,view) || shades(row,slices.far,view));
      // Houses behind the crest of the cliff whose shadows fall elsewhere.
      for (const row of rows) if (row.mesh) {
        const {min,max}=row.world, x=(min.x+max.x)/2, z=(min.z+max.z)/2, wide=Math.hypot(max.x-min.x,max.z-min.z)/2;
        row.mesh.visible=!(behindCrest(x,z,max.y,wide) && shadesNobody(x,z,wide));
      }
      if (mobile) selectMobile(view,now,turning);
      const changed=dirty;
      dirty=false;
      let available=facadeBudget();
      for (const row of wanted) {
        const front=mobile ? row.front : visible(view,row);
        const resident=mobile && row.mesh && row.full;
        if (mobile && (resident || row.pending && row.fullTarget)) available-=row.triangles;
        if (row.pending || row.retryAt>now || row.mesh && row.full===row.fullTarget) continue;
        const {min,max}=row.world, next=!front && looks.length>0 && peeked(min.x,min.z,max.x,max.z,18);
        if (!front && !next && row.d>skylineRadius && !resident && !row.shades) continue;
        const full=row.fullTarget && (front || next || row.d<=(mobile ? entranceRadius : 245));
        const priority=resident ? 0 : front ? 1 : 2;
        batch.push({row,full,priority});
      }
      batch.sort((a,b)=>a.priority-b.priority||a.row.d-b.row.d);
      for (const {row,full,priority} of batch) {
        if (running>=(mobile ? 2 : lanes(5))) break;
        // A downgrade still owns its full geometry until the proxy arrives.
        // Count those buffers and in-flight upgrades on every turn.
        if (mobile && full) {
          if (row.d>=entranceRadius && row.triangles>available) continue;
          available-=row.triangles;
        }
        running++;
        fetchRow(row,full,Math.max(1,priority)).catch(error=>{
          row.retryAt=performance.now()+10000;
          console.warn('Could not load the building. Retrying later.',row.code,error);
        }).finally(()=>running--);
      }
      return changed;
    },
  };
}
