// Hedges and bushes: many lumps that stick in each other. A box stands for each
// two metres of a hedge, a pointed one for a bush on its own.
import {sets} from './mesh.mjs'
import {dot} from './raster.mjs'

// Metres: how small and how large a lump is, and how much hedge goes into a box.
const least=.2, most=3, step=2

export function hedges(s,o,{clear,missing}) {
  const {n,piece,side,corners,position:p,area,kind,ink}=s, groups=new Map(), found=[], replaced=new Set()
  for (let i=0;i<n;) {
    let j=i, gain=0, all=0, large=0, seen=true
    const sides=new Set(), lo=[Infinity,Infinity,Infinity], hi=[-Infinity,-Infinity,-Infinity], from=i
    for (;j<n && piece[j]===piece[from];j++) {
      sides.add(side[j])
      all+=area[j]
      large=Math.max(large,area[j])
      for (let k=0;k<3;k++) for (let c=0;c<3;c++) {
        const x=p[3*corners[3*j+k]+c]
        lo[c]=Math.min(lo[c],x)
        hi[c]=Math.max(hi[c],x)
      }
    }
    i=j
    for (const q of sides) {
      gain+=missing[q]
      if (clear[q]) seen=false
    }
    const size=hi.map((x,c)=>x-lo[c]), wide=Math.max(...size)
    // Round all over: no flat side as a crate or a lamp has.
    if (!seen || kind[from]===1 || j-from<12 || wide>most || Math.min(...size)<Math.max(least,.25*wide) || large>.16*all) continue
    const [x,y,z]=ink.subarray(3*from,3*from+3), key=y>1.15*x && y>1.15*z ? 'green' : [x,y,z].map(x=>Math.round(8*Math.sqrt(x))).join()
    if (!groups.has(key)) groups.set(key,[])
    groups.get(key).push({lo,hi,size,centre:lo.map((x,c)=>(x+hi[c])/2),gain,sides,from})
  }
  let number=0
  for (const list of groups.values()) {
    if (list.length<6) continue
    // Those that touch are one hedge.
    const chain=sets(list.length), order=list.map((_,i)=>i).sort((a,b)=>list[a].lo[0]-list[b].lo[0])
    order.forEach((i,at)=>{
      const a=list[i]
      for (let k=at+1;k<order.length && list[order[k]].lo[0]<a.hi[0]+.1;k++) {
        const b=list[order[k]]
        if (b.lo[2]<a.hi[2]+.1 && b.hi[2]>a.lo[2]-.1 && b.lo[1]<a.hi[1] && b.hi[1]>a.lo[1]) chain.join(i,order[k])
      }
    })
    const hedge=new Map()
    list.forEach((a,i)=>{
      const r=chain.find(i)
      if (!hedge.has(r)) hedge.set(r,[])
      hedge.get(r).push(a)
    })
    for (const all of hedge.values()) {
      // In lengths of two metres, each beginning where most is left at one end.
      const rest=new Set(all), boxes=[]
      while (rest.size) {
        const first=[...rest].reduce((a,b)=>b.centre[0]+.37*b.centre[2]<a.centre[0]+.37*a.centre[2] ? b : a)
        const reach=Math.max(step,1.5*Math.max(first.size[0],first.size[2])), part=[...rest].filter(b=>Math.hypot(b.centre[0]-first.centre[0],b.centre[2]-first.centre[2])<=reach)
        for (const b of part) rest.delete(b)
        boxes.push(part)
      }
      if (all.reduce((t,a)=>t+a.gain,0)<6*boxes.length*o.least) continue
      number++
      for (const part of boxes) {
        const near=part.length>2 ? part : all.filter(b=>Math.hypot(b.centre[0]-part[0].centre[0],b.centre[2]-part[0].centre[2])<=2*step)
        const x=near.reduce((t,b)=>t+b.centre[0],0)/near.length, z=near.reduce((t,b)=>t+b.centre[2],0)/near.length
        let a=0, b=0
        for (const {centre:c} of near) {
          a+=(c[0]-x)**2-(c[2]-z)**2
          b+=2*(c[0]-x)*(c[2]-z)
        }
        // Along the hedge, across it and up. A lump fills four fifths of its box.
        const turn=Math.atan2(b,a)/2, along=[Math.cos(turn),0,Math.sin(turn)], across=[-along[2],0,along[0]], frame=[along,across,[0,1,0]]
        const lo=[0,0,0], hi=[0,0,0], single=part.length===1 && all.length===1
        frame.forEach((e,c)=>{
          const at=part.map(b=>dot(b.centre,e)), half=part.map(({size})=>(single ? .58 : .42)*(c===2 ? size[1] : (size[0]+size[2])/2))
          lo[c]=Math.min(...at.map((x,i)=>x-half[i]))
          hi[c]=Math.max(...at.map((x,i)=>x+half[i]))
          if (!c) return
          // Not as far as a single twig reaches.
          const m=at.reduce((t,x)=>t+x,0)/at.length, wide=1.5*Math.sqrt(at.reduce((t,x)=>t+(x-m)**2,0)/at.length)+half.reduce((t,x)=>t+x,0)/at.length
          lo[c]=Math.max(lo[c],m-wide)
          hi[c]=Math.min(hi[c],m+wide)
        })
        const point=q=>[0,1,2].map(k=>frame.reduce((t,e,c)=>t+e[k]*q[c],0)), at=part[0].from, colour={ink:ink.slice(3*at,3*at+3),kind:kind[at],seen:true,skin:'hedge '+number}
        if (single) {
          const m=lo.map((x,c)=>(x+hi[c])/2), top=[m[0],m[1],hi[2]], ring=[[hi[0],m[1],m[2]],[m[0],hi[1],m[2]],[lo[0],m[1],m[2]],[m[0],lo[1],m[2]]], foot=[m[0],m[1],lo[2]]
          for (let k=0;k<4;k++) for (const end of [top,foot]) {
            const points=[ring[k],ring[(k+1)%4],end].map(point)
            found.push({points,normal:outward(points,point(m)),...colour})
          }
          continue
        }
        for (const [c,up] of [[0,0],[0,1],[1,0],[1,1],[2,1]]) {
          const [d,e]=[0,1,2].filter(k=>k!==c), points=[[0,0],[1,0],[1,1],[0,1]].map(([u,v])=>{
            const q=[0,0,0]
            q[c]=up ? hi[c] : lo[c]
            q[d]=u ? hi[d] : lo[d]
            q[e]=v ? hi[e] : lo[e]
            return point(q)
          })
          found.push({points,normal:outward(points,point(lo.map((x,c)=>(x+hi[c])/2))),...colour})
        }
      }
      for (const a of all) for (const q of a.sides) replaced.add(q)
    }
  }
  return {found,replaced}
}

function outward(points,middle) {
  const [a,b,c]=points, u=b.map((x,k)=>x-a[k]), v=c.map((x,k)=>x-a[k]), n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]], l=Math.hypot(...n)
  const turn=n.reduce((t,x,k)=>t+x*(a[k]-middle[k]),0)<0 ? -1 : 1
  if (turn<0) points.reverse()
  return n.map(x=>x*turn/l)
}
