// Leaves, twigs, pebbles: many small things with nothing behind them. One in
// several stays and is as large as all of these together, so that a tree or a
// hedge stays as dense and as green as it was. A leaf is a triangle, a twig a strip.

// Metres: the longest small thing, and how large leaves and twigs may grow.
const small=.7, longest=3.5, leaf=.6, twig=.09

export function scatter(s,o,{open,missing,bare}) {
  const {n,piece,side,corners,position:p,face,area,kind,ink}=s, groups=new Map(), found=[], replaced=new Set()
  for (let i=0;i<n;) {
    let j=i, gain=0, free=0, large=i, ok=true
    const sides=new Set()
    while (j<n && piece[j]===piece[i]) {
      if (area[j]>area[large]) large=j
      sides.add(side[j++])
    }
    for (const q of sides) if (open[q]) {gain+=missing[q]; free+=bare[q]} else ok=false
    const from=i, to=j
    i=j
    if (!ok || free<=0 || free<.5*gain || kind[from]===1) continue
    let far=0, axis
    for (let t=from;t<to;t++) for (let k=0;k<3;k++) {
      const a=3*corners[3*t+k], b=3*corners[3*t+(k+1)%3], d=[p[b]-p[a],p[b+1]-p[a+1],p[b+2]-p[a+2]], l=Math.hypot(...d)
      if (l>far) {far=l; axis=d}
    }
    if (far>longest || far<.01) continue
    axis=axis.map(x=>x/far)
    let normal=[...face.subarray(3*large,3*large+3)]
    const along=normal[0]*axis[0]+normal[1]*axis[1]+normal[2]*axis[2]
    normal=normal.map((x,k)=>x-along*axis[k])
    const l=Math.hypot(...normal)
    if (l<.1) continue
    normal=normal.map(x=>x/l)
    const across=[normal[1]*axis[2]-normal[2]*axis[1],normal[2]*axis[0]-normal[0]*axis[2],normal[0]*axis[1]-normal[1]*axis[0]]
    const lo=[Infinity,Infinity,Infinity], hi=[-Infinity,-Infinity,-Infinity], frame=[axis,across,normal]
    let flat=0
    for (let t=from;t<to;t++) {
      flat+=area[t]*Math.abs(face[3*t]*normal[0]+face[3*t+1]*normal[1]+face[3*t+2]*normal[2])
      for (let k=0;k<3;k++) {
        const v=3*corners[3*t+k]
        frame.forEach((e,c)=>{
          const x=p[v]*e[0]+p[v+1]*e[1]+p[v+2]*e[2]
          lo[c]=Math.min(lo[c],x)
          hi[c]=Math.max(hi[c],x)
        })
      }
    }
    const [length,width,thick]=hi.map((x,c)=>x-lo[c]), thin=length>5*width
    if (thin ? width>twig : length>small) continue
    // What it covers: a leaf less than its rectangle, a round twig more than its flat side.
    const share=Math.min(1,flat/(thick>.3*width ? 2 : to-from>1 && thick<1e-3 && 2*length*width<flat*1.5 ? 2 : 1)/(length*width)), centre=[0,1,2].map(k=>frame.reduce((m,e,c)=>m+e[k]*(lo[c]+hi[c])/2,0))
    const key=[kind[from],thin,...[0,1,2].map(k=>Math.round(12*Math.sqrt(ink[3*from+k]))),Math.round(Math.log(length)/.5),Math.round(Math.log(width+.002)/.5)].join()
    if (!groups.has(key)) groups.set(key,[])
    groups.get(key).push({centre,frame,length,width:Math.max(.003,width)*(thin && thick>.3*width ? 1.25 : 1),thin,share,free,sides,at:from})
  }
  for (const list of groups.values()) {
    if (list.length<8) continue
    const free=list.reduce((t,a)=>t+a.free,0), length=list.reduce((t,a)=>t+a.length,0)/list.length, width=list.reduce((t,a)=>t+a.width,0)/list.length, {thin}=list[0]
    const most=Math.floor(thin ? twig/width : (leaf/length)**2)
    const dear=k=>.7*free<o.least*(thin ? 2 : 1)*Math.ceil(list.length/k)
    let k=1
    while (k<most && dear(k)) k++
    if (dear(k)) continue
    for (let i=k>>1;i<list.length;i+=k) {
      const {centre,frame:[a,b,normal],length,width,share,at}=list[i], long=length/2*(thin ? 1 : Math.sqrt(1.5*k*share)), wide=thin ? width/2*k : k*share*length*width/2/long
      const point=(x,y)=>centre.map((c,q)=>c+x*long*a[q]+y*wide*b[q])
      found.push({points:thin ? [point(-1,-1),point(1,-1),point(1,1),point(-1,1)] : [point(-1,-1),point(1,0),point(-1,1)],normal,ink:ink.slice(3*at,3*at+3),kind:kind[at]})
    }
    for (const a of list) for (const q of a.sides) replaced.add(q)
  }
  return {found,replaced}
}
