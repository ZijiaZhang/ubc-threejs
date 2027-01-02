// The cloth of the flag: a net of points held together by threads, in a wind that
// blows along x with eddies that travel down the flag. Small steps with one pass
// over the threads each (position based, after Macklin's "small steps"), so the
// weave hardly stretches. Metres and seconds, x away from the pole, y up.
export const WIDE=4.42, HIGH=2.21, COLS=44, ROWS=22
const N=(COLS+1)*(ROWS+1), cell=WIDE/COLS, STEP=1/360
const at=(i,j)=>j*(COLS+1)+i
const {sin,cos,sqrt,PI}=Math

// Nylon of 160 g a square metre; the heading and the hems are folded over.
const inverse=new Float32Array(N)
for (let j=0;j<=ROWS;j++) for (let i=1;i<=COLS;i++) inverse[at(i,j)]=i===COLS ? .55 : j===0 || j===ROWS ? .7 : 1
// a, b, rest length, how much of the error one pass takes back
const threads=[]
const thread=(i,j,k,l,give)=>{
  if (k<0 || k>COLS || l<0 || l>ROWS) return
  const a=at(i,j), b=at(k,l)
  if (inverse[a]+inverse[b]) threads.push([a,b,Math.hypot(k-i,l-j)*cell,give])
}
for (let j=0;j<=ROWS;j++) for (let i=0;i<=COLS;i++) {
  thread(i,j,i+1,j,1);thread(i,j,i,j+1,1)
  thread(i,j,i+1,j+1,.35);thread(i,j,i-1,j+1,.35)
  thread(i,j,i+2,j,i>COLS-7 ? .09 : .035);thread(i,j,i,j+2,i>COLS-5 ? .12 : .035)
}
const M=threads.length, A=new Uint16Array(M), B=new Uint16Array(M), rest=new Float32Array(M), wa=new Float32Array(M), wb=new Float32Array(M)
threads.forEach(([a,b,length,give],k)=>{
  const sum=inverse[a]+inverse[b]
  A[k]=a;B[k]=b;rest[k]=length;wa[k]=give*inverse[a]/sum;wb[k]=give*inverse[b]/sum
})

export function makeCloth(start) {
  const p=new Float32Array(3*N), v=new Float32Array(3*N), old=new Float32Array(3*N), push=new Float32Array(3*N)
  for (let j=0;j<=ROWS;j++) for (let i=0;i<=COLS;i++) {
    const k=3*at(i,j), x=i*cell
    p[k]=.17+x+(i ? 0 : .03*sin(PI*j/ROWS))
    p[k+1]=-j*cell-.06*x
    p[k+2]=.12*sin(2.2*x)*x/WIDE
  }
  let t=0, owed=0, hard=1, gone=0
  if (start) {
    for (let k=0;k<3*N;k++) { p[k]=start[k]/4000;v[k]=start[3*N+k]/1000 }
    t=start[6*N]/100
    gone=3.1*t
  }
  // Force of the air on each square, every 1/120 s.
  function blow() {
    push.fill(0)
    const speed=hard*(6.5+.9*sin(.53*t)+.5*sin(1.37*t+1.1))
    for (let j=0;j<ROWS;j++) for (let i=0;i<COLS;i++) {
      const a=3*at(i,j), b=a+3, c=a+3*(COLS+1), d=c+3
      const ux=p[d]-p[a],uy=p[d+1]-p[a+1],uz=p[d+2]-p[a+2], wx=p[b]-p[c],wy=p[b+1]-p[c+1],wz=p[b+2]-p[c+2]
      let nx=uy*wz-uz*wy, ny=uz*wx-ux*wz, nz=ux*wy-uy*wx
      const l=sqrt(nx*nx+ny*ny+nz*nz)||1
      nx/=l;ny/=l;nz/=l
      const x=p[a], y=p[a+1], run=x-gone
      const side=1.25*sin(2.35*run+.55*y+.4*sin(.7*t))+.85*sin(3.9*run-1.3*y+1.7*sin(.31*t+1))+.5*sin(6.7*run+2.1*y+2)
      const grow=hard*(.6+.12*x)
      const rx=speed-(v[a]+v[d])*.5, ry=hard*.45*sin(1.7*run+.9*y+3)-(v[a+1]+v[d+1])*.5, rz=side*grow-(v[a+2]+v[d+2])*.5
      const through=rx*nx+ry*ny+rz*nz, total=sqrt(rx*rx+ry*ry+rz*rz)
      // Newtons to metres a second squared, shared by four corners; a little drag along the cloth.
      const f=.5*1.2*1.15*through*total/.16/4, s=.012*1.2*total/.16/4
      const fx=f*nx+s*rx, fy=f*ny+s*ry, fz=f*nz+s*rz
      for (const k of [a,b,c,d]) { push[k]+=fx;push[k+1]+=fy;push[k+2]+=fz }
    }
  }
  function step() {
    for (let n=0,k=0;n<N;n++,k+=3) {
      if (!inverse[n]) continue
      const w=inverse[n]
      v[k]+=push[k]*w*STEP
      v[k+1]+=(push[k+1]*w-9.81)*STEP
      v[k+2]+=push[k+2]*w*STEP
      old[k]=p[k];old[k+1]=p[k+1];old[k+2]=p[k+2]
      p[k]+=v[k]*STEP;p[k+1]+=v[k+1]*STEP;p[k+2]+=v[k+2]*STEP
    }
    for (let k=0;k<M;k++) {
      const a=3*A[k], b=3*B[k], x=p[b]-p[a], y=p[b+1]-p[a+1], z=p[b+2]-p[a+2]
      const l=sqrt(x*x+y*y+z*z), e=(l-rest[k])/l, f=e*wa[k], g=e*wb[k]
      p[a]+=x*f;p[a+1]+=y*f;p[a+2]+=z*f
      p[b]-=x*g;p[b+1]-=y*g;p[b+2]-=z*g
    }
    for (let n=0,k=0;n<N;n++,k+=3) {
      if (!inverse[n]) continue
      for (let e=k;e<k+3;e++) v[e]=(p[e]-old[e])/STEP*.9992
    }
  }
  // A picture that took long gets at most a twentieth of a second: the flag then
  // flies a little slower, and nothing has to be caught up.
  // force: 1 is the wind it flew in from the start, about 6.5 m/s; in nearly none it hangs.
  function advance(dt,force=1) {
    hard=force
    owed+=Math.min(dt,.05)
    while (owed>=3*STEP) {
      blow()
      for (let k=0;k<3;k++) step()
      owed-=3*STEP
      t+=3*STEP
      gone+=3.1*hard*3*STEP
    }
  }
  return {p,v,advance,time:()=>t}
}

// Twice as fine as the net, rounded between its points, with normals.
export const FINE={cols:2*COLS,rows:2*ROWS}
export function smooth(p,position,normal) {
  const C=2*COLS+1, R=2*ROWS+1, w=3*C
  for (let j=0;j<=ROWS;j++) for (let e=0;e<3;e++) {
    const from=3*(COLS+1)*j+e, to=2*j*w+e
    for (let i=0;i<=COLS;i++) position[to+6*i]=p[from+3*i]
    for (let i=0;i<COLS;i++) {
      const b=p[from+3*i], c=p[from+3*i+3], a=i ? p[from+3*i-3] : 2*b-c, d=i<COLS-1 ? p[from+3*i+6] : 2*c-b
      position[to+6*i+3]=(9*(b+c)-a-d)/16
    }
  }
  for (let j=0;j<ROWS;j++) for (let k=0;k<w;k++) {
    const o=2*j*w+k, b=position[o], c=position[o+2*w], a=j ? position[o-2*w] : 2*b-c, d=j<ROWS-1 ? position[o+4*w] : 2*c-b
    position[o+w]=(9*(b+c)-a-d)/16
  }
  for (let j=0;j<R;j++) for (let i=0;i<C;i++) {
    const k=j*w+3*i, l=i ? k-3 : k, r=i<C-1 ? k+3 : k, u=j ? k-w : k, d=j<R-1 ? k+w : k
    const x=position[r]-position[l], y=position[r+1]-position[l+1], z=position[r+2]-position[l+2]
    const X=position[u]-position[d], Y=position[u+1]-position[d+1], Z=position[u+2]-position[d+2]
    const nx=y*Z-z*Y, ny=z*X-x*Z, nz=x*Y-y*X, s=1/(sqrt(nx*nx+ny*ny+nz*nz)||1)
    normal[k]=nx*s;normal[k+1]=ny*s;normal[k+2]=nz*s
  }
}
