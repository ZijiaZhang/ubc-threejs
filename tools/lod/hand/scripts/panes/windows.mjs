// Window frames for next to nothing: one plate in the colour of the frame behind
// all panes of a window, and every pane cut back to what one sees of it between
// the bars. The gaps between the panes are the frame then. A frame of ten boxes
// (120 triangles) becomes 2 triangles, and all windows of a building keep theirs.
//
//   import {windows} from './windows.mjs'; const {mesh,note}=windows(near,row,options)
//   node windows.mjs CODE [name=value ...]     writes near2/buildings/<uid>.bin beside this file
import fs from 'node:fs'
import {join} from 'node:path'
import {gzipSync} from 'node:zlib'
const T='../../../'
const {encode,open}=await import(T+'mesh.mjs'), {marked,fixed,rooms}=await import(T+'glass.mjs')
import {pieces} from './pieces.mjs'
import {glimpse} from './faces.mjs'
import {some} from './count.mjs'

export const defaults={
  plate:.05,     // metres the plate stands before the place of the glass near by
  pane:.085,     // and the panes
  fins:true,     // a blade on edge for every upright bar, for what one sees of it at an angle
  out:.045,      // metres that a blade may stand out before the frame it is for
  finsLevel:false, // and for the level ones, where one looks up at a tower
  slant:.1,      // of the depth of a bar, how much more of the pane goes on each side of it
  slantUp:.1,    // the same above and below
  runs:true,     // panels and rails of balconies in long runs instead of metre by metre
  bend:.025,     // and how far a run may cut a corner
  deep:.4,       // a bar reaches out no further than this
  wide:.17,      // and is no wider
  own:40,        // difference of colour within one frame
  roof:false,    // frames that have the finish of a roof count too
  lit:true,      // every pane keeps the room it has near by
}
const close=(a,b,by)=>Math.abs((a>>>24)-(b>>>24))+Math.abs((a>>>16&255)-(b>>>16&255))+Math.abs((a>>>8&255)-(b>>>8&255))<=by

export function windows(g,row,settings={}) {
  const o={...defaults,...settings}, {position:p,index,finish,normal,count}=g, T=count/3, clear=marked(row,g), keys=fixed(row), P=pieces(g), code=t=>{const v=4*index[3*t]; return (finish[v]<<24|finish[v+1]<<16|finish[v+2]<<8|finish[v+3])>>>0}
  const dot=(v,n)=>p[v]*n[0]+p[v+1]*n[1]+p[v+2]*n[2]
  // Panes: two triangles a b c, a c d, upright and square.
  const panes=[]
  for (let t=0;t+1<T;t++) {
    if (finish[4*index[3*t]+3]!==1 || clear[t] || clear[t+1] || keys.has(code(t))) continue
    const [a,b,c,a2,c2,d]=[0,1,2,3,4,5].map(k=>index[3*t+k])
    if (a!==a2 || c!==c2) continue
    const n=[normal[3*a],normal[3*a+1],normal[3*a+2]], l=Math.hypot(...n)
    if (Math.abs(n[1])>.02*l) continue
    // The true direction from the edges, the stored one has 127 steps only.
    const e=[p[3*c]-p[3*a],0,p[3*c+2]-p[3*a+2]], w=Math.hypot(...e)
    if (w<.12) continue
    let m=[-e[2]/w,0,e[0]/w]
    if (m[0]*n[0]+m[2]*n[2]<0) m=m.map(x=>-x)
    if ((m[0]*n[0]+m[2]*n[2])/l<.95) continue
    const s=[m[2],0,-m[0]], us=[a,b,c,d].map(v=>dot(3*v,s)), ys=[a,b,c,d].map(v=>p[3*v+1])
    const r=[Math.min(...us),Math.min(...ys),Math.max(...us),Math.max(...ys)]
    if (![0,1,2,3].every(k=>(Math.abs(us[k]-r[0])<.004 || Math.abs(us[k]-r[2])<.004) && (Math.abs(ys[k]-r[1])<.004 || Math.abs(ys[k]-r[3])<.004)) || r[3]-r[1]<.12) continue
    panes.push({t,n:m,s,at:dot(3*a,m),r,ids:[a,b,c,d]})
    t++
  }
  // Panes are boxes sometimes: the side that looks into the room goes, or it would get the frame.
  const inner=new Set(), cell=new Map(), spot=q=>[0,1,2].map(c=>(p[3*q.ids[0]+c]+p[3*q.ids[2]+c])/2), key=x=>x.map(v=>Math.floor(v/.3))
  for (const q of panes) {
    q.spot=spot(q)
    const k=key(q.spot).join()
    if (!cell.has(k)) cell.set(k,[])
    cell.get(k).push(q)
  }
  let seen
  for (const q of panes) {
    const [x,y,z]=key(q.spot)
    for (let i=0;i<27;i++) for (const o of cell.get([x+i%3-1,y+(i/3|0)%3-1,z+(i/9|0)-1].join()) ?? []) {
      if (o===q || inner.has(o) || inner.has(q) || o.n[0]*q.n[0]+o.n[2]*q.n[2]>-.999 || Math.hypot(...o.spot.map((v,c)=>v-q.spot[c]))>.12 || Math.abs(o.r[3]-o.r[1]-q.r[3]+q.r[1])>.03) continue
      if (!seen) {
        const of=[]
        for (let t=0;t<T;t++) if (!clear[t]) of.push(t)
        seen=new Float64Array(T)
        glimpse(some(g,t=>!clear[t]),row.bounds).forEach((v,i)=>{seen[of[i]]=v})
      }
      const a=seen[q.t]+seen[q.t+1], b=seen[o.t]+seen[o.t+1]
      if (!a && b) {inner.add(q); q.twin=o}
    }
  }
  const outer=panes.filter(q=>!inner.has(q))
  // Panes of one plane that touch each other but for a bar are one window.
  const planes=new Map(), windows=[]
  for (const q of outer) {
    const k=[q.n[0],q.n[2]].map(x=>Math.round(x*50)).join()
    let list=planes.get(k)
    if (!list) planes.set(k,list=[])
    let one=list.find(f=>f.n[0]*q.n[0]+f.n[2]*q.n[2]>.99995 && Math.abs(f.at-(q.at+(f.n[0]*f.mid[0]+f.n[2]*f.mid[1]-q.n[0]*f.mid[0]-q.n[2]*f.mid[1])))<.012)
    if (!one) list.push(one={n:q.n,s:q.s,at:q.at,mid:[p[3*q.ids[0]],p[3*q.ids[0]+2]],panes:[]})
    // All in the axes of the plane.
    q.r[0]=Infinity; q.r[2]=-Infinity
    for (const v of q.ids) {const u=dot(3*v,one.s); q.r[0]=Math.min(q.r[0],u); q.r[2]=Math.max(q.r[2],u)}
    q.f=one
    one.panes.push(q)
  }
  const gap=.16
  for (const list of planes.values()) for (const f of list) {
    const rest=new Set(f.panes)
    for (const first of f.panes) {
      if (!rest.delete(first)) continue
      const some=[first]
      for (const a of some) for (const b of rest) {
        const x=Math.max(a.r[0],b.r[0])-Math.min(a.r[2],b.r[2]), y=Math.max(a.r[1],b.r[1])-Math.min(a.r[3],b.r[3])
        if (x<gap && y<gap && (x<-.05 || y<-.05)) {rest.delete(b); some.push(b)}
      }
      const box=some.reduce((m,{r})=>[Math.min(m[0],r[0]),Math.min(m[1],r[1]),Math.max(m[2],r[2]),Math.max(m[3],r[3])],[1e9,1e9,-1e9,-1e9])
      windows.push({f,panes:some,box})
    }
  }
  // Thin pieces before the glass: which windows are they part of?
  const n=P.n, lo=new Float64Array(3*n).fill(1e9), hi=new Float64Array(3*n).fill(-1e9)
  for (let t=0;t<T;t++) for (let k=0;k<3;k++) for (let c=0;c<3;c++) {const x=p[3*index[3*t+k]+c], i=3*P.of[t]+c; lo[i]=Math.min(lo[i],x); hi[i]=Math.max(hi[i],x)}
  const inks=P.list.map(q=>q.code), isGlass=q=>(inks[q]&255)===1, gone=new Uint8Array(T), used=new Uint8Array(n), moved=new Float64Array(p.length), quads=[], note={panes:panes.length,windows:0,bars:0,plates:0,strips:0,kept:0}
  const extent=(q,f)=>{
    const r=[1e9,1e9,1e9,-1e9,-1e9,-1e9]
    for (const t of P.list[q].t) for (let k=0;k<3;k++) {const v=3*index[3*t+k], x=[dot(v,f.n)-f.at,dot(v,f.s),p[v+1]]; for (let c=0;c<3;c++) {r[c]=Math.min(r[c],x[c]); r[c+3]=Math.max(r[c+3],x[c])}}
    return r
  }
  const paneOf=new Map(outer.map(q=>[q.t,q]))
  for (const q of inner) {
    gone[q.t]=gone[q.t+1]=1
    // And the rim of such a box.
    const box=P.of[q.t]
    if (box===P.of[q.twin.t] && P.list[box].t.length<13) for (const t of P.list[box].t) if (t!==q.twin.t && t!==q.twin.t+1) gone[t]=1
  }
  note.inner=inner.size
  for (const w of windows) {
    const {f,box}=w, corner=[[box[0],0],[box[2],0]].map(([u])=>[0,2].map(c=>f.n[c]*f.at+f.s[c]*u))
    const x0=Math.min(corner[0][0],corner[1][0])-.3, x1=Math.max(corner[0][0],corner[1][0])+.3, z0=Math.min(corner[0][1],corner[1][1])-.3, z1=Math.max(corner[0][1],corner[1][1])+.3
    w.bars=[]
    w.loose=[]
    w.behind=[]
    for (let q=0;q<n;q++) {
      if (used[q] || lo[3*q]>x1 || hi[3*q]<x0 || lo[3*q+2]>z1 || hi[3*q+2]<z0 || lo[3*q+1]>box[3]+.2 || hi[3*q+1]<box[1]-.2) continue
      if (P.list[q].tris>400) continue
      const e=extent(q,f), du=e[4]-e[1], dv=e[5]-e[2]
      if (e[1]>box[2]+.05 || e[4]<box[0]-.05 || e[2]>box[3]+.05 || e[5]<box[1]-.05) continue
      if (isGlass(q) && clear[P.list[q].t[0]]) continue
      const slim=Math.min(du,dv)<=o.wide && e[0]>-.08 && e[0]<.06 && e[3]>.015 && e[3]<o.deep && Math.max(du,dv)>.2 && !isGlass(q)
      if (e[3]<.003 && e[0]+e[3]<-.006 && e[0]>-.2 && !isGlass(q) && e[1]>box[0]-.15 && e[4]<box[2]+.15 && e[2]>box[1]-.2 && e[5]<box[3]+.2 && Math.max(du,dv)>.3) {w.behind.push({q,e}); continue}
      const inside=e[1]>box[0]-.12 && e[4]<box[2]+.12 && e[2]>box[1]-.16 && e[5]<box[3]+.16
      if (slim && inside && !(o.roof ? /^(masonry|brick|granite)/ : /^(masonry|brick|granite|roof)/).test(P.list[q].ink)) w.bars.push({q,e,upright:dv>du,ink:inks[q]})
      else if (e[0]+e[3]>.005 && e[0]>-.004 && e[0]<.06 && e[3]<.12 && inside) w.loose.push({q,e})
    }
  }
  const own=rooms(g,clear,row.origin)
  for (const w of windows) {
    const {f,box}=w
    if (!w.bars.length) continue
    // The colour of the frame: that of the bars along the edges of panes.
    const votes=new Map(), edge=b=>w.panes.some(({r})=>b.upright ? [r[0],r[2]].some(x=>x>b.e[1]-.03 && x<b.e[4]+.03) && Math.min(b.e[5],r[3])-Math.max(b.e[2],r[1])>.7*(r[3]-r[1])
      : [r[1],r[3]].some(y=>y>b.e[2]-.03 && y<b.e[5]+.03) && Math.min(b.e[4],r[2])-Math.max(b.e[1],r[0])>.7*(r[2]-r[0]))
    for (const b of w.bars) {
      b.edge=edge(b)
      if (b.edge) votes.set(b.ink,(votes.get(b.ink) ?? 0)+Math.max(b.e[4]-b.e[1],b.e[5]-b.e[2])*Math.min(b.e[4]-b.e[1],b.e[5]-b.e[2]))
    }
    if (!votes.size) continue
    const ink=[...votes].sort((a,b)=>b[1]-a[1])[0][0], frame=w.bars.filter(b=>b.edge && close(b.ink,ink,o.own)), cross=w.bars.filter(b=>!frame.includes(b) && close(b.ink,ink,o.own))
    // Is every bar in its place at an edge of all panes that it touches?
    for (const b of [...frame]) for (const {r} of w.panes) {
      const mu=(b.e[1]+b.e[4])/2, mv=(b.e[2]+b.e[5])/2
      if (b.upright ? mu>r[0]+.06 && mu<r[2]-.06 && Math.min(b.e[5],r[3])-Math.max(b.e[2],r[1])>.1 : mv>r[1]+.06 && mv<r[3]-.06 && Math.min(b.e[4],r[2])-Math.max(b.e[1],r[0])>.1) {
        if (!cross.includes(b)) cross.push(b)
        b.both=true
      }
    }
    if (!frame.length) continue
    note.windows++
    // How far the plate and the panes come forward.
    const deep=Math.max(...frame.map(b=>b.e[3]))
    let plate=Math.min(o.plate,Math.max(.02,deep-.07)), up=plate+Math.min(o.pane-o.plate,.03+Math.max(0,deep-.08))
    // The lamp behind a pane follows from the place of its middle in a grid of rooms.
    const room=(u,y,out)=>[row.origin[0]+f.n[0]*(f.at+out)+f.s[0]*u,row.origin[1]+y,row.origin[2]+f.n[2]*(f.at+out)+f.s[2]*u].map((x,k)=>Math.floor(x/(k===1 ? 2.65 : 4.6))).join()
    const same=(q,c,up)=>!own[q.t] || [-.004,0,.004].every(e=>room((q.r[0]+q.r[2])/2,(q.r[1]+q.r[3])/2,0)===room((c[0]+c[2])/2+(up ? e : 0),(c[1]+c[3])/2,up+(up ? e : 0)))
    const wrong=up=>w.panes.reduce((t,q)=>t+!same(q,q.r,up),0)
    // Blinds and what else hangs on the pane moves with it.
    const hang=up=>{
      for (const {q,e} of w.loose) {
        if (used[q]) continue
        const mu=(e[1]+e[4])/2, mv=(e[2]+e[5])/2, on=w.panes.find(({r})=>mu>r[0] && mu<r[2] && mv>r[1] && mv<r[3])
        if (!on) continue
        used[q]=1
        for (const t of P.list[q].t) for (let k=0;k<3;k++) {
          const v=3*index[3*t+k], u=dot(v,f.s), y=p[v+1], cu=Math.min(on.new[2],Math.max(on.new[0],u)), cy=Math.min(on.new[3],Math.max(on.new[1],y))
          for (let c=0;c<3;c++) moved[v+c]=f.n[c]*up+f.s[c]*(cu-u)+(c===1 ? cy-y : 0)
          if (k===0 && P.list[q].tris===12 && normal[v]*f.n[0]+normal[v+2]*f.n[2]<100) gone[t]=1
        }
      }
    }
    if (wrong(.045)<wrong(up)) {
      plate=Math.min(plate,.01)
      up=.045
    }
    // On the border of two rooms: the window stays as it is near by.
    if (wrong(up) && wrong(0)<wrong(up)) {
      for (const q of w.panes) {q.new=q.r.slice(); q.up=0}
      hang(.02)
      note.left=(note.left ?? 0)+1
      continue
    }
    // Cut the panes back.
    const news=[]
    for (const q of w.panes) {
      const [u0,v0,u1,v1]=q.r, c=[u0,v0,u1,v1]
      for (const b of frame) {
        const [,a0,b0,D,a1,b1]=b.e
        if (b.upright) {
          if (Math.min(b1,v1)-Math.max(b0,v0)<.5*(v1-v0)) continue
          const more=o.slant*D
          if (a0<u0+.03 && a1>u0-.01 && a1<u1) c[0]=Math.max(c[0],a1+more)
          if (a1>u1-.03 && a0<u1+.01 && a0>u0) c[2]=Math.min(c[2],a0-more)
        } else {
          if (Math.min(a1,u1)-Math.max(a0,u0)<.5*(u1-u0)) continue
          const more=o.slantUp*D
          if (b0<v0+.03 && b1>v0-.01 && b1<v1) c[1]=Math.max(c[1],b1+more)
          if (b1>v1-.03 && b0<v1+.01 && b0>v0) c[3]=Math.min(c[3],b0-more)
        }
      }
      // Not less than half of it, and what has a lamp behind it must stay large enough for one,
      // what is too tall for a lamp too tall.
      const lamp=own[q.t], tall=[4.62,4.5].find(x=>v1-v0>x) ?? 0, need=[Math.max(.45*(u1-u0),lamp ? .43 : 0),Math.max(.5*(v1-v0),lamp ? 1.15 : 0,tall && tall+.006)]
      for (const k of [0,1]) {
        const lack=need[k]-(c[k+2]-c[k])
        if (lack>0) {
          const a=c[k]-q.r[k], b=q.r[k+2]-c[k+2], s=Math.min(1,lack/((a+b) || 1))
          c[k]-=a*s; c[k+2]+=b*s
        }
      }
      if (!same(q,c,up)) {
        // Even on both sides, then its middle stays.
        for (const k of [0,1]) {
          const x=Math.max(c[k]-q.r[k],q.r[k+2]-c[k+2])
          c[k]=q.r[k]+Math.min(x,(q.r[k+2]-q.r[k]-need[k])/2); c[k+2]=q.r[k+2]-Math.min(x,(q.r[k+2]-q.r[k]-need[k])/2)
        }
      }
      news.push([q,c])
    }
    // The plate: as large as the frame, or one for each pane where the window is no rectangle.
    const all=frame.reduce((m,{e,upright})=>upright ? [Math.min(m[0],e[1]),m[1],Math.max(m[2],e[4]),m[3]] : [m[0],Math.min(m[1],e[2]),m[2],Math.max(m[3],e[5])],box.slice())
    const size=r=>(r[2]-r[0])*(r[3]-r[1]), apart=w.panes.filter((q,i)=>!w.panes.slice(0,i).some(o=>Math.min(o.r[2],q.r[2])-Math.max(o.r[0],q.r[0])>.5*(q.r[2]-q.r[0]) && Math.min(o.r[3],q.r[3])-Math.max(o.r[1],q.r[1])>.5*(q.r[3]-q.r[1])))
    // Two panes behind each other fill a window once only.
    let full=apart.reduce((t,q)=>t+size(q.r),0)/size(box)>.93
    // A shop front with a door beside it is no rectangle, however small the rest.
    if (full && w.panes.length>1) for (let u=box[0]+.1;u<box[2] && full;u+=.2) for (let y=box[1]+.1;y<box[3] && full;y+=.2) full=w.panes.some(({r})=>u>r[0]-.13 && u<r[2]+.13 && y>r[1]-.13 && y<r[3]+.13)
    const plates=full ? [all] : w.panes.map(({r})=>frame.reduce((m,{e,upright})=>{
      if (Math.min(e[4],r[2])-Math.max(e[1],r[0])<-.02 || Math.min(e[5],r[3])-Math.max(e[2],r[1])<-.02) return m
      if (upright) return Math.min(e[5],r[3])-Math.max(e[2],r[1])<.5*(r[3]-r[1]) ? m : [Math.min(m[0],e[1]),m[1],Math.max(m[2],e[4]),m[3]]
      return Math.min(e[4],r[2])-Math.max(e[1],r[0])<.5*(r[2]-r[0]) ? m : [m[0],Math.min(m[1],e[2]),m[2],Math.max(m[3],e[5])]
    },r.slice()))
    for (const r of plates) quads.push({f,r,at:f.at+plate,ink,plate:true})
    note.plates+=plates.length
    if (full) for (const {q,e} of w.behind) if (!used[q] && e[1]>all[0]-.03 && e[4]<all[2]+.03 && e[2]>all[1]-.03 && e[5]<all[3]+.03) {
      used[q]=1
      for (const t of P.list[q].t) gone[t]=1
      note.behind=(note.behind ?? 0)+1
    }
    if (o.fins) for (const b of [...frame,...cross]) if (b.upright || o.finsLevel) {
      const [,a0,b0,D,a1,b1]=b.e
      const tip=Math.min(D+o.out,up+.8*D)
      if (tip-up<.02) continue
      if (b.upright) quads.push({fin:true,f,u:(a0+a1)/2,y:[b0,b1],out:[f.at+plate,f.at+tip],ink:b.ink})
      else quads.push({fin:true,level:true,f,u:[a0,a1],y:(b0+b1)/2,out:[f.at+plate,f.at+tip],ink:b.ink})
      note.fins=(note.fins ?? 0)+1
    }
    for (const b of cross) {
      quads.push({f,r:[b.e[1],b.e[2],b.e[4],b.e[5]],at:f.at+Math.max(b.e[3],up+.04),ink:b.ink})
      note.strips++
    }
    for (const b of new Set([...frame,...cross])) {
      used[b.q]=1
      for (const t of P.list[b.q].t) gone[t]=1
      note.bars++
    }
    for (const [q,c] of news) {
      q.new=c
      q.up=up
    }
    // Free of the pane by more than the grid of the far places.
    hang(up+.02)
  }
  // Balconies: what follows metre by metre becomes one long piece.
  const long=[]
  if (o.runs && !row.glazing) {
    const kinds=new Map()
    P.list.forEach((q,i)=>{
      if (used[i] || q.tris!==12) return
      const glass=isGlass(i), see=glass && clear[q.t[0]]
      if (glass && !see) return
      // Its axis lies level: the longest edge that does, and the box is square on it.
      const es=[]
      for (const t of q.t) for (let k=0;k<3;k++) {const a=3*index[3*t+k], b=3*index[3*t+(k+1)%3], d=[p[b]-p[a],p[b+1]-p[a+1],p[b+2]-p[a+2]], l=Math.hypot(...d); if (Math.abs(d[1])<.004 && l>.3) es.push([l,d[0]/l,d[2]/l])}
      if (!es.length) return
      let best
      for (const [,x,z] of es) {
        const r=[1e9,1e9,-1e9,-1e9]
        for (const t of q.t) for (let k=0;k<3;k++) {const a=3*index[3*t+k], u=p[a]*x+p[a+2]*z, w=p[a+2]*x-p[a]*z; r[0]=Math.min(r[0],u); r[1]=Math.min(r[1],w); r[2]=Math.max(r[2],u); r[3]=Math.max(r[3],w)}
        if (!best || r[3]-r[1]<best.r[3]-best.r[1]) best={x,z,r}
      }
      const {x,z,r}=best, y0=lo[3*i+1], y1=hi[3*i+1], thick=r[3]-r[1], length=r[2]-r[0]
      if (length<.3 || thick>(see ? .05 : .11) || (see ? y1-y0<.3 || y1-y0>2.2 : y1-y0>.12)) return
      const mid=(r[1]+r[3])/2, end=u=>[u*x-mid*z,u*z+mid*x]
      const key=[q.code,Math.round(y0*50),Math.round(y1*50),Math.round(thick*100)].join()
      if (!kinds.has(key)) kinds.set(key,[])
      kinds.get(key).push({i,y0,y1,thick,see,code:q.code,a:end(r[0]),b:end(r[2])})
    })
    const far=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1])
    for (const list of kinds.values()) {
      const rest=new Set(list)
      for (const first of list) {
        if (!rest.delete(first)) continue
        let line=[first.a,first.b], members=[first]
        for (let again=true;again;) {
          again=false
          for (const q of rest) for (const [a,b] of [[q.a,q.b],[q.b,q.a]]) {
            const e=line.at(-1), s=line[0], bend=(u,v,w,x)=>{const d=[v[0]-u[0],v[1]-u[1]], f=[x[0]-w[0],x[1]-w[1]]; return (d[0]*f[0]+d[1]*f[1])/Math.hypot(...d)/Math.hypot(...f)}
            if (far(e,a)<.13 && bend(line.at(-2),e,a,b)>.985) line.push(a,b)
            else if (far(s,a)<.13 && bend(line[1],s,a,b)>.985) line.unshift(b,a)
            else continue
            rest.delete(q)
            members.push(q)
            again=true
            break
          }
        }
        if (members.length<2) continue
        const thin=(from,to)=>{
          const a=line[from], b=line[to], l=far(a,b) || 1
          let most=0, at=0
          for (let k=from+1;k<to;k++) {const h=Math.abs((line[k][0]-a[0])*(b[1]-a[1])-(line[k][1]-a[1])*(b[0]-a[0]))/l; if (h>most) {most=h; at=k}}
          return most>o.bend ? [...thin(from,at).slice(0,-1),...thin(at,to)] : [a,b]
        }
        const points=thin(0,line.length-1)
        long.push({points,...first})
        for (const m of members) {used[m.i]=1; for (const t of P.list[m.i].t) gone[t]=1}
        note.runs=(note.runs ?? 0)+1
        note.inRuns=(note.inRuns ?? 0)+members.length
      }
    }
  }
  // Put it together: every pane gets corners of its own.
  const position=[], fin=[], nor=[], ids=[], out={}
  const place=new Map(), vertex=(x,m,ink)=>{position.push(...x); nor.push(...m); fin.push(ink>>>24,ink>>>16&255,ink>>>8&255,ink&255); return position.length/3-1}
  const from=[], what=[], loose=t=>{for (let k=0;k<3;k++) {const i=3*index[3*t+k]; if (moved[i] || moved[i+1] || moved[i+2]) return true} return false}
  for (let t=0;t<T;t++) {
    if (gone[t]) continue
    const q=paneOf.get(t)
    if (q?.new) {
      // Corner by corner as near by, so that the lamp keeps its pattern.
      const shift=up=>{
        const v=q.ids.map(i=>{
          const u=dot(3*i,q.f.s), y=p[3*i+1], mid=[(q.r[0]+q.r[2])/2,(q.r[1]+q.r[3])/2], nu=u<mid[0] ? q.new[0] : q.new[2], ny=y<mid[1] ? q.new[1] : q.new[3]
          return [p[3*i]+q.f.n[0]*up+q.f.s[0]*(nu-u),ny,p[3*i+2]+q.f.n[2]*up+q.f.s[2]*(nu-u)]
        })
        // Equal places stay equal to the last bit.
        for (let a=0;a<4;a++) for (let b=0;b<a;b++) for (const c of [0,1,2]) if (Math.abs(v[a][c]-v[b][c])<2e-4) v[a][c]=v[b][c]
        return v.map(x=>x.map(y=>Math.round(y*8192)/8192))
      }
      const v=shift(q.up).map((x,k)=>vertex(x,normal.subarray(3*q.ids[k],3*q.ids[k]+3),code(t)))
      q.at=ids.length/3
      ids.push(v[0],v[1],v[2],v[0],v[2],v[3])
      from.push([t,q.at],[t+1,q.at+1])
      what.push(1,1)
      t++
      continue
    }
    for (let k=0;k<3;k++) {
      const i=index[3*t+k]
      if (!place.has(i)) place.set(i,vertex([0,1,2].map(c=>p[3*i+c]+moved[3*i+c]),normal.subarray(3*i,3*i+3),(finish[4*i]<<24|finish[4*i+1]<<16|finish[4*i+2]<<8|finish[4*i+3])>>>0))
      ids.push(place.get(i))
    }
    from.push([t,ids.length/3-1])
    what.push(loose(t) ? 7 : 0)
  }
  const last=ids.length/3
  // The page turns the normal of what it sees from behind: the corners have to run round it.
  const free=(points,m,ink,is)=>{
    what.push(is,is)
    const [a,b,c]=points, u=[0,1,2].map(k=>b[k]-a[k]), w=[0,1,2].map(k=>c[k]-a[k])
    if ((u[1]*w[2]-u[2]*w[1])*m[0]+(u[2]*w[0]-u[0]*w[2])*m[1]+(u[0]*w[1]-u[1]*w[0])*m[2]<0) points.reverse()
    const q=points.map(x=>vertex(x,m.map(x=>Math.round(127*x)),ink))
    ids.push(q[0],q[1],q[2],q[0],q[2],q[3])
  }
  for (const {f,r,at,ink,fin,level,u,y,out,plate} of quads) {
    if (!fin) free([[r[0],r[1]],[r[2],r[1]],[r[2],r[3]],[r[0],r[3]]].map(([u,y])=>[f.n[0]*at+f.s[0]*u,y,f.n[2]*at+f.s[2]*u]),f.n,ink,at>f.at+.06 && !plate ? 4 : 2)
    else if (level) free([[u[0],out[0]],[u[1],out[0]],[u[1],out[1]],[u[0],out[1]]].map(([u,w])=>[f.n[0]*w+f.s[0]*u,y,f.n[2]*w+f.s[2]*u]),[0,-1,0],ink,3)
    else free([[out[0],y[0]],[out[1],y[0]],[out[1],y[1]],[out[0],y[1]]].map(([w,y])=>[f.n[0]*w+f.s[0]*u,y,f.n[2]*w+f.s[2]*u]),f.s,ink,3)
  }
  const middle=[(row.bounds[0]+row.bounds[3])/2,(row.bounds[2]+row.bounds[5])/2]
  for (const {points,y0,y1,thick,see,code} of long) for (let k=1;k<points.length;k++) {
    const [a,b]=[points[k-1],points[k]], l=Math.hypot(b[0]-a[0],b[1]-a[1])
    let m=[(b[1]-a[1])/l,-(b[0]-a[0])/l]
    if (m[0]*(a[0]+b[0]-2*middle[0])+m[1]*(a[1]+b[1]-2*middle[1])<0) m=m.map(x=>-x)
    // Glass blends twice, so it keeps its two sides. A rail shows its outer one.
    for (const side of see ? [1,-1] : [1]) {
      const by=side*thick/2
      free([[a,y0],[b,y0],[b,y1],[a,y1]].map(([q,y])=>[q[0]+m[0]*by,y,q[1]+m[1]*by]),[side*m[0],0,side*m[1]],code,see ? 6 : 5)
    }
  }
  // Groups of see-through panes stand at the end of the index: what is new goes before them.
  const tail=(row.glazing ?? []).reduce((t,x)=>t+x[1],0), order=[]
  for (let t=0;t<last-tail;t++) order.push(t)
  for (let t=last;t<ids.length/3;t++) order.push(t)
  for (let t=last-tail;t<last;t++) order.push(t)
  const array=Uint32Array.from(order.flatMap(t=>[ids[3*t],ids[3*t+1],ids[3*t+2]])), where=new Map(order.map((t,i)=>[t,i]))
  const mesh={n:position.length/3,count:array.length,position:new Float32Array(position),finish:Uint8Array.from(fin),normal:Int8Array.from(nor),index:position.length/3<65536 ? Uint16Array.from(array) : array}
  const after=rooms(mesh,marked(row,mesh),row.origin)
  let other=0
  for (const [a,b] of from) if (own[a]!==after[where.get(b)]) other++
  note.otherRooms=other/2
  note.triangles=[T,mesh.count/3]
  return {pairs:from.map(([a,b])=>[a,where.get(b)]),mesh,note,what:order.map(t=>what[t]),ofRooms:from.filter(([a,b])=>own[a]!==after[where.get(b)]).map(([a])=>a)}
}

if (process.argv[1]===import.meta.filename) {
  const here=import.meta.dirname, P=(process.env.DATA ?? 'public/')+'buildings/', set={}, codes=[]
  for (const a of process.argv.slice(2)) {
    const [k,v]=a.split('=')
    if (v===undefined) codes.push(k)
    else set[k]=+v
  }
  const rows=JSON.parse(fs.readFileSync(P+'index.json'))
  fs.mkdirSync(join(here,process.env.OUT ?? 'near3/buildings/horizon'),{recursive:true})
  for (const c of codes) {
    const row=rows.find(r=>r.code===c), {mesh,note}=windows(open(P+row.uid+'.bin'),row,set)
    fs.writeFileSync(join(here,process.env.OUT ?? "near3/buildings",row.uid+'.bin'),gzipSync(encode(mesh),{level:6}))
    console.log(c,JSON.stringify(note))
  }
}
