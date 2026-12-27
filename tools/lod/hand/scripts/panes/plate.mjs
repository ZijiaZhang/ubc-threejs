// Letters and small things as flat plates.
const {linear,screen}=await import('../../../look.mjs')
const inks=h=>[0,2,4].map(i=>linear[parseInt(h.slice(i,i+2),16)])

// The plate for one piece: a rectangle about its largest face, as pale as the piece covers it.
export function plate(g,q,rule) {
  const p=g.position, at=(t,k)=>{const v=3*g.index[3*t+k]; return [p[v],p[v+1],p[v+2]]}, sides=new Map()
  for (const t of q.t) {
    const [a,b,c]=[0,1,2].map(k=>at(t,k)), u=b.map((x,i)=>x-a[i]), w=c.map((x,i)=>x-a[i]), n=[u[1]*w[2]-u[2]*w[1],u[2]*w[0]-u[0]*w[2],u[0]*w[1]-u[1]*w[0]], l=Math.hypot(...n)
    if (l<1e-9) continue
    const m=g.normal, v=3*g.index[3*t], s=n[0]*m[v]+n[1]*m[v+1]+n[2]*m[v+2]<0 ? -1 : 1, key=n.map(x=>Math.round(8*s*x/l)).join()
    const side=sides.get(key) ?? {area:0,n:[0,0,0],points:[]}
    side.area+=l/2; side.n=side.n.map((x,i)=>x+s*n[i]); side.points.push(a,b,c); sides.set(key,side)
  }
  const side=[...sides.values()].sort((a,b)=>b.area-a.area)[0], l=Math.hypot(...side.n), n=side.n.map(x=>x/l)
  const all=q.t.flatMap(t=>[0,1,2].map(k=>at(t,k))), h=Math.hypot(n[0],n[2]), level=Math.hypot(n[1],n[2]), u=h>.5 ? [n[2]/h,0,-n[0]/h] : [0,-n[2]/level,n[1]/level]
  // Square on both, however the thing leans.
  const w=[n[1]*u[2]-n[2]*u[1],n[2]*u[0]-n[0]*u[2],n[0]*u[1]-n[1]*u[0]]
  const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2], range=d=>[Math.min(...all.map(x=>dot(x,d))),Math.max(...all.map(x=>dot(x,d)))]
  const [a,b]=range(u), [c,d]=range(w), depth=range(n), share=Math.min(1,side.area/((b-a)*(d-c)))
  const ink=inks(q.ink.split(' ')[1]).map((x,k)=>Math.round(screen(rule.on ? share*x+(1-share)*inks(rule.on)[k] : x)))
  const corner=(x,y,z)=>[0,1,2].map(k=>u[k]*x+w[k]*y+n[k]*z), out=[]
  // A thing with holes is drawn narrower instead of paler.
  const part=rule.on ? 1 : Math.max(share,.35), narrow=b-a<d-c, x0=(a+b)/2-(b-a)/2*(narrow ? part : 1), x1=a+b-x0, y0=(c+d)/2-(d-c)/2*(narrow ? 1 : part), y1=c+d-y0
  const z=rule.on ? depth[1]+(rule.out ?? 0) : (depth[0]+depth[1])/2
  out.push({points:[corner(x0,y0,z),corner(x1,y0,z),corner(x1,y1,z),corner(x0,y1,z)],n,ink})
  if (rule.both) out.push({points:out[0].points.slice().reverse(),n:n.map(x=>-x),ink})
  return out
}
