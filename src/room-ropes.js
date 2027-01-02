import * as T from 'three'

// The ropes between the lanes of the Aquatic Centre: strings of floats on a
// cable, in place of the plain tubes of the model. They take the colours and the
// baked light of those tubes. Six floats are one piece; close by they have rims
// and teeth, further away plain rings, far away a rod.
const TURN=28.0028*Math.PI/180, C=Math.cos(TURN), S=Math.sin(TURN), SIX=.6, LEVEL=.012, NEAR=5.5, MIDDLE=30
const pools=[[51.96,77.1,9.74,59.75,10,[1,2,3,4,5,6,7,8,9]],[22.95,45.3,36.05,61.1,8,[1,2,3,5,7]]]
const ropes=pools.flatMap(([u0,u1,v0,v1,n,some])=>some.map(i=>({u:u0+(u1-u0)*i/n,v0,v1})))
const colours=new Set([0x2c4a80,0xdcdcd4,0xcdb04a])

// Along the rope and out from it, for one float. A third number: how far in every other tooth stands.
const floats=[
  [24,[[0,.028],[.007,.028],[.007,.052],[.012,.066],[.027,.069],[.030,.066,.017],[.070,.066,.017],[.073,.069],[.088,.066],[.093,.052],[.093,.028],[.1,.028]]],
  [10,[[0,.03],[.007,.058],[.015,.068],[.085,.068],[.093,.058],[.1,.03]]],
]
function piece(level) {
  const pos=[], nor=[], ids=[], [sides,line]=floats[level] ?? [6,[[0,.064],[SIX,.064]]], many=floats[level] ? 6 : 1
  const at=(l,r,t)=>[r*Math.cos(t)*C-l*S,LEVEL+r*Math.sin(t),-r*Math.cos(t)*S-l*C]
  const a=new T.Vector3(), b=new T.Vector3(), c=new T.Vector3()
  for (let k=0;k<many;k++) for (let i=0;i+1<line.length;i++) for (let s=0;s<sides;s++) {
    const t=q=>2*Math.PI*(q+.37*k)/sides, deep=p=>p[1]-(s%2 ? p[2] ?? 0 : 0), [p,q]=[line[i],line[i+1]], l=.1*k
    const four=[at(l+p[0],deep(p),t(s)),at(l+p[0],deep(p),t(s+1)),at(l+q[0],deep(q),t(s+1)),at(l+q[0],deep(q),t(s))]
    a.fromArray(four[0]); b.fromArray(four[1]).sub(a); c.fromArray(four[2]).sub(a)
    const flat=b.cross(c)
    if (flat.lengthSq()<1e-14) continue
    flat.normalize()
    // Outwards from the cable, or along it on the faces of a float
    const middle=t(s+.5), out=new T.Vector3(Math.cos(middle)*C,Math.sin(middle),-Math.cos(middle)*S)
    const way=flat.dot(out), turned=Math.abs(way)>.05 ? way<0 : flat.dot(new T.Vector3(-S,0,-C))*(q[1]>p[1] ? -1 : 1)<0
    if (turned) flat.negate()
    const n=pos.length/3
    for (const [j,f] of four.entries()) {
      pos.push(...f)
      // Round where a float is round, flat at its teeth
      const angle=t(s+(j===1 || j===2 ? 1 : 0)), round=level || !p[2] ? out.set(Math.cos(angle)*C,Math.sin(angle),-Math.cos(angle)*S).multiplyScalar(Math.max(0,way ? Math.abs(way) : 0)) : null
      const along=-S*flat.x-C*flat.z
      if (round) nor.push(round.x-S*along,round.y,round.z-C*along); else nor.push(flat.x,flat.y,flat.z)
    }
    ids.push(...turned ? [n,n+2,n+1,n,n+3,n+2] : [n,n+1,n+2,n,n+2,n+3])
    // The cheek between a tooth and the gap beside it, towards the gap
    const far=p=>p[1]-(s%2 ? 0 : p[2] ?? 0)
    if (p[2] || q[2]) {
      const edge=t(s+1), own=deep(p)+deep(q)>far(p)+far(q), side=own ? 1 : -1, m=pos.length/3
      const nx=-Math.sin(edge)*side, ny=Math.cos(edge)*side
      for (const [l_,r] of [[p[0],deep(p)],[q[0],deep(q)],[q[0],far(q)],[p[0],far(p)]]) {
        pos.push(...at(l+l_,r,edge))
        nor.push(nx*C,ny,-nx*S)
      }
      a.fromArray(pos,3*m); b.fromArray(pos,3*m+3).sub(a); c.fromArray(pos,3*m+6).sub(a)
      // A cheek may begin in a point
      if (b.clone().cross(c).lengthSq()<1e-14) { b.fromArray(pos,3*m+6).sub(a); c.fromArray(pos,3*m+9).sub(a) }
      const right=b.cross(c).dot(new T.Vector3(nx*C,ny,-nx*S))>0
      ids.push(...right ? [m,m+1,m+2,m,m+2,m+3] : [m,m+2,m+1,m,m+3,m+2])
    }
  }
  const g=new T.BufferGeometry()
  g.setAttribute('position',new T.Float32BufferAttribute(pos,3))
  g.setAttribute('normal',new T.BufferAttribute(Int8Array.from(nor,v=>Math.round(127*Math.max(-1,Math.min(1,v)))),3,true))
  g.setIndex(ids)
  return g
}

// meshes: those of the room with light of their own for each corner. gloss: the
// number of that material. Returns the new meshes, what follows the visitor,
// and what follows the time of day.
export function laneRopes(meshes,gloss,material) {
  const found=ropes.map(()=>new Map()), of=(u,v)=>ropes.findIndex(r=>Math.abs(r.u-u)<.12 && v>r.v0-.1 && v<r.v1+.1)
  for (const mesh of meshes) {
    const g=mesh.geometry, {position:{array:p},normal:{array:n},finish:{array:f},bakedLight}=g.attributes, ids=g.index.array, groups=[]
    if (!bakedLight) continue
    const rope=i=>{
      if (!colours.has(f[4*i]<<16 | f[4*i+1]<<8 | f[4*i+2]) || Math.abs(p[3*i+1]-LEVEL)>.08) return -1
      return of(C*p[3*i]-S*p[3*i+2],-S*p[3*i]-C*p[3*i+2])
    }
    let to=0
    for (const {start,count,materialIndex} of g.groups) {
      const first=to
      for (let i=start;i<start+count;i+=3) {
        const own=[ids[i],ids[i+1],ids[i+2]], k=rope(own[0])
        if (k>=0 && rope(own[1])===k && rope(own[2])===k) {
          for (const j of own) if (n[3*j+1]>50) {
            const v=Math.round((-S*p[3*j]-C*p[3*j+2])*4)/4, key=v
            if (!found[k].has(key)) found[k].set(key,[])
            found[k].get(key).push([mesh,j])
          }
        } else {for (const j of own) ids[to++]=j}
      }
      groups.push([first,to-first,materialIndex])
    }
    g.clearGroups()
    for (const row of groups) g.addGroup(...row)
    g.setDrawRange(0,to)
  }
  // Every piece with the corners of the tube before and behind it
  const list=[]
  for (const [k,{u,v0,v1}] of ropes.entries()) {
    const keys=[...found[k].keys()].sort((a,b)=>a-b)
    if (!keys.length) return null
    const bands=Math.round((v1-v0)/2.4)
    for (let i=0,n=Math.floor((v1-v0)/SIX);i<n;i++) {
      const v=v0+(v1-v0)*i/n, mid=v+SIX/2, band=v0+(v1-v0)*(Math.floor((mid-v0)/(v1-v0)*bands)+.5)/bands
      const after=Math.max(1,keys.findIndex(q=>q>mid)), a=keys[after-1], b=keys[after] ?? a
      // The colour belongs to a whole band: from a corner inside of it
      const inks=found[k].get(a), other=found[k].get(b), same=inks.find(q=>other.some(r=>inkOf(q)===inkOf(r))) ?? inks[0]
      list.push({x:C*u-S*v,z:-S*u-C*v,v:band,ink:same,parts:[...inks.map(q=>[q,(1-(mid-a)/(b-a || 1))/inks.length]),...other.map(q=>[q,(mid-a)/(b-a || 1)/other.length])]})
    }
  }
  function inkOf([mesh,j]) { const f=mesh.geometry.attributes.finish.array; return f[4*j]<<16 | f[4*j+1]<<8 | f[4*j+2] }
  const mean=(row,name,c)=>row.parts.reduce((s,[[mesh,j],w])=>s+w*mesh.geometry.attributes[name].array[4*j+c],0)
  const levels=[0,1,2].map(level=>{
    const g=piece(level), make=()=>new T.InstancedBufferAttribute(new Uint8Array(4*list.length),4,true)
    for (const name of ['finish','grain','bakedLight']) g.setAttribute(name,make())
    const mesh=new T.InstancedMesh(g,material,list.length)
    mesh.name='AQUA ropes '+level
    mesh.receiveShadow=true
    mesh.count=1
    mesh.boundingSphere=new T.Sphere(new T.Vector3(C*50-S*35,0,-S*50-C*35),70)
    return mesh
  })
  const inks=new Uint8Array(4*list.length), grains=new Uint8Array(4*list.length), light=new Uint8Array(4*list.length)
  for (const [i,row] of list.entries()) {
    const [mesh,j]=row.ink, {finish,grain}=mesh.geometry.attributes
    for (let c=0;c<3;c++) inks[4*i+c]=finish.array[4*j+c]
    inks[4*i+3]=mean(row,'finish',3)
    for (let c=0;c<4;c++) grains[4*i+c]=grain.array[4*j+c]
    grains[4*i]=grains[4*i]&224 | gloss
  }
  let last
  function relight() {
    for (const [i,row] of list.entries()) for (let c=0;c<4;c++) light[4*i+c]=mean(row,'bakedLight',c)
    last=null
  }
  // origin: of the room
  function follow({x,y,z},origin) {
    const px=x-origin[0], py=y-origin[1], pz=z-origin[2]
    if (last && Math.hypot(px-last[0],py-last[1],pz-last[2])<.6) return
    last=[px,py,pz]
    const counts=[0,0,0]
    for (const [i,row] of list.entries()) {
      const d=Math.hypot(row.x-px,py,row.z-pz), level=d<NEAR ? 0 : d<MIDDLE ? 1 : 2, mesh=levels[level], to=counts[level]++
      const m=mesh.instanceMatrix.array, {finish,grain,bakedLight}=mesh.geometry.attributes
      m.fill(0,16*to,16*to+16)
      m[16*to]=m[16*to+5]=m[16*to+10]=m[16*to+15]=1
      m[16*to+12]=row.x
      m[16*to+14]=row.z
      for (const [attribute,from] of [[finish,inks],[grain,grains],[bakedLight,light]]) for (let c=0;c<4;c++) attribute.array[4*to+c]=from[4*i+c]
    }
    for (const [level,mesh] of levels.entries()) {
      mesh.count=Math.max(1,counts[level])
      // An empty level keeps one piece of no size.
      if (!counts[level]) mesh.instanceMatrix.array.fill(0,0,16)
      mesh.instanceMatrix.needsUpdate=true
      for (const name of ['finish','grain','bakedLight']) mesh.geometry.attributes[name].needsUpdate=true
    }
  }
  relight()
  return {meshes:levels,follow,relight}
}
