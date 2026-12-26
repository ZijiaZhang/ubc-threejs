// The page's own ground, props and building collision code on the files in
// public/, for Node tools. Only materials and animated effects are replaced;
// the replacements happen in memory while the modules load.
import { readFileSync } from 'node:fs';
import { registerHooks } from 'node:module';
import { fileURLToPath } from 'node:url';

const root = new URL('../',import.meta.url);
const stubs = {
  'props.js': [
    ['siteMaterial(renderer,reflection,fountain)','Promise.resolve(new THREE.MeshBasicMaterial())'],
    ['const shoots=shootMaterial();','const shoots=null;'],
    ['const fountain = createFountain(scene,renderer);','const fountain={};'],
    ['const updateJets = fountainJets(scene);','const updateJets=()=>{};'],
    ['const updateFlag = campusFlag(scene);','const updateFlag=()=>{};'],
    // Every dry surface above or below a point, for tools/bake-covered.mjs.
    ['  return {\n    floor:',`  function column(x,z) {
    const key = Math.floor(x)+8192*Math.floor(z), found = [];
    for (const tile of active) {
      if (tile.tier===2 || distance(tile,x,z)>.22) continue;
      const {cells,p,ink,idx} = localSurfaces(tile);
      for (const i of cells.get(key) ?? []) {
        const tag = ink[idx[i]*4+3];
        if (tag===6 || tag>>4&3) continue;
        const [a,b,c] = [3*idx[i],3*idx[i+1],3*idx[i+2]];
        const dx=x-p[a], dz=z-p[a+2], bx=p[b]-p[a], bz=p[b+2]-p[a+2];
        const cx=p[c]-p[a], cz=p[c+2]-p[a+2], det=bx*cz-bz*cx;
        if (Math.abs(det)<1e-8) continue;
        const u=(dx*cz-dz*cx)/det, v=(dz*bx-dx*bz)/det;
        if (u>=0 && v>=0 && u+v<=1) found.push(p[a+1]+u*(p[b+1]-p[a+1])+v*(p[c+1]-p[a+1]));
      }
    }
    return found;
  }
  return {
    column,
    floor:`],
  ],
  'buildings.js': [
    ['facade(renderer,reflection), json','Promise.resolve(new T.MeshBasicMaterial()), json'],
    ['    step(x,z,base,previous) {','    rows,\n    step(x,z,base,previous) {'],
  ],
};
registerHooks({load(url,context,next) {
  const name = url.split('/').pop();
  if (url.endsWith('.json')) return {format:'module',shortCircuit:true,
    source:'export default '+readFileSync(fileURLToPath(url),'utf8')};
  if (!url.startsWith(new URL('src/',root).href) || !Object.hasOwn(stubs,name)) return next(url,context);
  let source = readFileSync(fileURLToPath(url),'utf8').replaceAll('\r\n','\n');
  for (const [from,to] of stubs[name]) {
    if (!source.includes(from)) throw new Error(`Update tools/walk-world.mjs: ${name} no longer has "${from}"`);
    source = source.replace(from,to);
  }
  return {format:'module',source,shortCircuit:true};
}});

globalThis.matchMedia ??= () => ({matches:true});
globalThis.self ??= globalThis;
const online = globalThis.fetch;
globalThis.fetch = async (url,...rest) => {
  if (!String(url).startsWith('./')) return online(url,...rest);
  try {
    return new Response(readFileSync(new URL('public/'+String(url).slice(2).split('?')[0],root)));
  } catch {
    return new Response(null,{status:404});
  }
};

export const places = JSON.parse(readFileSync(new URL('public/places.json',root)));

// around() resolves when the full walking data around a point is resident.
export async function walkWorld() {
  const T = await import('three');
  const {terrainCells} = await import('../src/terrain-cells.js');
  const {createProps} = await import('../src/props.js');
  const {createBuildings} = await import('../src/buildings.js');
  const {json} = await import('../src/assets.js');
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(62,1.6,.11,900);
  const renderer = {capabilities:{getMaxAnisotropy:()=>1},info:{render:{frame:0}},shadowMap:{}};
  const ground = terrainCells(scene,await json('./ground/cells/index.json?v=street'),new T.MeshBasicMaterial(),
    {update() {}},{update() {},clear() {}},()=>1);
  const props = await createProps(scene,renderer,{},()=>{});
  const buildings = await createBuildings(scene,renderer,{},camera);
  async function around(x,z) {
    const p = Object.assign(new T.Vector3(x,0,z),{yaw:0,travelYaw:0});
    await Promise.all([ground.update(p,false),buildings.update(p,false),props.update(p,false)]);
  }
  return {scene,camera,ground,props,buildings,trees:{blocked:()=>false},around};
}
