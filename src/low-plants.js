// The low plants of the garden, grown here: sword fern, iris and the mondo grass of the island. At hand every pinna and every blade
// is a leaf of its own; further off a frond is a bent strip with a picture, and fewer, wider ones cover the same ground.
// The sheets have 2 x 2 cells: fern.png two green fronds, a dead one and single pinnae; iris.png three blades and the parts of the flower.
const {sin,cos,PI,hypot,max,min,sqrt,floor,round}=Math, GOLD=2.39996
const chance=seed=>()=>{seed=seed+0x6D2B79F5|0;let t=Math.imul(seed^seed>>>15,1|seed);t=t+Math.imul(t^t>>>7,61|t)^t;return ((t^t>>>14)>>>0)/4294967296}
const add=(a,b,k=1)=>[a[0]+b[0]*k,a[1]+b[1]*k,a[2]+b[2]*k], cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
const unit=a=>{const l=hypot(...a)||1;return [a[0]/l,a[1]/l,a[2]/l]}, mix=(a,b,k)=>a+(b-a)*k

function sheaf() {
  const P=[], N=[], U=[], C=[], I=[]
  // One strip: points of its middle line, its side, half widths, and which part of which cell lies on it ([u across, v along]).
  const strip=(mid,side,half,normal,cell,at,tone,hue=0,fold=0,columns=2)=>{
    const first=P.length/3, n=mid.length
    mid.forEach((p,i)=>{
      const k=i/(n-1), s=side[0].length?side[i]:side, m=normal[i], w=half(k), t=max(0,min(1.27,tone(k)))
      for (let c=0;c<columns;c++) {
        const q=columns===2?2*c-1:c-1, lift=fold*Math.abs(q)*w
        P.push(p[0]+s[0]*w*q+m[0]*lift,p[1]+s[1]*w*q+m[1]*lift,p[2]+s[2]*w*q+m[2]*lift)
        N.push(...unit(add(m,s,-q*fold)),0)
        U.push(...at((q+1)/2,k))
        C.push(round(t*200),round(max(0,min(255,(t+hue)*200))),cell&1,cell>>1)
      }
    })
    for (let i=0;i<n-1;i++) for (let c=0;c<columns-1;c++) { const a=first+i*columns+c, b=a+columns;I.push(a,a+1,b,a+1,b+1,b) }
  }
  return {strip,done:()=>({leaf:{position:new Float32Array(P),normal:Int8Array.from(N,v=>round(v*127)),uv:new Float32Array(U),color:Uint8Array.from(C),index:new Uint32Array(I)}})}
}
// The line of a frond or blade: it leaves the foot at `rise` and bows by `bow` on its way out.
function bent(foot,turn,rise,bow,length,n,power=1.25) {
  const out=[cos(turn),0,sin(turn)], points=[foot], normals=[], ways=[]
  for (let i=0;i<=n;i++) {
    const a=rise-bow*((i/n)**power), way=[out[0]*cos(a),sin(a),out[2]*cos(a)]
    ways.push(way);normals.push([-out[0]*sin(a),cos(a),-out[2]*sin(a)])
    if (i<n) { const b=rise-bow*(((i+.5)/n)**power);points.push(add(points[i],[out[0]*cos(b),sin(b),out[2]*cos(b)],length/n)) }
  }
  return {points,normals,ways,side:[-out[2],0,out[0]]}
}

// ---- Sword fern (Polystichum munitum): a vase of arching fronds, the young ones upright in the middle, last year's flat and brown below.
function fronds(seed,count,dead) {
  const r=chance(seed), list=[]
  for (let i=0;i<count;i++) {
    const k=(i+.5)/count, turn=i*GOLD+(r()-.5)*.5
    list.push({turn,rise:mix(1.50,.80,k**.8)+(r()-.5)*.16,bow:mix(1.15,1.20,k)+(r()-.5)*.45,length:mix(.80,.98,sin(PI*min(1,k*1.1)))*mix(.82,1.06,r()),tone:mix(1.04,.72,k)*mix(.88,1.1,r()),hue:mix(.09,-.02,k)+(r()-.5)*.05,cell:i&1,foot:[cos(turn)*.045*k,0,sin(turn)*.045*k]})
  }
  for (let i=0;i<dead;i++) { const turn=i*GOLD*1.3+1+r()*.6;list.push({turn,rise:mix(.38,.72,r()),bow:mix(.62,.98,r()),length:mix(.50,.74,r()),tone:mix(.45,.85,r()),hue:0,cell:2,foot:[cos(turn)*.05,.035,sin(turn)*.05],dead:true}) }
  return {list,r}
}
const WIDE=.142                     // half width of a frond to its length
function fern(level,phone) {
  const s=sheaf()
  if (level>0 || phone) {
    const far=phone?level:level-1, [count,dead,n,columns,wide]=phone?far?[7,1,2,2,1.75]:[14,2,4,2,1.12]:far?[13,1,2,2,1.45]:[22,4,4,3,1.05]
    for (const f of fronds(19,count,dead).list) {
      const {points,normals,side}=bent(f.foot,f.turn,f.rise,f.bow,f.length,n)
      // Seen from some way off the inside of the plant is dark.
      s.strip(points,side,()=>WIDE*f.length*wide,normals,f.cell,(u,k)=>[.5+(u-.5)*.58,.995-k*.985],k=>f.tone*mix(.40,1,min(1,k*1.7)),f.hue,columns===3?.28:0,columns)
    }
    return s.done()
  }
  const {list,r}=fronds(19,24,5)
  for (const f of list) {
    const n=12, {points,normals,ways,side}=bent(f.foot,f.turn,f.rise,f.bow,f.length,n), sway=(r()-.5)*.14
    const at=k=>{const i=min(n-1,floor(k*n)), q=k*n-i, mid=a=>[mix(a[i][0],a[i+1][0],q),mix(a[i][1],a[i+1][1],q),mix(a[i][2],a[i+1][2],q)];return {p:add(mid(points),side,sway*k*k*f.length),way:unit(mid(ways)),up:unit(mid(normals))}}
    const line=[...Array(8)].map((_,i)=>at(i/7.06))
    s.strip(line.map(q=>add(q.p,q.up,-.001)),side,k=>.0042*(1-.78*k),line.map(q=>q.up),3,(u,k)=>[k,(f.dead?.95:.86)+(u-.5)*.05],k=>f.tone*mix(.5,1,k),0)
    const pairs=f.dead?17:31
    for (let i=0;i<2*pairs;i++) {
      if (f.dead&&r()<.2) continue
      const sd=i&1?1:-1, u=.13+.865*((i>>1)+.5*(i&1))/pairs, y=(u-.13)/.87, {p,way,up}=at(u)
      const long=f.length*(.148*min(1,.50+y*2.6)*(1-y**2.3)**.9+.006)*mix(.92,1.06,r())*(f.dead?mix(.5,.95,r()):1), ahead=mix(1.40,1.0,y*y)+(r()-.5)*(f.dead?.7:.10)
      // Each pinna is held a little above the stalk, edge on to the light, and bows at its tip.
      const out=unit(add(add([0,0,0],side,sd*sin(ahead)),way,cos(ahead))), across=unit(cross(up,out)), roll=sd*.30+(r()-.5)*(f.dead?1.3:.22), lift=f.dead?-.25:.24
      const face=unit(add(add([0,0,0],up,cos(roll)),across,sin(roll))), edge=unit(cross(face,out)), w=f.length*.0122*(1-.5*y*y)*(f.dead?.85:1), h=face, droop=long*(f.dead?.5:.20)
      const foot=add(p,up,.001), body=add(add(foot,out,long*.55),up,long*.55*lift), tip=add(add(foot,out,long),up,long*lift-droop)
      const row=f.dead?3:floor(r()*3), tone=f.tone*mix(.66,1.02,min(1,u*1.6))*mix(.88,1.1,r()), flip=sd>0
      s.strip([foot,body,tip],edge,()=>w,[h,h,unit(add(h,out,.35))],3,(q,k)=>[k*.985+.005,.11+.20*row+(flip?q-.5:.5-q)*.184],k=>tone*mix(.86,1.05,k),f.hue+(r()-.5)*.04)
    }
  }
  return s.done()
}

// ---- Japanese iris: fans of sword-shaped blades, upright, some with a bent tip; flowers with three broad hanging petals.
function blades(s,{seed,count,segments,wide,spread,rise,bow,length,foot,tone,soft=.45,cells=3,shade=1}) {
  const r=chance(seed)
  for (let i=0;i<count;i++) {
    const turn=i*GOLD+(r()-.5)*.8, e=sqrt((i+.5)/count), f=foot*mix(.3,1,r())*e, a=mix(rise[1],rise[0],e*mix(.55,1,r())), b=mix(bow[0],bow[1],r()*mix(.5,1,e)), l=mix(length[0],length[1],r())
    const {points,normals,ways,side}=bent([cos(turn)*f*spread,0,sin(turn)*f*spread],turn,a,b,l,segments,1.7), yaw=(r()-.5)*2.2, t=mix(.78,1.06,r())
    // A blade stands at any angle to the line it leans along.
    const across=ways.map((w,j)=>unit(add([side[0]*cos(yaw),0,side[2]*cos(yaw)],normals[j],sin(yaw)))), out=[cos(turn)*.6,.75,sin(turn)*.6]
    s.strip(points,across,()=>wide*mix(.8,1.15,t),ways.map((w,j)=>{const m=unit(cross(across[j],w)), k=m[1]<0?-1:1;return unit([m[0]*k*(1-soft)+out[0]*soft,m[1]*k*(1-soft)+out[1]*soft,m[2]*k*(1-soft)+out[2]*soft])}),i%cells,(u,k)=>[.03+.94*u,.995-.99*k],k=>shade*t*mix(tone,1,min(1,k*1.35)),(r()-.4)*.07)
  }
  return r
}
function flower(s,r,foot,turn,high,white,{stalk,petals,segments,size}) {
  const line=bent(foot,turn,1.50,.10,high,stalk), top=line.points.at(-1)
  s.strip(line.points,line.side,()=>.0045,line.normals,3,(u,k)=>[.035+.04*u,.99-.98*k],()=>.9)
  const half=.185, mid=white?.70:.30
  for (let i=0;i<petals;i++) {
    const stands=i>=3, a=turn+i*PI*2/3+(stands?PI/3:0)+(r()-.5)*.2, l=size*(stands?.60:1), {points,normals,side}=bent(add(top,[0,stands?.01:.004,0]),a,stands?1.05:.55,stands?.35:1.75,l,segments,1.1)
    s.strip(points,side,()=>l*(stands?.30:.46),normals.map(n=>unit(add(n,[0,1,0],.5))),3,(u,k)=>[mid+(u-.5)*2*half,.985-.97*k],k=>mix(.92,1.1,k),0,stands?0:.16)
  }
}
function iris(seed,flowers,level,phone) {
  const s=sheaf(), far=phone?level:level-1, b=flowers
  const [count,segments,wide,stalk,petals,parts]=phone?far?[b?19:22,2,.021,0,3,1]:[b?42:44,4,.0125,2,3,2]:level===0?[62,5,.0108,3,6,4]:far?[18,2,.024,1,3,1]:[38,3,.0145,2,6,2]
  const r=blades(s,{seed,count,segments,wide,spread:1,rise:[1.16,1.52],bow:[.03,.50],length:[.55,.97],foot:.17,tone:.55})
  for (let i=0;i<flowers;i++) { const a=r()*6.28;flower(s,r,[cos(a)*.08,0,sin(a)*.08],a,mix(.90,1.0,r()),i>0===seed%2>0,{stalk:stalk||1,petals,segments:parts,size:.088}) }
  return s.done()
}
// ---- Mondo grass (Ophiopogon): a low mop of many narrow leaves that bow to the ground on all sides.
function mondo(level,phone) {
  const s=sheaf(), far=phone?level:level-1
  const [count,segments,wide]=phone?far?[45,2,.030]:[120,3,.0165]:level===0?[270,4,.0088]:far?[50,2,.027]:[135,2,.0150]
  blades(s,{seed:31,count,segments,wide,spread:1,rise:[.62,1.52],bow:[1.0,2.0],length:[.38,.60],foot:.17,tone:.30,soft:.28,shade:.84})
  return s.done()
}
const all={fern,iris:(l,p)=>iris(29,0,l,p),iris_b:(l,p)=>iris(43,2,l,p),tuft:mondo}
// The forms of a kind, from near to far: two with the former number of triangles for phones, three for computers.
export const lowPlant=(kind,phone)=>all[kind]&&[...Array(phone?2:3)].map((_,k)=>all[kind](k,phone))
