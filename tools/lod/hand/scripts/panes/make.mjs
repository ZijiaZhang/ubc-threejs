// Far versions with the windows set by hand and every small box face by face.
//   node make.mjs rest CODE ...    chooses the faces, writes what is left into near4 for the tool
//   node make.mjs join CODE ...    puts windows, faces and what the tool made of the rest into ../hand/<CODE>/<CODE>.glb
// make.json: "CODE": {triangles, rest: of these for walls, roofs and what is no box, window: options of windows.mjs,
//   skin: {bricks: their colours, wall: {colour: new colour}}, whole: finishes of large letters, plates: small letters, paint: another colour for what stands behind single stones}
import fs from 'node:fs'
import {join} from 'node:path'
import {gzipSync} from 'node:zlib'
import {windows} from './windows.mjs'
import {some} from './count.mjs'
import {boxes,glimpse,merge,pickets,worth} from './faces.mjs'
import {pieces} from './pieces.mjs'
import {plate} from './plate.mjs'
import {apart} from './apart.mjs'
import {best,writeOrdered} from './write.mjs'
const T='../../../'
const {encode,open,openFar}=await import(T+'mesh.mjs'), {marked,rooms}=await import(T+'glass.mjs')
const here=import.meta.dirname, P=(process.env.DATA ?? 'public/')+'buildings/', rows=JSON.parse(fs.readFileSync(P+'index.json')), [,,step,...codes]=process.argv
const options=JSON.parse(fs.readFileSync(join(here,'make.json'))), table=JSON.parse(fs.readFileSync(join(here,'table.json')))
const grid=x=>Math.round(x*128)/128

for (const c of codes) {
  const row=rows.find(r=>r.code===c), {triangles=table.buildings[c].triangles,rest=.25,window={},least=0,bars=0,fill=.86,pieces:kinds=[],whole=[],plates=[],paint={},skin}=options[c] ?? {}
  const file=join(here,'near4',c+'.bin')
  if (step==='rest') {
    const {mesh,what,note}=windows(open(fs.existsSync(join(here,'pre',row.uid+'.bin')) ? join(here,'pre',row.uid+'.bin') : P+row.uid+'.bin'),row,window), clear=marked(row,mesh), T=what.length
    // Thousands of thin bricks before a wall: they go and the wall takes their colour.
    const bare=new Uint8Array(T), hex=v=>[0,1,2].map(k=>mesh.finish[v+k].toString(16).padStart(2,'0')).join('')
    if (skin) {
      mesh.finish=Uint8Array.from(mesh.finish)
      for (const q of pieces(mesh).list) if (q.t.length<3 && Math.max(...q.size)<.4 && skin.bricks.includes(hex(4*mesh.index[3*q.t[0]]))) for (const t of q.t) bare[t]=1
      const done=new Set()
      for (const v of mesh.index) if (!done.has(v)) {done.add(v); const to=skin.wall[hex(4*v)]; if (to && mesh.finish[4*v+3]!==1) for (let k=0;k<3;k++) mesh.finish[4*v+k]=parseInt(to.slice(2*k,2*k+2),16)}
    }
    const list=boxes(mesh,t=>what[t] || bare[t] || clear[t]>1), boxed=bare.slice()
    for (const b of list) for (const t of b.t) boxed[t]=1
    const own=t=>!what[t] && !boxed[t], solid=some(mesh,t=>!clear[t] && !bare[t]), of=[]
    for (let t=0;t<T;t++) if (!clear[t] && !bare[t]) of.push(t)
    const value=new Float64Array(T), first=worth(solid,some(mesh,t=>!clear[t] && (own(t) || [1,2].includes(what[t]))),row.bounds)
    first.forEach((x,i)=>{value[of[i]]=x})
    // Panes one sees through count for a tenth of their pixels.
    if (clear.some(x=>x)) worth(mesh,null,row.bounds).forEach((x,t)=>{if (clear[t]) value[t]=x*.12})
    // Everything that may go or stay: two triangles each, four where one sees through.
    const maybe=[]
    const rows=bars ? pickets(list.filter(b=>!clear[b.t[0]]),bars) : [], one=merge(list.filter(b=>!b.gone && !clear[b.t[0]]),fill)
    note.rows=rows.length
    note.joined=one.joined
    for (const b of [...rows,...one.list,...list.filter(b=>clear[b.t[0]])]) {
      const see=clear[b.faces[0].t[0]]
      if (see) {
        const f=b.faces.slice().sort((a,b)=>b.area-a.area).slice(0,2)
        maybe.push({faces:f,see,code:b.code,n:2*f.length,value:f.reduce((s,f)=>s+f.t.reduce((s,t)=>s+value[t],0),0)})
      } else for (const f of b.faces) maybe.push({faces:[f],see,code:b.code,n:2,value:f.t.reduce((s,t)=>s+value[t],0)})
    }
    // The dark core behind walls and windows stays to the corner: moved by a hand it would come through.
    const core=q=>{const v=4*mesh.index[3*q.t[0]]; return Math.max(mesh.finish[v],mesh.finish[v+1],mesh.finish[v+2])<48 && Math.max(...q.size)>6 && q.t.length<251}
    for (const q of pieces(mesh).list) if (!what[q.t[0]] && !boxed[q.t[0]] && (core(q) || Math.max(...q.size)<12 && kinds.includes(q.ink))) for (const t of q.t) {
      boxed[t]=2
      maybe.push({one:t,few:q.t.length<31 || core(q),n:1,value:4*value[t]})
    }
    let fixed=0
    const keep=new Uint8Array(T), signs=[]
    // Lettering: large letters by their faces, small ones as plates in the mean colour.
    if (whole.length || plates.length) for (const q of pieces(mesh).list) {
      const rule=plates.find(r=>r.ink===q.ink), flat=q.size.slice().sort((a,b)=>a-b)
      if (what[q.t[0]] || !rule && !whole.includes(q.ink) || flat[0]>.12 || flat[2]>4) continue
      for (const t of q.t) boxed[t]=2
      if (rule) {
        if (flat[2]<(rule.size ?? .1)) continue
        for (const f of plate(mesh,q,rule)) signs.push({points:f.points,n:f.n.map(x=>Math.round(127*x)),code:(f.ink[0]<<24|f.ink[1]<<16|f.ink[2]<<8|mesh.finish[4*mesh.index[3*q.t[0]]+3])>>>0,see:0})
        fixed+=2
      } else {
        const sides=new Map(), area=t=>{const [a,b,c]=[0,1,2].map(k=>3*mesh.index[3*t+k]), p=mesh.position, u=[0,1,2].map(k=>p[b+k]-p[a+k]), w=[0,1,2].map(k=>p[c+k]-p[a+k]); return Math.hypot(u[1]*w[2]-u[2]*w[1],u[2]*w[0]-u[0]*w[2],u[0]*w[1]-u[1]*w[0])}
        for (const t of q.t) {const v=3*mesh.index[3*t], k=[0,1,2].map(i=>Math.round(mesh.normal[v+i]/16)).join(), s=sides.get(k) ?? {a:0,v:0,t:[]}; s.a+=area(t); s.v+=value[t]; s.t.push(t); sides.set(k,s)}
        for (const t of [...sides.values()].sort((a,b)=>b.a-a.a).slice(0,2).sort((a,b)=>b.v-a.v)[0].t) {keep[t]=1; fixed++}
      }
    }
    for (let t=0;t<T;t++) if ([1,2,5].includes(what[t])) {keep[t]=1; fixed++}
    for (let t=0;t+1<T;t++) if ([3,4].includes(what[t]) || what[t]===7 && what[t+1]===7 && mesh.index[3*t]===mesh.index[3*t+3]) {maybe.push({pair:t,n:2,value:value[t]+value[t+1]}); t++}
    for (let t=0;t<T;t++) if (what[t]===7 && !(what[t+1]===7 && mesh.index[3*t]===mesh.index[3*t+3]) && !(t && what[t-1]===7 && mesh.index[3*t]===mesh.index[3*t-3])) maybe.push({one:t,n:1,value:value[t]})
    for (let t=0;t+1<T;t++) if (what[t]===6) {maybe.push({pair:t,n:2,value:value[t]+value[t+1]}); t++}
    const left=rest<1 ? Math.round(rest*triangles) : rest
    // In two goes: what is there after the first may stand before something else. A twenty-fifth is
    // for what was left out, joined with its neighbours of nearly the same colour.
    let room=triangles-fixed-left, last=0, open1=maybe
    const chosen=[], shown=new Uint8Array(T), all=room, own1=m=>m.one!==undefined ? [m.one] : m.pair!==undefined ? [m.pair,m.pair+1] : m.faces.flatMap(f=>f.t)
    const take=spare=>{
      const rest=[]
      let full=false
      for (const m of open1.sort((a,b)=>b.value/b.n-a.value/a.n)) {
        if (full || m.n>room-spare || m.value/m.n<least) {full=true; rest.push(m); continue}
        room-=m.n
        last=m.value/m.n
        for (const t of own1(m)) shown[t]=1
        if (m.one!==undefined) keep[m.one]=1
        else if (m.pair!==undefined) keep[m.pair]=keep[m.pair+1]=1
        else chosen.push(m)
      }
      open1=rest
    }
    // A strip of wall between windows leaves a dark hole, however few places show it.
    note.walls=0
    const some1=new Uint32Array(T), own2=m=>m.value>.3 || own1(m).some(t=>some1[t]>12)
    glimpse(solid,row.bounds).forEach((x,i)=>{some1[of[i]]=x})
    for (const m of open1) if (m.few && own2(m) || m.faces?.[0].single && !m.see && m.faces[0].area>.5 && Math.abs(m.faces[0].n[1])<.3 && own2(m)) {m.value+=1e6; note.walls++}
    take(Math.round(all*.3))
    worth(solid,some(mesh,t=>!clear[t] && !bare[t] && (own(t) || [1,2].includes(what[t]) || shown[t])),row.bounds).forEach((x,i)=>{value[of[i]]=x})
    for (const m of open1) m.value=own1(m).reduce((s,t)=>s+value[t],0)*(m.one!==undefined && what[m.one]!==7 ? 4 : 1)
    take(Math.round(all/25))
    const out1=open1.filter(m=>m.faces && !m.see && m.value>1)
    const late=merge(out1.map(m=>({code:m.code,faces:m.faces.map(f=>({...f,t:[...f.t]}))})),.8,.12,75).list.map(b=>({faces:b.faces,see:0,code:b.code,n:2,value:b.faces[0].t.reduce((s,t)=>s+value[t],0)})).sort((a,b)=>b.value-a.value)
    note.late=0
    for (const m of late) if (room>=2) {chosen.push(m); room-=2; note.late++}
    // Everything that is settled as a list of quads. Sorted by finish, direction and column, so that
    // floor follows upon floor: that packs into half the bytes.
    const lamp=rooms(mesh,clear,row.origin), items=[], {position:p,normal:m,finish:f,index}=mesh
    const at=(i,k)=>[p[3*i],p[3*i+1],p[3*i+2]]
    for (let t=0;t<T;t++) if (keep[t]) {
      const [a,b,c]=[0,1,2].map(k=>index[3*t+k]), two=t+1<T && keep[t+1] && index[3*t+3]===a && index[3*t+4]===c && what[t+1]===what[t], ids=two ? [a,b,c,index[3*t+5]] : [a,b,c]
      items.push({points:ids.map(at),n:[m[3*a],m[3*a+1],m[3*a+2]],code:(f[4*a]<<24|f[4*a+1]<<16|f[4*a+2]<<8|f[4*a+3])>>>0,see:clear[t],lamp:what[t]===1 ? [lamp[t],two ? lamp[t+1] : 0] : 0,pane:what[t]===1})
      if (two) t++
    }
    items.push(...signs)
    for (const m of chosen) for (const f of m.faces) {
      const p=f.points.slice(), u=[0,1,2].map(k=>p[1][k]-p[0][k]), w=[0,1,2].map(k=>p[2][k]-p[0][k]), n=f.n
      if ((u[1]*w[2]-u[2]*w[1])*n[0]+(u[2]*w[0]-u[0]*w[2])*n[1]+(u[0]*w[1]-u[1]*w[0])*n[2]<0) p.reverse()
      items.push({points:p,n:n.map(x=>Math.round(127*x)),code:f.area>.3 && paint[(m.code>>>8).toString(16).padStart(6,'0')] ? (parseInt(paint[(m.code>>>8).toString(16).padStart(6,'0')],16)*256+(m.code&255))>>>0 : m.code,see:m.see})
    }
    for (const q of items) {
      const l=Math.hypot(q.n[0],q.n[2]), s=l>30 ? [q.n[2]/l,-q.n[0]/l] : [1,0], u=x=>x[0]*s[0]+x[2]*s[1], v=x=>l>30 ? x[1] : x[2]
      if (!q.pane && q.points.length===4) {
        // Start below on the left.
        let best=0
        q.points.forEach((x,i)=>{if (u(x)+v(x)<u(q.points[best])+v(q.points[best])-1e-4) best=i})
        q.points=[...q.points.slice(best),...q.points.slice(0,best)]
      }
      const x=q.points[0], d=(x[0]*q.n[0]+x[2]*q.n[2])/127
      q.key=[q.see,q.code,Math.round(Math.atan2(q.n[0],q.n[2])*30),Math.round(q.n[1]/20),Math.round(u(x)*8),Math.round(d*8),l>30 ? x[1] : x[1]*100+x[2]]
    }
    items.sort((a,b)=>{for (let k=0;k<a.key.length;k++) if (a.key[k]!==b.key[k]) return a.key[k]-b.key[k]; return 0})
    const pack=()=>{
      const position=[], normal=[], finish=[], index=[], see=[]
      for (const q of items) {
        const at=position.length/3
        for (const x of q.points) {position.push(...(q.exact ? x : x.map(grid))); normal.push(...q.n); finish.push(q.code>>>24,q.code>>>16&255,q.code>>>8&255,q.code&255)}
        q.at=index.length/3
        index.push(at,at+1,at+2)
        if (q.points.length===4) index.push(at,at+2,at+3)
        for (let k=2;k<q.points.length;k++) see.push(q.see)
      }
      return {position:new Float32Array(position),normal:Int8Array.from(normal),finish:Uint8Array.from(finish),index:position.length/3<65536 ? Uint16Array.from(index) : Uint32Array.from(index),count:index.length,see}
    }
    // Places on 1/128 m. A pane that would get another lamp by that keeps its own.
    let out=pack(), exact=0
    for (let round=0;round<3;round++) {
      const now=rooms(out,Uint8Array.from(out.see),row.origin)
      let n=0
      for (const q of items) if (q.pane && !q.exact && (now[q.at]!==q.lamp[0] || q.points.length===4 && now[q.at+1]!==q.lamp[1])) {q.exact=true; n++}
      if (!n) break
      exact+=n
      out=pack()
    }
    const see=out.see
    fs.writeFileSync(file,encode(out))
    fs.writeFileSync(join(here,'near4',c+'.see.json'),JSON.stringify(see))
    note.exact=exact
    const others=some(mesh,own)
    fs.writeFileSync(join(here,'near4/buildings',row.uid+'.bin'),gzipSync(encode(others),{level:6}))
    fs.writeFileSync(join(here,'near4',c+'.json'),JSON.stringify({all:{},buildings:{[c]:{triangles:left}}}))
    console.log(c,'windows',fixed,'faces',2*chosen.reduce((s,m)=>s+m.faces.length,0),'of',list.length,'boxes, together',out.count/3,'exact panes',exact,'last worth',last.toFixed(1),'bars',note.rows,'joined',note.joined,'late',note.late,'walls',note.walls,'| rest',others.count/3,'to',left,'| other rooms',note.otherRooms)
  } else {
    const {decode}=await import(T+'mesh.mjs'), a=decode(fs.readFileSync(file)), see=JSON.parse(fs.readFileSync(join(here,'near4',c+'.see.json')))
    const built=JSON.parse(fs.readFileSync(join(here,'try4/index.json'))).find(r=>r.uid===row.uid), far=openFar(join(here,'try4')+'/',JSON.parse(fs.readFileSync(join(here,'try4/horizon/index.json')))[row.uid]), seen=marked(built,far,1)
    const at=far.position.length/3, m={position:Float32Array.from([...far.position,...a.position]),normal:Int8Array.from([...far.normal,...a.normal]),finish:Uint8Array.from([...far.finish,...a.finish]),index:Uint32Array.from([...far.index,...Array.from(a.index,i=>i+at)])}
    const lit=rooms(m,Uint8Array.from({length:m.index.length/3},(_,t)=>t<far.count/3 ? seen[t] : see[t-far.count/3]),row.origin), [sides,most]=apart(m,lit)
    fs.mkdirSync(join(here,'../hand',c),{recursive:true})
    const rest=far.count/3, {order,sizes}=best(m,rest,see), all=[...Array(rest).keys(),...order], own=t=>t<rest ? seen[t] : see[t-rest]
    writeOrdered(join(here,'../hand',c,c+'.glb'),{...m,index:Uint32Array.from(all.flatMap(t=>[m.index[3*t],m.index[3*t+1],m.index[3*t+2]]))},c,t=>own(all[t]))
    console.log(c,'settled',a.count/3,'rest',far.count/3,'together',m.index.length/3,'moved apart',sides,'by at most',most.toFixed(3),'orders',sizes.join(' '))
  }
}
