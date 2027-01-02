// The leaves of the shrubs in the beds and of the planting, given the outline of a leaf when they are loaded. In the files a leaf is two
// halves of two or three triangles with a notch between, up to 25 cm long: from near a heap of cut paper. Here each becomes a shoot of
// three smaller leaves that cover the same: pointed ovals, folded along the rib and bowed. Nothing more is fetched, the materials stay.
import * as T from 'three'
const {hypot,min,max,round,sin,cos}=Math
const dice=(n,k)=>{const v=Math.sin(n*12.9898+k*78.233)*43758.5453;return v-Math.floor(v)}
const unit=a=>{const l=hypot(...a)||1;return [a[0]/l,a[1]/l,a[2]/l]}, sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]], cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
const go=(a,b,k)=>[a[0]+b[0]*k,a[1]+b[1]*k,a[2]+b[2]*k], dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2]

// Writes leaves into plain lists; `paint` is the colour of the old leaf.
function writer(channels) {
  const P=[], N=[], C=[], I=[]
  const corner=(p,n,paint,k)=>{P.push(...p);N.push(...unit(n));for (let c=0;c<channels;c++) C.push(c<3?min(255,round(paint[c]*k)):paint[c]);return P.length/3-1}
  // foot, tip, rib = the normal of the blade, wide = its whole width. Six triangles at hand, two further off.
  const leaf=(foot,tip,rib,wide,paint,fine,bow=.10)=>{
    const way=sub(tip,foot), l=hypot(...way), d=unit(way), side=unit(cross(rib,d)), up=unit(cross(d,side)), at=(k,q,h)=>go(go(go(foot,d,l*k),side,wide*q),up,h*l)
    const left=go(up,side,-.42), right=go(up,side,.42)
    if (!fine) {
      const a=corner(foot,up,paint,.82), b=corner(at(.46,-.5,.07),left,paint,1.03), c=corner(at(1,0,-bow*.6),go(up,d,.3),paint,1.02), e=corner(at(.46,.5,.07),right,paint,.95)
      I.push(a,b,c,a,c,e)
      return
    }
    const a=corner(foot,up,paint,.80), m=corner(at(.48,0,.02),up,paint,1.20), t=corner(at(1,0,-bow),go(up,d,.45),paint,1.02)
    const l1=corner(at(.30,-.47,.06),left,paint,.98), l2=corner(at(.70,-.29,.03),left,paint,1.05), r1=corner(at(.30,.47,.06),right,paint,.90), r2=corner(at(.70,.29,.03),right,paint,.97)
    I.push(a,l1,m,l1,l2,m,l2,t,m,a,m,r1,r1,m,r2,r2,m,t)
  }
  return {P,N,C,I,corner,leaf}
}
// Old corners: foot, left, rib, right, tip. Halves lie one behind the other with the same foot and tip.
function shoot(w,seed,foot,tip,rib,wide,paint,fine,count) {
  const way=sub(tip,foot), l=hypot(...way), d=unit(way), side=unit(cross(rib,d)), up=unit(cross(d,side))
  const one=(from,turn,long,k)=>{
    const a=turn+(dice(seed,k)-.5)*.35, e=(dice(seed,k+4)-.5)*.5, out=unit(go(go([0,0,0],d,cos(a)),side,sin(a))), p=go(go(foot,d,l*from),up,l*.02*(k-1)), end=go(go(p,out,l*long),up,l*long*e)
    const tone=.86+.30*dice(seed,k+8), own=paint.map((c,i)=>i<3?c*tone*(i?1:.94+.16*dice(seed,k+11)):c)
    w.leaf(p,end,unit(go(up,cross(out,up),(dice(seed,k+6)-.5)*.9)),wide*(long<.6?.56:.64),own,fine)
  }
  one(.40,0,.62,0)
  one(.06,-.80,.54,1)
  if (count>2) one(.20,.80,.52,2)
}
// A shrub of the beds (Int16 corners, pigment). 'fine' is for the plants at hand, 'plain' for the rest, 'phone' never costs more than the file.
export function bedLeaves(g,name,mode) {
  const P=g.attributes.position.array, N=g.attributes.normal.array, C=g.attributes.pigment.array, I=g.index.array, n=P.length/3
  if (/Petal|Sedge/.test(name)) return /Sedge/.test(name)?sedge(g,mode):null
  const root=new Uint32Array(n).map((_,i)=>i), find=a=>{while (root[a]!==a) a=root[a]=root[root[a]];return a}
  for (let i=0;i<I.length;i+=3) { root[find(I[i])]=find(I[i+1]);root[find(I[i+1])]=find(I[i+2]) }
  const sets=new Map(), at=i=>[P[3*i]/32767,P[3*i+1]/32767,P[3*i+2]/32767], way=i=>[N[3*i],N[3*i+1],N[3*i+2]], paint=i=>[C[4*i],C[4*i+1],C[4*i+2],C[4*i+3]]
  for (let i=0;i<I.length;i+=3) { const k=find(I[i]);if (!sets.has(k)) sets.set(k,{from:n,t:[]});const s=sets.get(k);s.t.push(I[i],I[i+1],I[i+2]);s.from=min(s.from,I[i],I[i+1],I[i+2]) }
  const list=[...sets.values()].sort((a,b)=>a.from-b.from), w=writer(4), leaves=[], rest=[]
  for (let i=0;i<list.length;i++) {
    const a=list[i], b=list[i+1], own=s=>C[4*s.from+3]>0&&s.t.length<10
    if (b&&own(a)&&own(b)&&a.t.length>=6&&b.t.length>=6&&b.from-a.from<=5) { leaves.push([...new Set([...a.t,...b.t])].sort((u,v)=>u-v));i++ } else rest.push(a)
  }
  if (!leaves.length) return null
  for (const {t} of rest) { const now=new Map();for (const v of t) { if (!now.has(v)) now.set(v,w.corner(at(v),way(v),paint(v),1));w.I.push(now.get(v)) } }
  const spare=mode==='phone'?(I.length-w.I.length)/3-4*leaves.length:Infinity
  leaves.forEach((all,j)=>{
    // The foot is the first corner, the tip the one farthest from it; across lies the width.
    const a=all[0], foot=at(a), points=all.map(at), tip=points.reduce((m,q)=>hypot(...sub(q,foot))>hypot(...sub(m,foot))?q:m), d=unit(sub(tip,foot))
    const rib=unit([0,1,2].map(k=>all.reduce((m,v)=>m+way(v)[k],0))), side=unit(cross(rib,d)), off=points.map(q=>dot(sub(q,foot),side)), wide=max(...off)-min(...off)
    shoot(w,j+a,foot,tip,rib,wide,paint(a),mode==='fine',mode!=='phone'||2*(j+1)<=spare?3:2)
  })
  return packed(w)
}
function packed({P,N,C,I}) {
  const out=new T.BufferGeometry()
  out.setIndex(new T.BufferAttribute(Uint16Array.from(I),1))
  out.setAttribute('position',new T.BufferAttribute(Int16Array.from(P,v=>round(max(-1,min(1,v))*32767)),3,true))
  out.setAttribute('normal',new T.BufferAttribute(Int8Array.from(N,v=>round(v*127)),3,true))
  out.setAttribute('pigment',new T.BufferAttribute(Uint8Array.from(C),4,true))
  return out
}
// A sedge of the beds: a fountain of narrow blades in place of 32 wide ones that rise together and part at the top.
function sedge(g,mode) {
  const C=g.attributes.pigment.array, paint=[C[0],C[1],C[2],C[3]], w=writer(4), [count,parts,wide]=mode==='fine'?[84,4,.011]:mode==='phone'?[32,2,.021]:[64,2,.0155]
  for (let i=0;i<count;i++) {
    const turn=i*2.39996+dice(i,1)*.6, e=Math.sqrt((i+.5)/count), rise=1.50-.62*e*(.6+.4*dice(i,2)), bow=.5+1.5*e*dice(i,3)+.5*e, long=(.84+.36*dice(i,4))/parts, out=[cos(turn),0,sin(turn)], side=[-out[2],0,out[0]], tone=.72+.5*dice(i,5)
    let p=[out[0]*.07*e,-.5,out[2]*.07*e], last=null
    for (let k=0;k<=parts;k++) {
      const a=rise-bow*(k/parts)**1.5, up=unit([-out[0]*sin(a)*.7,cos(a)+.45,-out[2]*sin(a)*.7]), t=tone*(.42+.72*min(1,k/parts*1.4)), own=k===parts?paint.map((c,q)=>q===0?c*1.25:c):paint, h=wide*(1-.35*k/parts)
      const now=k===parts?[w.corner(p,up,own,t)]:[w.corner(go(p,side,-h),go(up,side,-.35),own,t),w.corner(go(p,side,h),go(up,side,.35),own,t)]
      if (last) now.length>1?w.I.push(last[0],last[1],now[0],last[1],now[1],now[0]):w.I.push(last[0],last[1],now[0])
      last=now
      const b=rise-bow*((k+.5)/parts)**1.5
      p=go(p,[out[0]*cos(b),sin(b),out[2]*cos(b)],long)
    }
  }
  return packed(w)
}
// The planting's own shrubs: 1,550 leaves of five corners each and bare stems. `share` of the leaves for the middle distance, each then larger.
export function shrubLeaves(g,target=0) {
  const P=g.attributes.position.array, N=g.attributes.normal.array, C=g.attributes.color.array, I=g.index.array, n=P.length/3, w=writer(3), at=i=>[P[3*i],P[3*i+1],P[3*i+2]], way=i=>[N[3*i],N[3*i+1],N[3*i+2]], paint=i=>[C[3*i],C[3*i+1],C[3*i+2]]
  const leaf=new Uint8Array(n), list=[]
  for (let i=0;i+11<I.length;) { const v=I[i+2], q=[2,1,0,3,2,0,2,4,1,3,4,2];if (v!==undefined&&q.every((k,j)=>I[i+j]===v+k)) { list.push(v);leaf.fill(1,v,v+5);i+=12 } else i+=3 }
  if (list.length<100) return null
  const stems=[]
  // The ends of the stems, a finger's breadth wide and hidden in leaves, are left away.
  for (let i=0;i<I.length;i+=3) if (!leaf[I[i]]) { const [a,b,c]=[at(I[i]),at(I[i+1]),at(I[i+2])];if (max(hypot(...sub(a,b)),hypot(...sub(b,c)),hypot(...sub(c,a)))>.05) stems.push(I[i],I[i+1],I[i+2]) }
  const now=new Map(), every=target?max(1,list.length/(target/3/2)):1
  if (!target) for (const v of stems) { if (!now.has(v)) now.set(v,w.corner(at(v),way(v),paint(v),1));w.I.push(now.get(v)) }
  const grow=Math.sqrt(every)
  let next=0
  list.forEach((v,j)=>{
    if (j<next) return
    next+=every
    const foot=at(v), tip=at(v+4), d=unit(sub(tip,foot)), far=k=>{const q=sub(at(k),foot);return hypot(...go(q,d,-dot(q,d)))}, rib=unit(way(v+2)), l=hypot(...sub(tip,foot)), tone=.88+.26*dice(j,1)
    const centre=go(foot,d,l/2), own=paint(v).map((c,i)=>c*tone*(i?1:.95+.14*dice(j,2)))
    w.leaf(go(centre,d,-l/2*grow),go(centre,d,l/2*grow),rib,max(.28*l,far(v+1)+far(v+3))*grow,own,!target)
  })
  const out=new T.BufferGeometry(), m=w.P.length/3
  out.setAttribute('position',new T.BufferAttribute(new Float32Array(w.P),3))
  out.setAttribute('normal',new T.BufferAttribute(Int8Array.from(w.N,v=>round(v*127)),3,true))
  out.setAttribute('color',new T.BufferAttribute(Uint8Array.from(w.C),3,true))
  out.setAttribute('uv',new T.BufferAttribute(new Float32Array(2*m),2))
  out.setIndex(new T.BufferAttribute(m<65536?Uint16Array.from(w.I):Uint32Array.from(w.I),1))
  return out
}
