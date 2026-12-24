// OHM3: one tile of houses, hedges and walls. Written by
// tools/outer/load/outer_codec.py, read here unpacked. Light is a table with a
// row per .8 m cell and direction. Which row a vertex has follows from its
// place and normal, so the file does not carry it.

const MESH=0x334d484f, HEAD=52, LEAF=9

// light_rows() of outer_codec.py, in whole numbers on both sides.
function lightRows(place,oct,finish,n,cell) {
  const side=Math.floor(65535/cell)+1, bits=Math.min(20,33-Math.clz32(n)), mask=(1<<bits)-1
  // Every different code once, in a table that is at most half full.
  const table=new Uint32Array(mask+1), slot=new Uint32Array(n), codes=new Uint32Array(n)
  const find=code=>{
    let k=Math.imul(code,0x9e3779b1)>>>32-bits
    while (table[k]!==0 && table[k]!==code) k=k+1&mask
    return k
  }
  let rows=0, last=0
  for (let i=0,p=0;i<n;i++,p+=3) {
    let x=oct[2*i], z=oct[2*i+1], ax=x<0?-x:x, az=z<0?-z:z
    let y=127-ax-az
    const down=y<0
    if (down) {
      x=x<0 ? az-127 : 127-az
      z=z<0 ? ax-127 : 127-ax
      ax=x<0?-x:x
      az=z<0?-z:z
      y=-y
    }
    const most=ax>az ? ax>y ? ax : y : az>y ? az : y, leaf=finish[4*i+3]===LEAF, size=leaf ? 2*cell : cell
    // 0, 1 or 2 per axis: against it, across, along. Leaves count the longest axis only.
    const far=leaf ? 26*most : 10*most
    const dx=26*ax>=far ? x<0?0:2 : 1, dy=26*y>=far ? down?0:2 : 1, dz=26*az>=far ? z<0?0:2 : 1
    // One more than the code, because 0 means an empty place.
    const code=(((((dx*3+dy)*3+dz)*2+(leaf?1:0))*side+(place[p+1]/size|0))*side*side+(place[p]/size|0)*side+(place[p+2]/size|0)+1)>>>0
    if (i && code===last) {slot[i]=slot[i-1];continue}
    last=code
    const k=slot[i]=find(code)
    if (!table[k]) codes[rows++]=table[k]=code
  }
  const rank=new Uint16Array(mask+1), key=new Uint16Array(n)
  codes.subarray(0,rows).sort().forEach((code,r)=>{rank[find(code)]=r})
  for (let i=0;i<n;i++) key[i]=rank[slot[i]]
  return {key,rows}
}

export function decodeTile(buffer,offset=0) {
  const view=new DataView(buffer,offset)
  if (view.byteLength<HEAD || view.getUint32(0,true)!==MESH) throw Error('Not a tile of the outer map')
  const [n,m,fold,units]=[4,8,12,16].map(at=>view.getUint32(at,true))
  const [rows,parts,cell,places,quads]=[32,36,40,44,48].map(at=>view.getUint32(at,true))
  const origin=[20,24,28].map(at=>view.getFloat32(at,true))
  const start=HEAD+12*parts, size=start+3*m+9*n+6*places+10*rows
  if (offset+size>buffer.byteLength || quads>places || places>n) throw Error('Tile of the outer map is cut short')
  const ranges=Array.from({length:parts},(_,k)=>{
    const at=HEAD+12*k
    return {i:view.getInt16(at,true),j:view.getInt16(at+2,true),
      start:view.getUint32(at+4,true),count:view.getUint32(at+8,true)}
  })
  const data=new Uint8Array(buffer,offset+start,size-start)
  const position=new Float32Array(3*n), normal=new Int8Array(4*n)
  const light=new Uint8Array(10*rows), place=new Uint16Array(3*n)
  const index=n<65536 ? new Uint16Array(m) : new Uint32Array(m)

  // Corners are numbered in the order in which the triangles use them, places
  // in the order in which the corners do. Both are kept as how far they lie
  // behind the next new one. A new place is kept as what it differs from a
  // guess: the place before it, or for the fourth corner of a quad, which is
  // the only new one beside two of the triangle before, a+b-c.
  const known=new Uint32Array(places), refs=3*m
  let next=0, found=0, plain=refs+3*n, fourth=plain+6*(places-quads)
  const after=fourth+6*quads
  function corner(a,b,c,quad) {
    const v=next++, back=data[refs+v]|data[refs+n+v]<<8|data[refs+2*n+v]<<16
    if (back) {
      if (back>found) throw Error('Tile of the outer map is broken')
      const from=known[found-back]
      for (let k=0;k<3;k++) place[3*v+k]=place[from+k]
    } else {
      const count=quad ? quads : places-quads, at=quad ? fourth++ : plain++
      for (let k=0;k<3;k++) {
        const z=data[at+k*count]|data[at+(k+3)*count]<<8
        const guess=v ? place[a+k]+place[b+k]-place[c+k] : 0
        place[3*v+k]=guess+(z>>>1^-(z&1))
      }
      known[found++]=3*v
    }
  }
  let p=0, q=0, r=0
  for (let i=0;i<m;i+=3) {
    // The numbers of the new corners first, then their places.
    let x=0, fresh=0, one=0, top=next
    for (let k=0;k<3;k++) {
      const back=data[i+k]|data[m+i+k]<<8|data[2*m+i+k]<<16
      index[i+k]=x=top-back
      if (!back) {
        fresh++
        one=k
        top++
      }
    }
    if (top>n) throw Error('Tile of the outer map is broken')
    const a=index[i+(one+1)%3], b=index[i+(one+2)%3]
    if (fresh===1 && i && (a===p || a===q || a===r) && (b===p || b===q || b===r)) corner(3*a,3*b,3*(p+q+r-a-b),true)
    else while (next<top) {
      const last=3*(next-1)
      corner(last,last,last,false)
    }
    p=index[i]
    q=index[i+1]
    r=index[i+2]
  }
  if (next!==n || found!==places) throw Error('Tile of the outer map is broken')
  for (let i=0;i<3*n;i++) position[i]=place[i]/units

  const oct=new Int8Array(buffer,offset+start+after,2*n)
  for (let i=0;i<n;i++) {
    let x=oct[2*i]/127, z=oct[2*i+1]/127
    const y=1-Math.abs(x)-Math.abs(z)
    if (y<0) {
      const u=x
      x=(1-Math.abs(z))*(u<0?-1:1)
      z=(1-Math.abs(u))*(z<0?-1:1)
    }
    const s=127/Math.hypot(x,y,z)
    normal[4*i]=Math.round(x*s)
    normal[4*i+1]=Math.round(y*s)
    normal[4*i+2]=Math.round(z*s)
  }
  const finish=data.slice(after+2*n,after+6*n)
  const {key,rows:needed}=lightRows(place,oct,finish,n,cell)
  if (needed!==rows) throw Error('Light of a tile of the outer map does not fit')
  for (let k=0,at=after+6*n;k<10;k++) for (let i=0,value=0;i<rows;i++) light[10*i+k]=value=value+data[at++]&255
  if (fold) {
    // Kept in steps, red and blue as what they differ from green.
    const sky=fold&255, green=fold>>8&255, colour=fold>>16&255
    for (let i=0;i<10*rows;i+=10) {
      light[i]*=sky
      for (let k=i+1;k<i+10;k+=3) {
        const g=light[k+1]*=green
        light[k]=Math.max(0,Math.min(255,g+(light[k]<<24>>24)*colour))
        light[k+2]=Math.max(0,Math.min(255,g+(light[k+2]<<24>>24)*colour))
      }
    }
  }
  return {n,m,origin,position,normal,finish,key,light,index,ranges}
}

// The page's own vertex light: rgb is the bounce of one time of day, a the sky.
const first={sun:1,gold:4,night:7}
// A hedge is no wall: light enters between its leaves, goes through them and
// comes out again, also where the traced, closed body turns away from the sky.
// Judged beside street view: a clipped hedge in the shade is there about as
// bright as the lawn at its foot. Share of the sky, share it always has, and
// how much more of the light of its surroundings (the bytes are square roots).
const SKY=1.7, DEEP=.22*255, AROUND=Math.sqrt(7)
export function tileLight({n,key,light,finish},sky,target=new Uint8Array(4*n)) {
  const k=first[sky] ?? 1
  for (let i=0,a=0;i<n;i++,a+=4) {
    const b=10*key[i]
    target[a]=light[b+k]
    target[a+1]=light[b+k+1]
    target[a+2]=light[b+k+2]
    target[a+3]=light[b]
    if (finish?.[a+3]!==LEAF) continue
    target[a+3]=Math.min(255,light[b]*SKY+DEEP)
    for (let c=a;c<a+3;c++) target[c]=Math.min(255,target[c]*AROUND)
  }
  return target
}

// Rings of the houses in metres from the index, whose numbers are
// centimetres: a first point and then the steps to the next ones.
export function outlineRings(index) {
  return (index?.outlines ?? []).map(line=>{
    let x=line[0], z=line[1]
    const ring=[[x/100,z/100]]
    for (let i=2;i<line.length;i+=2) ring.push([(x+=line[i])/100,(z+=line[i+1])/100])
    return ring
  })
}
