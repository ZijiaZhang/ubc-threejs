// Rows of thin things: balusters, pickets, wires, louvres. One strip stands for
// two or more of them and is as wide as all of these together, so the row stays
// as dense as it was. Of rafters and fins, deeper than wide, some stay on edge.
import {sets} from './mesh.mjs'

// Metres: what counts as thin, how wide a strip may be, and how far apart strips
// may stand before a railing looks like a few posts.
const thick=.17, widest=.13, apart=.45

export function rows(s,o,{open,missing,bare,middle}) {
  const {n,piece,side,corners,position:p,face,kind,ink}=s, slim=new Map(), found=[], replaced=new Set(), boxes=[]
  for (let i=0;i<n;) {
    let j=i, gain=0, free=0
    const sides=new Set()
    while (j<n && piece[j]===piece[i]) sides.add(side[j++])
    let ok=true
    for (const q of sides) if (open[q]) {gain+=missing[q]; free+=bare[q]} else ok=false
    const from=i, to=j
    i=j
    if (!ok || !gain || kind[from]===1) continue
    // The longest edge gives the direction.
    let far=0, axis
    for (let t=from;t<to;t++) for (let k=0;k<3;k++) {
      const a=3*corners[3*t+k], b=3*corners[3*t+(k+1)%3], d=[p[b]-p[a],p[b+1]-p[a+1],p[b+2]-p[a+2]], l=Math.hypot(...d)
      if (l>far+1e-4) {far=l; axis=d}
    }
    if (far<.25) continue
    axis=axis.map(x=>x/far)
    if (axis[1]<0 || axis[1]===0 && axis[0]<0) axis=axis.map(x=>-x)
    // In a flat box the longest edge is a diagonal: take a straight one near it.
    let best=.02
    for (let t=from;t<to;t++) for (let k=0;k<3;k++) {
      const a=3*corners[3*t+k], b=3*corners[3*t+(k+1)%3], d=[p[b]-p[a],p[b+1]-p[a+1],p[b+2]-p[a+2]], l=Math.hypot(...d)
      if (l<.9*far) continue
      const c=(d[0]*axis[0]+d[1]*axis[1]+d[2]*axis[2])/l, m=[...Array(3).keys()].reduce((t,k)=>Math.max(t,Math.abs(d[k])/l),0)
      if (Math.abs(c)>.97 && m>best) {best=m; far=Math.max(far*.97,l); axis=d.map(x=>x/l*Math.sign(c))}
    }
    const lo=[Infinity,Infinity,Infinity], hi=[-Infinity,-Infinity,-Infinity]
    let a0=Infinity, a1=-Infinity
    const points=[]
    for (let t=from;t<to;t++) for (let k=0;k<3;k++) {
      const v=3*corners[3*t+k], q=[p[v],p[v+1],p[v+2]], a=q[0]*axis[0]+q[1]*axis[1]+q[2]*axis[2]
      points.push(q)
      a0=Math.min(a0,a); a1=Math.max(a1,a)
      for (let c=0;c<3;c++) {lo[c]=Math.min(lo[c],q[c]); hi[c]=Math.max(hi[c],q[c])}
    }
    const centre=lo.map((x,c)=>(x+hi[c])/2)
    let radius=0
    for (const q of points) {
      const d=q.map((x,c)=>x-centre[c]), a=d[0]*axis[0]+d[1]*axis[1]+d[2]*axis[2]
      radius=Math.max(radius,Math.hypot(...d.map((x,c)=>x-a*axis[c])))
    }
    if (2*radius>thick || a1-a0<5*radius) continue
    const v=3*from, key=[kind[from],...[0,1,2].map(k=>Math.round(ink[v+k]*200)),Math.round(Math.log(a1-a0)/.22),Math.round(Math.log(radius)/.3)].join()
    if (!slim.has(key)) slim.set(key,[])
    slim.get(key).push({centre,axis,points,length:a1-a0,radius,gain,free,sides,at:from})
  }
  let number=0
  for (const list of slim.values()) {
    if (list.length<4) continue
    // Join each with its nearest neighbours beside it.
    const cell=1.2, grid=new Map(), chain=sets(list.length), name=(x,y,z)=>x+','+y+','+z
    list.forEach((a,i)=>{
      a.cell=a.centre.map(x=>Math.floor(x/cell))
      const k=name(...a.cell)
      if (!grid.has(k)) grid.set(k,[])
      grid.get(k).push(i)
    })
    list.forEach((a,i)=>{
      const near=[]
      for (let x=-1;x<2;x++) for (let y=-1;y<2;y++) for (let z=-1;z<2;z++) for (const j of grid.get(name(a.cell[0]+x,a.cell[1]+y,a.cell[2]+z)) ?? []) {
        if (i===j) continue
        const b=list[j], d=b.centre.map((v,c)=>v-a.centre[c]), along=d[0]*a.axis[0]+d[1]*a.axis[1]+d[2]*a.axis[2]
        if (Math.abs(a.axis[0]*b.axis[0]+a.axis[1]*b.axis[1]+a.axis[2]*b.axis[2])<.98 || Math.abs(along)>.3*a.length) continue
        const across=d.map((v,c)=>v-along*a.axis[c]), l=Math.hypot(...across)
        if (l>1e-3 && l<1.2) near.push([l,j,across])
      }
      near.sort((u,v)=>u[0]-v[0])
      if (!near.length) return
      chain.join(i,near[0][1])
      const back=near.find(([l,,d])=>l<1.6*near[0][0] && d[0]*near[0][2][0]+d[1]*near[0][2][1]+d[2]*near[0][2][2]<-.8*l*near[0][0])
      if (back) chain.join(i,back[1])
    })
    const chains=new Map()
    list.forEach((a,i)=>{
      const r=chain.find(i)
      if (!chains.has(r)) chains.set(r,[])
      chains.get(r).push(a)
    })
    for (const run of chains.values()) {
      if (run.length<4) continue
      const {axis}=run[0], far=a=>run.reduce((m,b)=>{const l=Math.hypot(...b.centre.map((v,c)=>v-a.centre[c])); return l>m[0] ? [l,b] : m},[0,a])[1]
      const one=far(run[0]), two=far(one), d=two.centre.map((v,c)=>v-one.centre[c]), along=d[0]*axis[0]+d[1]*axis[1]+d[2]*axis[2]
      const line=d.map((v,c)=>v-along*axis[c]), l=Math.hypot(...line)
      if (l<.2) continue
      const dir=line.map(v=>v/l)
      run.forEach(a=>{a.place=a.centre[0]*dir[0]+a.centre[1]*dir[1]+a.centre[2]*dir[2]})
      run.sort((a,b)=>a.place-b.place)
      const pitch=l/(run.length-1)
      const extent=e=>run.reduce((t,a)=>{
        let lo=Infinity, hi=-Infinity
        for (const q of a.points) {
          const x=q[0]*e[0]+q[1]*e[1]+q[2]*e[2]
          lo=Math.min(lo,x); hi=Math.max(hi,x)
        }
        return t+(hi-lo)/run.length
      },0)
      const wide=extent(dir), deep=extent([axis[1]*dir[2]-axis[2]*dir[1],axis[2]*dir[0]-axis[0]*dir[2],axis[0]*dir[1]-axis[1]*dir[0]]), edge=deep>.06 && deep>1.6*wide
      const gain=run.reduce((t,a)=>t+a.gain,0), free=run.reduce((t,a)=>t+a.free,0)
      // Courses of brick before a wall only give it their colour.
      if (wide>(free>.5*gain ? .75 : .45)*pitch) continue
      let k=1
      const most=Math.max(1,Math.min(8,Math.floor(apart/pitch),edge ? 8 : Math.floor(widest/wide)))
      while (k<most && gain*(1-.04*k)<o.least*2*Math.ceil(run.length/k)) k++
      if (gain<o.least*Math.ceil(run.length/k)) continue
      number++
      for (let i=0;i<run.length;i+=k) {
        const some=run.slice(i,i+k), m=some.length
        if (m<=k/2 && i) continue
        const c=[0,1,2].map(x=>some.reduce((t,a)=>t+a.centre[x],0)/m), length=some.reduce((t,a)=>t+a.length,0)/m, b=some[m>>1].axis
        const before=run[Math.max(0,i-1)].centre, after=run[Math.min(run.length-1,i+m)].centre
        let e=after.map((x,q)=>x-before[q])
        const f=e[0]*b[0]+e[1]*b[1]+e[2]*b[2]
        e=e.map((x,q)=>x-f*b[q])
        const g=Math.hypot(...e)
        if (g<1e-3) continue
        e=e.map(x=>x/g)
        let normal=[b[1]*e[2]-b[2]*e[1],b[2]*e[0]-b[0]*e[2],b[0]*e[1]-b[1]*e[0]]
        const out=normal[0]*(c[0]-middle[0])+normal[1]*.01+normal[2]*(c[2]-middle[2])
        if (out<0) {normal=normal.map(x=>-x); e=e.map(x=>-x)}
        if (edge) [e,normal]=[normal,e.map(x=>-x)]
        const h=length/2, w=(edge ? deep : m*wide)/2, at=(x,y)=>c.map((v,q)=>v+x*w*e[q]+y*h*b[q])
        found.push({points:[at(-1,-1),at(1,-1),at(1,1),at(-1,1)],normal,ink:ink.slice(3*some[0].at,3*some[0].at+3),kind:kind[some[0].at],skin:free<.5*gain ? number : 0})
      }
      for (const a of run) for (const q of a.sides) replaced.add(q)
      const ends=run.flatMap(a=>[-1,1].map(z=>a.centre.map((x,c)=>x+z*a.length/2*a.axis[c])))
      boxes.push({dir,box:[0,1,2].map(c=>ends.reduce((m,q)=>Math.min(m,q[c]),Infinity)-.2).concat([0,1,2].map(c=>ends.reduce((m,q)=>Math.max(m,q[c]),-Infinity)+.2))})
    }
  }
  // The rails that hold them: without these a railing is no railing.
  const rails=new Set()
  for (const list of slim.values()) for (const {centre,axis,sides} of list) for (const {dir,box} of boxes) {
    if (centre.some((x,c)=>x<box[c] || x>box[c+3]) || Math.abs(axis[0]*dir[0]+axis[1]*dir[1]+axis[2]*dir[2])<.95) continue
    for (const q of sides) if (!replaced.has(q)) rails.add(q)
    break
  }
  return {strips:found,replaced,rails}
}
