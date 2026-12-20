// WebGL2 guarantees 256 array layers. A 4x4 subdivision keeps the nine
// full-res planes plus two fallback pages in one 146-layer sampler.
export const COLS=4, CELLS=16;
export const W=384, H=448, WIDTH=W*COLS, HEIGHT=H*COLS;
export const STRIDE=(W+2)*4, PAGE=STRIDE*(H+2);
export const GROUND=2*CELLS, WALL=6*CELLS, DEPTH=8*CELLS, BASE=9*CELLS;
export const LAYERS=BASE+2;

// Each stream stores four byte-wise first differences in separate planes.
// Restore modulo 256 and interleave to the original RGBA layout.
export function decode(buffer) {
  const src=new Uint8Array(buffer), dst=new Uint8Array(src.length);
  if (src.length%4) throw Error('光照包长度无效');
  for (let channel=0, p=0; channel<4; channel++) {
    let prev=0;
    for (let i=channel; i<dst.length; i+=4) dst[i]=prev=(prev+src[p++])&255;
  }
  return dst;
}

export function allocate() {
  const data=new Uint8Array(PAGE*LAYERS);
  data.fill(255,DEPTH*PAGE,BASE*PAGE);
  return data;
}

// Arrivals are independent. A shared depth page has one byte pair per
// wall chart plane. Updating one facade never erases another's depth.
function writeWall(data, bytes, rects, dirty) {
  let cursor=0;
  for (const [left,top,right,bottom,plane] of rects) {
    const width=right-left, pixels=width*(bottom-top);
    for (let k=0; k<CELLS; k++) {
      const ox=k%COLS*W-1, oy=(k>>2)*H-1;
      const x0=Math.max(ox,left), x1=Math.min(ox+W+2,right);
      const y0=Math.max(oy,top), y1=Math.min(oy+H+2,bottom);
      if (x0>=x1 || y0>=y1) continue;
      const tile=WALL+plane*CELLS+k;
      for (let y=y0; y<y1; y++) {
        const start=(y-top)*width+x0-left, offset=(y-oy)*STRIDE+4*(x0-ox);
        const p=cursor+4*start;
        data.set(bytes.subarray(p,p+4*(x1-x0)),tile*PAGE+offset);
        let src=cursor+4*pixels+2*start, dst=(DEPTH+k)*PAGE+offset+2*plane;
        for (let x=x0; x<x1; x++,dst+=4) {
          data[dst]=bytes[src++];
          data[dst+1]=bytes[src++];
        }
      }
      dirty(tile);
      dirty(DEPTH+k);
    }
    cursor+=6*pixels;
  }
  if (cursor!==bytes.length) throw Error('墙面光照尺寸错误');
}

export function install(data,entry,bytes,dirty=()=>{}) {
  if (entry.rects) return writeWall(data,bytes,entry.rects,dirty);
  const pair=entry.page<GROUND || entry.page===BASE;
  if (bytes.length!==PAGE*(pair?2:1)) throw Error('区域光照尺寸错误');
  data.set(bytes.subarray(0,PAGE),entry.page*PAGE);
  dirty(entry.page);
  if (pair) {
    const lower=entry.page+(entry.page===BASE ? 1 : CELLS);
    data.set(bytes.subarray(PAGE),lower*PAGE);
    dirty(lower);
  }
}
