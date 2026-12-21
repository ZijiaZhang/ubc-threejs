import assert from 'node:assert/strict';
import { gunzipSync, gzipSync } from 'node:zlib';
import { restoreTile } from '../src/tile-codec.js';
export function decode(bytes) {
  const raw = gunzipSync(bytes);
  return restoreTile(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.length));
}

// Same reversible fixed-point delta planes as pack-tiles.mjs. Check all
// positions (including signed zero), normals, material bytes and indices.
export function encode(data) {
  const [n,len] = new Uint32Array(data,0,2);
  const pos = new Float32Array(data,8,n*3);
  const offset = 8+19*n+n%4;
  const Index = n<65536 ? Uint16Array : Uint32Array;
  const index = new Index(data,offset,len);
  const bytes = new Uint8Array(data.slice(0));
  function plane(start,stride,i,diff,width) {
    const z=(diff<<1)^(diff>>31);
    for (let k=0; k<width; k++) bytes[start+i+k*stride]=z>>>(8*k);
  }
  for (let a=0; a<3; a++) {
    let prev = 0;
    for (let i=0; i<n; i++) {
      const f=pos[i*3+a], v=f*8192-(f<0 || Object.is(f,-0) ? 1 : 0);
      plane(8+4*n*a,n,i,v-prev,4);
      prev=v;
    }
  }
  let prev = 0;
  for (let i=0; i<len; i++) {
    const diff=index[i]-prev;
    plane(offset,len,i,n<65536 ? (diff<<16)>>16 : diff,index.BYTES_PER_ELEMENT);
    prev=index[i];
  }
  const packed = gzipSync(bytes,{level:7});
  assert(Buffer.from(decode(packed)).equals(Buffer.from(data)));
  return packed;
}
