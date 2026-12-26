import openings from './open-ground.json' with {type:'json'}
import { fast } from './fast.js'

// The campus ground passes below every building. Where a ground floor is open
// and lies lower than the ground around it, the terrain ends at the facade.
// tools/campus/open_ground.py lists convex outlines, counterclockwise in x and
// -z, for each cell. Cutting here, after export, keeps the lightmap: every new
// corner stays in the plane and the chart of its old triangle.
function clip(poly,[ax,ay],[bx,by],side) {
  const out=[], d=poly.map(p=>side*((bx-ax)*(p[1]-ay)-(by-ay)*(p[0]-ax)))
  for (let i=0;i<poly.length;i++) {
    const j=(i+1)%poly.length, p=poly[i], q=poly[j]
    if (d[i]>=0) out.push(p)
    if (d[i]*d[j]<0) {
      const t=d[i]/(d[i]-d[j])
      out.push(p.map((x,k)=>x+t*(q[k]-x)))
    }
  }
  if (out.length<3) return null
  // Area in space, since kerbs and steps of the terrain stand upright
  const [o]=out, sum=[0,0,0]
  for (let i=1;i+1<out.length;i++) for (let k=0;k<3;k++) {
    const m=(k+1)%3, n=(k+2)%3
    sum[k]+=(out[i][m]-o[m])*(out[i+1][n]-o[n])-(out[i][n]-o[n])*(out[i+1][m]-o[m])
  }
  return Math.hypot(...sum)>2e-7 ? out : null
}

// Convex polygons that remain of one outside all pieces. Points are x, -z, the
// height and anything that is to be interpolated with them.
export function subtract(poly,pieces) {
  let left=[poly]
  for (const piece of pieces) left=left.flatMap(part=>{
    const cut=[]
    let rest=part
    for (let i=0;i<piece.length;i++) {
      const a=piece[i], b=piece[(i+1)%piece.length], x=b[0]-a[0], y=b[1]-a[1]
      // An upright face along the outline belongs to the outside.
      if (rest.every(p=>Math.abs(x*(p[1]-a[1])-y*(p[0]-a[0]))<1e-5*Math.hypot(x,y))) return [part]
      const beyond=clip(rest,a,b,-1)
      rest=clip(rest,a,b,1)
      if (beyond) cut.push(beyond)
      if (!rest) return [part]
    }
    return cut
  })
  return left
}

// Lawn and earth beside new steps and walls: the ground below them went down
// and they are laid again at their old height (tools/ground25/steps). The file
// of a cell must keep its corners and triangles for the baked light, so the
// pieces come in ground/cells/laid.bin: for each cell rows of [triangle of the
// file, its three corners, number of pieces + surface << 24 (255: as the
// triangle)], then x, y, z of the three corners of every piece.
export function laidIndex(bytes) {
  const view=new DataView(bytes), cells=new Map()
  const pad=x=>String(x).padStart(3,'0')
  for (let i=0;i<view.byteLength;) {
    const rows=view.getUint32(i+4,true), count=view.getUint32(i+8,true)
    cells.set('SEC_'+pad(view.getUint8(i))+'_'+pad(view.getUint8(i+1))+'.'+view.getUint16(i+2,true),
      {rows:new Uint32Array(bytes,i+12,5*rows),xyz:new Float32Array(bytes,i+12+20*rows,9*count)})
    i+=12+20*rows+36*count
  }
  return cells
}

// The laid pieces of a cell without what lies in the outlines. A bank beside a
// new wall may reach through the facade: lawn stood in two rooms.
function trim({rows,xyz},pieces,boxes) {
  const less=rows.slice(), kept=[]
  for (let g=0,p=0;g<rows.length;g+=5) {
    let count=0
    for (const end=p+9*(rows[g+4]&0xffffff);p<end;p+=9) {
      const poly=[p,p+3,p+6].map(i=>[xyz[i],-xyz[i+2],xyz[i+1]])
      const near=pieces.filter((_,i)=>{
        const [x0,y0,x1,y1]=boxes[i]
        return poly.some(q=>q[0]>x0) && poly.some(q=>q[0]<x1) && poly.some(q=>q[1]>y0) && poly.some(q=>q[1]<y1)
      })
      const parts=near.length ? subtract(poly,near) : [poly]
      if (parts.length===1 && parts[0]===poly) {
        kept.push(...xyz.subarray(p,p+9))
        count++
      } else for (const part of parts) for (let k=1;k+1<part.length;k++,count++)
        for (const [x,y,h] of [part[0],part[k],part[k+1]]) kept.push(x,h,-y)
    }
    less[g+4]=(rows[g+4]&0xff000000 | count)>>>0
  }
  return {rows:less,xyz:new Float32Array(kept)}
}

// With ?fast=1: the box of an opening, found once.
const outlines=new Map()
function outline(q) {
  if (!outlines.has(q)) outlines.set(q,[Math.min(...q.map(p=>p[0])),Math.min(...q.map(p=>p[1])),Math.max(...q.map(p=>p[0])),Math.max(...q.map(p=>p[1]))])
  return outlines.get(q)
}

// Changes the decoded arrays of a terrain cell. A triangle that vanishes stays
// as a point, so that every source face still has a run of its own. Returns the
// three old corners and their weights for each new vertex. laid: the pieces of
// this cell from laidIndex. They stand before their triangle in its run, so
// that walkers and grass roots find the upper face, and keep its place in the
// light chart and, where they lie as it lay, its normals. The verge of a lawn
// comes from the faces the lawn edge has made of the triangle (lawn-edge.js),
// because three corners at a kerb would paint a whole piece as bare soil.
export function openGround(data,name,table=openings.cells,laid) {
  let pieces=table[name] ?? []
  if (!pieces.length && !laid) return null
  const {xyz,ns,finish,index,grassMargin,paint,sources}=data, n=xyz.length/3
  let boxes
  if (fast) {
    // With ?fast=1, see fast.js: the same result in less time. Only the openings
    // within reach of this mesh are looked at. The coarse grid knows them all.
    let west=Infinity, south=Infinity, east=-Infinity, north=-Infinity
    for (let i=0;i<xyz.length;i+=3) {
      const x=xyz[i], y=-xyz[i+2]
      if (x<west) west=x
      if (x>east) east=x
      if (y<south) south=y
      if (y>north) north=y
    }
    const all=pieces
    pieces=[]
    boxes=[]
    for (const q of all) {
      const box=outline(q)
      if (east<=box[0] || north<=box[1] || west>=box[2] || south>=box[3]) continue
      pieces.push(q)
      boxes.push(box)
    }
    // Laid pieces are put in also where no opening is within reach.
    if (!pieces.length && !laid) return null
  } else boxes=pieces.map(q=>[Math.min(...q.map(p=>p[0])),Math.min(...q.map(p=>p[1])),Math.max(...q.map(p=>p[0])),Math.max(...q.map(p=>p[1]))])
  if (laid && pieces.length) laid=trim(laid,pieces,boxes)
  const left=Math.min(...boxes.map(b=>b[0])), bottom=Math.min(...boxes.map(b=>b[1])), right=Math.max(...boxes.map(b=>b[2])), top=Math.max(...boxes.map(b=>b[3]))
  const beyond=(a,b,c)=>{
    const x=xyz[3*a], y=xyz[3*b], z=xyz[3*c], s=-xyz[3*a+2], t=-xyz[3*b+2], u=-xyz[3*c+2]
    return x<=left && y<=left && z<=left || x>=right && y>=right && z>=right ||
      s<=bottom && t<=bottom && u<=bottom || s>=top && t>=top && u>=top
  }
  // With ?fast=1. Most triangles lie between the openings. Tell them apart before
  // anything is made for them: the same test as `near` below, without a polygon.
  const none=(a,b,c)=>{
    const x=xyz[3*a], y=xyz[3*b], z=xyz[3*c], s=-xyz[3*a+2], t=-xyz[3*b+2], u=-xyz[3*c+2]
    const x0=Math.min(x,y,z), x1=Math.max(x,y,z), y0=Math.min(s,t,u), y1=Math.max(s,t,u)
    for (const [l,o,r,h] of boxes) if (x1>l && x0<r && y1>o && y0<h) return false
    return true
  }
  const faces=[], order=[], from=[], weights=[], sods=[], groups=new Map()
  for (let g=0,at=0;laid && g<laid.rows.length;at+=laid.rows[g+4]&0xffffff,g+=5) {
    if (!groups.has(laid.rows[g])) groups.set(laid.rows[g],[])
    groups.get(laid.rows[g]).push(g,at)
  }
  let painted=0, changed=false
  for (let t=0;t<index.length;t+=3) {
    const source=sources ? sources[t/3] : t/3, lots=groups.get(source)
    groups.delete(source)
    let run=t+3
    while (lots && run<index.length && sources?.[run/3]===source) run+=3
    for (let l=0;lots && l<lots.length;l+=2) {
      const g=lots[l], ids=laid.rows.subarray(g+1,g+4), [a,b,c]=ids, kind=laid.rows[g+4]>>>24
      const bx=xyz[3*b]-xyz[3*a], bz=xyz[3*b+2]-xyz[3*a+2], cx=xyz[3*c]-xyz[3*a], cz=xyz[3*c+2]-xyz[3*a+2], det=bx*cz-bz*cx
      if (Math.abs(det)<1e-9) continue
      changed=true
      for (let p=9*lots[l+1],end=p+9*(laid.rows[g+4]&0xffffff);p<end;p+=3) {
        // A bank may reach past the triangle: its light and verge end at the edge.
        const x=laid.xyz[p], z=laid.xyz[p+2], dx=x-xyz[3*a], dz=z-xyz[3*a+2]
        const v=Math.max(0,(dx*cz-dz*cx)/det), w=Math.max(0,(dz*bx-dx*bz)/det), u=Math.max(0,1-v-w), sum=u+v+w
        from.push(a,b,c)
        weights.push(u/sum,v/sum,w/sum)
        faces.push(n+weights.length/3-1)
        let verge=-1, margin=0
        for (let f=t;f<run && verge<0;f+=3) {
          const i=index[f], j=index[f+1], k=index[f+2]
          const ex=xyz[3*j]-xyz[3*i], ez=xyz[3*j+2]-xyz[3*i+2], fx=xyz[3*k]-xyz[3*i], fz=xyz[3*k+2]-xyz[3*i+2], area=ex*fz-ez*fx
          const q=((x-xyz[3*i])*fz-(z-xyz[3*i+2])*fx)/area, r=((z-xyz[3*i+2])*ex-(x-xyz[3*i])*ez)/area
          if (!(q>=-1e-3 && r>=-1e-3 && q+r<=1.001)) continue
          verge=finish[2*i+1]*(1-q-r)+finish[2*j+1]*q+finish[2*k+1]*r
          if (grassMargin) margin=grassMargin[i]*(1-q-r)+grassMargin[j]*q+grassMargin[k]*r
        }
        sods.push(n+weights.length/3-1,p,kind,verge,margin)
        if (p%9===6) order.push(source)
      }
    }
    if (beyond(index[t],index[t+1],index[t+2]) || fast && none(index[t],index[t+1],index[t+2])) {
      faces.push(index[t],index[t+1],index[t+2])
      order.push(sources ? sources[t/3] : t/3)
      if (t>=index.length-paint) painted+=3
      continue
    }
    const ids=[index[t],index[t+1],index[t+2]], start=faces.length
    const poly=ids.map((v,k)=>[xyz[3*v],-xyz[3*v+2],xyz[3*v+1],+(k===0),+(k===1),+(k===2)])
    const near=pieces.filter((_,i)=>{
      const [x0,y0,x1,y1]=boxes[i]
      return poly.some(p=>p[0]>x0) && poly.some(p=>p[0]<x1) && poly.some(p=>p[1]>y0) && poly.some(p=>p[1]<y1)
    })
    const parts=near.length ? subtract(poly,near) : [poly]
    if (parts.length===1 && parts[0]===poly) faces.push(...ids)
    else {
      changed=true
      for (const part of parts) {
        const corner=part.map(([,,,...w])=>{
          const k=w.findIndex(x=>x>1-1e-6)
          if (k>=0) return ids[k]
          from.push(...ids)
          weights.push(...w)
          return n+weights.length/3-1
        })
        for (let k=1;k+1<corner.length;k++) faces.push(corner[0],corner[k],corner[k+1])
      }
      if (!parts.length) faces.push(ids[0],ids[0],ids[0])
    }
    for (let i=start;i<faces.length;i+=3) order.push(sources ? sources[t/3] : t/3)
    if (t>=index.length-paint) painted+=faces.length-start
  }
  if (!changed) return null
  const count=n+weights.length/3
  const grow=(array,size,round)=>{
    const out=new array.constructor(count*size)
    out.set(array)
    for (let i=0;i<weights.length/3;i++) for (let k=0;k<size;k++) {
      let sum=0
      for (let j=0;j<3;j++) sum+=weights[3*i+j]*array[size*from[3*i+j]+k]
      out[size*(n+i)+k]=round ? Math.round(sum) : sum
    }
    return out
  }
  const marks=grow(finish,2,true), places=grow(xyz,3), normals=grow(ns,3,true), margins=grassMargin && grow(grassMargin,1)
  // The first of the two finish bytes is the number of a surface.
  for (let i=0;i<weights.length/3;i++) marks[2*(n+i)]=finish[2*from[3*i]]
  // Laid pieces lie where the list says. One that slopes otherwise than the old
  // ground did, a bank or the rise to a step, is lit as it lies.
  for (let i=0;i<sods.length;i+=15) {
    const q=[sods[i],sods[i+5],sods[i+10]]
    for (let k=0;k<3;k++) {
      const p=sods[i+5*k+1]
      places.set(laid.xyz.subarray(p,p+3),3*q[k])
      if (sods[i+2]<255) marks[2*q[k]]=sods[i+2]
      if (sods[i+5*k+3]<0) continue
      marks[2*q[k]+1]=Math.round(sods[i+5*k+3])
      if (margins) margins[q[k]]=sods[i+5*k+4]
    }
    const [a,b,c]=q.map(at=>places.subarray(3*at,3*at+3))
    const up=[(b[1]-a[1])*(c[2]-a[2])-(b[2]-a[2])*(c[1]-a[1]),(b[2]-a[2])*(c[0]-a[0])-(b[0]-a[0])*(c[2]-a[2]),(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])]
    const size=Math.hypot(...up)*(up[1]<0 ? -1 : 1), old=[0,1,2].map(k=>normals[3*q[0]+k]+normals[3*q[1]+k]+normals[3*q[2]+k])
    if (!size || up.reduce((sum,x,k)=>sum+x/size*old[k],0)>=.966*Math.hypot(...old) && old.some(Boolean)) continue
    for (const at of q) for (let k=0;k<3;k++) normals[3*at+k]=Math.round(127*up[k]/size)
  }
  Object.assign(data,{xyz:places,ns:normals,finish:marks,grassMargin:margins,paint:painted,
    index:new (count<65536 ? Uint16Array : Uint32Array)(faces),sources:new Uint32Array(order)})
  return {first:n,from:Uint32Array.from(from),weights:Float32Array.from(weights)}
}

// The coarse grid that lies below the cells while a sector is being loaded.
// Its corners are 8 m apart, so it can rise above a floor that lies lower than
// the ground around it.
const base={base:[...new Set(Object.values(openings.cells).flat().map(q=>JSON.stringify(q)))].map(q=>JSON.parse(q))}
export function openBase(xyz,ns,finish,index) {
  const data={xyz,ns,finish,index,paint:0}
  openGround(data,'base',base)
  return data
}
