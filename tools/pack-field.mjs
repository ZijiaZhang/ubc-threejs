// Run from the repository root. The source directory may be a separate
// copy of public/finishes. No input file is modified or removed.
// node tools/pack-field.mjs [path/to/finishes] [path/to/output/field]
import assert from 'node:assert/strict';
import { readFileSync as read, writeFileSync as write, mkdirSync } from 'node:fs';
import { gzipSync, gunzipSync } from 'node:zlib';
import { join } from 'node:path';
import { restoreTile } from '../src/tile-codec.js';
import { W,H,WIDTH,HEIGHT,STRIDE,PAGE,CELLS,GROUND,WALL,DEPTH,BASE,
         GROUND_WIDTH,GROUND_BANDS,BAND_PAGES,
         allocate,install,decode } from '../src/field-pages.js';

const input=process.argv[2] || 'public/finishes';
const output=process.argv[3] || 'public/finishes/field';
mkdirSync(output,{recursive:true});
const load=name=>gunzipSync(read(join(input,name+'.bin')));
const meta=name=>JSON.parse(read(join(input,name+'.json')));
const gi=meta('gi'), ground=meta('surface'), walls=meta('walls');
// Each time of day uses the same lookup geometry and depth layers.
assert.deepEqual(Object.keys(gi.lights),['sun','gold','night']);
assert.equal(gi.bounces,4);
const buildings=JSON.parse(read('public/buildings/index.json'));
assert.deepEqual([gi.width,gi.height,ground.width,ground.tiles,walls.tiles],
                 [WIDTH,HEIGHT,GROUND_WIDTH,GROUND_BANDS,2]);
for (const plan of [ground,walls]) {
  assert.deepEqual(plan.lights,gi.lights);
  assert.equal(plan.bounces,gi.bounces);
}

// A single building can touch several distant parts of both atlases.
// Project the actual facade vertices onto all four chart axes to recover
// the smallest sampling rectangles (plus a bilinear/roundoff margin).
function wallEntry([uid,faces],i) {
  const {origin:o,bounds:b}=buildings.find(r=>r.uid===uid);
  const packed=gunzipSync(read('public/buildings/'+uid+'.bin'));
  const raw=restoreTile(packed.buffer.slice(packed.byteOffset,packed.byteOffset+packed.length));
  const xyz=new Float32Array(raw,8,3*new Uint32Array(raw,0,1)[0]);
  const rects=faces.map(([u,v,_,plane],side)=>{
    const [a,b]=walls.axes[side<2 ? 1 : 0];
    let x0=Infinity,x1=-Infinity,y0=Infinity,y1=-Infinity;
    for (let j=0; j<xyz.length; j+=3) {
      const x=u+((xyz[j]+o[0])*a+(xyz[j+2]+o[2])*b)/walls.step;
      const y=v+(xyz[j+1]+o[1])/walls.step;
      x0=Math.min(x0,x); x1=Math.max(x1,x);
      y0=Math.min(y0,y); y1=Math.max(y1,y);
    }
    // Even row widths keep the combined color and depth packet 4-byte aligned.
    return [Math.max(0,(Math.floor(x0)-2)&~1),Math.max(0,Math.floor(y0)-2),
      Math.min(WIDTH,(Math.ceil(x1)+3)&~1),Math.min(HEIGHT,Math.ceil(y1)+2),plane];
  });
  return {name:'w'+i,tag:faces[0].join(','),rects,
    box:[o[0]+b[0],o[2]+b[2],o[0]+b[3],o[2]+b[5]]};
}

const facades=Object.entries(walls.faces).map(wallEntry);
const plane=WIDTH*HEIGHT*4, bandBytes=GROUND_WIDTH*HEIGHT*4, depth=load('wall-depth');
assert.equal(depth.length,plane);

function encode(bytes) {
  const out=Buffer.allocUnsafe(bytes.length);
  for (let c=0,p=0; c<4; c++) {
    let prev=0;
    for (let i=c; i<bytes.length; i+=4) {
      const v=bytes[i];
      out[p++]=v-prev;
      prev=v;
    }
  }
  return gzipSync(out,{level:6});
}

// Duplicate one texel from each neighbour. Linear filtering is therefore
// identical to the original even if only one side has arrived so far.
function tile(bytes,index,width=WIDTH,height=HEIGHT) {
  const cols=width/W;
  const x0=index%cols*W-1,y0=Math.floor(index/cols)*H-1;
  const out=Buffer.allocUnsafe(PAGE);
  for (let y=0;y<H+2;y++) {
    const row=Math.min(height-1,Math.max(0,y0+y))*width;
    for (let x=0;x<W+2;x++) {
      const p=(row+Math.min(width-1,Math.max(0,x0+x)))*4;
      out.writeUInt32LE(bytes.readUInt32LE(p),y*STRIDE+x*4);
    }
  }
  return out;
}

function fallback(bytes) {
  const out=Buffer.alloc(W*H*4);
  for (let y=0;y<H;y++) for (let x=0;x<W;x++) for (let c=0;c<4;c++) {
    let sum=0;
    for (let j=0;j<4;j++) for (let i=0;i<4;i++)
      sum+=bytes[4*((4*y+j)*WIDTH+4*x+i)+c];
    out[(y*W+x)*4+c]=Math.round(sum/16);
  }
  return tile(out,0,W,H);
}

function wallPacket(sides,entry) {
  const chunks=[];
  for (const [x0,y0,x1,y1,layer] of entry.rects) {
    const pixels=(x1-x0)*(y1-y0);
    const rect=Buffer.allocUnsafe(pixels*6);
    let p=0,d=4*pixels;
    for (let y=y0;y<y1;y++) for (let x=x0;x<x1;x++) {
      const offset=(y*WIDTH+x)*4;
      rect.writeUInt32LE(sides.readUInt32LE(layer*plane+offset),p);
      rect.writeUInt16LE(depth.readUInt16LE(offset+layer*2),d);
      p+=4; d+=2;
    }
    chunks.push(rect);
  }
  return Buffer.concat(chunks);
}

for (const key of Object.keys(gi.lights)) {
  const data=allocate();
  let total=0;
  function save(entry,bytes) {
    const file=join(output,key+'-'+entry.name+'.bin');
    const packet=encode(bytes);
    write(file,packet);
    total+=packet.length;
    // Read each file back and use the browser's exact decode and scatter.
    install(data,entry,decode(gunzipSync(read(file))));
  }
  const upperLower=load(key+'-gi'), pavement=load(key+'-ground'), sides=load(key+'-wall');
  assert.equal(upperLower.length,2*plane);
  assert.equal(pavement.length,ground.tiles*bandBytes);
  // The 16 cm fallback is sqrt encoded. Limit rounding error to one byte level.
  for(let i=0;i<pavement.length;i++) pavement[i]=Math.round(pavement[i]/3)*3;
  assert.equal(sides.length,walls.tiles*plane);
  const upper=upperLower.subarray(0,plane), lower=upperLower.subarray(plane);
  save({name:'base',page:BASE},Buffer.concat([fallback(upper),fallback(lower)]));
  for (let i=0;i<CELLS;i++)
    save({name:'g'+i,page:i},Buffer.concat([tile(upper,i),tile(lower,i)]));
  for (let band=0;band<ground.tiles;band++) {
    const offset=band*bandBytes;
    const src=pavement.subarray(offset,offset+bandBytes);
    if (band) {
      const seam=2*GROUND_WIDTH*4;
      assert(src.subarray(0,seam).equals(pavement.subarray(offset-seam,offset)),
        key+' ground seam '+band);
    }
    for (let i=0;i<BAND_PAGES;i++) {
      const n=i+band*BAND_PAGES;
      save({name:'p'+n,page:GROUND+n},tile(src,i,GROUND_WIDTH));
    }
  }
  for (const entry of facades) save(entry,wallPacket(sides,entry));

  // Compare decoded, scattered pixels with every row of the original
  // planes. Ground bands have a wider stride than the other planes.
  function verify(src,first,width) {
    for (let y=0;y<src.length/(4*width);y++) {
      const page=first+Math.floor(y/H)*(width/W);
      for (let x=0;x<width;x+=W) {
        const i=page+x/W;
        const p=i*PAGE+(y%H+1)*STRIDE+4;
        const q=(y*width+x)*4;
        assert(src.subarray(q,q+4*W).equals(data.subarray(p,p+4*W)),
          key+' mismatch page '+i+' row '+y);
      }
    }
  }
  verify(upperLower,0,WIDTH);
  verify(pavement,GROUND,GROUND_WIDTH);
  verify(sides,WALL,WIDTH);
  verify(depth,DEPTH,WIDTH);
  console.log(key, 'verified',BASE*W*H*4,'raw bytes, packed',total);
}

write(join(output,'index.json'),JSON.stringify({gi,ground,axes:walls.axes,step:walls.step,facades}));
