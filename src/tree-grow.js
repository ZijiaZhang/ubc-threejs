// A broadleaf tree worked out from its recipe: a seed, a height, a width and some twenty numbers for the habit.
// Nothing is downloaded but this text. The result is what the page used to read from three files: the list of leafy
// shoots, the list of limb rings, and the coarser models for the distance.
const {sin,cos,sqrt,max,min,round,floor,hypot,abs,exp,PI,atan2}=Math
const G=2.399963
export const clip=(x,a,b)=>x<a?a:x>b?b:x

export function chance(seed) {            // mulberry32
  let a=seed>>>0
  const random=()=>{a=a+0x6D2B79F5>>>0;let t=a;t=Math.imul(t^t>>>15,t|1);t^=t+Math.imul(t^t>>>7,t|61);return((t^t>>>14)>>>0)/4294967296}
  return {random,uniform:(p,q)=>p+(q-p)*random(),normal:(m,s)=>{const u=1-random(),v=random();return m+s*sqrt(-2*Math.log(u))*cos(2*PI*v)}}
}
function quantile(values,q) { const v=Float64Array.from(values).sort(), x=(v.length-1)*q, i=floor(x);return v[i]+(v[min(v.length-1,i+1)]-v[i])*(x-i) }
export const unit=(x,y,z)=>{const l=1/max(1e-9,sqrt(x*x+y*y+z*z));return [x*l,y*l,z*l]}
export const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]

// ---- the crown: every branch is a curve given by its numbers alone. Golden angle for the turn, a hash of the numbers
// for the chance, the way to an egg-shaped outline (a ray cut with an ellipsoid) for the length.
export function skeleton(seed,H,W,bole,{n1=13,n2=10,n3=7,n4=4,inner=0,lead=.74,t0=1.32,dt=.92,r0_=.10,dr=.10,low=.80,midh=.46,turn=[.95,.92,.80],lift2=.10,spread=1.25,far1=.80,crook=0}) {
  const hs=(a,b)=>{const x=sin(a*12.9898+b*78.233+seed*37.719)*43758.5453;return x-floor(x)}
  const STEP=.31*min(1.15,max(.34,H/16)), sc=min(1,max(.30,H/16)), lowest=bole*low
  const my=lowest+(H-lowest)*midh, hx=W/2, hy=(H-lowest)*max(midh,1-midh)
  let room=1<<15, P=new Float64Array(3*room), par=new Int32Array(room), kind=new Uint8Array(room), N=0
  const push=(x,y,z,q,k)=>{
    if (N===room) { room*=2;const a=new Float64Array(3*room), b=new Int32Array(room), c=new Uint8Array(room);a.set(P);b.set(par);c.set(kind);P=a;par=b;kind=c }
    P[3*N]=x;P[3*N+1]=y;P[3*N+2]=z;par[N]=q;kind[N]=k;return N++
  }
  const reach=(A,d)=>{
    const px=A[0]/hx, py=(A[1]-my)/hy, pz=A[2]/hx, qx=d[0]/hx, qy=d[1]/hy, qz=d[2]/hx
    const a=qx*qx+qy*qy+qz*qz, b=px*qx+py*qy+pz*qz, c=px*px+py*py+pz*pz-1, k=b*b-a*c
    return k>0?max(0,(-b+sqrt(k))/a):0
  }
  const zz=x=>abs((x-floor(x))*2-1)*2-1
  const zig=(s,p)=>zz(s*1.15+p)-zz(p)+.55*(zz(s*2.7+p*3.1)-zz(p*3.1))+.28*(zz(s*5.3+p*5.7)-zz(p*5.7))
  const frame=d=>{const u=unit(d[1]*.95-d[2]*.1,d[2]*.31-d[0]*.95,d[0]*.1-d[1]*.31);return [u,cross(d,u)]}
  // A branch: straight on, bent up or down with the square of the way, two slow waves, and elbows where a leader was lost.
  function lay(A,d,L,lift,wob,key,at) {
    const [u,w]=frame(d), f=[1,2,3,4].map(q=>hs(key,q)*6.28), n=max(2,round(L/STEP))
    const kn=(key<200&&at>=0?crook:0)+(key>=200&&L>1.6?crook*.75:0)+(at<0?crook*.10:0), a0=sin(f[0])+.45*sin(f[1]), b0=sin(f[2])+.45*sin(f[3])
    const fn=s=>{
      const a=(kn?kn*zig(s,f[0]/6.28):0)+wob*(sin(4.4*s+f[0])+.45*sin(10*s+f[1])-a0), b=(kn?kn*zig(s,f[2]/6.28+.37):0)+wob*(sin(5.2*s+f[2])+.45*sin(11*s+f[3])-b0)
      return [A[0]+L*(d[0]*s+a*u[0]+b*w[0]),A[1]+L*(d[1]*s+lift*s*s+a*u[1]+b*w[1]),A[2]+L*(d[2]*s+a*u[2]+b*w[2])]
    }
    const first=N
    let q=at
    for (let i=at>=0?1:0;i<=n;i++) q=push(...fn(i/n),q,i===1&&at>=0?1:0)
    return {fn,first,n,L,key,stem:at<0}
  }
  const node=i=>[P[3*i],P[3*i+1],P[3*i+2]], top=H*lead, stem=lay([0,-.3,0],[0,1,0],top,0,.0025,7,-1)
  let level=[]
  for (let k=0;k<n1;k++) {          // limbs on the stem: the lowest nearly level, the highest steep
    const x=(k+.5)/n1, s=(bole*.96+(top*.97-bole)*x**spread)/top+.012*(hs(k,3)-.5), a=k*G+hs(k,4)*.7, t=t0-dt*x**.8+.22*(hs(k,5)-.5)
    const d=[sin(a)*sin(t),cos(t),cos(a)*sin(t)], i=stem.first+min(stem.n,max(1,round(s*stem.n))), A=node(i)
    level.push(lay(A,d,max(1.2*sc,reach(A,unit(d[0],d[1]+.10,d[2]))*(far1+.16*hs(k,6))),r0_+dr*x,.045,100+k,i))
  }
  const bare=[stem,...level]
  const clear=(A,d,L,least)=>{for (let j=0;j<4&&A[1]+L*d[1]<least;j++) d=unit(d[0],d[1]+.35,d[2]);return d}      // turned up until its end is above the clear height
  const way=(b,s)=>{const p=b.fn(min(1,s+.04)), r=b.fn(max(0,s-.04));return unit(p[0]-r[0],p[1]-r[1],p[2]-r[2])}
  const T=[[n2+(inner?2:0),inner?.08:.20,turn[0],.06,.05,.30,.62,.5],[n3,inner?.10:.18,turn[1],.03,.06,.32,.60,.35],[n4,.25,turn[2],.04,.05,.35,.55,.22]]
  T.forEach(([n,lo,ang,lift,wob,out,part,least],l)=>{
    const next=[]
    for (const b of level) {
      const q=l?n:max(4,round(n*b.L/(5.2*sc)))
      for (let k=0;k<q;k++) {
        const K=b.key*17+k*3+l, s=lo+(1-lo)*(k+.35+.6*hs(K,1))/q, j=min(b.n,max(1,round(s*b.n))), i=b.first+j-1, A=node(i), e=way(b,s), [u,w]=frame(e)
        const a=k*G+hs(K,2)*.9, t=ang+.35*(hs(K,3)-.5)-.25*s, o=unit(A[0]/hx,(A[1]-my)/hy,A[2]/hx), c=cos(t), ca=cos(a)*sin(t), sa=sin(a)*sin(t)
        let d=unit(e[0]*c+u[0]*ca+w[0]*sa+o[0]*out,e[1]*c+u[1]*ca+w[1]*sa+o[1]*out+lift2,e[2]*c+u[2]*ca+w[2]*sa+o[2]*out)
        const L=min(b.L*part*(1.12-.55*s),reach(A,d)*.97+.15)*(.72+.42*hs(K,4))
        if (L<least*sc) continue
        if (inner) d=clear(A,d,L,bole*1.12)
        next.push(lay(A,d,L,lift,wob,K,i))
      }
    }
    level=next
    if (!l) bare.push(...next)
  })
  // Short leafy shoots on the stem and along the inner half of the limbs: the middle of a real tree is shaded, not empty.
  if (inner) for (const b of bare) {
    const foot=b.stem?(bole*1.12+.3)/top:.07, end=b.stem?.97:.85, q=round(b.L/sc*(end-foot)*inner*(b.stem?2.6:b.key<200?1.7:1))
    for (let k=0;k<q;k++) {
      const K=b.key*31+k*7+5, s=foot+(end-foot)*(k+hs(K,1))/q, j=min(b.n,max(1,round(s*b.n))), i=b.first+(b.stem?j:j-1), e=way(b,s), [u,w]=frame(e)
      const a=k*G+hs(K,2)*1.4, t=1.05+.5*(hs(K,3)-.5), A=node(i), L=(.50+1.5*hs(K,4)**1.2)*sc
      if (A[1]<bole*1.25 && hypot(A[0]-P[3*b.first],A[2]-P[3*b.first+2])<2.2*sc) continue
      const c=cos(t), ca=cos(a)*sin(t), sa=sin(a)*sin(t)
      lay(A,clear(A,unit(e[0]*c+u[0]*ca+w[0]*sa,e[1]*c+u[1]*ca+w[1]*sa+.34,e[2]*c+u[2]*ca+w[2]*sa),L,bole*1.3),L,.10,.10,K,i)
    }
  }
  const limb=new Uint8Array(N)            // which main limb a node hangs on; 0 = the stem
  for (let i=stem.n+1,c=0;i<N;i++) limb[i]=par[i]<=stem.n?1+(c++)%120:limb[par[i]]
  return {P,par,kind,limb,n:N,STEP,sc}
}

// ---- a smooth line through the points of a branch (cubic, "not a knot" at both ends, as scipy does it)
function smooth(x,y,n) {
  const S=[0,1,2].map(()=>new Float64Array(n)), h=new Float64Array(n), a=new Float64Array(n), b=new Float64Array(n), c=new Float64Array(n)
  for (let i=0;i<n-1;i++) h[i]=x[i+1]-x[i]
  for (let q=0;q<3;q++) {
    const m=i=>(y[3*i+3+q]-y[3*i+q])/h[i], r=S[q]
    const d0=h[0]+h[1], d1=h[n-2]+h[n-3]
    b[0]=h[1];c[0]=d0;r[0]=((h[0]+2*d0)*h[1]*m(0)+h[0]*h[0]*m(1))/d0
    for (let i=1;i<n-1;i++) { a[i]=h[i];b[i]=2*(h[i-1]+h[i]);c[i]=h[i-1];r[i]=3*(h[i]*m(i-1)+h[i-1]*m(i)) }
    a[n-1]=d1;b[n-1]=h[n-3];r[n-1]=(h[n-2]*h[n-2]*m(n-3)+(2*d1+h[n-2])*h[n-3]*m(n-2))/d1
    for (let i=1;i<n;i++) { const w=a[i]/b[i-1];b[i]-=w*c[i-1];r[i]-=w*r[i-1] }
    r[n-1]/=b[n-1]
    for (let i=n-2;i>=0;i--) r[i]=(r[i]-c[i]*r[i+1])/b[i]
  }
  return S
}
// Points, directions, thickness and frames at k even steps along one branch.
function along(ch,k) {
  const {pts,rad,at:L,smooth:S,seat,big}=ch, n=rad.length, end=L[n-1], C=new Float64Array(3*k), D=new Float64Array(3*k), R=new Float64Array(k), s=new Float64Array(k), U=new Float64Array(3*k)
  for (let i=0,j=0;i<k;i++) {
    const v=s[i]=i===k-1?end:end*i/(k-1)
    while (j<n-2&&v>=L[j+1]) j++
    const h=L[j+1]-L[j], t=(v-L[j])/h
    for (let q=0;q<3;q++) {
      const p0=pts[3*j+q], p1=pts[3*j+3+q]
      if (S) {
        const m0=S[q][j], m1=S[q][j+1], g=(p1-p0)/h, w=(m0+m1-2*g)/h, z=(g-m0)/h-w, d=v-L[j]
        C[3*i+q]=p0+d*(m0+d*(z+d*w/h));D[3*i+q]=m0+d*(2*z+3*d*w/h)
      } else C[3*i+q]=p0+(p1-p0)*t
    }
    R[i]=(rad[j]+(rad[j+1]-rad[j])*t)*clip((end-v)/.30,.34,1)*(seat>0?1+.55*exp(-max(v-seat*.9,0)/max(.03,big*1.3)):1)      // runs out into the shoot; the collar
  }
  if (!S) for (let i=0;i<k;i++) for (let q=0;q<3;q++) { const a=max(0,i-1), b=min(k-1,i+1);D[3*i+q]=(C[3*b+q]-C[3*a+q])/(b-a) }
  let u=null
  for (let i=0;i<k;i++) {
    const t=unit(D[3*i],D[3*i+1],D[3*i+2])
    u||=unit(...cross(t,[.31,.2,.93]))
    const f=u[0]*t[0]+u[1]*t[1]+u[2]*t[2]
    u=unit(u[0]-t[0]*f,u[1]-t[1]*f,u[2]-t[2]*f)
    D.set(t,3*i);U.set(u,3*i)
  }
  return {C,D,R,U,s,k,end}
}
const turned=(x,y,z,out,o)=>{      // three axes -> one quaternion
  const t=x[0]+y[1]+z[2]
  let a,b,c,d
  if (t>x[0]&&t>y[1]&&t>z[2]) { d=t+1;a=y[2]-z[1];b=z[0]-x[2];c=x[1]-y[0] }
  else if (x[0]>=y[1]&&x[0]>=z[2]) { a=1-t+2*x[0];b=x[1]+y[0];c=x[2]+z[0];d=y[2]-z[1] }
  else if (y[1]>=z[2]) { b=1-t+2*y[1];a=y[0]+x[1];c=y[2]+z[1];d=z[0]-x[2] }
  else { c=1-t+2*z[2];a=z[0]+x[2];b=z[1]+y[2];d=x[1]-y[0] }
  const l=1/sqrt(a*a+b*b+c*c+d*d)
  out[o]=a*l;out[o+1]=b*l;out[o+2]=c*l;out[o+3]=d*l
}

// ---- limbs as rings of numbers: the graphics card draws the tubes
function rings(chains,seed) {
  const rnd=chance(seed), parts=[[],[]], count=[0,0]
  for (const ch of chains) {
    const thick=ch.big>.028, k=max(2,floor(ch.at[ch.rad.length-1]/(thick?.13:.30))+1), a=along(ch,k), row=new Float32Array(12*k), ph=rnd.uniform(0,6)+10*ch.limb
    for (let i=0;i<k;i++) {
      const u=a.U.subarray(3*i,3*i+3), t=a.D.subarray(3*i,3*i+3), o=12*i
      row.set([a.C[3*i],a.C[3*i+1],a.C[3*i+2],a.R[i]],o)
      turned(u,cross(t,u),t,row,o+4)
      if (i&&row[o+4]*row[o-8]+row[o+5]*row[o-7]+row[o+6]*row[o-6]+row[o+7]*row[o-5]<0) for (let q=4;q<8;q++) row[o+q]=-row[o+q]
      row.set([a.s[i],ch.big,ph,i===k-1?1:ch.seat===0?2:0],o+8)
    }
    parts[thick?0:1].push(row);count[thick?0:1]+=k
  }
  const rows=Math.ceil((count[0]+count[1])/1024), data=new Float32Array(rows*1024*12)
  let o=0
  for (const row of parts.flat()) { data.set(row,o);o+=row.length }
  return {thick:count[0],thin:count[1],rows,data}
}

// ---- limbs as a mesh for the distance: swellings, collars where they leave the stem, ribs at the foot
function bark(chains,level,r0,seed,own) {
  const sides=own?own[0]:[26,14,8,5][level], least=own?own[1]:[0,.010,.03,.08][level]*min(1,r0/.2), fine=own?own[2]:[1,1.7,3,6][level], rnd=chance(seed), jobs=[]
  let n=0, tri=0
  for (const ch of chains) {
    if (ch.big<least) continue
    const {big}=ch, m=max(3,floor(sides*min(1,(big/.10)**.55))), k=max(2,floor(ch.at[ch.rad.length-1]/((big>.07?.09:big>.022?.15:.17)*fine))+1)
    jobs.push([ch,m,k,[0,0,0,0,0,0].map(()=>rnd.uniform(0,6))]);n+=k*(m+1);tri+=(k-1)*m*6
  }
  const g=mesh(n,tri)
  let v=0, o=0
  for (const [ch,m,k,f] of jobs) {
    const {big}=ch, a=along(ch,k), about=max(1,round(2*PI*big/.62)), tone=floor(.7*(.30+.70*min(1,big/.11))*200), base=v
    for (let i=0;i<k;i++) {
      const s=a.s[i], u=a.U.subarray(3*i,3*i+3), w=cross(a.D.subarray(3*i,3*i+3),u), h=a.C[3*i+1], e=ch.seat===0?exp(-max(h,0)/.42):0
      for (let j=0;j<=m;j++,v++) {
        const q=j*2*PI/m, c=cos(q), d=sin(q)
        let lump=1+(.055*sin(2*q+s*1.9/max(.25,big*4)+f[0])+.04*sin(3*q-s*2.7+f[1])+.035*sin(q+s*5.1+f[2]))*min(1,big/.05)
        if (e) lump*=1+e*(.42+.26*sin(5*q+f[3])+.14*sin(3*q+f[4]))
        const r=a.R[i]*lump, x=c*u[0]+d*w[0], y=c*u[1]+d*w[1], z=c*u[2]+d*w[2]
        g.position[3*v]=a.C[3*i]+x*r;g.position[3*v+1]=h+y*r;g.position[3*v+2]=a.C[3*i+2]+z*r
        g.normal[4*v]=x*127;g.normal[4*v+1]=y*127;g.normal[4*v+2]=z*127
        g.uv[2*v]=j/m*about;g.uv[2*v+1]=s/1.24
        g.color[4*v]=g.color[4*v+1]=tone;g.color[4*v+2]=2*ch.limb
      }
    }
    for (let i=0;i<k-1;i++) for (let j=0;j<m;j++) { const p=base+i*(m+1)+j, q=p+m+1;g.index[o++]=p;g.index[o++]=p+1;g.index[o++]=q;g.index[o++]=p+1;g.index[o++]=q+1;g.index[o++]=q }
  }
  return g
}
export const mesh=(n,i)=>({position:new Float32Array(3*n),normal:new Int8Array(4*n),uv:new Float32Array(2*n),color:new Uint8Array(4*n),index:new Uint32Array(i)})

// ---- how much light reaches every shoot, and which way is out of the crown there
export function daylight(sp,cell,reach) {
  const n=sp.length, p=new Float64Array(3*n), lo=[Infinity,Infinity,Infinity], hi=[-Infinity,-Infinity,-Infinity]
  sp.forEach((a,i)=>{for (let q=0;q<3;q++) { const v=p[3*i+q]=a.foot[q]+a.way[q]*a.size*.5, k=floor(v/cell);if (k<lo[q]) lo[q]=k;if (k>hi[q]) hi[q]=k }})
  const L=lo.map(v=>v-2), D=hi.map((v,q)=>v-L[q]+4), g=new Float64Array(D[0]*D[1]*D[2]), box=(x,y,z)=>(clip(floor(x/cell)-L[0],0,D[0]-1)*D[1]+clip(floor(y/cell)-L[1],0,D[1]-1))*D[2]+clip(floor(z/cell)-L[2],0,D[2]-1)
  for (let i=0;i<n;i++) g[box(p[3*i],p[3*i+1],p[3*i+2])]+=sp[i].size**2*(sp[i].wide??1)
  const dirs=[[0,1,0],[0,1,0]]
  for (let i=0;i<6;i++) dirs.push(unit(sin(i*PI/3)*.75,.66,cos(i*PI/3)*.75))
  for (let i=0;i<6;i++) dirs.push(unit(sin(i*PI/3+.5),.12,cos(i*PI/3+.5)))
  const steps=[], light=new Float64Array(n), dim=.42/cell**2
  for (let q=1.2;q<reach/cell+1;q+=1) steps.push(q*cell)
  for (const d of dirs) for (let i=0;i<n;i++) { let t=0;for (const q of steps) t+=g[box(p[3*i]+d[0]*q,p[3*i+1]+d[1]*q,p[3*i+2]+d[2]*q)];light[i]+=exp(-t*dim)/dirs.length }
  const a=quantile(light,.03), b=quantile(light,.97)
  for (let i=0;i<n;i++) light[i]=clip((light[i]-a)/(b-a),0,1)
  // Outward: away from the middle of the sixty nearest shoots. Looked up in a grid, ring by ring.
  const near=min(60,n), start=new Int32Array(g.length+1), list=new Int32Array(n), at=new Int32Array(n)
  for (let i=0;i<n;i++) start[(at[i]=box(p[3*i],p[3*i+1],p[3*i+2]))+1]++
  for (let i=0;i<g.length;i++) start[i+1]+=start[i]
  const fill=start.slice()
  for (let i=0;i<n;i++) list[fill[at[i]]++]=i
  const out=new Float64Array(3*n), dist=new Float64Array(n), who=new Int32Array(n)
  let cx=0, cz=0
  for (let i=0;i<n;i++) { cx+=p[3*i]/n;cz+=p[3*i+2]/n }
  for (let i=0;i<n;i++) {
    const x=p[3*i], y=p[3*i+1], z=p[3*i+2], kx=floor(x/cell)-L[0], ky=floor(y/cell)-L[1], kz=floor(z/cell)-L[2]
    let m=0, r=0, seen=0, bound=Infinity
    for (;;r++) {
      for (let a=max(0,kx-r);a<=min(D[0]-1,kx+r);a++) for (let b=max(0,ky-r);b<=min(D[1]-1,ky+r);b++) {
        const shell=abs(a-kx)===r||abs(b-ky)===r
        for (let c=kz-r;c<=kz+r;c+=shell||!r?1:2*r) {
          if (c<0||c>=D[2]) continue
          const e=(a*D[1]+b)*D[2]+c
          for (let j=start[e];j<start[e+1];j++) { const w=list[j];who[m]=w;dist[m++]=(p[3*w]-x)**2+(p[3*w+1]-y)**2+(p[3*w+2]-z)**2 }
        }
      }
      if (m===n) break
      // Everything nearer than this lies in the boxes looked at so far.
      bound=min(x-(kx-r+L[0])*cell,(kx+r+1+L[0])*cell-x,y-(ky-r+L[1])*cell,(ky+r+1+L[1])*cell-y,z-(kz-r+L[2])*cell,(kz+r+1+L[2])*cell-z)**2
      if (m>=near) { seen=0;for (let j=0;j<m;j++) if (dist[j]<=bound) seen++;if (seen>=near) break }
    }
    pick(dist,who,m,near)
    let sx=0, sy=0, sz=0
    for (let j=0;j<near;j++) { const w=3*who[j];sx+=p[w];sy+=p[w+1];sz+=p[w+2] }
    const c=unit(x-cx,0,z-cz)
    out.set(unit(x-sx/near+c[0]*.25,y-sy/near+.12,z-sz/near+c[2]*.25),3*i)
  }
  return {light,out}
}
function pick(d,w,m,k) {            // the k smallest to the front
  let lo=0, hi=m-1
  while (lo<hi) {
    const v=d[lo+hi>>1]
    let i=lo, j=hi
    while (i<=j) { while (d[i]<v) i++;while (d[j]>v) j--;if (i<=j) { const a=d[i], b=w[i];d[i]=d[j];w[i++]=w[j];d[j]=a;w[j--]=b } }
    if (k-1<=j) hi=j; else if (k-1>=i) lo=i; else break
  }
}

// ---- shoots as cards: nested levels, a coarser one keeps every n-th card and draws it larger
function cards(sp,light,out,least,folded,keep,grow,soft,hue) {
  const n=max(4,floor(sp.length*keep)), order=sp.map((a,i)=>i).sort((a,b)=>sp[b].rank-sp[a].rank+(a-b)*1e-9).slice(0,n), m=folded?3:2, k=2*m, g=mesh(n*k,n*6*(m-1)), cols=folded?[-1,0,1]:[-1,1]
  order.forEach((q,i)=>{
    const a=sp[q], d=unit(...a.way), side=unit(...cross(a.up,d)), up=cross(d,side), size=a.size*grow, w=size*.5, o=[out[3*q],out[3*q+1],out[3*q+2]], back=size*(1-1/grow)*.5
    const flip=up[0]*o[0]+up[1]*o[1]+up[2]*o[2]<0?-1:1, tone=(least+(1-least)*light[q])*(1+.10*sin(q*12.9)), c=q%3, grey=clip(tone*200,0,255), green=clip(tone*(hue?1+hue[i]:1)*200,0,255)
    let v=i*k
    for (let r=0;r<2;r++) for (const e of cols) {
      const lift=folded?abs(e)*.16*w*flip:0, x=[0,1,2].map(j=>(up[j]*flip-side[j]*e*(folded?.25:0))*(1-soft)+o[j]*soft), l=unit(...x)
      for (let j=0;j<3;j++) { g.position[3*v+j]=a.foot[j]-d[j]*back+d[j]*size*r+side[j]*w*e+up[j]*lift;g.normal[4*v+j]=l[j]*127 }
      g.uv[2*v]=.5+.49*e;g.uv[2*v+1]=1-r*.995
      g.color[4*v]=grey;g.color[4*v+1]=green;g.color[4*v+2]=c%2+2*a.limb;g.color[4*v+3]=c>>1
      v++
    }
    for (let j=0;j<m-1;j++) { const b=i*k+j, z=6*(j*n+i);g.index.set([b,b+1,b+m,b+1,b+m+1,b+m],z) }
  })
  return g
}

// ---- the way games draw it (trial, ?game=1): about ten thousand triangles. Every card is a whole branch of some five thousand leaves.
function gameTree(sp,light,out,chains,{r0,seed,least,H,W,bole},{cards:many=860,wood=4800,size=2.1,deep=1.7}={}) {
  const rnd=chance(seed+7), cell=.8, key=(x,y,z)=>(floor(x/cell)+512)*1048576+(floor(y/cell)+512)*1024+floor(z/cell)+512, boxes=new Map(), n=sp.length
  const mid=sp.map(a=>[0,1,2].map(q=>a.foot[q]+a.way[q]*a.size*.5))
  mid.forEach((p,i)=>{const k=key(...p), b=boxes.get(k)||boxes.set(k,[0,0]).get(k);b[0]++;b[1]+=light[i]})
  const lightAt=(x,y,z)=>{let s=.6, v=.6;for (let a=-1;a<2;a++) for (let b=-1;b<2;b++) for (let c=-1;c<2;c++) {const q=boxes.get(key(x+a*cell,y+b*cell,z+c*cell));if (q) {const w=q[0]*exp(-(a*a+b*b+c*c)*.8);s+=w;v+=w*q[1]/q[0]}}return v/s}
  // In tufts, as the shoots grow: a tuft is what hangs on one stretch of a limb, and between the tufts one looks into the dark.
  let pickd=[]
  for (let r=1.1;r>.1&&pickd.length<many;r*=.94) {
    pickd=[]
    const grid=new Map(), g=(x,y,z)=>(floor(x/r)+512)*1048576+(floor(y/r)+512)*1024+floor(z/r)+512
    for (let i=0;i<n;i++) {
      const p=mid[i], e=r*(1.5-.6*light[i]), lump=sin(p[0]*2.1+sp[i].limb*1.7+seed)*sin(p[1]*2.6+sp[i].limb*2.3)*sin(p[2]*2.1+sp[i].limb*.9+seed*1.3);let ok=lump>-.22||rnd.random()<.12
      for (let a=-2;a<3&&ok;a++) for (let b=-2;b<3&&ok;b++) for (let c=-2;c<3&&ok;c++) for (const j of grid.get(g(p[0]+a*r,p[1]+b*r,p[2]+c*r))||[]) if ((mid[j][0]-p[0])**2+(mid[j][1]-p[1])**2+(mid[j][2]-p[2])**2<e*e) {ok=false;break}
      if (!ok) continue
      const k=g(...p);(grid.get(k)||grid.set(k,[]).get(k)).push(i);pickd.push(i)
    }
  }
  pickd=pickd.slice(0,many)
  const m=mesh(pickd.length*6,pickd.length*12), cy=bole+(H-bole)*.45
  pickd.forEach((q,i)=>{
    const a=sp[q], z=size*rnd.uniform(.78,1.08)*min(1.05,max(.4,a.w)), d=unit(a.way[0],a.way[1]*(1-.4*clip((mid[q][1]-H*.7)/(H*.2),0,1))*.9+.06,a.way[2]), o=[out[3*q],out[3*q+1],out[3*q+2]]
    const foot=[0,1,2].map(j=>a.foot[j]-d[j]*(z*.52-a.size*.5))
    // The flat side looks out of the crown as much as up, and every card rolls about its own branch: none are seen edge on all together.
    const top=clip((mid[q][1]-H*.72)/(H*.2),0,1), t=unit(o[0]*1.0+rnd.normal(0,.6+top*.5),o[1]*.7+.35-top*.6+rnd.normal(0,.5),o[2]*1.0+rnd.normal(0,.6+top*.5)), side=unit(...cross(t,d)), up=cross(d,side), hue=rnd.normal(0,.05), flip=rnd.random()<.5?-1:1
    for (let r=0;r<2;r++) for (let c=-1;c<2;c++) {
      const v=6*i+3*r+c+1, lift=-abs(c)*.13*z-(r?.05*z:0), p=[0,1,2].map(j=>foot[j]+d[j]*z*r+side[j]*c*z*.5+up[j]*lift)
      const w=unit(p[0]/(W*.5),(p[1]-cy)/(H*.5),p[2]/(W*.5)), l=unit(...[0,1,2].map(j=>o[j]*.45+w[j]*.75+(up[j]*.8+side[j]*c*.35)*.35))
      const tone=least*.55+(1-least*.55)*lightAt(...p)**deep*(r?1:.72)*(c?1:.88)      // darker towards the foot of the branch and in its fold
      for (let j=0;j<3;j++) {m.position[3*v+j]=p[j];m.normal[4*v+j]=l[j]*127}
      m.uv[2*v]=.5+.498*c*flip;m.uv[2*v+1]=1-r*.998
      m.color[4*v]=clip(tone*200,0,255);m.color[4*v+1]=clip(tone*(1+hue)*200,0,255);m.color[4*v+2]=i%2+2*a.limb;m.color[4*v+3]=i>>1&1
    }
    const b=6*i;m.index.set([b,b+1,b+3,b+1,b+4,b+3,b+1,b+2,b+4,b+2,b+5,b+4],12*i)
  })
  let trunk
  for (const s of [1,.9,.8,.7,.6,.5,.42]) if ((trunk=bark(chains,2,r0,seed,[max(3,round(11*s)),.020/s*min(1,r0/.2)*1.7,4.2/s])).index.length/3<=wood) break
  return {wood:trunk,leaf:m}
}

// Foliage in pads: what hangs on one branch of a limb is pressed into a shallow dome, so that between the pads one sees limbs, sky and shade.
function padded({P,par,kind,n},{flat=.45,pull=.90,dome=.16}) {
  const deep=new Uint8Array(n), own=new Int32Array(n).fill(-1), at=[], sum=[]
  for (let i=1;i<n;i++) {
    deep[i]=deep[par[i]]+(kind[i]?1:0)
    if (deep[i]===2&&kind[i]) {own[i]=at.length;at.push(par[i]);sum.push([0,0,0,0,0])} else own[i]=own[par[i]]
    const a=sum[own[i]];if (a) {a[0]+=P[3*i];a[1]+=P[3*i+1];a[2]+=P[3*i+2];a[3]++}
  }
  for (const a of sum) for (let q=0;q<3;q++) a[q]/=max(1,a[3])
  for (let i=1;i<n;i++) {const a=sum[own[i]];if (a) a[4]=max(a[4],hypot(P[3*i]-a[0],P[3*i+2]-a[2]))}
  for (let i=1;i<n;i++) {
    const c=own[i], a=sum[c];if (!a||a[3]<6) continue
    const A=3*at[c], x=P[3*i], y=P[3*i+1], z=P[3*i+2], w=clip(hypot(x-P[A],y-P[A+1],z-P[A+2])/(a[4]*.7+.2),0,1)
    const nx=a[0]+(x-a[0])*pull, nz=a[2]+(z-a[2])*pull, rim=min(1,hypot(x-a[0],z-a[2])/max(.2,a[4])), mid=a[1]+dome*a[4]*(.5-rim*rim)
    P[3*i]+=(nx-x)*w;P[3*i+1]+=(mid+(y-mid)*flat-y)*w;P[3*i+2]+=(nz-z)*w
  }
  return own
}
// Every leaf takes the light the way its whole pad does (Horizon Zero Dawn, GDC 2018, slides 51 to 55): out of the pad, not out of the leaf.
function padOut(sp,out,H) {
  const all=new Map()
  for (const a of sp) { const c=all.get(a.pad)??[0,0,0,0,0,0];for (let q=0;q<3;q++) c[q]+=a.foot[q]+a.way[q]*a.size*.5;c[3]++;all.set(a.pad,c) }
  for (const c of all.values()) for (let q=0;q<3;q++) c[q]/=c[3]
  for (const a of sp) { const c=all.get(a.pad);c[4]+=((a.foot[0]-c[0])**2+(a.foot[2]-c[2])**2)/c[3];c[5]+=(a.foot[1]-c[1])**2/c[3] }
  const of=(c,p,o)=>{const r=1.5*sqrt(c[4])+.2, t=1.6*sqrt(c[5])+.2, w=unit(p[0],(p[1]-H*.55)*.8,p[2]);return unit((p[0]-c[0])/r+w[0]*.35+o[0]*.3,(p[1]-c[1])/t+.30+w[1]*.35+o[1]*.3,(p[2]-c[2])/r+w[2]*.35+o[2]*.3)}
  sp.forEach((a,i)=>{
    const c=all.get(a.pad);c[6]=a.limb;if (a.pad<0||c[3]<8) return
    out.set(of(c,[0,1,2].map(q=>a.foot[q]+a.way[q]*a.size*.5),[out[3*i],out[3*i+1],out[3*i+2]]),3*i)
  })
  return {all,of}
}
// The whole tree in ten thousand triangles, after the same slides (61 to 77): cards of small branches laid over the pads. A card may turn any way,
// so that none of them are seen edge on together: what light it takes is the pad's, never its own.
// Thin wood from the branches that are drawn to the pads that would hang in the air, along the way the tree grew; the widest gaps first.
function sticks(chains,thin,{Q,par,own},all,room) {
  const on=new Uint8Array(par.length), jobs=[], first=new Map(), P=i=>[Q[3*i],Q[3*i+1],Q[3*i+2]], gap=(a,b)=>hypot(a[0]-b[0],a[1]-b[1],a[2]-b[2])
  for (const ch of chains) if (ch.big>=thin) ch.nodes.forEach((i,j)=>{if (j||!ch.seat) on[i]=1})
  on[0]=1
  for (let i=1;i<par.length;i++) if (own[i]>=0&&!first.has(own[i])) first.set(own[i],i)
  for (const [pad,i] of first) { const c=all.get(pad);if (!c||c[3]<3) continue;let a=i;while (!on[a]) a=par[a];jobs.push([gap(c,P(a)),i,c]) }
  jobs.sort((a,b)=>b[0]-a[0])
  const lines=[];let left=room
  for (const [,i,c] of jobs) {
    const way=[];let a=i;while (!on[a]) {way.push(a);a=par[a]}
    const from=P(a), to=[c[0],c[1],c[2]], long=gap(from,to);if (long<.4) continue
    const n=way.length, some=n>5&&long>1.4?[way[floor(n*.68)],way[floor(n*.34)],way[0]]:n>1?[way[floor(n*.5)],way[0]]:n?[way[0]]:[], pts=[from,...some.map(P),to].filter((p,k,l)=>!k||gap(p,l[k-1])>.12)
    if (pts.length<2||(left-=6*(pts.length-1))<0) break
    for (const q of way) on[q]=1
    lines.push([pts,long,c[6]||0])
  }
  const g=mesh(3*lines.reduce((t,l)=>t+l[0].length,0),18*lines.reduce((t,l)=>t+l[0].length-1,0));let v=0, o=0
  for (const [pts,long,limb] of lines) {
    const e=pts[pts.length-1], d=unit(e[0]-pts[0][0],e[1]-pts[0][1],e[2]-pts[0][2]), u=unit(...cross(d,abs(d[1])>.9?[1,0,0]:[0,1,0])), w=cross(d,u), base=v
    pts.forEach((p,k)=>{for (let j=0;j<3;j++,v++) {
      const x=cos(j*2*PI/3), y=sin(j*2*PI/3), r=min(.016,.006+.004*long)*(1-.75*k/(pts.length-1))
      for (let q=0;q<3;q++) {const z=x*u[q]+y*w[q];g.position[3*v+q]=p[q]+z*r;g.normal[4*v+q]=z*127}
      g.uv[2*v]=j/3;g.uv[2*v+1]=k*.4;g.color[4*v]=g.color[4*v+1]=28;g.color[4*v+2]=2*limb
    }})
    for (let k=0;k<pts.length-1;k++) for (let j=0;j<3;j++) { const p=base+3*k+j, q=base+3*k+(j+1)%3;g.index[o++]=p;g.index[o++]=q;g.index[o++]=p+3;g.index[o++]=q;g.index[o++]=q+3;g.index[o++]=p+3 }
  }
  return g
}
function joined(a,b) {
  const n=a.position.length/3, g=mesh(n+b.position.length/3,a.index.length+b.index.length)
  for (const k of ['position','normal','uv','color']) {g[k].set(a[k]);g[k].set(b[k],a[k].length)}
  g.index.set(a.index);for (let i=0;i<b.index.length;i++) g.index[a.index.length+i]=b.index[i]+n
  return g
}
// Where the tree has real leaves, in cubes of 0.22 m. A card may only lie where they are: a branch that reached out into
// the open stood there from afar and was gone as soon as the single leaves took over (user, 2026-12-30).
const CUBE=.22
// The largest way of a corner from one form to the next, metres.
export const GROW=4
function leafy(sp) {
  const lo=[1e9,1e9,1e9], hi=[-1e9,-1e9,-1e9]
  for (const a of sp) for (let q=0;q<3;q++) {lo[q]=min(lo[q],a.foot[q]-1.2);hi[q]=max(hi[q],a.foot[q]+1.2)}
  const [w,h,l]=[0,1,2].map(q=>Math.ceil((hi[q]-lo[q])/CUBE)+1), full=new Uint8Array(w*h*l)
  const at=(x,y,z)=>{const i=floor((x-lo[0])/CUBE), j=floor((y-lo[1])/CUBE), k=floor((z-lo[2])/CUBE);return i<0||j<0||k<0||i>=w||j>=h||k>=l?-1:(i*h+j)*l+k}
  for (const a of sp) {
    const side=cross(a.way,a.up), r=a.size*.30
    for (let t=.15;t<1.01;t+=.17) for (let e=-1;e<2;e++) {const i=at(...[0,1,2].map(q=>a.foot[q]+a.way[q]*a.size*t+side[q]*r*e*(1.1-t*.5)));if (i>=0) full[i]=1}
  }
  return (x,y,z)=>{const i=at(x,y,z);return i>=0&&full[i]}
}
// The share of a card that lies on real leaves. The picture is a pointed oval: its corners do not count.
const TRIES=8, FITS=.80
const SPOTS=[[.1,0],[.25,-.24],[.25,0],[.25,.24],[.42,-.36],[.42,-.13],[.42,.13],[.42,.36],[.6,-.34],[.6,-.12],[.6,.12],[.6,.34],[.78,-.22],[.78,0],[.78,.22],[.93,0]]
function lies(real,foot,d,side,z) {let n=0;for (const [u,v] of SPOTS) if (real(foot[0]+(d[0]*u+side[0]*v)*z,foot[1]+(d[1]*u+side[1]*v)*z,foot[2]+(d[2]*u+side[2]*v)*z)) n++;return n/SPOTS.length}
function padTree(sp,light,out,chains,{all,of},{r0,seed,least,H,bones},{cards:many=2600,total=9990,size=1.0,even,hang=0,dense}={},next=null) {
  const cell=.7, key=(x,y,z)=>(floor(x/cell)+512)*1048576+(floor(y/cell)+512)*1024+floor(z/cell)+512, boxes=new Map(), n=sp.length
  const mid=sp.map(a=>[0,1,2].map(q=>a.foot[q]+a.way[q]*a.size*.5)), pads=new Map(), chosen=[]
  mid.forEach((p,i)=>{
    const k=key(...p), b=boxes.get(k)||boxes.set(k,[0,0]).get(k);b[0]++;b[1]+=light[i]
    const id=sp[i].pad<0?'in'+sp[i].limb:sp[i].pad;(pads.get(id)||pads.set(id,[]).get(id)).push(i)
  })
  const lightAt=(x,y,z,l)=>{let s=.8, v=.8*l;for (let a=-1;a<2;a++) for (let b=-1;b<2;b++) for (let c=-1;c<2;c++) {const q=boxes.get(key(x+a*cell,y+b*cell,z+c*cell));if (q) {const w=q[0]*exp(-(a*a+b*b+c*c)*1.1);s+=w;v+=w*q[1]/q[0]}}return v/s}
  // Every pad gets its share, spread as far apart as its shoots allow, the lit ones first; not too evenly, or the crown looks dotted.
  const loose=even?Float64Array.from({length:n},(_,i)=>.45+.55*((i*.754877)%1)):null, worth=i=>(.65+.35*light[i])*(loose?loose[i]:1)
  const weigh=[...pads.values()].map(l=>l.length**.85*(even?.25+.75*l.reduce((s,i)=>s+light[i],0)/l.length:1)), sum=weigh.reduce((a,b)=>a+b,0)
  ;[...pads.values()].forEach((l,j)=>{
    const share=many*weigh[j]/sum, want=min(l.length,bones?max(1,round(share)):floor(share+j*.618034%1)), far=new Float64Array(l.length).fill(1e9)
    let q=l.reduce((a,b,i)=>light[b]>light[l[a]]?i:a,0)
    for (let k=0;k<want;k++) {      // of the far forms some pads get none; the next finer form always holds the cards of the coarser one
      chosen.push(l[q]);far[q]=-1
      let best=-1
      for (let i=0;i<l.length;i++) if (far[i]>=0) {const a=mid[l[i]], b=mid[l[q]];far[i]=min(far[i],hypot(a[0]-b[0],a[1]-b[1],a[2]-b[2]));best=max(best,far[i]*worth(l[i]))}
      q=far.findIndex((f,i)=>f>=0&&f*worth(l[i])===best);if (q<0) break
    }
  })
  // A card with fewer than two others about it would float beside the crown.
  { const R=1.45*size, at=new Map(), k=(p,a=0,b=0,c=0)=>(floor(p[0]/R)+a+512)*1048576+(floor(p[1]/R)+b+512)*1024+floor(p[2]/R)+c+512
    for (const q of chosen) {const c=k(mid[q]);(at.get(c)||at.set(c,[]).get(c)).push(q)}
    const stay=chosen.filter(q=>{let n=-1;for (let a=-1;a<2;a++) for (let b=-1;b<2;b++) for (let c=-1;c<2;c++) for (const o of at.get(k(mid[q],a,b,c))||[]) if (hypot(mid[o][0]-mid[q][0],mid[o][1]-mid[q][1],mid[o][2]-mid[q][2])<R&&++n>1) return true;return false})
    if (stay.length>.8*chosen.length) chosen.splice(0,chosen.length,...stay) }
  // The cards of the next coarser form come first, in its order: the same number is the same card at every distance.
  if (next) {const has=new Set(next.cards.map(c=>c.q));chosen.splice(0,chosen.length,...next.cards.map(c=>c.q),...chosen.filter(q=>!has.has(q)))}
  let trunk, thin
  const room=total-2*chosen.length, extra=bones?room*.36:0
  for (const s of [1,.9,.8,.7,.6,.5,.42,.36,.3,.25,.21,.17,.14,.11,.09,.07]) if ((trunk=bark(chains,2,r0,seed,[max(3,round(11*s)),thin=.012/s*min(1,r0/.2)*1.7,4.2/s])).index.length/3<=room-extra) break
  if (bones) trunk=joined(trunk,sticks(chains,thin,bones,all,room-trunk.index.length/3))
  const m=mesh(chosen.length*4,chosen.length*6), padSize=q=>{const c=all.get(sp[q].pad), wide=sp[q].pad>=0&&c[3]>=8?1.5*sqrt(c[4])+.2:1;return clip(sp[q].w,.6,1.05)*clip(wide/.9,.62,1)}
  // Kinds with short twigs or small pads would get small cards and an open crown: on average all cover alike.
  // A slender tree has fewer shoots than cards were asked for: those there are grow instead.
  const few=dense?min(2.2,max(1,sqrt(many/max(1,chosen.length)))):1
  const fit=(even?even/sqrt(chosen.reduce((s,q)=>s+padSize(q)**2,0)/max(1,chosen.length)):1)*few
  const real=sp.real??=leafy(sp), kept=[], grow=new Int16Array(16*chosen.length)
  chosen.forEach((q,i)=>{
    // Every card has numbers of its own, so that the same card of a coarser level lies the same way.
    const rnd=chance(seed*977+q), a=sp[q], c=all.get(a.pad), o=[out[3*q],out[3*q+1],out[3*q+2]], p0=mid[q], own=a.pad>=0&&c[3]>=8
    let z=size*(even?rnd.uniform(.66,1.28):rnd.uniform(.80,1.15))*padSize(q)*fit;const from=own?unit(p0[0]-c[0],(p0[1]-c[1])*.6,p0[2]-c[2]):o
    const hue=rnd.normal(0,.07), flip=rnd.random()<.5?-1:1
    // Several ways to lie and to be moved; the first that is nearly as good as the best. What still hangs over is made smaller.
    const same=next?.cards[i];let best=same??null
    for (let turn=0;turn<TRIES&&!same;turn++) {
      const d=unit(a.way[0]*.6+from[0]*.75+rnd.normal(0,.22+.04*turn),a.way[1]*.5+from[1]*.5+.06-hang+rnd.normal(0,.20+.04*turn),a.way[2]*.6+from[2]*.75+rnd.normal(0,.22+.04*turn))
      const t=unit(o[0]*.55+rnd.normal(0,.75),o[1]*.55+.15+rnd.normal(0,.75),o[2]*.55+rnd.normal(0,.75)), side=unit(...cross(t,d))
      for (const back of [.55,.8]) {
        const foot=[0,1,2].map(j=>p0[j]-d[j]*z*back), good=lies(real,foot,d,side,z)
        if (!best||good>best.good+.06) best={d,side,back,good}
      }
    }
    const {d,side,back}=best
    let foot=[0,1,2].map(j=>p0[j]-d[j]*z*back)
    for (let k=0;k<4&&best.good<FITS&&!same;k++) {z*=.88;foot=[0,1,2].map(j=>p0[j]-d[j]*z*back);best.good=lies(real,foot,d,side,z)}
    for (let r=0;r<2;r++) for (let e=-1;e<2;e+=2) {
      const v=4*i+2*r+(e>0?1:0), p=[0,1,2].map(j=>foot[j]+d[j]*z*r+side[j]*e*z*.5), l=own?of(c,p,o):o
      const tone=(least+(1-least)*lightAt(...p,light[q]))*(r?1:.80)
      for (let j=0;j<3;j++) {m.position[3*v+j]=p[j];m.normal[4*v+j]=l[j]*127}
      m.uv[2*v]=.5+.498*e*flip;m.uv[2*v+1]=1-r*.998
      m.color[4*v]=clip(tone*200,0,255);m.color[4*v+1]=clip(tone*(1+hue)*200,0,255);m.color[4*v+2]=q%2+2*a.limb;m.color[4*v+3]=q>>1&1
      if (same) {const {leaf:n}=next;for (let j=0;j<4;j++) {m.normal[4*v+j]=n.normal[4*v+j];m.color[4*v+j]=n.color[4*v+j]}}
      // What it becomes in the next form: its place there, or nothing, drawn back to its foot.
      if (next) {for (let j=0;j<3;j++) grow[4*v+j]=clip(((same?next.leaf.position[3*v+j]:foot[j])-p[j])/GROW,-1,1)*32767;grow[4*v+3]=same?0:32767}
    }
    kept.push({q,d,side,back,good:best.good})
    const b=4*i;m.index.set([b,b+1,b+2,b+1,b+3,b+2],6*i)
  })
  m.grow=grow
  return {wood:trunk,leaf:m,cards:kept,size:size*fit}
}
const STEPS=[[1.8,.78],[1.0,1.0],[.54,1.32],[.27,1.80]], FULLER=[[2.3,.80],[1.25,1.05],[.54,1.42],[.27,1.95]]
// Computers: more and smaller cards. With few large ones the leaf of a crown stays the same in sum but gathers in
// some dozens of islands with the sky between them, and the tree looks thin from afar (user, 2026-12-30).
const DENSE=[[3.2,.63],[2.1,.77],[1.25,1.0],[.68,1.34]]
// Computers without a graphics card of their own (power.js): fewer triangles in all than the old trees had.
const LEAN=[[2.5,.69],[1.7,.90],[.55,1.62],[.30,2.4]]
// How many cards a crown needs and how large: by its surface, so that a small tree has fewer and smaller ones.
export function cardPlan({W,H,bole},{more=1.15,wide=1.05,even=.95,hang=0,fit=[1,1,1,1]}={},dense=false) {
  const a=W/2, c=(H-bole)/2, skin=4*PI*((a**3.2+2*(a*c)**1.6)/3)**(1/1.6), size=clip((skin/670)**.24,.5,1.05)*wide, cards=round(3.9*skin/size**2*more)
  return (dense==='lean'?LEAN:dense?DENSE:even?FULLER:STEPS).map(([share,grow],k)=>({even,hang,dense,cards:max(30,round(cards*share)),size:size*grow*fit[k],total:max([700,300,170,110][k],round(cards*share*[3.84,2.6,2.7,2.35][k]))}))
}
export function tree({seed,H,W,r0,bole,long=1,twig=1,tint=.10,floor:least=.32,lat=1,fill=.35,game,pads,card,...habit}) {
  const bones=skeleton(seed,H,W,bole,habit), {P,par,kind,limb,n,STEP,sc}=bones, rnd=chance(seed+1), radii=new Float64Array(n)
  const pad=pads&&padded(bones,pads)
  if (pads) {if (pads.least!==undefined) least=pads.least}
  let high=0
  for (let i=0;i<n;i++) { radii[i]=hypot(P[3*i],P[3*i+2]);high=max(high,P[3*i+1]) }
  const wide=(W-.7)/(2*quantile(radii,.985)), tall=(H-.45-bole)/(high-bole)
  for (let i=0;i<n;i++) { const y=P[3*i+1], f=1+(wide-1)*clip((y-bole*.6)/(H*.3),0,1);P[3*i]*=f;P[3*i+2]*=f;if (y>bole) P[3*i+1]=bole+(y-bole)*tall }
  // Who hangs on whom, and Leonardo's rule: the exponent that gives the measured stem.
  const start=new Int32Array(n+1), kids=new Int32Array(n)
  for (let i=1;i<n;i++) start[par[i]+1]++
  for (let i=0;i<n;i++) start[i+1]+=start[i]
  const next=start.slice()
  for (let i=1;i<n;i++) kids[next[par[i]]++]=i
  const load=e=>{const a=new Float64Array(n), tip=(.0052*sc**.5)**e, on=(.0019*sc**.5)**e;for (let i=n-1;i>=0;i--) { a[i]+=start[i]===start[i+1]?tip:on;if (i) a[par[i]]+=a[i] }return a}
  let lo=1.6, hi=3.4, e=0
  for (let i=0;i<18;i++) { e=(lo+hi)/2;if (load(e)[2]**(1/e)>r0) lo=e; else hi=e }
  const rad=load(e).map(v=>v**(1/e)), Q=P.slice(0,3*n)
  const best=(i,value)=>{let k=kids[start[i]];for (let j=start[i]+1;j<start[i+1];j++) if (value(kids[j])>value(k)) k=kids[j];return k}
  for (let r=0;r<2;r++) for (let i=1;i<n;i++) if (start[i]<start[i+1]) { const k=best(i,q=>rad[q]), a=par[i];for (let q=0;q<3;q++) Q[3*i+q]=.5*Q[3*i+q]+.25*(Q[3*a+q]+Q[3*k+q]) }
  const chains=[], todo=[[0,0]]
  while (todo.length) {
    let [i,seat]=todo.pop()
    const c=seat?[par[i],i]:[i], rr=seat?[min(rad[i],rad[par[i]]*.85),rad[i]]:[rad[i]]
    while (start[i]<start[i+1]) {
      const k=best(i,q=>rad[q]*(kind[q]?1:1.25))
      for (let j=start[i];j<start[i+1];j++) if (kids[j]!==k) todo.push([kids[j],rad[i]])
      i=k;c.push(i);rr.push(rad[i])
    }
    const m=c.length, pts=new Float64Array(3*m), at=new Float64Array(m)
    for (let j=0;j<m;j++) { for (let q=0;q<3;q++) pts[3*j+q]=Q[3*c[j]+q];if (j) at[j]=at[j-1]+sqrt((pts[3*j]-pts[3*j-3])**2+(pts[3*j+1]-pts[3*j-2])**2+(pts[3*j+2]-pts[3*j-1])**2) }
    chains.push({pts,nodes:c,rad:rr,at,seat,big:max(...rr),limb:limb[seat?c[1]:c[0]],smooth:m>3?smooth(at,pts,m):null})
  }
  // Leafy shoots on the outer nodes.
  const far=new Int32Array(n), items=[]
  for (let i=n-1;i>0;i--) far[par[i]]=max(far[par[i]],far[i]+1)
  const any=(m,s)=>[rnd.normal(m,s),rnd.normal(m,s),rnd.normal(m,s)], thin=.020*sc**.6
  for (let i=1;i<n;i++) {
    if (rad[i]>thin||P[3*i+1]<bole*.6) continue
    let want=(far[i]===0?1.35:far[i]<=2?.55:far[i]<=5?.25:.1)*lat
    if (far[i]<=1) want=max(want,far[i]===0?1:.45)
    const q=[Q[3*i],Q[3*i+1],Q[3*i+2]], a=3*par[i], d=unit(q[0]-Q[a],q[1]-Q[a+1],q[2]-Q[a+2]), o=unit(q[0],(q[1]-H*.52)*.8,q[2])
    for (let h=0,all=floor(want)+(rnd.random()<want%1?1:0);h<all;h++) {
      const end=far[i]===0&&h===0, s=unit(...cross(d,any(0,1))), z=end?any(0,.12):null
      const v=end?unit(d[0]+z[0],d[1]+z[1],d[2]+z[2]):unit(d[0]*.55+s[0]*.75+o[0]*.25,d[1]*.55+s[1]*.75+o[1]*.25+.05,d[2]*.55+s[2]*.75+o[2]*.25), g=any(0,.28)
      let f=unit(o[0]*.55+g[0],.95+o[1]*.55+g[1],o[2]*.55+g[2])
      const t=f[0]*v[0]+f[1]*v[1]+f[2]*v[2]
      f=unit(f[0]-v[0]*t,f[1]-v[1]*t,f[2]-v[2]*t)
      let k=end?floor(rnd.random()*10):[3,4,5,6,7,9,1][floor(rnd.random()*7)]
      if (hypot(P[3*i],P[3*i+2])<W*.32&&P[3*i+1]<H*.8) k=[6,7,5,6][floor(rnd.random()*4)]
      const w=twig*rnd.uniform(.85,1.15), b=end?0:rnd.random()*STEP
      items.push({foot:[q[0]-d[0]*b,q[1]-d[1]*b,q[2]-d[2]*b],way:v,up:f,size:.80*long*.92*w,rank:rnd.random()*.99,limb:limb[i],kind:k,w,pad:pad?pad[i]:-1})
    }
  }
  // Drawn in a random order, so that a coarser level thins out evenly.
  const mix=chance(seed), sp=items.map((a,i)=>(a.id=i,a))
  for (let i=sp.length-1;i>0;i--) { const j=floor(mix.random()*(i+1));[sp[i],sp[j]]=[sp[j],sp[i]] }
  const big=max(.45,sc), {light,out}=daylight(sp,.7*big,4.5*big), hue=Float64Array.from(sp,()=>rnd.normal(0,tint))
  const laid=pads?.round&&padOut(sp,out,H)
  // Fewer and larger cards with the distance, after the tree of Horizon Zero Dawn (10,000, 2,600, 1,200 and some 200 triangles); ours needs some 450 at last, or the crown has holes.
  // From the coarsest to the finest, so that every form holds the cards of the next one.
  let coarser=null
  const coarse=game?.steps&&laid&&cardPlan({W,H,bole},card,game.mix!=='phone'&&game.mix).map((plan,k)=>[plan,k]).reverse().map(([plan,k])=>coarser=padTree(sp,light,out,chains,laid,{r0,seed,least,H,bones:k?null:{Q,par,own:pad}},plan,coarser)).reverse()
  // How many times as wide as the cards of the finest form those of each form are: so often their picture is laid over them.
  const grain=coarse&&coarse.map(c=>max(1,c.size/coarse[0].size));coarse?.forEach((c,k)=>{coarse[k]={wood:c.wood,leaf:c.leaf}})

  if (coarse&&!game.mix) return {grain,levels:coarse,nodes:n,height:H+.2,trunk:r0*.95}
  if (game&&!coarse) { const g=laid?padTree(sp,light,out,chains,laid,{r0,seed,least,H},game):gameTree(sp,light,out,chains,{r0,seed,least,H,W,bole},game), copy=m=>Object.fromEntries(Object.entries(m).map(([k,v])=>[k,v.slice()]));return {levels:[g,...[1,2,3].map(()=>({wood:copy(g.wood),leaf:copy(g.leaf)}))],nodes:n,height:H+.2,trunk:r0*.95} }
  const rows=Math.ceil(sp.length/1024), list=new Float32Array(rows*1024*12)
  sp.forEach((a,q)=>{
    const o=12*a.id, h=1+max(-.6,hue[a.id])
    list.set([...a.foot,a.w+2*a.kind+20*a.limb],o)
    turned(cross(a.way,a.up),a.way,a.up,list,o+4)
    list.set([out[3*q]*h,out[3*q+1]*h,out[3*q+2]*h,(least+(1-least)*light[q])*(1+.07*sin(a.id*12.9))],o+8)
  })
  const dark=quantile(light,fill), inside=sp.map((a,i)=>i).filter(i=>light[i]<dark)
  const levels=[{leaf:cards(inside.map(i=>sp[i]),Float64Array.from(inside,i=>light[i]),Float64Array.from(inside.flatMap(i=>[out[3*i],out[3*i+1],out[3*i+2]])),least,true,1,1,.5)}]
  if (coarse) levels.push(...coarse)      // ?game=3: single leaves near, then the cards
  else for (const [k,[keep,grow,soft]] of [[.72,1.5,.55],[.42,1.9,.80],[.11,3.4,.9]].entries()) {
    const m=max(4,floor(sp.length*keep)), tones=Float64Array.from({length:m+1},()=>rnd.normal(0,tint))
    levels.push({wood:bark(chains,k+1,r0,seed),leaf:cards(sp,light,out,least,k===0,keep,grow,soft,tones)})
  }
  return {grain:coarse&&[1,...grain],twigs:{n:sp.length,rows,data:list},limbs:rings(chains,seed),levels,nodes:n,height:H+.2,trunk:r0*.95}
}
