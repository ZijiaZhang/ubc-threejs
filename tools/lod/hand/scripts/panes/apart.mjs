// Faces of the finished far mesh that lie too close to each other, moved apart by the tool's own rule:
// the lower one sinks, panes stay. The mesh is changed where it is.
const T='../../../'
const {lift}=await import(T+'lift.mjs')

// lamp: the room behind each pane, nothing where it has none.
export function apart(m,lamp=[],limit=.045) {
  const {position:p,index,finish}=m, T=index.length/3, face=new Float32Array(3*T), area=new Float32Array(T), kind=new Uint8Array(T)
  for (let t=0;t<T;t++) {
    const [a,b,c]=[0,1,2].map(k=>3*index[3*t+k]), u=[0,1,2].map(k=>p[b+k]-p[a+k]), v=[0,1,2].map(k=>p[c+k]-p[a+k])
    const n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]], l=Math.hypot(...n)
    face.set(n.map(x=>x/(l || 1)),3*t)
    area[t]=l/2
    kind[t]=finish[4*index[3*t]+3]&7
  }
  // A side is what shares corners and looks the same way.
  const up=Int32Array.from({length:T},(_,t)=>t), root=t=>{while (up[t]!==t) t=up[t]=up[up[t]]; return t}, owner=new Map()
  for (let t=0;t<T;t++) for (let k=0;k<3;k++) {
    const v=index[3*t+k], o=owner.get(v)
    if (o===undefined) owner.set(v,t)
    else if (face[3*t]*face[3*o]+face[3*t+1]*face[3*o+1]+face[3*t+2]*face[3*o+2]>.999) up[root(t)]=root(o)
  }
  const sides=new Map()
  for (let t=0;t<T;t++) if (area[t]>1e-7) {
    const q=root(t), s=sides.get(q) ?? {q,list:[],t,size:0,seen:1,box:[Infinity,Infinity,Infinity,-Infinity,-Infinity,-Infinity]}
    s.list.push(t)
    s.size+=area[t]
    if (area[t]>area[s.t]) s.t=t
    for (let k=0;k<9;k++) {
      const x=p[3*index[3*t+(k/3|0)]+k%3]
      s.box[k%3]=Math.min(s.box[k%3],x)
      s.box[k%3+3]=Math.max(s.box[k%3+3],x)
    }
    sides.set(q,s)
  }
  // A large sheet of glass has no lamp, it may sink behind panes.
  for (const s of sides.values()) if (s.size>10 || s.size>3 && !s.list.some(t=>lamp[t])) for (const t of s.list) if (kind[t]===1) kind[t]=0
  const go=()=>lift({position:p,corners:index,face,area,kind},[...sides.values()]), first=go()
  // And one that stands right behind others.
  for (const q of first[1].keys()) for (const t of sides.get(q).list) kind[t]=0
  const [moves]=first[1].size ? go() : first, done=new Set()
  let most=0
  for (const [q,x] of moves) {
    const far=Math.round(Math.max(-limit,Math.min(limit,x))*80)/80
    most=Math.max(most,Math.abs(x))
    for (const t of sides.get(q).list) for (let k=0;k<3;k++) {
      const v=index[3*t+k]
      if (done.has(v)) continue
      done.add(v)
      for (let c=0;c<3;c++) p[3*v+c]+=far*face[3*t+c]
    }
  }
  return [moves.size,most]
}
