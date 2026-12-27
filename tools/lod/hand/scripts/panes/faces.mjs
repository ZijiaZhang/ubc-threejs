// Boxes of a near version face by face, each with the pixels one ever sees of it from 40 m.
import {prepare,camera,shot,idsOf,W,H} from './cmp.mjs'
import {pieces} from './pieces.mjs'
import {linear,screen} from '../../../look.mjs'

// Places all round the building, 40 m from its box and about as far from each other.
export function places([x0,,z0,x1,y1,z1],distance=40,step=38) {
  const out=[], a=x1-x0, b=z1-z0, at=(x,z,tx,tz,ty,eye=1.7)=>{
    const f=[tx-x,ty-eye,tz-z], l=Math.hypot(...f), d=f.map(q=>q/l), m=Math.hypot(d[0],d[2]), right=[-d[2]/m,0,d[0]/m]
    out.push({at:[x,eye,z],d,right,up:[right[1]*d[2]-right[2]*d[1],right[2]*d[0]-right[0]*d[2],right[0]*d[1]-right[1]*d[0]]})
  }
  const heights=y1>26 ? [Math.min(y1*.25,12),Math.min(y1*.75,40)] : [Math.max(1.7,Math.min(y1*.5,8))]
  const n=Math.max(1,Math.round(a/step)), m=Math.max(1,Math.round(b/step))
  for (const ty of heights) {
    for (let i=0;i<n;i++) {const x=x0+(i+.5)*a/n; at(x,z0-distance,x,z0,ty); at(x,z1+distance,x,z1,ty)}
    for (let i=0;i<m;i++) {const z=z0+(i+.5)*b/m; at(x0-distance,z,x0,z,ty); at(x1+distance,z,x1,z,ty)}
    // Along the walls too, that is where what stands out counts.
    const s=distance*.7, cx=(x0+x1)/2, cz=(z0+z1)/2
    for (const [x,z,ax,az] of [[x0-s,z0-s,x0,z0],[x1+s,z0-s,x1,z0],[x0-s,z1+s,x0,z1],[x1+s,z1+s,x1,z1]]) {at(x,z,ax*.7+cx*.3,az*.7+cz*.3,ty); at(x,z,ax,cz,ty); at(x,z,cx,az,ty)}
  }
  // One look from above for the roofs.
  const top=y1+30
  for (const [x,z] of [[x0-30,z0-30],[x1+30,z1+30]]) at(x,z,(x0+x1)/2,(z0+z1)/2,y1,top)
  return out
}

// What each triangle of the mesh is worth: pixels, times how much their colour differs from what one sees
// where only the base is there. The most of all places.
export function worth(mesh,base,bounds) {
  const g=prepare(mesh), h=base && prepare(base), T=mesh.count/3, most=new Float64Array(T), cams=places(bounds), w=2*W
  for (const [i,c] of cams.entries()) {
    const B=h && shot(h,c,52.8), A=shot(g,c,52.8), ids=idsOf(), n=new Float64Array(T), by=i<cams.length-2 ? .25 : .06
    for (let y=0;y<H;y++) for (let x=0;x<W;x++) {
      const j=4*(y*W+x), e=!h ? 60 : Math.abs(A[j]-B[j])+Math.abs(A[j+1]-B[j+1])+Math.abs(A[j+2]-B[j+2])+(A[j+3]-B[j+3]>60 ? 90 : 0)
      const s=Math.min(1.5,Math.max(.08,e/60))*by
      for (const o of [0,1,w,w+1]) {const t=ids[2*y*w+2*x+o]; if (t>=0) n[t]+=s}
    }
    for (let t=0;t<T;t++) most[t]=Math.max(most[t],n[t])
  }
  return most
}

// The pieces that are boxes: which triangles, and the six faces.
export function boxes(g,skip=()=>false) {
  const P=pieces(g), {position:p,index}=g, out=[]
  P.list.forEach((q,i)=>{
    if (q.t.length>150 || skip(q.t[0])) return
    const planes=[]
    for (const t of q.t) {
      const [a,b,c]=[0,1,2].map(k=>3*index[3*t+k]), u=[0,1,2].map(k=>p[b+k]-p[a+k]), v=[0,1,2].map(k=>p[c+k]-p[a+k]), n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]], l=Math.hypot(...n)
      if (l<1e-7) continue
      const s=g.normal.subarray(a,a+3), turn=n[0]*s[0]+n[1]*s[1]+n[2]*s[2]<0 ? -1 : 1, m=n.map(x=>turn*x/l), at=m[0]*p[a]+m[1]*p[a+1]+m[2]*p[a+2]
      const same=planes.find(f=>f.n[0]*m[0]+f.n[1]*m[1]+f.n[2]*m[2]>.995 && Math.abs(f.at-at)<.012)
      if (same) {same.t.push(t); same.area+=l/2}
      else planes.push({n:m,at,t:[t],area:l/2})
    }
    if (planes.length>16 || planes.length>1 && planes.length<5) return
    const faces=[]
    for (const f of planes) {
      // The corners of its rectangle: along its longest edge that is no diagonal.
      let best
      for (const t of f.t) for (let k=0;k<3;k++) {
        const a=3*index[3*t+k], b=3*index[3*t+(k+1)%3], d=[0,1,2].map(c=>p[b+c]-p[a+c]), l=Math.hypot(...d)
        if (l<1e-4) continue
        const e=d.map(x=>x/l), w=[f.n[1]*e[2]-f.n[2]*e[1],f.n[2]*e[0]-f.n[0]*e[2],f.n[0]*e[1]-f.n[1]*e[0]], r=[1e9,1e9,-1e9,-1e9]
        for (const t of f.t) for (let k=0;k<3;k++) {const v=3*index[3*t+k], x=p[v]*e[0]+p[v+1]*e[1]+p[v+2]*e[2], y=p[v]*w[0]+p[v+1]*w[1]+p[v+2]*w[2]; r[0]=Math.min(r[0],x); r[1]=Math.min(r[1],y); r[2]=Math.max(r[2],x); r[3]=Math.max(r[3],y)}
        const area=(r[2]-r[0])*(r[3]-r[1])
        if (!best || area<best.area) best={area,e,w,r}
      }
      // A wall with a door in it is no rectangle, a bar cut slantwise at its ends is one.
      if (!best || f.area<(planes.length===1 ? .995 : best.area<1 ? .88 : .97)*best.area) return
      const {e,w,r}=best
      faces.push({single:planes.length===1,n:f.n,t:f.t,area:best.area,points:[[r[0],r[1]],[r[2],r[1]],[r[2],r[3]],[r[0],r[3]]].map(([x,y])=>[0,1,2].map(c=>e[c]*x+w[c]*y+f.n[c]*f.at))})
    }
    out.push({i,t:q.t,code:q.code,faces})
  })
  return out
}

const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2]

// Railings: of every "one" upright bars in a row one stays, as wide as all of them.
// Returns the new faces and marks the boxes that go. Each new face stands for the triangles of its bars.
export function pickets(list,one=2,wide=1.1) {
  const kinds=new Map(), out=[]
  list.forEach((b,i)=>{
    const p=b.faces.flatMap(f=>f.points), lo=Math.min(...p.map(q=>q[1])), hi=Math.max(...p.map(q=>q[1]))
    if (b.faces.length<5 || hi-lo<.5 || hi-lo>8 || !b.faces.every(f=>Math.abs(f.n[1])>.99 || Math.abs(f.n[1])<.05)) return
    const sides=b.faces.filter(f=>Math.abs(f.n[1])<.05), w=sides.map(f=>f.area/(hi-lo))
    if (Math.max(...w)>.045) return
    const k=[b.code,Math.round((hi-lo)*25)].join()
    if (!kinds.has(k)) kinds.set(k,[])
    kinds.get(k).push({b,i,lo,hi,w:Math.max(...w),x:p.reduce((s,q)=>s+q[0],0)/p.length,z:p.reduce((s,q)=>s+q[2],0)/p.length})
  })
  for (const all of kinds.values()) {
    const rest=new Set(all), cell=new Map(), at=q=>[Math.floor(q.x*2),Math.floor(q.z*2)]
    for (const q of all) {const k=at(q).join(); if (!cell.has(k)) cell.set(k,[]); cell.get(k).push(q)}
    const near=(q,d)=>{
      let best, l=.32
      const [a,b]=at(q)
      for (let i=-1;i<2;i++) for (let j=-1;j<2;j++) for (const r of cell.get([a+i,b+j].join()) ?? []) {
        if (!rest.has(r) || Math.abs(r.lo-q.lo)>.12) continue
        const x=r.x-q.x, z=r.z-q.z, m=Math.hypot(x,z)
        if (m<l && m>.02 && (!d || (x*d[0]+z*d[1])/m>.98)) {l=m; best=r}
      }
      return best
    }
    for (const first of all) {
      if (!rest.delete(first)) continue
      const row=[first]
      let q=near(first)
      if (!q) continue
      const d=[q.x-first.x,q.z-first.z], l=Math.hypot(...d)
      d[0]/=l; d[1]/=l
      for (let r=q;r;r=near(r,d)) {rest.delete(r); row.push(r)}
      for (let r=near(first,[-d[0],-d[1]]);r;r=near(r,[-d[0],-d[1]])) {rest.delete(r); row.unshift(r)}
      if (row.length<4) continue
      const n=[-d[1],0,d[0]]
      for (let i=0;i<row.length;i+=one) {
        const some=row.slice(i,i+one), x=some.reduce((s,r)=>s+r.x,0)/some.length, z=some.reduce((s,r)=>s+r.z,0)/some.length, w=wide*some.length*some[0].w/2, {lo,hi}=some[0]
        for (const r of some) r.b.gone=true
        out.push({code:some[0].b.code,faces:[{n,area:2*w*(hi-lo),t:some.flatMap(r=>r.b.t),points:[[-w,lo],[w,lo],[w,hi],[-w,hi]].map(([u,y])=>[x+d[0]*u,y,z+d[1]*u])}]})
      }
    }
  }
  return out
}

// Faces of one plane and one finish that fill a rectangle together become one: courses of stone, long posts.
const apart=(a,b)=>[24,16,8].reduce((s,x)=>s+Math.abs((a>>>x&255)-(b>>>x&255)),0)
// The most pixels one sees of each triangle from eight sides, for walls in a recess that no other place looks into.
export function glimpse(mesh,bounds) {
  const g=prepare(mesh), most=new Uint32Array(mesh.count/3)
  for (let k=0;k<8;k++) {
    shot(g,camera(bounds,.6+k*Math.PI/4,40),52.8)
    const n=new Uint32Array(most.length)
    for (const t of idsOf()) if (t>=0) n[t]++
    n.forEach((x,t)=>{most[t]=Math.max(most[t],x)})
  }
  return most
}

// What a face adds to a rectangle where they do not lie upon each other.
const more=(m,q)=>{
  const x=Math.min(m.r[2],q.r[2])-Math.max(m.r[0],q.r[0]), y=Math.min(m.r[3],q.r[3])-Math.max(m.r[1],q.r[1])
  return x<=0 || y<=0 ? q.area : q.area*(1-x*y/((q.r[2]-q.r[0])*(q.r[3]-q.r[1])))
}
export function merge(list,fill=.86,gap=.03,mixed=0) {
  const planes=new Map(), out=[]
  for (const b of list) for (const f of b.faces) {
    // Single bricks in three shades of red become one face in their mean colour.
    const small=f.area<.05 && Math.min(...[1,3].map(i=>Math.hypot(...[0,1,2].map(c=>f.points[i][c]-f.points[0][c]))))<.11
    const n=f.n, ink=[24,16,8].map(x=>b.code>>>x&255), red=small && ink[0]-ink[2]>25
    const k=red ? 'red' : mixed ? b.code&255 : b.code, d=dot(n,f.points[0])
    if (!planes.has(k)) planes.set(k,[])
    const near=planes.get(k), own=near.find(g=>dot(g.n,n)>.9992 && f.points.every(x=>Math.abs(dot(g.n,x)-g.d)<(red ? .03 : .014)) && (!mixed || apart(g[0].code,b.code)<mixed))
    if (own) own.push({code:b.code,f})
    else near.push(Object.assign([{code:b.code,f}],{d,n,red}))
  }
  let joined=0
  for (const all of [...planes.values()].flat()) {
    const room=all.red ? .09 : gap, full=all.red ? .6 : fill
    let n=all[0].f.n
    if (all.red && Math.abs(n[1])<.1) {
      // The direction of so small a face is not exact: that of the whole row is.
      const at=q=>q.f.points[0][0]*n[2]-q.f.points[0][2]*n[0], [a,b]=all.reduce(([a,b],q)=>[at(q)<at(a) ? q : a,at(q)>at(b) ? q : b],[all[0],all[0]]).map(q=>q.f.points[0]), d=[b[0]-a[0],b[2]-a[2]], w=Math.hypot(...d)
      if (w>1) n=[-d[1]/w,0,d[0]/w]
    }
    const level=Math.abs(n[1])>.9, l=Math.hypot(n[0],n[2])
    if (all.length<2 || level || Math.abs(n[1])>.1) {for (const q of all) out.push({code:q.code,faces:[q.f]}); continue}
    const s=[n[2]/l,0,-n[0]/l], at=dot(n,all[0].f.points[0])
    let some=all.map(q=>{const u=q.f.points.map(x=>dot(x,s)), y=q.f.points.map(x=>x[1]); return {r:[Math.min(...u),Math.min(...y),Math.max(...u),Math.max(...y)],area:q.f.area,t:q.f.t,code:q.code,all:q.f.area,ink:[24,16,8].map(x=>q.f.area*linear[q.code>>>x&255]),at:dot(n,q.f.points[0]),single:q.f.single,one:q.f}})
    // Stacks and rows first, then whatever fills its box.
    // Bricks course by course: their bond has every second one in the same place.
    const ends=all.red ? .12 : .02
    for (const how of all.red ? [[1,3,0,2],[0,2,1,3],'any'] : [[0,2,1,3],[1,3,0,2],'any']) for (let again=true;again;) {
      again=false
      some.sort((a,b)=>how==='any' ? a.r[1]-b.r[1] : a.r[how[2]]-b.r[how[2]])
      const next=[]
      for (const q of some) {
        const m=next.findLast(m=>{
          if (how!=='any' && !(Math.abs(m.r[how[0]]-q.r[how[0]])<(how[0] ? .02 : ends) && Math.abs(m.r[how[1]]-q.r[how[1]])<(how[0] ? .02 : ends) && q.r[how[2]]-m.r[how[3]]<room)) return false
          const x=Math.max(m.r[0],q.r[0])-Math.min(m.r[2],q.r[2]), y=Math.max(m.r[1],q.r[1])-Math.min(m.r[3],q.r[3])
          if (x>room || y>room) return false
          const r=[Math.min(m.r[0],q.r[0]),Math.min(m.r[1],q.r[1]),Math.max(m.r[2],q.r[2]),Math.max(m.r[3],q.r[3])]
          return (m.area+more(m,q))/((r[2]-r[0])*(r[3]-r[1]))>(how==='any' ? full : all.red ? .5 : .7)
        })
        if (!m) {next.push(q); continue}
        const plus=more(m,q)
        if (!all.red && q.area>m.area) m.at=q.at
        m.r=[Math.min(m.r[0],q.r[0]),Math.min(m.r[1],q.r[1]),Math.max(m.r[2],q.r[2]),Math.max(m.r[3],q.r[3])]
        m.area+=plus
        m.all+=q.all
        m.t=[...m.t,...q.t]
        if (m.code!==q.code) m.mixed=true
        m.ink=m.ink.map((x,k)=>x+q.ink[k])
        if ((q.code&255)!==2) m.kind=q.code&255
        if (all.red) m.at=Math.max(m.at,q.at)
        m.one=null
        m.single ||= q.single
        joined++
        again=true
      }
      some=next
    }
    for (const q of some) out.push({code:q.mixed ? (q.ink.map(x=>Math.round(screen(x/q.all))).reduce((s,x)=>s*256+x,0)*256+(q.kind ?? (q.code&255)))>>>0 : q.code,faces:[q.one ?? {single:q.single,n,area:q.area,t:q.t,points:[[q.r[0],q.r[1]],[q.r[2],q.r[1]],[q.r[2],q.r[3]],[q.r[0],q.r[3]]].map(([u,y])=>[n[0]*q.at+s[0]*u,y,n[2]*q.at+s[2]*u])}]})
  }
  return {list:out,joined}
}
