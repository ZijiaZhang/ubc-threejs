"""More parts of many: poles, logs, furniture, piles, rafts."""
from parts import *
def roundlog(L,r0,r1,seed,sides=(14,7,4),segs=(9,3,1),axis=0,bark=0.,key='log',crook=.02,bent=None):
    """A log along x (centred) or standing along y (from 0 up). bark: share of bark left in plates."""
    out=[]
    for sd,sg in zip(sides,segs):
        t=np.linspace(0,1,sg+1); q=np.zeros((sg+1,3)); q[:,axis]=(t-.5)*L if axis==0 else t*L; w=crook*L*np.sin(t*math.pi*1.4+seed)*np.sin(t*math.pi); q[:,(axis+1)%3 if axis==0 else 0]+=w*.4; q[:,2]+=w
        r=r0+(r1-r0)*t; r=r*(1+.04*np.sin(t*9+seed))
        def c(P,N,sg=sg):
            C=woodcolor(P,N if axis==0 else np.stack([N[:,0],np.clip(N[:,0]*.4+.3,-1,1),N[:,2]],1),key,seed,strand=(np.arctan2(N[:,2],N[:,1]) if axis==0 else np.arctan2(N[:,2],N[:,0]))*1.7)
            if bark: b=smooth(.12,.3,fbm(P*np.array([.5,1,1] if axis==0 else [1,.35,1]),.5,seed+8)+bark-.5); C=mix(C,rgb('#5B4334')*(1+.2*noise(P,.1,seed)[:,None]),b)
            return C
        out.append(pole(q,r,sd,mat='driftwood',seed=seed,split=.14 if sd>=10 else 0,color=c,grain=axis,rough=.07 if sd>8 else .03,caps=(axis==0,True)))
    return out
def standing(L,r0,r1,seed,bark,crook):
    """A pole stuck into the sand: damp and dark at the foot (the first quarter metre is under the sand), the top broken and split."""
    out=roundlog(L,r0,r1,seed,axis=1,bark=bark,crook=crook,key='log')
    for k,s in enumerate(out):
        p,n,c,m,u,t=s.arrays(); a=np.arctan2(p[:,2]-p[p[:,1]>L-.05][:,2].mean(),p[:,0]-p[p[:,1]>L-.05][:,0].mean()); top=p[:,1]>L-.05
        if k<2: cut=.20*np.clip(noise(np.stack([np.cos(a)*1.4,np.sin(a)*1.4,0*a],1),1.,seed+5)+.35,0,1)+.24*np.exp(-((a-.6)/.35)**2)+.16*np.exp(-((np.abs(a-.6)-math.pi)/.3)**2); p[:,1]-=np.where(top,cut,0); c=np.where(top[:,None],mix(c,rgb('#5A4E42'),.45*(cut>.18)),c)
        c=mix(c,rgb('#332B24'),smooth(.72,.34,p[:,1]+.10*noise(p,.2,seed))*.72); s.P,s.C=[p],[c]
    return out
part(71,'standing pole',(26,70,320),(10,30,110),(90,40))(lambda:standing(5,.16,.125,3,.35,.012))
part(72,'standing pole bare',(26,70,320),(10,30,110),(90,40))(lambda:standing(5,.135,.103,8,.08,.02))
part(73,'edge log',(16,45,220),(8,22,80),(60,25))(lambda:roundlog(4,.17,.145,5,crook=.008))
part(74,'edge log grey',(16,45,220),(8,22,80),(60,25))(lambda:roundlog(4,.155,.17,12,crook=.012,key='rail'))
@part(75,'log round',(18,60),(8,25))
def round_seat():
    def c(P,N): return mix(rgb('#6B5140')*(1+.25*noise(P*[1,.3,1],.06,3)[:,None]),rgb('#8A7F72'),smooth(.1,.5,noise(P,.4,4)))
    a=pole([(0,-.05,0),(0,.2,0),(0,.42,0)],[.43,.42,.41],18,mat='bark',seed=2,caps=(False,True),rough=.08,grain=1,color=c); b=pole([(0,-.05,0),(0,.42,0)],.42,8,mat='bark',seed=2,caps=(False,True),grain=1,color=c); return [a,b]
def plank(a,b,w,h,key='board',seed=1,seg=2,mat='timber',color=None,up=(0,1,0),bottom=True): return beam(a,b,w,h,up,seg,.006,key,mat,seed,chip=.003,crown=False,bottom=bottom,color=color)
def dark(hexa,amount=.12):
    def f(P,N): q=rgb(hexa)*(1+amount*fbm(P*[.35,1,1],.25,7))[:,None]; return mix(q,rgb('#A59C8D'),smooth(.6,1.,N[:,1])*.28)
    return f
@part(76,'picnic table',(22,70,240),(10,28,90),(70,30))
def table():
    a=Soup(); wood=dark('#5E4632'); 
    for i,z in enumerate((-.32,-.16,0,.16,.32)): a.put(plank((-.95,.76+.002*(i%2),z),(.95,.76+.002*((i+1)%2),z),.145,.05,seed=i+3,color=wood))
    for z in (-.68,.68):
        for k in (-.08,.08): a.put(plank((-.95,.45,z+k),(.95,.45,z+k),.145,.05,seed=int(z*9+k*70)+20,color=wood))
    for x in (-.62,.62):
        a.put(plank((x,.71,-.4),(x,.71,.4),.09,.09,seed=31,color=wood)); a.put(plank((x,.40,-.75),(x,.40,.75),.09,.12,seed=33,color=wood))
        for sg in (-1,1): a.put(beam((x+.05,.02,sg*.62),(x+.05,.68,sg*.22),.09,.09,(1,0,0),2,.006,'board','timber',seed=35,crown=False,color=wood))
    b=Soup(); b.put(box((0,.735,0),(1.9,.05,.8),color=rgb('#6E5842'),mat='timber',faces='xXYzZ'))
    for z in (-.68,.68): b.put(box((0,.425,z),(1.9,.05,.31),color=rgb('#6E5842'),mat='timber',faces='xXYzZ'))
    for x in (-.62,.62):
        b.put(box((x,.36,0),(.09,.09,1.5),color=rgb('#4E3B2B'),mat='timber',faces='xXzZ'))
        for sg in (-1,1): b.put(beam((x+.05,.0,sg*.62),(x+.05,.7,sg*.22),.09,.09,(1,0,0),1,.004,'board','timber',seed=35,crown=False,color=wood,caps=(False,False)))
    c=Soup(); c.put(box((0,.735,0),(1.9,.05,.8),color=rgb('#6E5842'),mat='timber',faces='xXYzZ'))
    for z in (-.68,.68): c.put(box((0,.425,z),(1.9,.05,.31),color=rgb('#6E5842'),mat='timber',faces='Yz' if z<0 else 'YZ'))
    c.put(box((0,.3,0),(1.2,.6,.5),color=rgb('#33271D'),mat='plain',faces='xXzZ')); return [a,b,c]
def slab(r,h,color,seed):
    def c(P,N): return rgb(color)*(1+.10*fbm(P,.7,seed))[:,None]*np.where(N[:,1]>.5,1,.72)[:,None]
    return lathe([(r,-.4),(r,h-.02),(r-.02,h),(r*.5,h+.004),(0,h+.004)],22,c,'concrete',grain=1)
part(77,'round pad',(60,240),(30,90),(0,0))(lambda:[slab(1.6,.05,'#A7A49C',3),lathe([(1.6,-.3),(1.6,.05),(0,.05)],9,rgb('#A7A49C'),'concrete')])
@part(78,'square pad',(60,240),(30,90),(0,0))
def pad(): return [box((0,-.15,0),(2.6,.4,2.2),color=rgb('#A7A49C'),mat='concrete',faces='xXYzZ',grain=1),box((0,-.15,0),(2.6,.4,2.2),color=rgb('#A7A49C'),mat='concrete',faces='xXYzZ',grain=1)]
@part(100,'worn earth',(34,110),(14,40),(0,0))
def earth():
    """Trodden ground round a picnic table: a flat lens whose ragged rim goes under the grass."""
    out=[]
    for n,rings in ((30,(0,.45,.78,.92,1.)),(12,(0,.7,1.))):
        a=np.arange(n)/n*2*math.pi; edge=1+.13*np.sin(3*a+1)+.09*np.sin(5*a+2.2)+.06*np.sin(11*a); P=[[0,.035,0]]
        for k in rings[1:]: q=1+(edge-1)*k; P+=[[2.35*k*g*math.cos(t),.035-.075*k**5-.004*math.sin(9*t+k*20),1.85*k*g*math.sin(t)] for g,t in zip(q,a)]
        P=np.array(P); m=len(rings)-1; T=[(0,1+i,1+(i+1)%n) for i in range(n)]+[t for j in range(m-1) for i in range(n) for t in ((1+j*n+i,1+(j+1)*n+i,1+(j+1)*n+(i+1)%n),(1+j*n+i,1+(j+1)*n+(i+1)%n,1+j*n+(i+1)%n))]; T=np.array(T); v=P[T]; no=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0])[:,1]; T=np.where(no[:,None]<0,T[:,::-1],T); d=np.hypot(P[:,0]/2.35,P[:,2]/1.85); C=mix(rgb('#7C6C55')*(1+.16*fbm(P,.7,5))[:,None],rgb('#5E5A3A'),smooth(.62,1.,d)*.8); out.append(Soup().add(P,(0,1,0),C,'grit',T))
    return out
def strip(seed,cuts):
    """White line of a stall, 5 m along x, worn by tyres."""
    s=Soup(); rng=np.random.default_rng(seed); x=-2.5
    for a,b in cuts:
        n=max(1,int((b-a)/.45)); X=np.linspace(a,b,n+1); w=.052*rng.uniform(.72,1.05,(n+1,2)); P=np.concatenate([np.stack([X,0*X,-w[:,0]],1),np.stack([X,0*X,w[:,1]],1)]); i=np.arange(n); T=np.concatenate([np.stack([i,i+n+1,i+1],1),np.stack([i+1,i+n+1,i+n+2],1)]); C=np.tile(rgb('#C9C8C0')[None],(2*n+2,1))*np.tile(rng.uniform(.62,1.05,n+1),2)[:,None]; s.add(P,(0,1,0),C,'plain',T)
    return s
part(97,'stall line',(26,130),(10,55),(0,0))(lambda:[strip(3,((-2.5,-1.1),(-1.02,.55),(.72,1.5),(1.58,2.5))),box((0,0,0),(4.9,.001,.095),color=rgb('#ABAAA3'),mat='plain',faces='Y')])
@part(98,'parking block',(18,60,170),(8,26,70),(40,18))
def parkblock():
    """Low concrete block at the head of a stall, corners knocked off, two iron pins."""
    c=lambda P,N:mix(rgb('#9FA09D')*(1+.13*fbm(P,.35,8))[:,None],rgb('#66645A'),.6*smooth(.05,.0,P[:,1])+.25*smooth(.2,.7,noise(P,.22,3))); a=beam((-.92,.135,0),(.92,.135,0),.17,.16,(0,1,0),9,.028,'timber','concrete',seed=8,chip=.022,color=c,crown=False)
    for x in (-.55,.55): a.put(lathe([(.016,.12),(.016,.142),(0,.145)],7,rgb('#6B4A35'),'rust'),t=(x,0,0))
    return [a,box((0,.055,0),(1.84,.16,.16),color=rgb('#A19E94'),mat='concrete',faces='xXYzZ'),box((0,.055,0),(1.84,.16,.16),color=rgb('#A19E94'),mat='concrete',faces='YzZ')]
@part(99,'curb',(24,80,200),(10,34,80),(0,0))
def curb():
    c=lambda P,N:mix(rgb('#A3A198')*(1+.11*fbm(P,.6,4))[:,None],rgb('#5F5E50'),.6*smooth(.06,-.02,P[:,1])+.35*smooth(.25,.7,noise(P,.4,6))); return [beam((-1.5,.13,0),(1.5,.13,0),.16,.34,(0,1,0),7,.02,'timber','concrete',seed=5,chip=.012,color=c,crown=False,bottom=False),box((0,-.02,0),(3.,.30,.155),color=rgb('#9A988E'),mat='concrete',faces='xXYzZ'),box((0,-.02,0),(3.,.30,.155),color=rgb('#9A988E'),mat='concrete',faces='YzZ')]
@part(79,'bench',(20,60,200),(9,26,80),(60,25))
def bench():
    """Park bench: timber slats on two cast legs, back at +z, one looks to -z."""
    wood=dark('#7A5B3E',.16); a=Soup(); b=Soup()
    for i in range(4): a.put(plank((-.9,.44+.004*i*(i-3)*-.5,-.24+.13*i),(.9,.44+.004*i*(i-3)*-.5,-.24+.13*i),.115,.04,seed=i,color=wood))
    for i in range(3): y=.58+.115*i; z=.225+.035*i; a.put(plank((-.9,y,z),(.9,y,z),.1,.035,seed=i+9,up=(0,.29,-.957),color=wood))
    iron=rgb('#3B3F3E')
    for x in (-.72,.72):
        a.put(pole([(x,-.1,-.2),(x,.40,-.24)],.022,6,mat='plain',color=lambda P,N:np.repeat(iron[None],len(P),0),caps=(False,False))); a.put(pole([(x,-.1,.22),(x,.42,.18),(x,.88,.33)],.022,6,mat='plain',color=lambda P,N:np.repeat(iron[None],len(P),0),caps=(False,True)))
        a.put(box((x,.405,-.03),(.045,.03,.5),color=iron,mat='plain')); a.put(pole([(x,.40,-.22),(x,.63,-.24),(x,.66,-.12),(x,.66,.24)],.018,6,mat='plain',color=lambda P,N:np.repeat(iron[None],len(P),0),caps=(False,False)))
    b.put(box((0,.42,-.045),(1.8,.04,.5),color=rgb('#806145'),mat='timber')); m=frame((1,0,0),(0,.29,-.957)); b.put(box((0,.695,.26),(1.8,.03,.32),m=m,color=rgb('#806145'),mat='timber'))
    for x in (-.72,.72): b.put(box((x,.2,-.02),(.04,.44,.42),color=iron,mat='plain',faces='xXzZ'))
    c=Soup(); c.put(box((0,.42,-.045),(1.8,.04,.5),color=rgb('#806145'),mat='timber',faces='YzZ')); c.put(box((0,.695,.26),(1.8,.03,.32),m=m,color=rgb('#806145'),mat='timber',faces='yYzZ')); return [a,b,c]
@part(80,'bin',(20,60,180),(9,26,70),(60,25))
def bin():
    """Litter bin with a dome lid."""
    def c(P,N): return mix(rgb('#3F4A42')*(1+.12*noise(P,.3,2)[:,None]),rgb('#2A2D28'),smooth(.25,0,P[:,1])*.6)
    lid=lambda P,N:rgb('#2E3431')*(1+.1*noise(P,.2,3)[:,None]); out=[]
    for sd,ribs in ((20,True),(10,False),(6,False)):
        s=Soup(); s.put(lathe([(.27,-.1),(.285,.04),(.285,.78)],sd,c,'metal'))
        if ribs:
            for y in (.12,.42,.72): s.put(lathe([(.285,y),(.297,y+.012),(.297,y+.03),(.285,y+.042)],sd,c,'metal'))
        s.put(dome([(.285,.775),(.302,.785),(.302,.84),(.292,.91),(.270,.965),(.236,1.02),(.185,1.066),(.12,1.098),(.055,1.115),(.0005,1.12)] if sd>10 else [(.30,.78),(.302,.84),(.27,.965),(.185,1.066),(.0005,1.12)],sd,lid,(-math.pi/2,.50,.835,.985) if sd>10 else None,rgb('#39413C')) if sd>6 else lathe([(.30,.78),(.30,.9),(0,1.12)],sd,lid,'metal')); s.put(box((0,.91,-.262),(.24,.12,.06),color=rgb('#141A16'),mat='plain',faces='xXyYz')) if sd==10 else None; out.append(s)
    return out
@part(81,'bear-proof bin',(24,70,180),(10,28,70),(60,25))
def bear():
    a=Soup(); body=rgb('#4A3B2E'); lid=rgb('#2F5F93')
    a.put(box((0,.52,0),(.82,1.04,.72),color=body,mat='plain',faces='xXzZ')); a.put(box((0,.06,0),(.86,.12,.76),color=body*.7,mat='plain',faces='xXYzZ'))
    v=np.array([(-.43,1.04,.38),(.43,1.04,.38),(.43,1.22,.38),(-.43,1.22,.38),(-.43,1.04,-.38),(.43,1.04,-.38),(.43,1.10,-.38),(-.43,1.10,-.38)]); 
    for f,n in (((0,1,2,3),(0,0,1)),((4,5,6,7),(0,0,-1)),((3,2,6,7),(0,1,-.16)),((0,3,7,4),(-1,0,0)),((1,2,6,5),(1,0,0))): a.put(plate(v[list(f)],n,lid,'plain'))
    a.put(box((0,1.085,-.385),(.5,.03,.03),color=rgb('#1C1D1E'),mat='plain')); a.put(box((0,.55,-.365),(.7,.8,.01),color=body*1.18,mat='plain',faces='xXyYz')); a.put(box((.28,.6,-.38),(.03,.16,.03),color=rgb('#8C8F90'),mat='plain')); a.put(box((-.05,.72,-.372),(.3,.22,.004),color=rgb('#D9D6C8'),mat='plain',faces='z'))
    b=Soup(); b.put(box((0,.52,0),(.84,1.04,.74),color=body,mat='plain',faces='xXzZ')); b.put(box((0,1.12,0),(.86,.16,.76),color=lid,mat='plain',faces='xXYzZ')); return [a,b,b]
@part(82,'lane post',(20,90),(10,40),(0,0))
def lane():
    c=lambda P,N:mix(rgb('#E9E2C9'),rgb('#8B8574'),smooth(.25,.0,P[:,1]))*(1+.05*noise(P,.1,3)[:,None]); return [merge(lathe([(.10,0),(.10,.03),(.04,.05),(.04,.88),(.03,.9),(0,.9)],10,c,'plain'),lathe([(.041,.66),(.0415,.74),(.041,.74)],10,rgb('#F4F4F0'),'plain')),lathe([(.045,0),(.045,.9),(0,.9)],5,c,'plain')]
@part(83,'bike loop',(20,70),(9,28),(30,0))
def loop():
    c=lambda P,N:mix(rgb('#6F7476'),rgb('#8A5A3A'),smooth(.35,.6,noise(P,.12,5))*.6); q=[(-.35,-.05,0),(-.35,.62,0),(-.30,.75,0),(-.18,.82,0),(.18,.82,0),(.30,.75,0),(.35,.62,0),(.35,-.05,0)]
    return [pole(q,.024,8,mat='metal',color=c,caps=(False,False),rough=0),pole([q[0],q[2],q[5],q[7]],.024,4,mat='metal',color=c,caps=(False,False),rough=0)]
def bay(post=True):
    """Split-rail fence bay 2.4 m along x: a post at x -1.2 and two split rails."""
    c=lambda P,N:woodcolor(P,N,'log',4,strand=P[:,1]*9+P[:,2]*7)*np.array([1.06,1.04,.98]); a=Soup(); b=Soup()
    for s,sg,ch in ((a,3,.02),(b,1,0)):
        s.put(beam((-1.2,1.0,0),(-1.2,-.4,0),.13,.11,(0,0,1),2 if s is a else 1,.012,'log','driftwood',seed=3,chip=ch*.4,color=c,crown=False,caps=(True,False)))
        for y,sd in ((.86,5),(.46,8)): s.put(beam((-1.25,y+.05,.03*(1 if sd==5 else -1)),(1.25,y+.05,-.03*(1 if sd==5 else -1)),.085,.12,(0,1,0),sg*2 if s is a else 1,.02,'log','driftwood',seed=sd,chip=ch,color=c,crown=False,grain=0,bend=.015))
    return [a,b]
part(84,'split-rail bay',(22,75,260),(10,30,90),(70,30))(lambda:(lambda q:[q[0],q[1],q[1]])(bay()))
@part(85,'park post',(22,80,220),(10,30,80),(60,25))
def parkpost():
    c=lambda P,N:mix(woodcolor(P,N,'timber',6,strand=P[:,0]*9),rgb('#565C40'),smooth(.35,.0,P[:,1])*.5); return [beam((0,.72,-.11),(0,-.3,-.11),.22,.22,(0,0,-1),2,.022,'timber','timber',seed=6,chip=.01,color=c,crown=False,caps=(True,False)),box((0,.21,0),(.22,1.02,.22),color=rgb("#93836D"),mat="timber",faces="xXYzZ",grain=1),box((0,.21,0),(.22,1.02,.22),color=rgb("#93836D"),mat="timber",faces="xXYzZ",grain=1)]
@part(86,'parking log',(20,70,220),(9,28,80),(50,20))
def parklog(): return roundlog(2.6,.15,.14,21,crook=.004,sides=(12,6,4),segs=(6,2,1))
def pile(seed,n,h,r,lean):
    def f():
        rng=np.random.default_rng(seed); q=[(rng.uniform(-.28,.28)*(n>1),rng.uniform(-.28,.28)*(n>1),rng.uniform(0,6.3),rng.uniform(0,lean),rng.uniform(.72,1.),rng.uniform(.85,1.15)) for _ in range(n)]; out=[]
        for sd,sg in ((12,8),(6,2),(4,1)):
            s=Soup()
            for x,z,a,l,k,w in q:
                t=np.linspace(0,1,sg+1); H=(h+3)*k; d=np.array([math.sin(l)*math.cos(a),math.cos(l),math.sin(l)*math.sin(a)]); P0=np.stack([x+d[0]*H*t,-3+d[1]*H*t,z+d[2]*H*t],1); rr=r*w*(1.05-.22*t)
                def c(P,N): return mix(rgb('#5B4C3E')*(1+.25*fbm(P*[1,.2,1],.2,seed)[:,None]),rgb('#8A7F72'),smooth(h*.35,h*.95,P[:,1])*.75)
                s.put(pole(P0,rr,sd,mat='driftwood',seed=seed+int(a*9),color=c,rough=.12 if sd>6 else .05,grain=1 if l<.02 else 3,caps=(False,True)))
                if sd==12:       # ragged top: broken spikes and a cap of weed
                    top=P0[-1]
                    for _ in range(4): b=rng.uniform(0,6.3); e=top+np.array([math.cos(b),0,math.sin(b)])*r*.55; s.put(pole([e-[0,.1,0],e+[rng.normal(0,.02),rng.uniform(.05,.22),rng.normal(0,.02)]],[.06,.018],5,mat='driftwood',color=c,seed=3,grain=3,caps=(False,True)))
            out.append(s)
        return out
    return f
part(87,'pile single',(45,160,790),(18,60,585),(80,0))(pile(3,1,3.2,.19,.12)); part(88,'pile cluster',(45,160,790),(18,60,585),(80,0))(pile(8,3,3.4,.18,.14)); part(89,'dolphin',(60,200,790),(25,80,585),(80,0))(pile(15,7,5,.21,.12))
def raft(seed):
    def f():
        rng=np.random.default_rng(seed); COL=['#A98A76','#B59A86','#B59A86','#A89888','#C2A792','#9C8877','#8F7460']; logs=[]
        rows=rng.integers(2,4); xs=np.linspace(-9.4,9.4,rows+1)
        for i in range(rows):
            z=-9.2
            while z<9.2:
                r=rng.uniform(.13,.3)
                if rng.random()<.12: z+=rng.uniform(.3,1.2); continue
                L=min(xs[i+1]-xs[i],rng.uniform(.72,1.02)*(xs[i+1]-xs[i])); logs.append(((xs[i]+xs[i+1])/2+rng.normal(0,.35),z+r,L*.98,r,rng.normal(0,.035) if rng.random()<.93 else rng.normal(0,.35),rgb(COL[rng.integers(0,7)]) if rng.random()>.08 else rgb('#D8B98A'),rng.uniform(-.02,.16))); z+=2*r*rng.uniform(.98,1.12)
        out=[]
        for sd,sg in ((7,2),(4,1),(3,1)):
            s=Soup()
            for x,z,L,r,a,c,y in logs:
                d=np.array([math.cos(a),0,math.sin(a)])*L/2; t=np.linspace(-1,1,sg+1); q=np.array([x,.19+y,z])+t[:,None]*d
                s.put(pole(q,np.linspace(r*1.08,r*.88,sg+1),sd,mat='driftwood',seed=int(z*9),grain=0,rough=.05,caps=(sd>3,sd>3),color=lambda P,N,c=c:mix(c*(1+.16*fbm(P*[.12,1,1],.3,seed)[:,None]),rgb('#3F342B'),smooth(.0,-.6,N[:,1])*.8)))
            for k,(a,b) in enumerate((((-10.6,-9.9),(10.6,-9.9)),((-10.6,9.9),(10.6,9.9)),((-10.1,-10.3),(-10.1,10.3)),((10.1,-10.3),(10.1,10.3)))):
                y=.30 if k<2 else .42; t=np.linspace(0,1,sg*2+1)[:,None]; q=np.array([a[0],y,a[1]])*(1-t)+np.array([b[0],y+.03,b[1]])*t; s.put(pole(q,np.linspace(.25,.21,len(t)),max(sd,4),mat='driftwood',seed=k,grain=0 if k<2 else 2,rough=.05,color=lambda P,N:mix(rgb('#C9C3B8')*(1+.12*fbm(P*[.3,1,.3],.4,seed)[:,None]),rgb('#4A3F35'),smooth(.0,-.6,N[:,1])*.8)))
                if sd==7:
                    for e in (a,b): s.put(pole([(e[0]*.97-.3,.35,e[1]*.97),(e[0]*.97,.72,e[1]*.97),(e[0]*.97+.3,.35,e[1]*.97)],.03,4,mat='rust',color=lambda P,N:np.repeat(rgb('#5E3B28')[None],len(P),0),caps=(False,False)))
            out.append(s)
        return out
    return f
part(90,'boom raft a',(70,220,790),(25,90,585),(100,0))(raft(3)); part(91,'boom raft b',(70,220,790),(25,90,585),(100,0))(raft(19))
part(92,'spar buoy',(80,790),(30,585),(0,0))(lambda:[lathe([(.10,-1),(.12,.0),(.12,1.2),(.09,1.4),(0,1.45)],12,lambda P,N:mix(rgb('#F0EFEA'),rgb('#7C7A5E'),smooth(.25,-.05,P[:,1])),'plain'),lathe([(.12,-1),(.12,1.4),(0,1.45)],5,rgb('#F0EFEA'),'plain')])
@part(93,'far stone',(200,),(80,),(0,0))
def farstone():
    v=np.array([(-.5,.05,.1),(.1,-.05,.42),(.5,.02,-.05),(-.05,.0,-.42),(-.16,.32,.08),(.2,.28,-.08)]); f=[(0,1,4),(1,5,4),(1,2,5),(2,3,5),(3,4,5),(3,0,4)]; s=Soup()
    for t in f:
        q=v[list(t)]; n=np.cross(q[1]-q[0],q[2]-q[0]); t2=[[0,1,2]]; 
        if n@(q.mean(0)-[0,-.1,0])<0: t2=[[0,2,1]]; n=-n
        s.add(q,unit(n),rgb('#A29F97'),'rubble',t2)
    return [s]
