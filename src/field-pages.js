// WebGL2 guarantees 256 array layers. Probes and facades use 4x4 pages
// per plane. Each ground band is 5x4, for 182 layers including fallback.
export const COLS=4, CELLS=16;
export const W=384, H=448, WIDTH=W*COLS, HEIGHT=H*COLS;
export const GROUND_COLS=5, GROUND_BANDS=5, GROUND_WIDTH=W*GROUND_COLS;
export const BAND_PAGES=GROUND_COLS*COLS, GROUND_PAGES=BAND_PAGES*GROUND_BANDS;
export const STRIDE=(W+2)*4, PAGE=STRIDE*(H+2);
export const GROUND=2*CELLS, WALL=GROUND+GROUND_PAGES, DEPTH=WALL+2*CELLS, BASE=DEPTH+CELLS;
export const LAYERS=BASE+2;

// Each stream stores four byte-wise first differences in separate planes.
// Restore modulo 256 and interleave to the original RGBA layout.
export function decode(buffer,scratch) {
  const src=new Uint8Array(buffer);
  if (src.length%4) throw Error('Invalid lighting packet length');
  // A caller that consumes the pixels immediately may lend a workspace.
  // Larger packets retain the normal, independently owned output.
  const dst=scratch instanceof Uint8Array && scratch.buffer!==src.buffer && scratch.length>=src.length
    ? scratch.subarray(0,src.length) : new Uint8Array(src.length);
  for (let channel=0, p=0; channel<4; channel++) {
    let prev=0;
    for (let i=channel; i<dst.length; i+=4) dst[i]=prev=(prev+src[p++])&255;
  }
  return dst;
}

export function allocate(extra=0) {
  const data=new Uint8Array(PAGE*(LAYERS+extra));
  data.fill(255,DEPTH*PAGE,BASE*PAGE);
  return data;
}

// Both allocation and upload must include the one-texel halo on each side.
// A facade can cross colour tiles and share depth tiles with its neighbours.
function wallPages(rects, visit) {
  let cursor=0;
  for (const [left,top,right,bottom,plane] of rects) {
    const width=right-left, pixels=width*(bottom-top);
    for (let k=0; k<CELLS; k++) {
      const ox=k%COLS*W-1, oy=(k>>2)*H-1;
      const x0=Math.max(ox,left), x1=Math.min(ox+W+2,right);
      const y0=Math.max(oy,top), y1=Math.min(oy+H+2,bottom);
      if (x0>=x1 || y0>=y1) continue;
      visit(WALL+plane*CELLS+k,DEPTH+k,{x0,y0,x1,y1,ox,oy,left,top,width,plane,pixels,cursor});
    }
    cursor+=6*pixels;
  }
  return cursor;
}

export function layersFor({page,rects}) {
  if (page===BASE) return [BASE,BASE+1];
  if (page<GROUND) return [page,page+CELLS];
  if (!rects) return [page];
  const layers=new Set();
  wallPages(rects,(colour,depth)=>{layers.add(colour);layers.add(depth);});
  return [...layers];
}

function drawWall(bytes,{x0,y0,x1,y1,ox,oy,left,top,width,plane,pixels,cursor},rgba,depths) {
  for (let y=y0; y<y1; y++) {
    const start=(y-top)*width+x0-left, offset=(y-oy)*STRIDE+4*(x0-ox);
    if (rgba) {
      const p=cursor+4*start;
      rgba.set(bytes.subarray(p,p+4*(x1-x0)),offset);
    }
    if (depths) {
      let src=cursor+4*pixels+2*start, dst=offset+2*plane;
      for (let x=x0; x<x1; x++,dst+=4) {
        depths[dst]=bytes[src++];
        depths[dst+1]=bytes[src++];
      }
    }
  }
}

// Several facades may contribute to one layer, including separate pairs
// of depth channels. Keep only the original compact rectangles and replay
// them in load order when an incoming facade touches a shared page.
export function wallCache(scratch,upload) {
  const active=new Map(), tile=scratch.subarray(0,PAGE);
  function add(entry,bytes) {
    const parts=new Map();
    function put(id,part) {
      if (!parts.has(id)) parts.set(id,[]);
      parts.get(id).push(part);
    }
    const length=wallPages(entry.rects,(colour,depth,part)=>{
      put(colour,part);
      put(depth,part);
    });
    if (length!==bytes.length) throw Error('Invalid wall lighting data size');
    active.set(entry,{parts,bytes});
    for (const id of parts.keys()) {
      const depth=id>=DEPTH;
      tile.fill(depth?255:0);
      for (const record of active.values()) {
        const blocks=record.parts.get(id);
        if (!blocks) continue;
        for (const part of blocks) drawWall(record.bytes,part,depth?null:tile,depth?tile:null);
      }
      upload(id,tile);
    }
  }
  return {add,evict:entry=>active.delete(entry),clear:()=>active.clear()};
}

// Desktop and the offline packer use a contiguous buffer. With no CPU
// mirror, full mobile layers borrow the decoded bytes until upload returns.
export function install(data,entry,bytes,dirty=()=>{},slot=id=>id) {
  if (entry.rects) {
    const length=wallPages(entry.rects,(colour,depth,part)=>{
      const tile=slot(colour), z=slot(depth);
      drawWall(bytes,part,data.subarray(tile*PAGE,(tile+1)*PAGE),data.subarray(z*PAGE,(z+1)*PAGE));
      dirty(tile);
      dirty(z);
    });
    if (length!==bytes.length) throw Error('Invalid wall lighting data size');
    return;
  }
  const layers=layersFor(entry);
  if (bytes.length!==PAGE*layers.length) throw Error('Invalid area lighting data size');
  for (const [i,id] of layers.entries()) {
    const tile=slot(id);
    const pixels=bytes.subarray(i*PAGE,(i+1)*PAGE);
    if (data) data.set(pixels,tile*PAGE);
    dirty(tile,pixels);
  }
}
