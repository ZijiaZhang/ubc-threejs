// A conifer worked out from its recipe, whorl by whorl up the stem: every branch bends as its kind does, carries side twigs
// on both sides, and those carry flat sprays. The same steps, in the same order, as conifer() that used to write the files.
import {chance,clip,cross,daylight,mesh,unit} from './tree-grow.js'
import {coniferCards} from './tree-grow-conifer-cards.js'
import {armCards,toNext} from './tree-grow-conifer-arms.js'
const {sin,cos,sqrt,max,min,round,floor,hypot,abs,exp,PI}=Math

// What the kinds share. prof: how far a branch reaches at height u (0 to 1), (1-u^e)^a*(b+c*min(1,u*d)); up: how steep it leaves the stem.
const KIND={
  cedar:{R:.0138,gap:.20,S:.50,prof:[.80,.55,.45,5,1],up:[-.12,.55],bend:(f,u)=>-.16*(1-f)*(1-u)+.15*f,side:-.22,hang:.62},
  hemlock:{R:.0112,gap:.22,S:.42,prof:[.72,.5,.5,5,1],up:[-.10,.45],bend:()=>-.13,side:-.18,hang:.34},
  fir:{R:.0112,gap:.25,S:.46,prof:[.95,.5,.5,3.5,1.55],up:[-.30,1.0],bend:f=>-.10+.16*f,side:-.10,hang:.42},
  pine:{R:.0112,gap:.30,S:.40,prof:[.75,.62,.38,3,2.1],up:[-.02,.85],bend:f=>-.10+.34*f,side:.25,hang:-.95},
}
const LEVELS=[[1,1,.45],[.60,1.20,.55],[.17,2.2,.75],[.05,3.8,.85]], TUFTS=[[1,1,.45],[.70,1.10,.5],[.34,1.45,.7],[.11,2.5,.8]]

// The stem and the branches as tubes: positions, thickness, tone, which main branch.
function wood(tubes,level,few) {      // few: for the card form, fewest triangles: the stem with rings `step` apart, branches with three
  const sides=few?few.sides:[12,8,6,4][level], least=few?few.least:[.004,.012,.03,.06][level], jobs=[], stout=few?.4*max(...tubes[0][1]):0, stem=rad=>max(...rad)>stout, stems=few?tubes.filter(t=>stem(t[1])).length:1
  let n=0, tri=0
  for (const [pts,rad,tone,g] of tubes) {
    if (max(...rad)<least&&!(few&&stem(rad))) continue
    const n_=pts.length, skip=few?!stem(rad)?max(1,Math.ceil((n_-1)/2)):max(1,round(few.step*stems**.5/Math.abs((pts[n_-1][1]-pts[0][1])/(n_-1)||1))):[1,1,2,3][level]
    let P=pts, R=rad
    if (pts.length>4&&skip>1) { const k=[];for (let i=0;i<pts.length;i+=skip) k.push(i);if (k.at(-1)!==pts.length-1) k.push(pts.length-1);P=k.map(i=>pts[i]);R=k.map(i=>rad[i]) }
    const big=max(...R), m=few&&!stem(rad)?3:max(3,big>.05?max(4,round(sides/stems**.3)):big>.015?min(sides,6):3)
    jobs.push([P,R,tone,g,m,max(1,round(2*PI*big/.55))]);n+=P.length*(m+1);tri+=(P.length-1)*m*6
  }
  const o=mesh(n,tri)
  let v=0, q=0
  for (const [P,R,tone,g,m,about] of jobs) {
    const k=P.length, base=v, shade=floor(clip(tone*200,0,255)), way=i=>{const a=P[max(0,i-1)], b=P[min(k-1,i+1)];return unit(b[0]-a[0],b[1]-a[1],b[2]-a[2])}
    let u=unit(...cross(way(0),[.31,.2,.93])), along=0
    for (let i=0;i<k;i++) {
      const t=way(i), f=u[0]*t[0]+u[1]*t[1]+u[2]*t[2], p=P[i]
      u=unit(u[0]-t[0]*f,u[1]-t[1]*f,u[2]-t[2]*f)
      const w=cross(t,u)
      if (i) along+=sqrt((p[0]-P[i-1][0])**2+(p[1]-P[i-1][1])**2+(p[2]-P[i-1][2])**2)
      for (let j=0;j<=m;j++,v++) {
        const c=cos(j*2*PI/m), s=sin(j*2*PI/m)
        for (let a=0;a<3;a++) { const x=c*u[a]+s*w[a];o.position[3*v+a]=p[a]+x*R[i];o.normal[4*v+a]=x*127 }
        o.uv[2*v]=j/m*about;o.uv[2*v+1]=along/1.1
        o.color[4*v]=o.color[4*v+1]=shade;o.color[4*v+2]=2*g
      }
    }
    for (let i=0;i<k-1;i++) for (let j=0;j<m;j++) { const a=base+i*(m+1)+j, b=a+m+1;o.index[q++]=a;o.index[q++]=a+1;o.index[q++]=b;o.index[q++]=a+1;o.index[q++]=b+1;o.index[q++]=b }
  }
  return o
}

// Sprays as cards, nested: a coarser level keeps the weightiest and draws them larger; the pointed tip stays a tip.
function sprays(sp,order,light,out,least,level,[keep,swell,soft],pointed) {
  const n=max(4,floor(sp.length*keep)), fold=level<2, cols=fold?[-1,0,1]:[-1,1], rows=level?[0,1]:[0,.55,1], m=cols.length, k=m*rows.length, g=mesh(n*k,n*6*(m-1)*(rows.length-1))
  let top=-Infinity
  for (const a of sp) top=max(top,a.foot[1])
  for (let i=0;i<n;i++) {
    const q=order[i], a=sp[q], grow=pointed?1+(swell-1)*clip((top-a.foot[1])/4,.12,1):swell, d=unit(...a.way), side=unit(...cross(a.up,d)), up=cross(d,side)
    const size=a.size*grow, w=size*a.wide*.5, back=size*(1-1/grow)*.5, ox=out[3*q], oy=out[3*q+1], oz=out[3*q+2], flip=up[0]*ox+up[1]*oy+up[2]*oz<0?-1:1
    const cell=(i*7+q)%4, tone=clip((least+(1-least)*light[q])*(1+.10*sin(q*12.9))*200,0,255), turn=fold?.25:0, hard=1-soft
    const px=a.foot[0]-d[0]*back, py=a.foot[1]-d[1]*back, pz=a.foot[2]-d[2]*back
    let v=i*k
    for (const r of rows) for (const e of cols) {
      const lift=((fold?abs(e)*.16*w:0)-(level?0:r*r*.13*size))*flip, s=size*r, b=w*e, z=side, y=e*turn
      const l=unit((up[0]*flip-z[0]*y)*hard+ox*soft,(up[1]*flip-z[1]*y)*hard+oy*soft,(up[2]*flip-z[2]*y)*hard+oz*soft)
      g.position[3*v]=px+d[0]*s+z[0]*b+up[0]*lift;g.position[3*v+1]=py+d[1]*s+z[1]*b+up[1]*lift;g.position[3*v+2]=pz+d[2]*s+z[2]*b+up[2]*lift
      g.normal[4*v]=l[0]*127;g.normal[4*v+1]=l[1]*127;g.normal[4*v+2]=l[2]*127
      g.uv[2*v]=.5+.49*e;g.uv[2*v+1]=1-r*.995
      g.color[4*v]=g.color[4*v+1]=tone;g.color[4*v+2]=cell%2+2*a.limb;g.color[4*v+3]=cell>>1
      v++
    }
    for (let r=0;r<rows.length-1;r++) for (let c=0;c<m-1;c++) {
      const b=i*k+r*m+c, z=6*((r*(m-1)+c)*n+i), I=g.index
      I[z]=b;I[z+1]=b+1;I[z+2]=b+m;I[z+3]=b+1;I[z+4]=b+m+1;I[z+5]=b+m
    }
  }
  return g
}

// Corners of a spray (first, second, coarser level) and of a card: across, along.
const SPRAY=[0,1,2].map(l=>(l?[0,1]:[0,.55,1]).flatMap(r=>(l<2?[0,.5,1]:[0,1]).map(e=>[e,r])))
// At least so many sprays in the two levels before the cards: a small tree has few, and a tenth of them is no crown.
const LEAST=[900,420]

function finished({r,sp,tubes,inner,how,cell,reach,pointed,trunk,twigs,recipe,arms}) {
  // Drawn in a random order, so that a coarser level thins out evenly.
  for (let i=sp.length-1;i>0;i--) { const j=floor(r.random()*(i+1));[sp[i],sp[j]]=[sp[j],sp[i]] }
  const {light,out}=daylight(sp,cell,reach), key=Float64Array.from(sp,(a,i)=>-a.rank+i*1e-9), order=sp.map((_,i)=>i).sort((a,b)=>key[a]-key[b])
  const {game}=recipe, fit=recipe.card?.fit??[1,1,1,1]
  // The share of sprays that stay, how much they grow for it, how round they are lit. game.mix: with all sprays near by; 'phone': and beyond that as on a phone.
  const thrifty=()=>[.30,.11].map((k,i)=>{const share=max(min(k,[6500,2300][i]/sp.length),min(1,LEAST[i]/sp.length));return [share,min(3.2,max(1,.80/sqrt(share)))*fit[i],.6+.1*i]})
  const plan=!game?.steps?how:game.mix==='phone'?[[1,1,.45],...thrifty()]:game.mix?how.slice(0,3).map(([k,g,s],i)=>{if (!i) return [k,g,s];const share=max(k,min(1,LEAST[i-1]/sp.length));return [share,(1+(g-1)*sqrt(k/share))*fit[i-1],s]})
    :thrifty()
  const levels=plan.map((h,level)=>({wood:wood(tubes,game?.steps&&!game.mix?level+1:level),leaf:sprays(sp,order,light,out,inner,level,h,pointed)}))
  if (game?.steps) levels.slice(0,-1).forEach((l,i)=>toNext(l.leaf,SPRAY[i],levels[i+1].leaf,SPRAY[i+1]))
  let height=0
  for (let i=1,P=levels[0].leaf.position;i<P.length;i+=3) height=max(height,P[i])
  if (game?.steps) {
    const cards=coniferCards(recipe,{sp,twigs,light,out,inner,height},few=>wood(tubes,0,few),fit.slice(2)).slice(2), {position,color}=levels[0].wood
    if (arms) armCards({inner},{sp,arms,light,out,twigs,height},fit.slice(2)).forEach((leaf,i)=>{cards[i].leaf=leaf})
    else toNext(cards[0].leaf,SPRAY[2],cards[1].leaf,SPRAY[2])
    return {levels:[...levels,...cards],height,trunk,nodes:sp.length,foot:{position,color}}
  }
  return {levels,height,trunk,nodes:sp.length}
}

export const conifer=recipe=>(recipe.con==='tuft'?tufted:layered)(recipe,recipe)

function layered({con,seed,h,crown0,rmax,R,prof,up,stubs=1.6,gap=1,S=1,inner=.26,rag=0,leaders=[],hang,bare,thin=1},recipe) {
  const F=KIND[con], r=chance(seed), any=(m,s)=>[r.normal(m,s),r.normal(m,s),r.normal(m,s)], tubes=[], sp=[], twigs=[], arms=[], pine=con==='pine'
  const [pa,pb,pc,pd,pe=1]=prof||F.prof, [u0,u1]=up||F.up, R0=h*(R??F.R)
  const spray=(foot,way,over,size,wide,rank,limb)=>sp.push({foot,way,up:over,size,wide,rank,limb,twig:twigs.length-1,arm:arms.length-1})
  r.random();r.random()
  const wob=[0,0,0,0].map(()=>r.uniform(0,6)), ax=y=>[.03*sin(y*.21+wob[0]),y,.03*sin(y*.17+wob[1])]
  const steps=(from,to,by)=>{const o=[];for (let i=0;from+i*by<to;i++) o.push(from+i*by);return o}
  const ys=[-.4,0,.35,.8,1.5,...steps(2.6,h,1.25),h]
  tubes.push([ys.map(ax),ys.map(y=>max(.012,R0*(1-(max(y,0)/h)**1.15*.985))*(1+.55*exp(-max(y,0)*1.7))),1,0])
  // Short dead stubs under the crown.
  for (let i=0,n=floor(h*crown0*stubs);i<n;i++) {
    const b=ax(r.uniform(.25,1)*h*crown0), a=r.uniform(0,2*PI), d=unit(cos(a),r.uniform(-.35,.05),sin(a)), l=r.uniform(.3,1.5)
    tubes.push([[b,[b[0]+d[0]*l*.5,b[1]+d[1]*l*.5,b[2]+d[2]*l*.5],[b[0]+d[0]*l,b[1]+d[1]*l-.08*l,b[2]+d[2]*l]],[.022,.014,.005],.8,1])
  }
  const cols=[[ax,h*crown0,h,rmax]]
  for (const [a,f0,f1,off,rr] of leaders) {          // more tops beside the main one
    const x=cos(a)*off, z=sin(a)*off, q=y=>{const p=ax(y), f=min(1,max(0,(y-h*f0)/3.2))**.6;return [p[0]+x*f,p[1],p[2]+z*f]}, yy=[...steps(h*f0-.5,h*f1,1.1),h*f1]
    tubes.push([yy.map(q),yy.map(y=>max(.012,R0*.55*(1-(y-h*f0+.5)/(h*(f1-f0)+.5)*.97))),1,0]);cols.push([q,h*f0+.8,h*f1,rmax*rr])
  }
  let last=0
  cols.forEach(([axis,Y0,H,rm],column)=>{
    let y=Y0, ang=r.uniform(0,6)
    while (y<H-.25) {
      const u=(y-Y0)/(H-Y0)
      ang+=2.399+r.normal(0,.35)
      const b=axis(y), reach=(1-u**pe)**pa*(pb+pc*min(1,u*pd)), tip=min(1,.34+.15*(H-y))
      const L=max(.35*tip+.05,rm*reach*r.uniform(.62,1.12)*(1+.16*sin(ang+wob[2])+.12*sin(y*1.1+wob[3]))*min(1.45,max(.3,1+rag*(sin(ang*3+y*.8+wob[0])+sin(ang*2-y*1.55+wob[1])+.7*sin(y*2.6+ang+wob[2])))))
      const n=max(3,floor(L/.42)), pts=[b]
      let dd=unit(cos(ang),u0+u1*u+r.normal(0,up?.12:.10),sin(ang))
      for (let i=0;i<n;i++) {
        const f=(i+1)/n, bend=(up?-.05+.22*f:F.bend(f,u))*(1.6/sqrt(n)), g=any(0,.035), p=pts[i]
        dd=unit(dd[0]+g[0],dd[1]+bend+g[1],dd[2]+g[2])
        pts.push([p[0]+dd[0]*L/n,p[1]+dd[1]*L/n,p[2]+dd[2]*L/n])
      }
      const limb=column?0:min(127,++last), rb=min(R0*.42,.010+.0105*L), size=F.S*S*tip
      tubes.push([pts,pts.map((_,i)=>rb+(.005-rb)*i/n),1,limb])
      arms.push({pts,limb})
      // Side twigs with hanging sprays.
      for (let i=1;i<n+.01;i+=.5) {
        const f=i/n
        if (f<(pine?.45:.20)&&L>1.6&&r.random()<(bare??(pine?.92:.75))) continue
        const j=floor(i), c=pts[min(j+1,n)], p=i===j?pts[j]:[0,1,2].map(a=>(pts[j][a]+c[a])/2), o=pts[j-1], a2=unit(pts[j][0]-o[0],pts[j][1]-o[1],pts[j][2]-o[2]), sd=unit(...cross(a2,[0,1,0]))
        for (const q of [-1,1]) {
          const l=min(1.25,.30+L*.26)*(1.12-f*.62)*r.uniform(.75,1.15), g=any(0,.10), e=unit(a2[0]*.62+sd[0]*q*.8+g[0],a2[1]*.62+sd[1]*q*.8+F.side+g[1],a2[2]*.62+sd[2]*q*.8+g[2]), m=max(1,floor(l/.20))
          twigs.push({foot:p,way:e,long:l,size,f,limb})
          if (l>.55) tubes.push([[p,[p[0]+e[0]*l*.5,p[1]+e[1]*l*.5-.02,p[2]+e[2]*l*.5],[p[0]+e[0]*l,p[1]+e[1]*l-.10*l,p[2]+e[2]*l]],[.0085,.0055,.0025],1,limb])
          for (let k=0;k<=m;k++) {
            const s=l*(k/(m+.4)), sz=size*r.uniform(.72,1.12)*(k<m?1:1.08), w=.35*r.normal(.5,.6), drop=(hang??F.hang)*r.uniform(.5,1.5), z=any(0,.12)
            const v=unit(e[0]*.8+a2[0]*w+z[0],e[1]*.8+a2[1]*w-drop+z[1],e[2]*.8+a2[2]*w+z[2]), x=any(0,.28)
            spray([p[0]+e[0]*s,p[1]+e[1]*s,p[2]+e[2]*s],v,unit(a2[0]*.25+x[0]-v[0]*v[1],1+a2[1]*.25+x[1]-v[1]*v[1],a2[2]*.25+x[2]-v[2]*v[1]),sz,.92,r.random()*.6+(k===m?.25:0)+.15*f,limb)
          }
        }
        if (i===n) twigs.push({foot:[p[0]-a2[0]*.15,p[1]-a2[1]*.15,p[2]-a2[2]*.15],way:a2,long:.1,size:size*1.1,f:1,limb})
        if (i===n) for (let k=0;k<2;k++) {
          const g=any(0,.18), v=unit(a2[0]+g[0],a2[1]-.12+g[1],a2[2]+g[2]), x=any(0,.3)
          spray([p[0]-a2[0]*.15,p[1]-a2[1]*.15,p[2]-a2[2]*.15],v,unit(x[0],1+x[1],x[2]),size*.95,.92,1,limb)
        }
      }
      y+=F.gap*gap*r.uniform(.55,1.5)*(1.15-.55*u)
    }
    for (let k=0;k<3;k++) twigs.push({foot:ax(h-min(.62,.09*h)-k*min(.22,.03*h)),way:[[.05,1,.02],[-.25,1,.2],[.2,1,-.28]][k],long:.1,size:min(.62,.085*h),f:1,limb:0,top:1})
    const last_=sp.length
    for (let k=0;k<6;k++) { const x=r.normal(0,.35), z=r.normal(0,.35);spray(ax(h-.5-k*.12),unit(x,1,z),unit(...any(0,1)),.75,.7,1,0) }
    for (let k=last_;k<sp.length;k++) sp[k].arm=-1      // the pointed top belongs to no branch
  })
  return finished({recipe,arms,twigs,r,sp,tubes,inner,how:(pine?TUFTS:LEVELS).map(([k,g,s],i)=>[i?k*thin:k,g,s]),cell:.8,reach:5.6,pointed:true,trunk:max(...tubes.slice(0,3).map(([,q])=>q[min(2,q.length-1)]))})
}

// The giant sequoia and the incense cedars after street view: foliage in tufts at the ends of the twigs, bare stems, gaps between the clumps.
const CLUMPS=[[1,1,.60],[.45,1.42,.68],[.17,2.25,.75],[.045,4.1,.85]]
function tufted({seed,h,stems,crown0,prof:[pa,pb,pc,pd,pe],tuft,size,per,gap,rag,holes,up:[u0,u1],inner,side=.55,feet=.55,start=.42,step=.46},recipe) {
  const r=chance(seed), any=(m,s)=>[r.normal(m,s),r.normal(m,s),r.normal(m,s)], tubes=[], sp=[], twigs=[]
  for (const [a,off,share,R0,rm,lean] of stems) {          // direction and distance of the foot, height, thickness, reach, how far the top drifts off
    const ox=cos(a), oz=sin(a), wob=[0,0,0,0].map(()=>r.uniform(0,6)), H=h*share
    const ax=y=>{const q=off+lean*(max(y,0)/h)**.7;return [ox*q+.10*sin(y*.33+wob[0]),y,oz*q+.10*sin(y*.29+wob[1])]}, ys=[-.4,0,.25,.6,1.1]
    for (let i=0;1.9+i<H;i++) ys.push(1.9+i)
    ys.push(H)
    tubes.push([ys.map(ax),ys.map(y=>max(.012,R0*(1-(max(y,0)/H)**1.1*.985))*(1+feet*exp(-max(y,0)*1.9))),1,0])
    let y=h*crown0*r.uniform(.8,1.2), ang=r.uniform(0,6)
    while (y<H-.2) {
      const u=(y-h*crown0)/(H-h*crown0), v=max(u,0)
      ang+=2.399+r.normal(0,.4)
      const dx=cos(ang), dz=sin(ang), away=off||lean?dx*ox+dz*oz:1
      y+=gap*r.uniform(.5,1.5)*(1.1-.45*u)
      if (r.random()<holes*(1-u)) continue
      const L=max(.35,rm*(pb+pc*min(1,v*pd))*max(0,1-v**pe)**pa*r.uniform(.70,1.12)*(1+rag*(sin(ang*2+y*.9+wob[2])*.6+sin(y*1.7-ang+wob[3])*.5))*(away>-.2?1:.62)), n=max(3,floor(L/.38)), pts=[ax(y)]
      let d=unit(dx,u0+u1*u+r.normal(0,.10),dz)
      for (let i=0;i<n;i++) {
        const g=any(0,.05), p=pts[i]
        d=unit(d[0]+g[0],d[1]+(-.10+.30*(i+1)/n)*1.4/sqrt(n)+g[1],d[2]+g[2])
        pts.push([p[0]+d[0]*L/n,p[1]+d[1]*L/n,p[2]+d[2]*L/n])
      }
      const rb=min(R0*.40,.012+.011*L), end=L>1.1?L*start:.12, by=step*r.uniform(.8,1.2), many=Math.ceil((L-end)/by)
      tubes.push([pts,pts.map((_,i)=>rb+(.006-rb)*i/n),1,0])
      for (let i=0;i<many;i++) {
        const f=(L-i*by)/L, at=min(n-1,floor(f*n)), t=f*n-at, A=pts[at], B=pts[at+1], p=[0,1,2].map(q=>A[q]+(B[q]-A[q])*t), G=pts[min(n,floor(f*n)+1)], e=unit(G[0]-A[0],G[1]-A[1],G[2]-A[2]), places=f>.96?[[p,e]]:[]
        for (const q of [-1,1]) {
          if (f>.96&&q>0) continue
          const l=side*r.uniform(.6,1.25)*min(1,.45+L*.25), x=cross(e,[0,1,0]), w=unit(x[0]*q+e[0]*.7,x[1]*q+e[1]*.7+r.normal(.10,.30),x[2]*q+e[2]*.7), c=[p[0]+w[0]*l,p[1]+w[1]*l,p[2]+w[2]*l]
          places.push([c,w])
          if (l>.25) tubes.push([[p,[p[0]+w[0]*l*.5,p[1]+w[1]*l*.5-.02,p[2]+w[2]*l*.5],c],[.010,.007,.004],1,0])
        }
        for (const [c,w] of places) {
          const k=max(4,floor(per*r.uniform(.7,1.3))), g=tuft*r.uniform(.75,1.25)
          twigs.push({foot:[c[0]-w[0]*g*.6,c[1]-w[1]*g*.6,c[2]-w[2]*g*.6],way:w,long:g*.6,size:size*1.1,f,limb:0})
          for (let j=0;j<k;j++) {
            const z=unit(...any(0,1)), v=unit(w[0]*.55+z[0]*.85,w[1]*.55+z[1]*.85+.10,w[2]*.55+z[2]*.85)
            sp.push({foot:[c[0]+z[0]*g*.42,c[1]+z[1]*g*.42,c[2]+z[2]*g*.42],way:v,up:unit(...cross(v,any(0,1))),size:size*r.uniform(.7,1.25),wide:.92,rank:r.random(),limb:0,twig:twigs.length-1})
          }
        }
      }
    }
    for (let i=0;i<12;i++) { const foot=ax(H-.3*r.random()), x=r.normal(0,.5), z=r.normal(0,.5);sp.push({foot,way:unit(x,1,z),up:unit(...any(0,1)),size:size*1.1,wide:.8,rank:1,limb:0,twig:-1}) }
  }
  return finished({recipe,twigs,r,sp,tubes,inner,how:CLUMPS,cell:.55,reach:4.5,pointed:false,trunk:.4})
}
