// The conifers in some thousand triangles, for phones and for the distance: a card for a side twig with all its hanging sprays
// (pictures <kind>-card, made by game/twig.py), fewer and larger ones with the distance. Two of the four twigs of a picture are seen
// from above and lie like a roof along their twig, two are seen from the side and hang from it, so a crown is closed from every side.
import {chance,clip,cross,mesh,unit} from './tree-grow.js'
const {sqrt,max,min,round,floor,ceil,PI}=Math

// hangs: share of cards seen from the side; roof, sag: how far a fan bends down across and along; end: which way the last card of a branch leans
const LOOK={cedar:{hangs:.55,roof:.34,sag:.30,end:-.80},hemlock:{hangs:.42,roof:.22,sag:.22,end:-.62},fir:{hangs:.48,roof:.26,sag:.26,end:-.62},pine:{hangs:.42,roof:-.12,sag:-.16,end:.30,more:.60,grow:.90},tuft:{hangs:.4,roof:.1,sag:0,end:-.1,more:1.45,grow:1.12}}
const STEPS=[[1,1,.55],[.36,1.62,.70],[.165,2.35,.80],[.075,3.35,.86]]
const G=.6180339887

export function coniferCards({con,h,rmax=3,width,seed,hang,card={}},{sp,twigs,light,out,inner,height},wood,fit=[1,1]) {
  const look={...LOOK[con],...card}, rnd=chance(seed*31+7), W=width||2*rmax, n=twigs.length
  const lit=new Float64Array(n), way=new Float64Array(3*n), many=new Float64Array(n)
  sp.forEach((a,i)=>{const t=a.twig;if (t<0) return;lit[t]+=light[i];many[t]++;for (let q=0;q<3;q++) way[3*t+q]+=out[3*i+q]})
  twigs.forEach((t,i)=>{t.light=lit[i]/max(1,many[i]);t.out=unit(way[3*i],way[3*i+1]+1e-6,way[3*i+2]);t.z=(t.long*.88+t.size*1.05)*(look.grow||1);t.key=((i*G)%1)/(.62+.38*t.f+(t.top?9:0));t.r=[0,1,2,3,4].map(()=>rnd.random())})
  const order=twigs.map((_,i)=>i).sort((a,b)=>twigs[a].key-twigs[b].key), mean=sqrt(twigs.reduce((s,t)=>s+t.z*t.z,0)/n)
  // How many cards a crown needs: by its surface (a cone) and the size of its twigs; a tree with fewer twigs has a card for each of them.
  // Kinds with very many sprays (sequoia, incense cedar) are denser, with more and somewhat larger cards.
  const skin=PI*W/2*sqrt(height*height+W*W/4), dense=clip(sqrt(sp.length/skin/34),1,1.9), want=clip(round(7.4*(look.more||1)*dense*skin/mean**2),260,2050), count=min(n,want), fill=clip(sqrt(want/count),1,1.10)*dense**.6
  return STEPS.map(([share,grow,soft],level)=>{
    const near=!level, m=max(24,round(count*share)), chosen=order.slice(0,m), c=near?3:2, g=mesh(m*c*2,m*(c-1)*6), swell=grow*fill*(fit[level-2]??1)
    chosen.forEach((id,i)=>{
      const t=twigs[id], [r0,r1,r2,r3,r4]=t.r, top=height-t.foot[1], big=1+(swell-1)*clip(top/(.17*height),.10,1), z=t.z*big*(.86+.30*r0), half=z*(t.top?.34:.5), end=t.f===1&&!t.top, hung=r1<look.hangs&&!t.top&&!end
      const fall=(hang??.5)*(near?.10:.16), d=unit(t.way[0]+(r2-.5)*.24,t.way[1]+(t.top?0:end?look.end*(.75+.5*r3):-fall*(.5+r3)),t.way[2]+(r4-.5)*.24)
      const level_=unit(...cross(d,[0,1,0])), up=cross(level_,d), roll=(r2-.5)*(hung?1.15:end?.7:1.0)*(r3>.5?1:-1), cs=Math.cos(roll), sn=Math.sin(roll)
      // Side: from the twig to the right of the picture. Seen from the side that is downwards; seen from above to either hand.
      const s0=hung?[-up[0],-up[1],-up[2]]:level_, n0=hung?level_:up, side=[0,1,2].map(q=>s0[q]*cs+n0[q]*sn), over=[0,1,2].map(q=>n0[q]*cs-s0[q]*sn)
      const back=z*(1-1/big)*.64+(near?.06*z:0), shift=hung?.33*half:0, foot=[0,1,2].map(q=>t.foot[q]-d[q]*back+side[q]*shift), o=t.out, face=over[0]*o[0]+over[1]*o[1]+over[2]*o[2]<0?-1:1
      const flip=!hung&&r4<.5?-1:1, tone=clip(inner+(1-inner)*t.light,0,1)*(1+.16*(r3-.5)), hue=1+.12*(r0-.5), cell=(r2<.5?0:1)+(hung?2:0)
      for (let r=0;r<2;r++) for (let j=0;j<c;j++) {
        const e=near?j-1:2*j-1, v=i*c*2+r*c+j, bent=near?(hung?.13:-look.roof)*Math.abs(e)*half:0, tip=(hung?0:-look.sag*.5)*r*r*z*(near?1:.7), turn=near?e*.30:0
        for (let q=0;q<3;q++) {
          g.position[3*v+q]=foot[q]+d[q]*z*r+side[q]*e*half+over[q]*bent+(q===1?tip:0)
          g.normal[4*v+q]=0
        }
        const l=unit(...[0,1,2].map(q=>(over[q]*face+side[q]*turn)*(1-soft)+o[q]*soft))
        for (let q=0;q<3;q++) g.normal[4*v+q]=l[q]*127
        g.uv[2*v]=.5+.498*e*flip;g.uv[2*v+1]=1-r*.998
        const w=tone*(r?1.05:.80)
        g.color[4*v]=clip(w*200,0,255);g.color[4*v+1]=clip(w*hue*200,0,255);g.color[4*v+2]=cell%2+2*t.limb;g.color[4*v+3]=cell>>1
      }
      // Nothing hangs into the ground.
      let low=9;for (let v=i*c*2;v<(i+1)*c*2;v++) low=min(low,g.position[3*v+1])
      if (low<-.25) for (let v=i*c*2;v<(i+1)*c*2;v++) g.position[3*v+1]-=(low+.25)*.9
      for (let j=0;j<c-1;j++) { const b=i*c*2+j;g.index.set([b,b+1,b+c,b+1,b+c+1,b+c],6*(i*(c-1)+j)) }
    })
    // The stem, and as many of the thickest branches as there is room for.
    const room=[clip(count*.95,260,1900),clip(count*.20,110,380),clip(count*.085,70,150),clip(count*.03,32,56)][level]
    let w
    for (const least of [.012,.016,.02,.024,.028,.033,.038,.044,.05,.056,.063,.07,.08,.1,1e3]) if ((w=wood({least,sides:[9,6,5,4][level],step:[.12,.2,.3,.5][level]*height*.35})).index.length/3<=room) break
    return {wood:w,leaf:g}
  })
}
