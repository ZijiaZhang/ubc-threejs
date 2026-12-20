import * as T from 'three';
import { restoreTile } from './tile-codec.js';

export async function load(url) {
  for (let attempt=0; ; attempt++) {
    let response;
    try {
      response = await fetch(url);
    } catch(error) {
      if (attempt===2) throw error;
    }
    if (response?.ok) return response;
    if (response && (attempt===2 || (response.status<500 && response.status!==429)))
      throw new Error(url + ' · HTTP ' + response.status);
    await new Promise(resolve=>setTimeout(resolve,800*2**attempt+Math.random()*350));
  }
}

export const json = async url => (await load(url)).json();

// Buildings and furniture use the very same metre-scale source scans.
const shared = new WeakMap();
export function finishMap(renderer,name) {
  if (!shared.has(renderer)) shared.set(renderer,new Map());
  const bank=shared.get(renderer);
  if (!bank.has(name)) {
    bank.set(name,new T.TextureLoader().loadAsync('./finishes/'+name+'.webp').then(map=>{
      map.wrapS = map.wrapT = T.RepeatWrapping;
      if (name.startsWith('base')) map.colorSpace = T.SRGBColorSpace;
      map.anisotropy = renderer.capabilities.getMaxAnisotropy();
      return map;
    }));
  }
  return bank.get(name);
}

export async function unpack(url) {
  const { body } = await load(url);
  return new Response(body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
}

// Shared layout from buildings.py and props_pack.py. Normal data is padded
// to a four-byte boundary so the index can be viewed without copying.
export function geometry(encoded) {
  const buffer = restoreTile(encoded);
  const [n, count] = new Uint32Array(buffer, 0, 2);
  const mesh = new T.BufferGeometry();
  mesh.setAttribute('position', new T.BufferAttribute(new Float32Array(buffer,8,n*3),3));
  mesh.setAttribute('finish', new T.BufferAttribute(new Uint8Array(buffer,8+12*n,n*4),4,true));
  mesh.setAttribute('normal', new T.BufferAttribute(new Int8Array(buffer,8+16*n,n*3),3,true));
  const Index = n < 65536 ? Uint16Array : Uint32Array;
  mesh.setIndex(new T.BufferAttribute(new Index(buffer,8+16*n+Math.ceil(3*n/4)*4,count),1));
  return mesh;
}
