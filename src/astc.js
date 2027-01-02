// Pictures packed as ASTC 4x4: a quarter of the memory on the card, read by every phone and by Apple's computers. Written for speed, not for the
// last tenth of quality: one line of colours to a block of 16 points. Three of the many ways a block can be written are used, all with
// 8 steps between the ends: colours without alpha; any colours with alpha, their ends on 192 values; colours of one hue with an alpha of its
// own (the rim of a leaf), ends on 256 values. Whichever comes closest is taken.
const seven=Float32Array.of(0,9,18,27,37,46,55,64)
const px=new Float32Array(64), line=new Float32Array(16), best=new Uint8Array(16), trial=new Uint8Array(16), out=new Uint8Array(16)
const e0=new Float32Array(4), e1=new Float32Array(4), q0=new Float32Array(4), q1=new Float32Array(4), axis=new Float32Array(4), mean=new Float32Array(4), cov=new Float32Array(16), values=new Uint8Array(8), kept=new Uint8Array(8)
// 192 values: six bits and a number from 0 to 2 (a trit); five trits lie together in eight bits, spread between the six bits of their values.
const code192=new Uint8Array(256), value192=new Uint8Array(256), trits=new Int16Array(243).fill(-1), tritsOf3=new Int16Array(27).fill(-1)
{
  const all=[]
  for (let d=0;d<3;d++) for (let m=0;m<64;m++) {
    const a=m&1?511:0, b=m>>1&1, c=m>>2&1, D=m>>3&1, e=m>>4&1, f=m>>5&1, B=f<<8|e<<7|D<<6|c<<5|b<<4|f, t=(d*5+B)^a
    all.push([(a&128)|t>>2,d<<6|m])
  }
  for (let v=0;v<256;v++) {let near=all[0];for (const x of all) if (Math.abs(x[0]-v)<Math.abs(near[0]-v)) near=x;value192[v]=near[0];code192[v]=near[1]}
  for (let T=255;T>=0;T--) {
    const long=(T>>2&7)===7, C=long?(T>>5)<<2|T&3:T&31, t4=long?2:(T>>5&3)===3?2:T>>7, t3=long?2:(T>>5&3)===3?T>>7:T>>5&3
    const [t2,t1,t0]=(C&3)===3?[2,C>>4,(C>>3&1)<<1|(C>>2&1&~(C>>3&1))]:(C>>2&3)===3?[2,2,C&3]:[C>>4,C>>2&3,(C>>1&1)<<1|(C&1&~(C>>1&1))]
    trits[t0+3*t1+9*t2+27*t3+81*t4]=T
    if (T<32) tritsOf3[t0+3*t1+9*t2]=T
  }
}
const byte=v=>v<0?0:v>255?255:Math.round(v)
// The nearest step for every point between q0 and q1; returns the error.
function choose(steps,channels,to) {
  let dd=0, error=0
  for (let c=0;c<channels;c++) {axis[c]=q1[c]-q0[c];dd+=axis[c]*axis[c]}
  const top=steps.length-1
  for (let i=0;i<16;i++) {
    let t=0
    for (let c=0;c<channels;c++) t+=(px[4*i+c]-q0[c])*axis[c]
    const k=dd>0?Math.max(0,Math.min(top,Math.round(t/dd*top))):0, w=steps[k]/64
    to[i]=k
    for (let c=0;c<channels;c++) {const d=px[4*i+c]-q0[c]-axis[c]*w;error+=d*d}
  }
  return error
}
// The two ends that suit the chosen steps best (least squares).
function refine(steps,channels,from) {
  let aa=0, ab=0, bb=0
  for (let i=0;i<16;i++) {const w=steps[from[i]]/64;aa+=(1-w)*(1-w);ab+=w*(1-w);bb+=w*w}
  const det=aa*bb-ab*ab
  if (det<1e-4) return false
  for (let c=0;c<channels;c++) {
    let a=0, b=0
    for (let i=0;i<16;i++) {const w=steps[from[i]]/64;a+=(1-w)*px[4*i+c];b+=w*px[4*i+c]}
    e0[c]=(a*bb-b*ab)/det
    e1[c]=(b*aa-a*ab)/det
  }
  return true
}
function ends(channels) {
  for (let c=0;c<channels;c++) {let s=0;for (let i=0;i<16;i++) s+=px[4*i+c];mean[c]=s/16}
  cov.fill(0)
  for (let i=0;i<16;i++) for (let c=0;c<channels;c++) for (let d=c;d<channels;d++) cov[4*c+d]+=(px[4*i+c]-mean[c])*(px[4*i+d]-mean[d])
  for (let c=0;c<channels;c++) for (let d=0;d<c;d++) cov[4*c+d]=cov[4*d+c]
  let big=0
  for (let c=1;c<channels;c++) if (cov[5*c]>cov[5*big]) big=c
  let a=cov[4*big], b=cov[4*big+1], c=cov[4*big+2], d=channels>3?cov[4*big+3]:0
  for (let turn=0;turn<4;turn++) {
    const x=cov[0]*a+cov[1]*b+cov[2]*c+cov[3]*d, y=cov[4]*a+cov[5]*b+cov[6]*c+cov[7]*d, z=cov[8]*a+cov[9]*b+cov[10]*c+cov[11]*d, w=cov[12]*a+cov[13]*b+cov[14]*c+cov[15]*d, n=Math.hypot(x,y,z,w)
    if (!(n>0)) break
    a=x/n;b=y/n;c=z/n;d=w/n
  }
  const n=Math.hypot(a,b,c,d)||1, v=[a/n,b/n,c/n,d/n]
  let low=0, high=0
  for (let i=0;i<16;i++) {let t=0;for (let k=0;k<channels;k++) t+=(px[4*i+k]-mean[k])*v[k];if (t<low) low=t;if (t>high) high=t}
  for (let k=0;k<channels;k++) {e0[k]=mean[k]+low*v[k];e1[k]=mean[k]+high*v[k]}
}
const round=channels=>{for (let c=0;c<channels;c++) {q0[c]=byte(e0[c]);q1[c]=byte(e1[c]);if (channels>3) {q0[c]=value192[q0[c]];q1[c]=value192[q1[c]]}}}
function bitsAt(at,n,v) {for (let i=0;i<n;i++) if (v>>i&1) out[at+i>>3]|=1<<(at+i&7)}
function write(way,to,at) {
  out.fill(0)
  bitsAt(0,11,83)
  bitsAt(13,4,way)
  if (way===12) {
    let p=17
    for (let from=0;from<8;from+=5) {
      const c=[0,1,2,3,4].map(i=>from+i<8?code192[kept[from+i]]:0), T=(from?tritsOf3:trits)[(c[0]>>6)+3*(c[1]>>6)+9*(c[2]>>6)+(from?0:27*(c[3]>>6)+81*(c[4]>>6))]
      for (let i=0,t=0;i<(from?3:5);i++) {const n=[2,2,1,2,1][i];bitsAt(p,6,c[i]&63);bitsAt(p+6,n,T>>t);p+=6+n;t+=n}
    }
  } else for (let i=0;i<6;i++) bitsAt(17+8*i,8,kept[i])
  for (let i=0;i<16;i++) for (let b=0;b<3;b++) if (best[i]>>b&1) {const p=127-(3*i+b);out[p>>3]|=1<<(p&7)}
  to.set(out,at)
}
function block(to,at) {
  let clear=false
  for (let i=3;i<64;i+=4) if (px[i]<255) {clear=true;break}
  const channels=clear?4:3
  let error=Infinity, way=0
  const straight=channels_=>{
    ends(channels_)
    for (let turn=0;turn<2;turn++) {
      if (turn&&!refine(seven,channels_,trial)) break
      round(channels_)
      // The format reads the ends the other way round, with other colours, when the first is the brighter one.
      if (q0[0]+q0[1]+q0[2]>q1[0]+q1[1]+q1[2]) for (let c=0;c<channels_;c++) {const t=q0[c];q0[c]=q1[c];q1[c]=t}
      const e=choose(seven,channels_,trial)
      if (e<error) {
        error=e;way=channels_>3?12:8
        best.set(trial)
        for (let c=0;c<channels_;c++) {kept[2*c]=q0[c];kept[2*c+1]=q1[c]}
      }
      if (e===0) break
    }
  }
  if (channels===3) {straight(3);write(8,to,at);return}
  straight(4)
  // One hue: the brighter end as it is, the other a share of it, each with its own alpha.
  if (error>0) {
    ends(4)
    for (let turn=0;turn<2;turn++) {
      if (turn&&!refine(seven,4,trial)) break
      if (e0[0]+e0[1]+e0[2]>e1[0]+e1[1]+e1[2]) for (let c=0;c<4;c++) {const t=e0[c];e0[c]=e1[c];e1[c]=t}
      for (let c=0;c<3;c++) q1[c]=byte(e1[c])
      const full=q1[0]*q1[0]+q1[1]*q1[1]+q1[2]*q1[2], share=full?byte(256*(e0[0]*q1[0]+e0[1]*q1[1]+e0[2]*q1[2])/full):255
      for (let c=0;c<3;c++) q0[c]=q1[c]*share>>8
      q0[3]=byte(e0[3]);q1[3]=byte(e1[3])
      const e=choose(seven,4,trial)
      if (e<error) {error=e;way=10;best.set(trial);kept[0]=q1[0];kept[1]=q1[1];kept[2]=q1[2];kept[3]=share;kept[4]=q0[3];kept[5]=q1[3]}
    }
  }
  write(way,to,at)
}
export function squeeze(rgba,w,h) {
  const across=Math.ceil(w/4), down=Math.ceil(h/4), to=new Uint8Array(16*across*down)
  for (let y=0;y<down;y++) for (let x=0;x<across;x++) {
    for (let j=0;j<4;j++) for (let i=0;i<4;i++) {
      const s=4*(Math.min(h-1,4*y+j)*w+Math.min(w-1,4*x+i)), d=4*(4*j+i)
      px[d]=rgba[s];px[d+1]=rgba[s+1];px[d+2]=rgba[s+2];px[d+3]=rgba[s+3]
    }
    block(to,16*(y*across+x))
  }
  return to
}
// The next small copy: each point the mean of four; colours that the card reads as sRGB are averaged as light, as it does itself.
const light=Float32Array.from({length:256},(_,i)=>i<11?i/255/12.92:((i/255+.055)/1.055)**2.4), back=Uint8Array.from({length:4097},(_,i)=>{const v=i/4096;return Math.round(255*(v<.0031308?12.92*v:1.055*v**(1/2.4)-.055))})
export function half(rgba,w,h,color) {
  const W=Math.max(1,w>>1), H=Math.max(1,h>>1), to=new Uint8Array(4*W*H)
  for (let y=0;y<H;y++) for (let x=0;x<W;x++) {
    const a=4*(Math.min(h-1,2*y)*w+Math.min(w-1,2*x)), b=4*(Math.min(h-1,2*y)*w+Math.min(w-1,2*x+1)), c=4*(Math.min(h-1,2*y+1)*w+Math.min(w-1,2*x)), d=4*(Math.min(h-1,2*y+1)*w+Math.min(w-1,2*x+1)), o=4*(y*W+x)
    for (let k=0;k<4;k++) to[o+k]=color&&k<3?back[Math.round(1024*(light[rgba[a+k]]+light[rgba[b+k]]+light[rgba[c+k]]+light[rgba[d+k]]))]:(rgba[a+k]+rgba[b+k]+rgba[c+k]+rgba[d+k]+2)>>2
  }
  return {rgba:to,w:W,h:H}
}
export function squeezeAll(rgba,w,h,color) {
  const mips=[]
  for (;;) {
    mips.push({data:squeeze(rgba,w,h),width:w,height:h})
    if (w===1&&h===1) return mips
    ;({rgba,w,h}=half(rgba,w,h,color))
  }
}
