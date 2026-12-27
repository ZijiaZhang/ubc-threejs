// Files of the small things (racks, benches, lamps), written by tools/lod-small/pack.mjs
// and read here and there. A level of a model is a street tile without a place:
// the same corners, normals, colours and finishes, see tile-codec.js.
import { restoreTile } from './tile-codec.js'

const LEVELS=0x314c4d53, PLACES=0x31504d53
export const NONE=255, PAINTS=3

// Several levels in one file: how many, the length of each and what it has besides, then the
// levels. COAT: it can be painted, a byte for each corner says with which colour of its
// kind, 0 for none. SHEET: its place on the shared picture (small-sheet.js), u and v in eighths of
// a pixel, 0 0 for none; all low bytes of u, all high ones, then v. HOLES: some of it has holes.
const COAT=1, SHEET=2, HOLES=4
// In v. CUT: this part of the picture has holes. FADES: a mark that lies on something, chips or
// a sticker, and goes with the distance; a net or the figure of a sign stays.
export const CUT=0x4000, FADES=0x8000
// Rows of the picture that repeat along u over its whole width. Each thing begins elsewhere in them.
const STRIPS=[72*8,1552*8], TURN=2048*8
export function decodeLevels(buffer) {
  const [magic,count]=new Uint32Array(buffer,0,2)
  if (magic!==LEVELS) throw Error('Not a file of small models')
  const sizes=new Uint32Array(buffer,8,2*count), list=[]
  let at=8+8*count
  for (let k=0;k<count;k++) {
    const g=level(restoreTile(buffer.slice(at,at+=sizes[2*k])))
    const has=sizes[2*k+1]
    if (has&COAT) {
      g.coat=new Uint8Array(buffer,at,g.n)
      at+=Math.ceil(g.n/4)*4
    }
    if (has&SHEET) {
      const b=new Uint8Array(buffer,at,4*g.n)
      g.uv=new Uint16Array(2*g.n)
      for (let i=0,n=g.n;i<n;i++) {
        g.uv[2*i]=b[i]|b[n+i]<<8
        g.uv[2*i+1]=b[2*n+i]|b[3*n+i]<<8
      }
      at+=4*g.n
    }
    g.holes=(has&HOLES)>0
    list.push(g)
  }
  if (at!==buffer.byteLength) throw Error('File of small models is cut short')
  return list
}
function level(data) {
  const [n,m]=new Uint32Array(data,0,2), Index=n<65536 ? Uint16Array : Uint32Array
  const finish=new Uint8Array(data,8+12*n,4*n), index=new Index(data,8+19*n+n%4,m)
  // Clear panes are drawn apart and stand at the end.
  let solid=m
  while (solid && finish[4*index[solid-1]+3]===0x81) solid-=3
  return {n,m,solid,position:new Float32Array(data,8,3*n),finish,normal:new Int8Array(data,8+16*n,3*n),index}
}
// levels: [{record, coat, uv}], the record as tile-codec.js reads it.
export function encodeLevels(levels) {
  const wide=coat=>coat ? Math.ceil(coat.length/4)*4 : 0
  const out=new Uint8Array(8+levels.reduce((sum,{record,coat,uv})=>sum+8+record.byteLength+wide(coat)+(uv ? 2*uv.length : 0),0))
  new Uint32Array(out.buffer,0,2).set([LEVELS,levels.length])
  let at=8+8*levels.length
  levels.forEach(({record,coat,uv},i)=>{
    if (record.byteLength%4) throw Error('A level must end on four bytes')
    new Uint32Array(out.buffer,8+8*i,2).set([record.byteLength,(coat ? COAT : 0)|(uv ? SHEET : 0)|(uv?.some((v,k)=>k%2 && v&CUT) ? HOLES : 0)])
    out.set(new Uint8Array(record),at)
    at+=record.byteLength
    if (coat) out.set(coat,at)
    at+=wide(coat)
    if (uv) {
      const n=uv.length/2
      for (let k=0;k<n;k++) {
        out[at+k]=uv[2*k]&255
        out[at+n+k]=uv[2*k]>>8
        out[at+2*n+k]=uv[2*k+1]&255
        out[at+3*n+k]=uv[2*k+1]>>8
      }
      at+=4*n
    }
  })
  return out
}

// Where they stand, in columns: kind, place in 1/4096 m, turn about the plumb line,
// the slope they lean with, size along their own axes, colours in place of the kind's own,
// and what those are made of: four bits a colour, see classes().
const COLUMNS=[['kind',Uint16Array,1],['at',Int32Array,3],['turn',Uint16Array,1],['lean',Int16Array,2],['scale',Uint16Array,3],['paint',Uint8Array,3*PAINTS],['made',Uint16Array,1]]
// A thing may be of metal where its model is painted. The finish bytes of the tiles it can have: paint, metal,
// rubber, stone and timber. None of them stops or carries a walker otherwise than the others. 0: as the model.
export const MADE=[0,2,3,4,5]
export const classes=list=>list.reduce((bits,v,k)=>{
  if (v!==null && !MADE.includes(v)) throw Error('A colour cannot be made of '+v)
  return v===null ? bits : bits|v+1<<4*k
},0)
export function decodePlaces(buffer) {
  const [magic,n]=new Uint32Array(buffer,0,2), rows={n}
  if (magic!==PLACES) throw Error('Not a file of small things')
  let at=8
  for (const [name,Type,size] of COLUMNS) {
    rows[name]=new Type(buffer,at,n*size)
    at+=Math.ceil(rows[name].byteLength/4)*4
  }
  if (at!==buffer.byteLength) throw Error('File of small things is cut short')
  return rows
}
export function encodePlaces(rows) {
  const parts=COLUMNS.map(([name,Type,size])=>{
    const a=Type.from(rows[name])
    if (a.length!==rows.n*size) throw Error('Column '+name)
    return a
  })
  const out=new Uint8Array(8+parts.reduce((sum,a)=>sum+Math.ceil(a.byteLength/4)*4,0))
  new Uint32Array(out.buffer,0,2).set([PLACES,rows.n])
  let at=8
  for (const a of parts) {
    out.set(new Uint8Array(a.buffer),at)
    at+=Math.ceil(a.byteLength/4)*4
  }
  return out
}

// The three axes of a thing and its foot, twelve numbers, axes with their size.
export function frame(rows,i,out=new Float64Array(12)) {
  const a=rows.turn[i]*2*Math.PI/65536, c=Math.cos(a), s=Math.sin(a)
  const ux=rows.lean[2*i]/32767, uz=rows.lean[2*i+1]/32767, uy=Math.sqrt(1-ux*ux-uz*uz)
  // The turn first, then the shortest way from the plumb line to the slope.
  const k=1/(1+uy), tip=(x,z)=>{
    const d=ux*x+uz*z
    return [x-ux*d*k,-d,z-uz*d*k]
  }
  const axes=[tip(c,-s),[ux,uy,uz],tip(s,c)]
  for (let j=0;j<3;j++) for (let q=0;q<3;q++) out[3*j+q]=axes[j][q]*rows.scale[3*i+j]/4096
  for (let q=0;q<3;q++) out[9+q]=rows.at[3*i+q]/4096
  return out
}
// How a colour of the model changes for a thing of another colour. The corners hold the shade
// in the folds, dust and wear, so it is a factor, of light and not of the bytes. What is lighter than the
// colour is soil on it: a dark blue thing painted grey would get red feet if the soil were a factor too.
const light=v=>v<=.04045 ? v/12.92 : ((v+.055)/1.055)**2.4, byte=v=>v<=.0031308 ? v*12.92 : 1.055*v**(1/2.4)-.055
const coats=new Map()
function coatOf(own,wanted) {
  const key=own.join()+'>'+wanted.join()
  let table=coats.get(key)
  if (table) return table
  table=new Uint8Array(768)
  for (let c=0;c<3;c++) {
    const from=Math.max(light(own[c]/255),1e-4), to=light(wanted[c]/255), gain=to/from
    for (let v=0;v<256;v++) {
      const l=light(v/255)
      table[256*c+v]=Math.round(255*Math.min(1,byte(l>from ? to+(l-from)*Math.min(1,gain) : l*gain)))
    }
  }
  coats.set(key,table)
  return table
}
// Corners of a level at its place, written to `position`, `normal` (stride four) and `finish` from corner `at` on.
// `dress`: the colours of the kind, its finish byte for each and the row of the list, for paint and what it is made of.
export function settle({n,position:p,normal:q,finish:f,coat},m,dress,position,normal,finish,at) {
  const [ax,ay,az,bx,by,bz,cx,cy,cz,x,y,z]=m
  const a2=1/(ax*ax+ay*ay+az*az), b2=1/(bx*bx+by*by+bz*bz), c2=1/(cx*cx+cy*cy+cz*cz)
  for (let i=0,j=3*at,k=4*at;i<3*n;i+=3,j+=3,k+=4) {
    const u=p[i], v=p[i+1], w=p[i+2]
    position[j]=ax*u+bx*v+cx*w+x
    position[j+1]=ay*u+by*v+cy*w+y
    position[j+2]=az*u+bz*v+cz*w+z
    const r=q[i]*a2, s=q[i+1]*b2, t=q[i+2]*c2
    const nx=ax*r+bx*s+cx*t, ny=ay*r+by*s+cy*t, nz=az*r+bz*s+cz*t, l=127/(Math.sqrt(nx*nx+ny*ny+nz*nz)||1)
    normal[k]=Math.round(nx*l)
    normal[k+1]=Math.round(ny*l)
    normal[k+2]=Math.round(nz*l)
  }
  finish.set(f,4*at)
  if (!dress || !coat) return
  const {paints,made,rows:{paint,made:other},i:row}=dress
  // Screws and gaskets that share a colour with a part of another finish keep theirs.
  const parts=paints.map((own,k)=>{
    const wanted=paint.subarray(9*row+3*k,9*row+3*k+3), to=(other[row]>>4*k&15)-1
    const table=own.every((v,c)=>v===wanted[c]) ? null : coatOf(own,[...wanted])
    return table || to>=0 ? {table,from:made?.[k],to} : null
  })
  if (parts.some(Boolean)) for (let i=0,k=4*at;i<n;i++,k+=4) {
    const part=coat[i] && parts[coat[i]-1]
    if (!part) continue
    const {table,from,to}=part
    if (to>=0 && finish[k+3]===from) finish[k+3]=to
    if (!table) continue
    finish[k]=table[finish[k]]
    finish[k+1]=table[256+finish[k+1]]
    finish[k+2]=table[512+finish[k+2]]
  }
}
// Its places on the shared picture, four numbers a corner from corner `at` on: u, v, how far along the strip this
// thing begins, and 0, or 1 where there are holes, 2 where they belong to a mark that fades.
export function lay({n,uv},turn,place,at) {
  if (!uv) return place.fill(0,4*at,4*(at+n))
  const along=Math.floor(turn*TURN)
  for (let i=0,k=4*at;i<n;i++,k+=4) {
    const v=uv[2*i+1]&0x3fff
    place[k]=uv[2*i]
    place[k+1]=v
    place[k+2]=v>=STRIPS[0] && v<STRIPS[1] ? along : 0
    place[k+3]=uv[2*i+1]&CUT ? uv[2*i+1]&FADES ? 2 : 1 : 0
  }
}
