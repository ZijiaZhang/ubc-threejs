// Four tileable reliefs of the shore, computed, not photographed:
//   0 sand    4.2 m  rg slope  b height against its surroundings  a chips
//   1 stones  3.0 m  rg slope  b tone of the stone                a height
//   2 litter  2.4 m  rg slope  b tone of the leaf                 a height
//   3 bank    5.0 m  rg slope  b tone                             a rills
// The slope is the gradient of a height in metres times the gain in GAIN.
// node reliefs.mjs <out.raw> : size x size x 4 bytes, four layers. pack.py makes the pictures.
import fs from 'node:fs'
export const METRES=[4.2,3,2.4,5], GAIN=[.62,.34,.55,.62]
const n=2048, half=n/2

function random(seed) {
  return ()=>{
    seed=seed+0x6d2b79f5|0
    let t=Math.imul(seed^seed>>>15,1|seed)
    t=t+Math.imul(t^t>>>7,61|t)^t
    return ((t^t>>>14)>>>0)/4294967296
  }
}
const smooth=(a,b,x)=>{const t=Math.min(1,Math.max(0,(x-a)/(b-a)));return t*t*(3-2*t)}
const clamp=(v,a=0,b=1)=>Math.min(b,Math.max(a,v)), wrap=i=>((i%n)+n)%n

function stamp(x,y,r,visit) {
  const i0=Math.floor((x-r)*n), i1=Math.ceil((x+r)*n), j0=Math.floor((y-r)*n), j1=Math.ceil((y+r)*n)
  for (let j=j0;j<=j1;j++) for (let i=i0;i<=i1;i++) visit(wrap(j)*n+wrap(i),(i+.5)/n-x,(j+.5)/n-y)
}
function blur(h,r,passes=2) {
  if (r<1) return
  const line=new Float32Array(n), w=2*r+1
  for (let pass=0;pass<passes;pass++) for (const down of [false,true]) for (let k=0;k<n;k++) {
    const at=down?i=>i*n+k:i=>k*n+i
    let sum=0
    for (let i=-r;i<=r;i++) sum+=h[at(wrap(i))]
    for (let i=0;i<n;i++) {line[i]=sum/w;sum+=h[at(wrap(i+r+1))]-h[at(wrap(i-r))]}
    for (let i=0;i<n;i++) h[at(i)]=line[i]
  }
}
// Smooth noise that repeats after the tile, cells per tile.
function noise(seed,cells,rows=cells) {
  const rand=random(seed), v=Float32Array.from({length:cells*rows},rand)
  return (x,y)=>{
    x*=cells;y*=rows
    const i=Math.floor(x),j=Math.floor(y),u=x-i,w=y-j,a=u*u*(3-2*u),b=w*w*(3-2*w)
    const at=(p,q)=>v[(((q%rows)+rows)%rows)*cells+((p%cells)+cells)%cells]
    return (at(i,j)*(1-a)+at(i+1,j)*a)*(1-b)+(at(i,j+1)*(1-a)+at(i+1,j+1)*a)*b-.5
  }
}
const field=f=>{const h=new Float32Array(n*n);for(let j=0;j<n;j++)for(let i=0;i<n;i++)h[j*n+i]=f((i+.5)/n,(j+.5)/n);return h}
const pixels=new Uint8Array(4*4*half*half)
function write(layer,h,blue,alpha) {
  const k=n/METRES[layer]/2, at=layer*4*half*half, gx=new Float32Array(n*n), gy=new Float32Array(n*n)
  for (let j=0;j<n;j++) for (let i=0;i<n;i++) {
    gx[j*n+i]=(h[j*n+wrap(i+1)]-h[j*n+wrap(i-1)])*k; gy[j*n+i]=(h[wrap(j+1)*n+i]-h[wrap(j-1)*n+i])*k
  }
  const mean=(a,i,j)=>(a[2*j*n+2*i]+a[2*j*n+2*i+1]+a[(2*j+1)*n+2*i]+a[(2*j+1)*n+2*i+1])/4, byte=v=>Math.round(255*clamp(v))
  for (let j=0;j<half;j++) for (let i=0;i<half;i++) {
    const o=at+4*(j*half+i), g=GAIN[layer]
    pixels[o]=byte(.5+.5*g*mean(gx,i,j)); pixels[o+1]=byte(.5+.5*g*mean(gy,i,j))
    pixels[o+2]=byte(mean(blue,i,j)); pixels[o+3]=byte(mean(alpha,i,j))
  }
}

function sand() {
  const S=METRES[0], rand=random(11), a=noise(1,6), b=noise(2,15), c=noise(3,38)
  const h=field((x,y)=>.026*a(x,y)+.022*b(x,y)+.011*c(x,y))
  // Loose sand slides back: what stays of an old step is a soft bowl of 25 to
  // 35 cm with a low wall, higher where the toes pushed off.
  for (let k=0;k<Math.round(9.4*S*S);k++) {
    const x=rand(), y=rand(), turn=6.283*rand(), c=Math.cos(turn), s=Math.sin(turn), old=.25+.75*rand()
    const L=.100+.050*rand(), W=L*(.55+.25*rand()), deep=(.026+.034*rand())*(1-.50*old), wall=.42+.35*old, p1=6.283*rand(), p2=6.283*rand(), push=.3+.7*rand()
    stamp(x,y,2.3*L/S,(o,u,v)=>{
      u*=S;v*=S
      const p=(u*c+v*s)/L, q=(v*c-u*s)/W, ang=Math.atan2(q,p), r=Math.hypot(p,q)
      const e=r*(1+(.10*Math.sin(2*ang+p1)+.06*Math.sin(3*ang+p2)+.03*Math.sin(5*ang+p1*2))*Math.min(1,r))
      if (e>2.3) return
      const inside=1-smooth(1-wall,1+wall*.55,e)
      const rim=Math.exp(-((e-1.42)**2)*5.5)*(1-.6*push*Math.cos(ang))
      h[o]=h[o]*(1-.72*inside)-deep*inside*(1-.2*r)+.24*deep*rim
    })
  }
  // Whole feet, most of them one before the other in the line of a walk: heel
  // and ball dig in, the arch hardly, and the push throws a lip up behind.
  const step=(x,y,turn,side)=>{
    const c=Math.cos(turn), s=Math.sin(turn), old=rand(), L=.066+.022*rand(), W=.052+.017*rand(), deep=(.028+.026*rand())*(1-.50*old), wall=.55+.75*old, push=.4+.7*rand(), p1=6.283*rand(), slip=.18*(rand()-.5)
    stamp(x,y,(L+.17)/S,(o,u,v)=>{
      u*=S;v*=S
      // A line from heel to ball with a radius that grows towards the toes.
      const p=u*c+v*s, q=(v*c-u*s)*side+slip*p*p/L, at=clamp(p/L,-1,1), ang=Math.atan2(q,p)
      const r=W*(.92+.20*at-.10*Math.exp(-(((at+.10)/.35)**2)))*(1+.07*Math.sin(3*ang+p1)+.04*Math.sin(5*ang+2*p1))
      const out=Math.hypot(p-at*L,q)-r
      if (out>.10) return
      const inside=1-smooth(-.012-.026*wall,.008+.020*wall,out)
      const sole=.80+.22*Math.exp(-(((at+.80)/.45)**2))+.28*Math.exp(-(((at-.70)/.50)**2))
      const rim=Math.exp(-(((out-.032)/.024)**2))*(1-.75*push*Math.cos(ang))
      h[o]=h[o]*(1-.85*inside)-deep*inside*sole+.26*deep*Math.max(0,rim)
    })
  }
  for (let k=0;k<8;k++) {
    let x=rand(), y=rand(), turn=6.283*rand(), side=1
    const stride=(.60+.20*rand())/S, wide=(.065+.035*rand())/S, n=5+Math.floor(4*rand()), out=.05+.12*rand()
    for (let i=0;i<n;i++) {
      turn+=.10*(rand()-.5)
      x+=Math.cos(turn)*stride;y+=Math.sin(turn)*stride
      step(x-Math.sin(turn)*wide*side,y+Math.cos(turn)*wide*side,turn+out*side+.12*(rand()-.5),side)
      side=-side
    }
  }
  for (let k=0;k<Math.round(1.0*S*S);k++) step(rand(),rand(),6.283*rand(),rand()<.5?1:-1)
  blur(h,Math.round(n*.0115/S),3)
  const low=Float32Array.from(h); blur(low,Math.round(n*.10/S),2)
  // Crumbs of damp sand and the marks of drops and small feet.
  for (let k=0;k<5200;k++) {
    const x=rand(), y=rand(), r=(.0035+.010*rand()*rand()), up=rand()<.62?1:-.8
    stamp(x,y,r/S,(o,u,v)=>{const e=1-(u*u+v*v)*(S/r)**2;if(e>0)h[o]+=up*.34*r*e})
  }
  for (let o=0;o<n*n;o++) h[o]+=.0010*(rand()-.5)
  const chips=new Float32Array(n*n)
  for (let k=0;k<1500;k++) {
    const x=rand(), y=rand(), turn=6.283*rand(), c=Math.cos(turn), s=Math.sin(turn), rank=.10+.90*rand(), kind=rand()
    const L=(kind<.55?.006+.016*rand()*rand():kind<.68?.025+.055*rand():.004+.008*rand())/S, W=L*(kind<.55?.35+.35*rand():kind<.68?.06:.8), bend=(rand()-.5)*.5
    stamp(x,y,L+3/n,(o,u,v)=>{
      const p=(u*c+v*s)/L, q=(v*c-u*s)/W+(kind<.68&&kind>=.55?bend*8*(p*p-.3):bend*p)
      const e=kind<.55?Math.max(Math.abs(p),Math.abs(q)*(.8+.2*Math.abs(p))):Math.hypot(p,q), on=1-smooth(.86,1.1,e)
      if (on>0) {chips[o]=Math.max(chips[o],rank*on);h[o]+=.0016*on}
    })
  }
  write(0,h,Float32Array.from(h,(v,o)=>.5+(v-low[o])*13),chips)
}

function stones() {
  const S=METRES[1], rand=random(29), rough=noise(8,90), fine=noise(9,260), grains=noise(10,430), blot=noise(12,150)
  const h=field((x,y)=>-.040+.008*rough(x,y)), tone=field((x,y)=>.30+.3*fine(x,y))
  // Grey, blue-black, brown to salmon, white: a place on the tone scale each.
  const pick=()=>{const p=rand();return p<.56?.24+.28*rand():p<.86?.05+.15*rand():p<.95?.64+.14*rand():.87+.12*rand()}
  // Sizes as on a real shore, from 25 cm down to grit, few large and many
  // small. The large ones lie first, the others fill in between and lean on
  // them, half hidden.
  const cells=60, grid=Array.from({length:cells*cells},()=>[]), placed=[]
  const near=(x,y,r,visit)=>{
    const m=Math.ceil((r+.13)/S*cells), i=Math.floor(x*cells), j=Math.floor(y*cells)
    for (let v=-m;v<=m;v++) for (let u=-m;u<=m;u++) for (const q of grid[((j+v+cells*4)%cells)*cells+(i+u+cells*4)%cells]) visit(q)
  }
  const lay=(x,y,r,limit)=>{
    let over=0
    near(x,y,r,q=>{
      let dx=Math.abs(q.x-x), dy=Math.abs(q.y-y);dx=Math.min(dx,1-dx);dy=Math.min(dy,1-dy)
      const gap=Math.hypot(dx,dy)*S-.92*(q.r+r)
      if (gap<0) over=Math.max(over,-gap/Math.min(q.r,r))
    })
    if (over>limit) return
    const one={x,y,r}
    placed.push(one)
    grid[Math.floor(y*cells)*cells+Math.floor(x*cells)].push(one)
    const long=1+.75*rand()*rand(), flat=.52+.45*rand(), turn=6.283*rand(), c=Math.cos(turn), s=Math.sin(turn), t=pick(), lean=.40+.40*rand()
    const tx=(rand()-.5)*lean, ty=(rand()-.5)*lean, rise=-.040+r*(.10+.45*rand())-over*r*.5, w1=6.283*rand(), w2=6.283*rand(), pow=2+1.1*rand()*rand(), egg=.35*(rand()-.5)
    const spots=t<.55&&rand()<.42?.5+.5*rand():.10, vein=rand()<.05&&r>.012?(rand()-.5)*.9:9, vt=rand()*6.283, vb=(rand()-.5)*1.2, vw=.012+.02*rand()
    // A broken side on every third stone.
    const cut=rand()<.34?.45+.4*rand():9, ca=6.283*rand(), cs=.8+1.2*rand()
    stamp(x,y,r*long*1.16/S,(o,u,v)=>{
      u*=S;v*=S
      const p=(u*c+v*s)/(r*long), q=(v*c-u*s)/r, a=Math.atan2(q,p), edge=(1+egg*p)*(1+.06*Math.sin(2*a+w1)+.05*Math.sin(3*a+w2)+.018*Math.sin(7*a+w1))
      const e=Math.abs(p/edge)**pow+Math.abs(q/edge)**pow
      if (e>=1) return
      let z=r*flat*Math.sqrt(1-e)
      const side=p*Math.cos(ca)+q*Math.sin(ca)
      if (side>cut) z-=Math.min(z,(side-cut)*cs*r)
      z+=rise+tx*u+ty*v+r*.05*blot((x+u/S),(y+v/S))
      if (z>h[o]) {
        const i=(o%n)/n, j=Math.floor(o/n)/n
        h[o]=z; tone[o]=t+spots*(t>.55?.10:.42)*(t<.55?Math.max(-.5*t-.02,Math.min(.10,grains(i,j)*.8+.35*blot(i,j))):grains(i,j)*.5)
        if (Math.abs(p*Math.cos(vt)+q*Math.sin(vt)-vein+vb*p*q)<vw) tone[o]=.88
      }
    })
  }
  for (let k=0;k<26;k++) lay(rand(),rand(),.075+.055*rand()*rand(),.10)
  for (let k=0;k<240;k++) lay(rand(),rand(),.040+.034*rand(),.22)
  for (let k=0;k<1900;k++) lay(rand(),rand(),.020+.020*rand()**1.5,.36)
  for (let k=0;k<7000;k++) lay(rand(),rand(),.0105+.010*rand()**1.4,.45)
  for (let k=0;k<11000;k++) lay(rand(),rand(),.0055+.005*rand(),.50)
  console.log('stones',placed.length)
  for (let j=0;j<n;j++) for (let i=0;i<n;i++) {const o=j*n+i;h[o]+=.0012*fine(i/n,j/n)}
  // The height channel holds the rank: a share of w covers w of the ground.
  const order=Float32Array.from(h).sort(), rank=v=>{let a=0,b=order.length-1;while(a<b){const m=a+b>>1;if(order[m]<v)a=m+1;else b=m}return a/order.length}
  write(1,h,tone,Float32Array.from(h,rank))
}

function litter() {
  const S=METRES[2], rand=random(47), a=noise(21,9), b=noise(22,31), c=noise(23,120)
  const h=field((x,y)=>.020*a(x,y)+.010*b(x,y)+.005*c(x,y)), tone=field((x,y)=>.07+.10*(b(x,y)+.5)*(c(x,y)+.5)+.05*c(x,y))
  function put(x,y,R,shape,lift,t,curl) {
    const turn=6.283*rand(), co=Math.cos(turn), si=Math.sin(turn), bend=(rand()-.5)*curl
    stamp(x,y,R/S,(o,u,v)=>{
      const p=(u*co+v*si)*S/R, q=(v*co-u*si)*S/R, e=shape(p,q)
      if (e<=0) return
      const rib=Math.abs(q)<.022?.12:0, z=h[o]*.55+lift*(.35+.65*Math.min(1,e*5))+bend*R*(p*p+q*q)
      h[o]=z;tone[o]=clamp(t+rib*(t>.5?-1:1)+.05*(rand()-.5)-.08*(1-Math.min(1,e*3)))
    })
  }
  const oval=(p,q)=>{const w=.42*(1-p*p)**.8*(1-.18*p)*(1+.05*Math.sin(p*34));return Math.abs(p)<1?Math.max(0,w-Math.abs(q)):0}
  // Five pointed lobes of a big-leaf maple.
  const maple=(p,q)=>{const r=Math.hypot(p,q),g=Math.atan2(q,p),l=Math.abs(Math.cos(g*2.5*.98))**1.1,w=.34+.60*l*(1-.28*Math.abs(g)/3.14)+.03*Math.sin(g*23);return Math.max(0,w-r)*(Math.abs(g)>2.75?.0:1)}
  const age=()=>{const p=rand();return p<.40?.20+.16*rand():p<.78?.42+.18*rand():p<.95?.66+.14*rand():.88+.1*rand()}
  const line=(L,W)=>(p,q)=>Math.abs(p)<1?Math.max(0,W/L-Math.abs(q+.10*Math.sin(p*3)))*L/W*.3:0
  for (let k=0;k<2600;k++) {const L=.012+.022*rand();put(rand(),rand(),L,line(L,.0011),.0012,.30+.25*rand(),0)}
  for (let k=0;k<640;k++) {
    const m=rand()
    if (m<.17) put(rand(),rand(),.055+.050*rand(),maple,.005,age(),.10)
    else if (m<.86) put(rand(),rand(),.026+.024*rand(),oval,.004,age(),.16)
    else {const L=.05+.13*rand()*rand();put(rand(),rand(),L,line(L,.0025+.004*rand()),.007,.26+.35*rand(),0)}
    if (k%2) for (let i=0;i<3;i++) {const L=.012+.02*rand();put(rand(),rand(),L,line(L,.0011),.0012,.30+.3*rand(),0)}
  }
  blur(h,1,1)
  const low=Float32Array.from(h); blur(low,Math.round(n*.022/S),2)
  write(2,h,tone,Float32Array.from(h,(v,o)=>.5+(v-low[o])*42))
}

function bank() {
  const S=METRES[3], rand=random(71), c=noise(33,61), d=noise(34,190), wide=noise(35,5,3), warp=noise(36,9,5), warp2=noise(37,23,14), gate=noise(38,7,5)
  // Water runs straight down: furrows of every width, sharp ribs between
  // them, each fading in and out along the height.
  const cut=[[5,1,.110],[12,2,.070],[26,3,.036],[53,6,.017],[104,12,.008]].map(([x,y,m],i)=>[noise(40+i,x,y),m,noise(50+i,Math.max(3,x>>1),y*2)])
  const rill=new Float32Array(n*n)
  const h=field((x,y)=>{
    const u=x+.030*warp(x,y)+.011*warp2(x,y)
    let z=.07*wide(x,y)+.013*c(x,y)+.004*d(x,y), sum=0
    for (const [f,m,g] of cut) {
      const t=1-Math.min(1,Math.abs(f(u,y))*3.4), k=clamp(.62+1.3*g(x,y)+.5*gate(x,y))
      const v=t**1.7*k
      z-=m*v;sum=Math.max(sum,v*Math.min(1,m*30))
    }
    rill[Math.floor(y*n)*n+Math.floor(x*n)]=sum
    return z
  })
  // Small scars where a slab has come off, sharp at the top.
  for (let k=0;k<46;k++) {
    const x=rand(), y=rand(), W=(.05+.22*rand()*rand())/S, H=W*(.35+.7*rand()), deep=.006+.016*rand(), p1=rand()*6.283
    stamp(x,y,1.3*Math.max(W,H),(o,u,v)=>{
      const p=u/W, q=v/H, ang=Math.atan2(q,p), e=Math.hypot(p,q)*(1+.16*Math.sin(3*ang+p1)+.09*Math.sin(7*ang+2*p1))
      if (e<1) h[o]-=deep*(q>0?1-smooth(.70,1,e):(1-smooth(.1,1,e)))
    })
  }
  // Crumbs and clods lie in the furrows and on ledges.
  for (let k=0;k<7000;k++) {
    const x=rand(), y=rand(), r=.003+.017*rand()**4, long=1+.8*rand(), turn=6.283*rand(), co=Math.cos(turn), si=Math.sin(turn), o0=wrap(Math.round(y*n))*n+wrap(Math.round(x*n))
    if (rand()>.18+.82*rill[o0]) continue
    stamp(x,y,r*long/S,(o,u,v)=>{const p=(u*co+v*si)*S/(r*long),q=(v*co-u*si)*S/r,e=1-Math.max(p*p+q*q,(Math.abs(p)+Math.abs(q))**2*.62);if(e>0)h[o]+=.62*r*Math.sqrt(e)})
  }
  blur(h,1,1)
  const low=Float32Array.from(h); blur(low,Math.round(n*.05/S),2)
  const tone=new Float32Array(n*n)
  for (let j=0;j<n;j++) for (let i=0;i<n;i++) {const o=j*n+i;tone[o]=.5+(h[o]-low[o])*8+.22*c(i/n,j/n)+.16*d(i/n,j/n)}
  write(3,h,tone,rill)
}
sand();stones();litter();bank()
fs.writeFileSync(process.argv[2],pixels)
