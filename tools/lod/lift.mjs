import {dot,paint,parallel,project} from './raster.mjs'

// Faces that lie on each other flicker from far away. Sink the lower one until
// what is above stands clear of it. Panes stay where they are, their rooms are
// found by their place, so what lies on glass is lifted instead. The page itself, with
// its near plane at 11 cm, tells depths of 1 cm apart at 140 m, of 3 cm at 240 m and of
// 5 cm at 300 m. More room than this was tried: thin walls then sink into what is
// behind them, and the picture from 40 m gets worse.
const clear=.03, tight=.01, same=.995, reach=.12, rounds=80

// Names for a direction, one for storing and all under which its equals may be.
const step=.03, named=n=>n.map(x=>Math.round(x/step)+0).join()
const names=n=>n.reduce((all,x)=>[...new Set([-.3,.3].map(d=>Math.round(x/step+d)+0))].flatMap(q=>all.map(a=>[...a,q])),[[]]).map(q=>q.join())

// sides: [{q, list: its triangles, t: the largest of them, size, seen: square metres in
// all pictures together, box}], those that stay. A curved one comes facet by facet, and
// all its facets move alike. Returns how far to move each along its normal, and the
// panes that lie behind others.
export function lift(s,sides) {
  const {position:p,corners,face}=s, out=new Map(), blind=new Map()
  const moves=new Map(), list=sides.map(({q,list:of,t,size,seen,box})=>{
    if (!moves.has(q)) moves.set(q,{up:0})
    const glass=s.kind[t]===1
    const n=[face[3*t],face[3*t+1],face[3*t+2]], v=3*corners[3*t]
    const centre=t=>[0,1,2].map(k=>(p[3*corners[3*t]+k]+p[3*corners[3*t+1]+k]+p[3*corners[3*t+2]+k])/3)
    // Points spread over the side, more of them where a triangle is large.
    const middle=centre(t), points=[middle]
    let rest=.5
    for (const o of of) for (rest+=20*s.area[o]/size;rest>=1;rest--) {
      const i=points.length
      let u=(.7549*i)%1, v=(.5698*i)%1
      if (u+v>1) [u,v]=[1-u,1-v]
      points.push([0,1,2].map(k=>p[3*corners[3*o]+k]*(1-u-v)+p[3*corners[3*o+1]+k]*u+p[3*corners[3*o+2]+k]*v))
    }
    return {q,n,of,at:n[0]*p[v]+n[1]*p[v+1]+n[2]*p[v+2],size,seen,box,points,glass,move:moves.get(q),covered:new Set()}
  })
  const inside=(a,x)=>a.of.some(t=>{
    // Looking along the normal: the same side of all three edges.
    let sign=0
    for (let k=0;k<3;k++) {
      const a=3*corners[3*t+k], b=3*corners[3*t+(k+1)%3], n=face.subarray(3*t,3*t+3)
      const u=[p[b]-p[a],p[b+1]-p[a+1],p[b+2]-p[a+2]], w=[x[0]-p[a],x[1]-p[a+1],x[2]-p[a+2]]
      const c=(u[1]*w[2]-u[2]*w[1])*n[0]+(u[2]*w[0]-u[0]*w[2])*n[1]+(u[0]*w[1]-u[1]*w[0])*n[2]
      if (Math.abs(c)<1e-6) continue
      if (sign && c>0!==sign>0) return false
      sign=c
    }
    return true
  })
  // Which of two that look the same way lies above, and how close they come: they
  // need not be quite parallel, so only the places count where they meet.
  const above=[], backs=[]
  const pair=(a,b,turn)=>{
    let least=Infinity, most=-Infinity, sum=0, count=0
    const at=h=>{least=Math.min(least,h); most=Math.max(most,h); sum+=h; count++}
    const covered=[], under=[]
    a.points.forEach((x,i)=>{if (inside(b,x)) {at(dot(b.n,x)-b.at); under.push(i)}})
    b.points.forEach((x,i)=>{if (inside(a,x)) {at((a.at-dot(a.n,x))/turn); covered.push(i)}})
    if (!count) return
    let mean=sum/count
    // Of two in one plane the smaller one lies on top.
    if (Math.abs(mean)<.002 ? b.size<a.size || b.size===a.size && b.q<a.q : mean<0) {
      [a,b]=[b,a];
      [least,mean]=[-most,-mean]
      covered.splice(0,Infinity,...under)
    }
    if (mean>=2*reach || least>=reach) return
    if (a.glass && b.glass) {
      if (mean<clear) for (const i of covered) b.covered.add(i)
    } else above.push([a,b,Math.max(0,least)])
  }
  // The two sides of a slab or a panel must not come out through each other.
  const back=(a,b)=>{
    const thick=a.at+b.at
    if (thick>.002 && thick<.3 && (a.points.some(x=>inside(b,x)) || b.points.some(x=>inside(a,x)))) backs.push([a,b,thick])
  }
  list.sort((a,b)=>a.box[0]-b.box[0])
  list.forEach((a,i)=>{
    for (let j=i+1;j<list.length && list[j].box[0]<a.box[3]+reach;j++) {
      const b=list[j]
      const turn=a.n[0]*b.n[0]+a.n[1]*b.n[1]+a.n[2]*b.n[2]
      if (Math.abs(turn)<same || a.box[1]>b.box[4]+reach || a.box[4]<b.box[1]-reach || a.box[2]>b.box[5]+reach || a.box[5]<b.box[2]-reach) continue
      if (a.q===b.q) continue
      if (turn<0) back(a,b)
      else pair(a,b,turn)
    }
  })
  // A pane right behind others goes, or moves back as a dark one where it is larger.
  for (const a of list) {
    const share=a.covered.size/a.points.length
    if (share<.6) continue
    blind.set(a.q,share>.95)
    a.glass=false
  }
  // Little by little until all have room: the lower one sinks rather than that the upper
  // one rises, a pane does neither, and of the two sides of a slab the smaller one
  // yields: a wall has many ends of beams and floors behind it. Where there is no room for all, as between two
  // panes, the last rounds see to it that at least the order stays.
  const push=(a,b,far,rise,sink)=>{
    if (far<=0 || !(rise+sink)) return
    a.up=Math.min(.2,a.up+far*rise/(rise+sink))
    b.up=Math.max(-.2,b.up-far*sink/(rise+sink))
  }
  for (let round=0;round<rounds;round++) {
    const last=round>=rounds/2, room=last ? tight : clear
    for (const [a,b,h] of above) push(a.move,b.move,room-h-a.move.up+b.move.up,a.glass ? 0 : last ? .5 : .1,b.glass ? 0 : 1)
    for (const [a,b,thick] of backs) {
      const far=Math.min(room,thick)-thick-a.move.up-b.move.up, x=a.glass ? 0 : b.size, y=b.glass ? 0 : a.size
      if (far<=0 || !(x+y)) continue
      a.move.up+=far*x/(x+y)
      b.move.up+=far*y/(x+y)
    }
  }
  for (const [q,{up}] of moves) if (Math.abs(up)>1e-4) out.set(q,up)
  return [out,blind]
}

// A roof and the ceiling below it are often one plane drawn twice, and which of
// them one sees is chance. Give such a pair a thickness: the inner one moves, as
// shingles and bricks lie close on the outer one, and what lies in one plane with
// a pane goes behind it. Returns the places of the corners.
export function thicken(s,position,bounds,glass) {
  const {corners,side,area,face,sides,n}=s, out=position.slice(), size=new Float64Array(sides), first=new Int32Array(sides).fill(-1), list=[]
  for (let t=0;t<n;t++) {
    const q=side[t]
    size[q]+=area[t]
    if (first[q]<0 || area[t]>area[first[q]]) first[q]=t
  }
  const at=t=>[0,1,2].reduce((m,k)=>m+face[3*t+k]*position[3*corners[3*t]+k],0)
  const planes=new Map(), pairs=new Map(), box=new Map()
  for (let q=0;q<sides;q++) if (size[q]>1) list.push(q)
  for (const q of list) {
    const t=first[q], k=named([...face.subarray(3*t,3*t+3)])
    if (!planes.has(k)) planes.set(k,[])
    planes.get(k).push(q)
    box.set(q,[Infinity,Infinity,Infinity,-Infinity,-Infinity,-Infinity])
  }
  for (let t=0;t<n;t++) {
    const b=box.get(side[t])
    if (b) for (let k=0;k<9;k++) {
      const x=position[3*corners[3*t+(k/3|0)]+k%3]
      b[k%3]=Math.min(b[k%3],x)
      b[k%3+3]=Math.max(b[k%3+3],x)
    }
  }
  const meet=(b,c,near)=>[0,1,2].every(k=>Math.min(b[k+3],c[k+3])-Math.max(b[k],c[k])>=-near)
  // How far a side may come forward before it is in front of what covers it.
  const free=q=>{
    const t=first[q], h=at(t)
    let most=clear
    for (const p of names([...face.subarray(3*t,3*t+3)]).flatMap(k=>planes.get(k) ?? [])) {
      const gap=at(first[p])-h
      if (gap>.002 && gap-.005<most && meet(box.get(q),box.get(p),clear+.01)) most=Math.max(0,gap-.005)
    }
    return most
  }
  let sight
  for (const q of list) {
    const t=first[q], h=at(t), b=box.get(q)
    for (const p of names([...face.subarray(3*t,3*t+3)].map(x=>-x)).flatMap(k=>planes.get(k) ?? [])) {
      const thick=h+at(first[p])
      if (Math.abs(thick)>.012 || !meet(b,box.get(p),.013)) continue
      if (glass(t)) continue
      sight??=fronts(s,position,bounds,first)
      const front=sight[q]-sight[p], small=size[q]<.6*size[p] ? q : size[p]<.6*size[q] ? p : -1
      // A shop front drawn on a wall, but the wrong way round: one is to see it.
      if (small>=0 && Math.abs(thick)<.002 && sight[small]<0) {
        pairs.set(small,-tight-thick)
      } else if (front<0) {
        const own=free(q), other=free(p)
        if (own>=other || glass(first[p])) pairs.set(q,own-thick)
        else pairs.set(p,other-thick)
      }
      else if (glass(first[p])) pairs.set(q,-clear-thick)
    }
  }
  // What moves must not change places with what lies before or behind it.
  for (let round=0;round<8;round++) for (const [q,up] of pairs) {
    const t=first[q], h=at(t)
    for (const p of names([...face.subarray(3*t,3*t+3)]).flatMap(k=>planes.get(k) ?? [])) {
      const gap=at(first[p])-h, sign=Math.sign(gap), other=pairs.get(p) ?? 0
      if (p===q || Math.abs(gap)<.002 || Math.abs(gap)>4*clear || !meet(box.get(q),box.get(p),4*clear)) continue
      const less=Math.min(Math.abs(gap),.004)-sign*(gap+other-pairs.get(q))
      if (less<=0) continue
      const own=pairs.get(q), a=Math.max(0,sign*own), b=Math.max(0,-sign*other)
      if (!(a+b)) continue
      pairs.set(q,own-sign*Math.min(a,less*a/(a+b)))
      if (b) pairs.set(p,other+sign*Math.min(b,less*b/(a+b)))
    }
  }
  const moved=new Set()
  for (let t=0;t<n;t++) if (pairs.has(side[t])) for (let k=0;k<3;k++) {
    const v=corners[3*t+k]
    if (moved.has(v)) continue
    moved.add(v)
    for (let c=0;c<3;c++) out[3*v+c]+=pairs.get(side[t])*face[3*t+c]
  }
  return out
}

// Whether one sees each side from its front, above zero, or from behind.
function fronts({corners,side,face,n,sides},position,bounds,first) {
  const out=new Float64Array(sides), count=position.length/3, pixel=Math.max(.1,Math.sqrt((bounds[3]-bounds[0]+bounds[5]-bounds[2])*(bounds[4]-bounds[1]+3)/60000))
  let xy
  for (let i=0;i<18;i++) {
    const v=parallel(bounds,i*Math.PI/4+.2,i<8 ? .1 : i<16 ? .8 : -.7,pixel), ids=new Int32Array(v.W*v.H).fill(-1)
    xy=project(v,position,count,xy)
    paint(...xy,corners,0,n,v.W,v.H,new Float32Array(v.W*v.H).fill(-1e9),ids)
    for (const t of ids) if (t>=0) {
      const q=side[t], f=3*first[q]
      out[q]+=dot(face.subarray(f,f+3),v.to)>0 ? 1 : -1
    }
  }
  return out
}
