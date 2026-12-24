import * as T from 'three'

// What the shader has to know about a place to age it: the floor under every
// surface, the pieces a surface belongs to, and where people walk. All of it
// comes from the meshes and the walking data, so no file grows.

// The spare bytes of grain. The material keeps the lower five bits of the first
// and the direction of the grain the lower two of the second.
const EDGE=1, WALL=2, LEAF=3, ROUND=4  // narrow faces, large ones, door leaves, curved ones
const LOW=-10                          // no floor below
const CELL=.4, LEVELS=4

const pause=()=>new Promise(resolve=>setTimeout(resolve))
// Work in slices, so that a phone keeps drawing.
function pacer(slice=9) {
  let t=performance.now()
  return ()=>performance.now()-t>slice && pause().then(()=>{t=performance.now()})
}

function inside(points,u,v,r) {
  let hit=false
  let [a,b]=points.at(-1)
  for (const [c,d] of points) {
    if ((b>v)!==(d>v) && u<a+(v-b)*(c-a)/(d-b)) hit=!hit
    const x=c-a, y=d-b, t=Math.max(0,Math.min(1,((u-a)*x+(v-b)*y)/(x*x+y*y || 1)))
    if ((u-a-x*t)**2+(v-b-y*t)**2<r*r) return true
    a=c; b=d
  }
  return hit
}

// Floors by square metre. Walls stand on their edge, hence the margin.
function floors({decks}) {
  const cells=new Map(), key=(u,v)=>Math.floor(u)*4096+Math.floor(v)
  for (const row of decks) {
    const us=row[0].map(p=>p[0]), vs=row[0].map(p=>p[1])
    for (let i=Math.floor(Math.min(...us)-.4);i<=Math.max(...us)+.4;i++)
      for (let j=Math.floor(Math.min(...vs)-.4);j<=Math.max(...vs)+.4;j++) {
        const k=key(i,j)
        if (!cells.has(k)) cells.set(k,[])
        cells.get(k).push(row)
      }
  }
  // The highest floor that is not above the limit
  return (u,v,limit)=>{
    let y=LOW
    for (const [points,h,[a,b]] of cells.get(key(u,v)) ?? []) {
      const top=h+(u-points[0][0])*a+(v-points[0][1])*b
      if (top>y && top<=limit && inside(points,u,v,.35)) y=top
    }
    return y
  }
}

function union(n) {
  const up=new Uint32Array(n).map((_,i)=>i)
  const root=i=>{
    while (up[i]!==i) i=up[i]=up[up[i]]
    return i
  }
  return {root,join(i,j) {
    i=root(i); j=root(j)
    if (i<j) up[j]=i; else up[i]=j
  }}
}

export function roomTraces({origin,walk},floor) {
  const a=walk.turn*Math.PI/180, c=Math.cos(a), s=Math.sin(a), under=floors(walk)
  const wooden=new Set(['veneer','panels','laminate','paint','gloss','steel','boards'].map(name=>walk.kinds.indexOf(name)))
  const leaves=[]
  const points=walk.decks.flatMap(d=>d[0]), us=points.map(p=>p[0]), vs=points.map(p=>p[1])
  const u0=Math.min(...us)-CELL, v0=Math.min(...vs)-CELL
  const m=Math.ceil((Math.max(...us)-u0)/CELL)+1, n=Math.ceil((Math.max(...vs)-v0)/CELL)+1
  // The four largest level floors. Stairs and landings wear evenly.
  const sizes=[]
  for (const [outline,h,[p,q]] of walk.decks) {
    if (Math.abs(p)+Math.abs(q)>.02) continue
    let area=0
    outline.forEach(([x,y],i)=>{ const [z,w]=outline[(i+1)%outline.length]; area+=(x*w-z*y)/2 })
    const same=sizes.find(level=>Math.abs(level[0]-h)<.2)
    if (same) same[1]+=Math.abs(area); else sizes.push([h,Math.abs(area)])
  }
  const levels=sizes.filter(l=>l[1]>15).sort((p,q)=>q[1]-p[1]).slice(0,LEVELS).map(l=>l[0])
  const map=new T.DataArrayTexture(new Uint8Array(2*m*n*Math.max(1,levels.length)),m,n,Math.max(1,levels.length))
  map.format=T.RGFormat
  map.unpackAlignment=1
  map.magFilter=map.minFilter=T.LinearFilter
  const uniforms={roomUse:{value:map},roomPaths:{value:new T.Vector4(u0,v0,1/(m*CELL),1/(n*CELL))},
    roomLevels:{value:new T.Vector4(...Array.from({length:LEVELS},(_,i)=>levels[i] ?? 1e3))}}

  // Writes the floor below, the kind of face and a number of the piece into
  // the spare bytes of a mesh.
  async function mark(g) {
    const {grain,position:{array:p,count},normal:{array:normals}}=g.attributes, index=g.index?.array
    if (!grain || !index) return
    const rest=pacer(), code=grain.array, face=union(count), piece=union(count)
    for (let i=0;i<index.length;i+=3) { face.join(index[i],index[i+1]); face.join(index[i],index[i+2]) }
    await rest()
    // Faces that share a corner and a material belong to one piece.
    const size=2**Math.ceil(Math.log2(2*count)), table=new Int32Array(size).fill(-1)
    for (let i=0;i<count;i++) {
      piece.join(i,face.root(i))
      const x=Math.round(p[3*i]*1024), y=Math.round(p[3*i+1]*1024), z=Math.round(p[3*i+2]*1024), kind=code[4*i]&31
      let at=(Math.imul(x,73856093)^Math.imul(y,19349663)^Math.imul(z,83492791)^Math.imul(kind,2654435))&(size-1)
      for (;;at=(at+1)&(size-1)) {
        const j=table[at]
        if (j<0) { table[at]=i; break }
        if (Math.round(p[3*j]*1024)===x && Math.round(p[3*j+1]*1024)===y && Math.round(p[3*j+2]*1024)===z && (code[4*j]&31)===kind) {
          piece.join(i,j)
          break
        }
      }
      if (!(i&4095)) await rest()
    }
    const box=new Map()
    for (let i=0;i<count;i++) {
      const k=face.root(i), u=c*p[3*i]-s*p[3*i+2], v=-s*p[3*i]-c*p[3*i+2], z=p[3*i+1]
      const b=box.get(k)
      if (!b) { box.set(k,[u,v,z,u,v,z,0]); continue }
      if (normals[3*i]*normals[3*k]+normals[3*i+1]*normals[3*k+1]+normals[3*i+2]*normals[3*k+2]<15800) b[6]=ROUND
      if (u<b[0]) b[0]=u; else if (u>b[3]) b[3]=u
      if (v<b[1]) b[1]=v; else if (v>b[4]) b[4]=v
      if (z<b[2]) b[2]=z; else if (z>b[5]) b[5]=z
    }
    await rest()
    for (const [k,b] of box) {
      const up=Math.abs(normals[3*k+1])/127, du=b[3]-b[0], dv=b[4]-b[1], dz=b[5]-b[2]
      const [short,long]=(up>.98 ? [du,dv] : [Math.hypot(du,dv),dz/Math.sqrt(1-up*up)]).sort((x,y)=>x-y)
      let sort=short<.045 ? EDGE : short>1.5 ? WALL : b[6]
      if (up<.2 && dz>1.85 && dz<2.45 && short>.6 && short<1.35 && wooden.has(code[4*k]&31)) {
        const u=(b[0]+b[3])/2, v=(b[1]+b[4])/2, y=under(u,v,b[2]+.3)
        if (Math.abs(b[2]-y)<.08) { sort=LEAF; leaves.push([u,v,y]) }
      }
      b[6]=sort
    }
    for (let i=0;i<count;i++) {
      const k=face.root(i), b=box.get(k), u=c*p[3*i]-s*p[3*i+2], v=-s*p[3*i]-c*p[3*i+2]
      const y=Math.round(Math.max(0,Math.min(65535,(under(u,v,b[2]+.3)-LOW)*1000)))
      code[4*i]=code[4*i]&31 | b[6]<<5
      code[4*i+1]=code[4*i+1]&3 | (Math.imul(piece.root(i)+1,0x9e3779b1)>>>26)<<2
      code[4*i+2]=y>>8
      code[4*i+3]=y&255
      if (!(i&4095)) await rest()
    }
    grain.needsUpdate=true
  }

  // Shortest ways from the outer doors to all other doors and to the seats.
  // Where many of them meet, the floor is worn. Red is use, green the
  // neighbourhood of doors, where hands touch the wall.
  async function finish() {
    const rest=pacer(), data=map.image.data, size=m*n
    const place=(u,v)=>[Math.floor((u-u0)/CELL),Math.floor((v-v0)/CELL)]
    const outer=walk.doors.map(d=>Array.isArray(d) ? [(d[0]+d[2])/2,(d[1]+d[3])/2,0]
      : (([p,q]=[0,0],[x0,y0,x1,y1],turn=0)=>{
        const e=Math.cos(turn*Math.PI/180), f=Math.sin(turn*Math.PI/180), x=(x0+x1)/2, y=(y0+y1)/2
        return [p+e*x-f*y,q+f*x+e*y,d.z ?? 0]
      })(d.at,d.box,d.turn))
    for (const [layer,level] of levels.entries()) {
      const open=new Uint8Array(size), flow=new Float32Array(size), near=u=>Math.abs(u-level)<.5
      for (let j=0;j<n;j++) {
        for (let i=0;i<m;i++) {
          const u=u0+(i+.5)*CELL, v=v0+(j+.5)*CELL
          // Most cells belong to another level. Doorways have no deck.
          const deck=under(u,v,level+.3)
          if (deck>LOW && !near(deck)) continue
          const y=floor(origin[0]+c*u-s*v,origin[2]-s*u-c*v,origin[1]+level+.05,.24)
          if (y!=null && near(y-origin[1])) open[j*m+i]=1
        }
        await rest()
      }
      // The nearest open cell, for doors in walls and seats at tables
      const entry=(u,v,reach=3)=>{
        const [i,j]=place(u,v)
        let best=-1, far=1e9
        for (let y=Math.max(0,j-reach);y<=Math.min(n-1,j+reach);y++) for (let x=Math.max(0,i-reach);x<=Math.min(m-1,i+reach);x++) {
          const d=(x-i)**2+(y-j)**2
          if (open[y*m+x] && d<far) { far=d; best=y*m+x }
        }
        return best
      }
      const doors=[...outer,...leaves].filter(d=>near(d[2]))
      const seats=walk.solids.filter(([,low,high])=>low<level+.6 && high>level+.35 && high<level+1.3 && low>level-.3)
        .map(([q])=>[q.reduce((t,p)=>t+p[0],0)/q.length,q.reduce((t,p)=>t+p[1],0)/q.length])
      const thin=(list,most)=>list.filter((_,i)=>i%Math.ceil(list.length/most)===0)
      const goals=[...thin(doors,40).map(d=>[entry(d[0],d[1]),1]),...thin(seats,40).map(d=>[entry(d[0],d[1],4),.35])].filter(g=>g[0]>=0)
      const starts=[...new Set(thin(outer.filter(d=>near(d[2])).concat(leaves.filter(d=>near(d[2])).slice(0,4)),12).map(d=>entry(d[0],d[1])))].filter(k=>k>=0)
      const cost=new Float32Array(size), from=new Int32Array(size)
      for (const start of starts) {
        // Dial's buckets instead of a heap: steps cost 2 to 6 units.
        cost.fill(1e9); from.fill(-1)
        const queue=[[start]]
        cost[start]=0
        for (let d=0;d<queue.length;d++) for (const k of queue[d] ?? []) {
          if (cost[k]!==d) continue
          const x=k%m, y=(k-x)/m
          for (let e=0;e<9;e++) {
            const i=x+e%3-1, j=y+Math.floor(e/3)-1, q=j*m+i
            if (e===4 || i<1 || j<1 || i>=m-1 || j>=n-1 || !open[q]) continue
            // Nobody walks along a wall.
            const tight=open[q-1]+open[q+1]+open[q-m]+open[q+m]<4
            const t=d+(e&1 ? 2 : 3)+(tight ? 3 : 0)
            if (t<cost[q]) { cost[q]=t; from[q]=k; (queue[t]??=[]).push(q) }
          }
        }
        for (const [goal,weight] of goals) for (let k=goal;k>=0 && from[k]>=0;k=from[k]) flow[k]+=weight
        await rest()
      }
      // Chairs scrape around tables, and nobody can walk one exact line.
      for (const [u,v] of seats) for (let q=0;q<9;q++) {
        const [i,j]=place(u+(q%3-1)*.6,v+(Math.floor(q/3)-1)*.6)
        if (i>=0 && j>=0 && i<m && j<n) flow[j*m+i]+=1.2
      }
      let next=new Float32Array(size), last=flow
      for (let pass=0;pass<6;pass++) {
        for (let j=1;j<n-1;j++) for (let i=1;i<m-1;i++) {
          const k=j*m+i
          next[k]=(4*last[k]+2*(last[k-1]+last[k+1]+last[k-m]+last[k+m])+last[k-m-1]+last[k-m+1]+last[k+m-1]+last[k+m+1])/16
        }
        [last,next]=[next,last]
      }
      const busy=last.filter((_,k)=>open[k] && last[k]>.05).sort(), usual=Math.max(.6,busy[Math.floor(busy.length*.7)] ?? 1)
      const hand=doors.map(([u,v])=>[(u-u0)/CELL-.5,(v-v0)/CELL-.5])
      for (let j=0;j<n;j++) {
        if (!(j&7)) await rest()
        for (let i=0;i<m;i++) {
          const k=j*m+i, at=2*(layer*size+k)
          data[at]=255*(1-Math.exp(-last[k]/usual))
          let d=1e9
          for (const [x,y] of hand) d=Math.min(d,(x-i)**2+(y-j)**2)
          data[at+1]=255*Math.exp(-d*CELL*CELL/.5)
        }
      }
      await rest()
    }
    map.needsUpdate=true
  }
  return {uniforms,mark,finish}
}
