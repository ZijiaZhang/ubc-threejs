"""Parts 32-35: patches of 12 to 20 cobbles lying in the ground; 36-39 wrack; 40-43 heaps of sticks and bark; 44-47 shells and chips"""
import numpy as np, forms as F, kit
SCALE=[('#7d7c78',.45),('#44484e',.25),('#80695a',.12),('#b7b4ab',.18)]      # grey, blue-black, red-brown, pale: the shares of the stones printed on the ground
def join(rows):
    p=[];f=[];c=[];m=[];n=0
    for P,T,C,M in rows: p.append(P); f.append(T+n); c.append(np.broadcast_to(C,(len(P),3))); m.append(np.full(len(T),M)); n+=len(P)
    return np.concatenate(p),np.concatenate(f),np.clip(np.concatenate(c),0,1),np.concatenate(m)
def build(where):
    out=[]
    for k,(num,lo,hi,span,big) in enumerate([(22,.045,.17,.95,2),(17,.05,.27,1.10,2),(24,.04,.12,.85,0),(15,.06,.32,1.25,3)]):      # half sizes in metres
        r=np.random.default_rng(320+k); spots=[]
        for t in range(6000):
            if len(spots)==num: break
            s=lo+(hi-lo)*(r.uniform(.6,1) if len(spots)<big else r.random()**2.6*.55); a=r.uniform(0,6.28); d=span*np.sqrt(r.random()); q=np.array([d*np.cos(a),d*np.sin(a)])
            if all(np.linalg.norm(q-b[0])>(s+b[1])*.86 for b in spots): spots.append((q,s))
        order=sorted(range(len(spots)),key=lambda i:-spots[i][1]); far=set(order[:14])
        for l in (0,1):
            rows=[]
            for i,(q,s) in enumerate(spots):
                if l and i not in far: continue
                g=np.random.default_rng(3300+k*50+i); fine=(2 if s>.2 else 1) if l==0 else (1 if s>.2 else 0); half=[s,s*g.uniform(.62,.92),s*g.uniform(.40,.68)]; tone=F.srgb(SCALE[g.choice(4,p=[w for _,w in SCALE]) if s<.16 else g.choice([0,0,3])][0])*g.uniform(.84,1.16); up=s*g.uniform(-.16,.16); seed=int(g.integers(9999)); turn=g.uniform(0,6.28); lean=g.normal(0,.22,2)
                u,T=F.icosphere(fine); u=u/(np.abs(u)**2.5).sum(1)[:,None]**(1/2.5); P=u*np.array(half)*(1+.16*F.fbm(u*1.3+seed,seed,2))[:,None]; v=F.unit(g.normal(size=3)+np.array([0,0,.5])); dv=(P@v).max()*g.uniform(.72,.92); P=P-np.maximum(P@v-dv,0)[:,None]*v*.8
                c,d=np.cos(turn),np.sin(turn); P=P@(np.array([[c,-d,0],[d,c,0],[0,0,1]])@np.array([[1,0,lean[0]],[0,1,lean[1]],[-lean[0],-lean[1],1]])).T; P=P+np.array([*q,up]); T=T[P[T][:,:,2].max(1)>-.03]
                rows.append((P,T,tone*(1+.10*F.fbm(P*9,7,2)+.10*F.smooth(.0,s*.5,P[:,2])-.05)[:,None],5))
            p,f,c,m=join(rows); used,back=np.unique(f,return_inverse=True); p,c,f=p[used],c[used],back.reshape(-1,3); out.append(kit.mesh(f'SHORE_THING_{32+k}_cobbles{k+1}_L{l}',p,f,c,m,2,angle=80,where=where)); print(out[-1].name,len(f),len(p),flush=True)
    return out
