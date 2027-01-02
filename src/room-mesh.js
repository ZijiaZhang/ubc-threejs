// The corners of a mesh of a ground floor or the museum, out of its packed file. Without three.js: room-worker.js does it beside the page.
// The plain faces of a room have a page of light and a place on it instead of
// the byte for the lamps, see room-light.js. side is the size of a page.
export function restoreMesh(record,buffer,units,side) {
  const count=record.vertices, length=3*record.triangles
  const data=new Uint8Array(buffer)
  if(data.length!==(record.paged?24:14)*count+3*length) throw Error('Unexpected museum mesh size: '+record.file)
  let cursor=0
  function restore(target,offset,stride,n,mul) {
    let value=0
    for(let i=0;i<n;i++) {
      const p=cursor+i
      value+=data[p] | data[p+n]<<8 | (data[p+2*n]<<24)>>8
      target[offset+stride*i]=value*mul
    }
    cursor+=3*n
  }
  const pos=new Float32Array(count*3),normal=new Int8Array(count*3)
  for(let c=0;c<3;c++) restore(pos,c,3,count,1/units)
  for(let c=0;c<3;c++) for(let i=0;i<count;i++)normal[3*i+c]=data[cursor++]
  const tint=new Uint8Array(count*4)
  // Rooms add a material and the direction of its grain to each colour.
  const grain=record.palette[0].length>3 && new Uint8Array(count*4)
  for(let i=0;i<count;i++) {
    const rgb=record.palette[data[cursor+i]]
    if(grain) {
      grain[4*i]=rgb[3]&31
      grain[4*i+1]=rgb[3]>>5
    }
    tint[4*i]=rgb[0]; tint[4*i+1]=rgb[1]; tint[4*i+2]=rgb[2]
    if(!record.paged) tint[4*i+3]=data[cursor+count+i]
  }
  cursor+=2*count
  let place, gain
  if(record.paged) {
    place=new Uint16Array(4*count)
    gain=new Uint8Array(4*count)
    for(let i=0;i<count;i++) {
      place[4*i+2]=data[cursor-count+i]
      for(let c=0;c<4;c++)gain[4*i+c]=data[cursor+c*count+i]
    }
    cursor+=4*count
    // From 1/32 of a texel to the range of the attribute
    for(let c=0;c<2;c++) restore(place,c,4,count,65535/(32*side))
  }
  const index=count<65536 ? new Uint16Array(length) : new Uint32Array(length)
  restore(index,0,1,length,1)
  // The sphere as three.js would have it.
  let [ax,ay,az,bx,by,bz]=[Infinity,Infinity,Infinity,-Infinity,-Infinity,-Infinity]
  for(let i=0;i<pos.length;i+=3) {
    const x=pos[i],y=pos[i+1],z=pos[i+2]
    if(x<ax)ax=x; if(x>bx)bx=x; if(y<ay)ay=y; if(y>by)by=y; if(z<az)az=z; if(z>bz)bz=z
  }
  const cx=(ax+bx)*.5,cy=(ay+by)*.5,cz=(az+bz)*.5
  let far=0
  for(let i=0;i<pos.length;i+=3) far=Math.max(far,(pos[i]-cx)**2+(pos[i+1]-cy)**2+(pos[i+2]-cz)**2)
  return {pos,normal,tint,grain,place,gain,index,sphere:count ? [cx,cy,cz,Math.sqrt(far)] : [0,0,0,-1]}
}
