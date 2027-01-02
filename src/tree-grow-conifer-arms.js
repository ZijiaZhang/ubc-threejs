// The conifers in the distance, branch by branch. What one sees of them from afar are the tiers of their branches: so every
// branch keeps its place, its length, its breadth and the way it hangs, all measured from its own sprays, and only the sprays
// become a picture: a roof of two halves along the branch, one card that hangs in its middle for those who look from the side, and
// one across its outer end for those it points at: without that one a gap ran down both sides of the stem.
import {GROW,clip,cross,mesh,unit} from './tree-grow.js'
const {sqrt,max,min,round,floor,abs}=Math

// arms: how many branches at most; long: a picture for every so many breadths of a branch
const FORMS=[{arms:150,long:2.1,soft:.62},{arms:88,long:9,soft:.72}]
const FILL=.66, HANGS=.50      // so much of the breadth of a picture is twig, seen from above and from the side

const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2], part=(list,f)=>{list.sort((a,b)=>a-b);return list[min(list.length-1,floor(list.length*f))]}

export function armCards({inner},{sp,arms,light,out,twigs,height},fit=[1,1]) {
  const own=arms.map(()=>[]), n=sp.length
  for (let i=0;i<n;i++) if (sp[i].arm>=0) own[sp[i].arm].push(i)
  const all=arms.map((a,i)=>measured(a,own[i],sp,light,out)).filter(Boolean).sort((a,b)=>a.y-b.y)
  let kept=all
  const forms=FORMS.map(({arms:most,long,soft},k)=>{
    kept=fewer(kept,most)
    return {k,soft,fit:fit[k],cards:kept.flatMap(({arm,more})=>sections(arm,min(3,max(1,round(arm.long/(2*arm.wide)/long*2))),more,k))}
  })
  const tops=twigs.filter(t=>t.top)
  return forms.map((f,k)=>built(f,forms[k+1],tops,inner,height))
}

// One branch: its line, and for every spray where along it, how far beside and how high it hangs.
function measured(arm,own,sp,light,out) {
  const {pts,limb}=arm, n=pts.length, S=[]
  if (own.length<3) return null
  for (const i of own) {
    const {foot,way,size}=sp[i]
    let best=1e9, at=0
    for (let k=0;k<n;k++) {const p=pts[k], d=(p[0]-foot[0])**2+(p[1]-foot[1])**2+(p[2]-foot[2])**2;if (d<best) {best=d;at=k}}
    S.push({f:at/(n-1),foot,tip:[0,1,2].map(q=>foot[q]+way[q]*size*.92),light:light[i],out:[out[3*i],out[3*i+1],out[3*i+2]]})
  }
  const from=max(0,part(S.map(s=>s.f),.04)-.04), A=pts[floor(from*(n-1))], B=pts[n-1], a=unit(B[0]-A[0],B[1]-A[1],B[2]-A[2]), side=unit(...cross(a,[0,1,0]))
  const wide=max(.12,part(S.flatMap(s=>[s.foot,s.tip].map(p=>abs(dot([p[0]-A[0],p[1]-A[1],p[2]-A[2]],side)))),.86))
  const long=max(.2,(B[0]-A[0])*a[0]+(B[1]-A[1])*a[1]+(B[2]-A[2])*a[2])
  const it={limb,pts,S,from,wide,long,y:A[1],area:long*wide}
  return {arm:it,area:it.area,y:it.y,more:1}
}
// Fewer branches: small ones stand closely and lose the most, those that stay are the broader for it.
function fewer(list,most) {
  if (list.length<=most) return list
  let lo=0, hi=1e3
  for (let i=0;i<40;i++) {const m=(lo+hi)/2;if (list.reduce((s,a)=>s+min(1,sqrt(a.area)/m),0)>most) lo=m;else hi=m}
  const kept=[];let owed=.5
  for (const a of list) {const w=min(1,sqrt(a.area)/hi);owed+=w;if (owed>=1) {owed-=1;kept.push({...a,more:a.more*min(1.8,w**-.7)})}}
  return kept
}
function sections(arm,count,more,k) {
  const {pts,S,from,wide}=arm, n=pts.length-1, point=f=>{const x=clip(f,0,1)*n, i=min(n-1,floor(x)), t=x-i;return [0,1,2].map(q=>pts[i][q]+(pts[i+1][q]-pts[i][q])*t)}, L=[]
  for (let j=0;j<count;j++) {
    const f0=from+(1-from)*(j-(j?.22:0))/count, f1=from+(1-from)*(j+1)/count, A=point(f0), B=point(f1), a=unit(B[0]-A[0],B[1]-A[1],B[2]-A[2])
    const side=unit(...cross(a,[0,1,0])), up=cross(side,a), mine=S.filter(s=>s.f>=f0-.06&&s.f<=f1+.06)
    if (!mine.length) continue
    const X=[], Y=[], E=[]
    let light=0, tip=0, tips=0;const o=[0,0,0]
    for (const s of mine) {
      for (const p of [s.foot,s.tip]) {const d=[p[0]-A[0],p[1]-A[1],p[2]-A[2]];X.push(abs(dot(d,side)));Y.push(dot(d,up));E.push(dot(d,a))}
      light+=s.light;for (let q=0;q<3;q++) o[q]+=s.out[q]
      if (s.f>(f0+f1)/2) {tip+=s.light;tips++}
    }
    // The roof: a line through the sprays, height over distance from the branch.
    const m=X.length, mx=X.reduce((s,x)=>s+x,0)/m, my=Y.reduce((s,x)=>s+x,0)/m, slope=clip(X.reduce((s,x,i)=>s+(x-mx)*(Y[i]-my),0)/max(1e-6,X.reduce((s,x)=>s+(x-mx)**2,0)),-1.1,.7)
    const near=min(0,part([...E],.06)), end=part([...E],.97), breadth=max(.10,part([...X],.88)), high=part([...Y],.95), low=part([...Y],.05), id=(arm.limb*7+j*3+floor(arm.y*50))
    L.push({arm,j,count,last:j===count-1,A,a,side,up,near,end,breadth:breadth*more,base:my-slope*mx,slope,high:my+(high-my)*more,low:my+(low-my)*more,light:light/mine.length,tip:tips?tip/tips:light/mine.length,out:unit(o[0],o[1]+1e-6,o[2]),id,limb:arm.limb})
  }
  return L
}
// A point of a card: h -1 and 1 the halves of the roof, 0 the card that hangs, 2 the one across; e across from 0 to 1, r along (or down).
function spot(c,h,e,r,fit) {
  if (h===2) {const w=c.breadth/FILL*fit*.92, t=max(.16,(c.high-c.low)/FILL*fit), l=c.near+(c.end-c.near)*.62;return [0,1,2].map(q=>c.A[q]+c.a[q]*(l+r*.12*w)+c.side[q]*(2*e-1)*w+c.up[q]*(c.high+t*.12-r*t))}
  const w=c.breadth/FILL*fit, tall=max(.10,(c.high-c.low)/HANGS*fit), along=c.near+(c.end-c.near)*r, x=h*e*w, y=h?c.base+c.slope*e*w:c.high+(tall-(c.high-c.low))*.25-e*tall
  return [0,1,2].map(q=>c.A[q]+c.a[q]*along+c.side[q]*x+c.up[q]*y)
}
function built({cards,soft,fit},next,tops,inner,height) {
  const n=cards.length*3+cards.filter(c=>c.last).length+tops.length*2, g=mesh(4*n,6*n), grow=new Int16Array(16*n), G=g.index, there=new Map((next?.cards||[]).map(c=>[c.arm,c]))
  let i=0
  const quad=(P,N,T,U,cell,limb,to,gone)=>{
    for (let v=0;v<4;v++) {
      const o=4*i+v
      for (let q=0;q<3;q++) {
        g.position[3*o+q]=P[v][q];g.normal[4*o+q]=N[v][q]*127
        if (to) grow[4*o+q]=clip((to[v][q]-P[v][q])/GROW,-1,1)*32767
      }
      if (gone) grow[4*o+3]=32767
      g.uv[2*o]=U[v][0];g.uv[2*o+1]=U[v][1]
      const w=T[v][0];g.color[4*o]=clip(w*200,0,255);g.color[4*o+1]=clip(w*T[v][1]*200,0,255);g.color[4*o+2]=cell%2+2*limb;g.color[4*o+3]=cell>>1
    }
    G.set([0,1,2,1,3,2].map(x=>x+4*i),6*i);i++
  }
  for (const c of cards) {
    const s=Math.sin(c.id*12.9898)*43758.5453, r0=s-floor(s), hue=1+.12*(r0-.5), flip=r0<.5, far=there.get(c.arm), o=c.out, face=c.up[1]<0?-1:1
    const tone=r=>clip(inner+(1-inner)*(r?c.tip:2*c.light-c.tip),.1,1)*(r?1.03:.86)*(1+.12*(r0-.5))
    // Where it is in the next form: the same stretch of its branch there, or drawn back to the branch.
    const goal=(h,e,r)=>far?spot(far,h,e,h===2?r:clip((c.j+r)/c.count,0,1),next.fit):[0,1,2].map(q=>c.A[q]+c.a[q]*c.end*r)
    const corners=[[0,0],[1,0],[0,1],[1,1]]
    for (const h of c.last?[-1,1,0,2]:[-1,1,0]) {
      const l0=h===2?c.a:h?unit(c.up[0]*face-c.slope*h*c.side[0],c.up[1]*face-c.slope*h*c.side[1],c.up[2]*face-c.slope*h*c.side[2]):c.side.map(x=>x*(dot(c.side,o)<0?-1:1))
      const l=unit(...[0,1,2].map(q=>l0[q]*(1-soft)+o[q]*soft))
      const u=(e)=>h===2?.002+.996*e:h?(flip?.5-.498*h*e:.5+.498*h*e):.06+.92*e
      quad(corners.map(([e,r])=>spot(c,h,e,r,fit)),corners.map(()=>l),corners.map(([,r])=>[tone(r),hue]),corners.map(([e,r])=>[u(e),1-r*.998]),(r0*7%1<.5?0:1)+(h?0:2),c.limb,next?corners.map(([e,r])=>goal(h,e,r)):null,!far)
    }
  }
  // The pointed top: two cards crosswise.
  for (const t of tops) {
    const z=(t.long*.88+t.size*1.05)*1.15, d=t.way, a=unit(...cross(d,[.31,.2,.93])), b=cross(d,a)
    for (const s of [a,b]) {const P=[[-1,0],[1,0],[-1,1],[1,1]].map(([e,r])=>[0,1,2].map(q=>t.foot[q]+d[q]*z*(r-.12)+s[q]*e*z*.32));quad(P,P.map(()=>unit(...t.out)),P.map((_,v)=>[(inner+(1-inner)*t.light)*(v>1?1.03:.86),1]),[[.02,1],[.98,1],[.02,.002],[.98,.002]],0,t.limb,P)}
  }
  for (let v=0;v<4*n;v++) if (g.position[3*v+1]<-.25) g.position[3*v+1]=-.25-(g.position[3*v+1]+.25)*-.1
  if (next) g.grow=grow
  return g
}
// Sprays, and the cards of tufts: a coarser level holds the first of a finer one, larger. On the way there they grow to it, the others
// draw back to where they sit. shape: for every corner of a card how far across and along it lies, for this level and the next.
export function toNext(g,shape,next,then) {
  const k=shape.length, n=g.position.length/3/k, kn=then.length, m=next.position.length/3/kn, grow=new Int16Array(4*n*k), P=g.position, Q=next.position
  const ends=[[0,0],[1,0],[0,1],[1,1]].map(([e,r])=>then.findIndex(s=>s[0]===e&&s[1]===r)), foot=shape.findLastIndex(s=>!s[1])
  for (let i=0;i<n;i++) for (let v=0;v<k;v++) {
    const o=k*i+v, [e,r]=shape[v]
    for (let q=0;q<3;q++) {
      const at=j=>Q[3*(kn*i+ends[j])+q], x=i<m?(at(0)*(1-e)+at(1)*e)*(1-r)+(at(2)*(1-e)+at(3)*e)*r:(P[3*k*i+q]+P[3*(k*i+foot)+q])/2
      grow[4*o+q]=clip((x-P[3*o+q])/GROW,-1,1)*32767
    }
    grow[4*o+3]=i<m?0:32767
  }
  g.grow=grow
}
