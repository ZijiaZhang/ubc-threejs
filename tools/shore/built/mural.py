"""Paint for the two searchlight towers: our own design in the colours the study lists. No words, no copy of any real work.

    python tools/shore/built/mural.py      writes public/shore/built/mural.webp and mural-s.webp

One strip per tower (One above, Two below), unrolled: u 0..25.42 m starts at the right rear corner and runs over the right side, the round front and the left side
to the back; v runs from the roof (7.0 m) down to the foot (0 m). Letters are heaps of strokes that spell nothing."""
import math,os
import numpy as np
from PIL import Image,ImageDraw,ImageFilter,ImageChops
HERE=os.path.dirname(os.path.abspath(__file__)); OUT=os.path.join(HERE,'..','..','..','public','shore','built')
W,H=4096,1024; LONG,TOP=25.42,7.0; PX,PY=W/LONG,H/TOP
def hx(c): return tuple(int(c[i:i+2],16) for i in (1,3,5))
def smoothnoise(rng,w,h,cells,oct=4):
    out=np.zeros((h,w)); amp=1
    for k in range(oct):
        n=max(2,int(cells*2**k)); g=rng.random((max(2,int(n*h/w*1.0)+2),n+2)).astype('f4'); out+=amp*np.asarray(Image.fromarray(g).resize((w,h),Image.BICUBIC)); amp*=.55
    out-=out.min(); return out/out.max()
def concrete(rng,base):
    n=smoothnoise(rng,W,H,14,6); f=rng.normal(0,1,(H,W)); y=np.linspace(TOP,0,H)[:,None]; board=.19; row=np.floor((y+.03*0)/board).astype(int).ravel(); shade=rng.uniform(-.075,.075,64)[row][:,None]; frac=((y/board)%1); joint=np.exp(-((np.minimum(frac,1-frac))*board/.011)**2)
    x=np.arange(W)[None]/PX; ends=np.zeros((H,W)); 
    for r in np.unique(row):
        for e in np.cumsum(rng.uniform(1.8,3.6,14)): ends[row==r]+=np.exp(-((x[0]-e)/.010)**2)
    v=1+.30*(n-.5)+.03*f+.4*shade-.10*np.clip(ends,0,1); c=np.array(hx(base))[None,None]*v[...,None]
    warm=smoothnoise(rng,W,H,7,4); c*=1+np.stack([.05*(warm-.5),0*warm,-.09*(warm-.5)],-1); pits=smoothnoise(rng,W,H,420,2)>.86; c[pits]*=.72; return c
def over(img,rgba): img.alpha_composite(rgba)
def layer(): return Image.new('RGBA',(W,H),(0,0,0,0))
def stroke(d,p,w,c):
    d.line([tuple(q) for q in p],fill=c,width=int(w),joint='curve')
    for q in (p[0],p[-1]): d.ellipse([q[0]-w/2,q[1]-w/2,q[0]+w/2,q[1]+w/2],fill=c)
def piece(img,rng,x0,y0,w,h,fill,line,back,hi):
    """A painted block: fat bent ribbons, a cast shadow, an outline, shine. x0,y0 lower left corner in metres."""
    X,Y=lambda x:(x0+x)*PX,lambda y:(TOP-(y0+y))*PY; n=int(w/ (h*.62)); mask=Image.new('L',(W,H),0); d=ImageDraw.Draw(mask); fat=h*.21
    # No letters: one ribbon that swings, folds and doubles back through the whole block, a second one across it, arrows, balls and bolts. Nothing here can be read.
    t=np.linspace(0,1,150); turns=max(1.6,n*.62)*rng.uniform(.9,1.1); a0,a1,a2=rng.uniform(0,6.3,3)
    for k,(size,thick) in enumerate(((.33,1.),(.27,.72))):
        u=h*.22+(w-h*.44)*t+h*.27*np.sin(6.283*turns*1.5*t+a0+2.1*k); v=h*(.50+size*np.sin(6.283*turns*(.8+.35*k)*t+a1+1.7*k)+.10*np.sin(6.283*turns*2.3*t+a2)); stroke(d,[(X(p),Y(q)) for p,q in zip(u,v)],fat*thick*PX,255)
        e=1 if k==0 else 0; p=np.array([u[-1],v[-1]]) if e else np.array([u[0],v[0]]); q=np.array([u[-9],v[-9]]) if e else np.array([u[8],v[8]]); g=(p-q)/(np.hypot(*(p-q))+1e-6); r=np.array([-g[1],g[0]]); d.polygon([(X(c[0]),Y(c[1])) for c in (p+g*h*.30,p+r*h*.25-g*h*.05,p-r*h*.25-g*h*.05)],fill=255)
    for _ in range(n):       # balls and bolts between the folds
        cx,cy=rng.uniform(.1,.9)*w,rng.uniform(.12,.9)*h
        if rng.random()<.5: q=h*rng.uniform(.07,.13); d.ellipse([X(cx-q),Y(cy+q),X(cx+q),Y(cy-q)],fill=255)
        else: q=h*.16; d.polygon([(X(cx+a*q),Y(cy+b*q)) for a,b in ((-.5,1),(.5,.9),(.1,.2),(.7,.25),(-.6,-1.1),(-.1,-.1),(-.7,-.1))],fill=255)
    o=int(h*.055*PX)|1; big=mask.filter(ImageFilter.MaxFilter(min(o,41))); cloud=mask.filter(ImageFilter.GaussianBlur(h*.16*PX)).point(lambda v:255 if v>52 else 0).filter(ImageFilter.GaussianBlur(2)); sh=ImageChops.offset(big,int(h*.07*PX),int(h*.075*PY)); ImageDraw.Draw(sh).rectangle([0,0,W,int(H*.3)],fill=0)
    def paint(m,c): l=Image.new('RGBA',(W,H),c+(255,)); l.putalpha(m); over(img,l)
    paint(cloud,hx(back)); paint(sh,tuple(int(v*.45) for v in hx(line))); paint(big,hx(line))
    g=np.asarray(mask,float); yy=np.linspace(0,1,H)[:,None]; t=np.clip(((TOP-np.linspace(0,TOP,H))[:,None]-y0)/h,0,1); wob=smoothnoise(rng,W,H,30,2); t=np.clip(t+.35*(wob-.5),0,1); A,B=np.array(hx(fill)),np.array(hx(hi)); c=np.zeros((H,W,4),np.uint8); s=np.clip((t-.42)/.16,0,1)[...,None]; c[...,:3]=A*(1-s)+B*s; c[...,3]=g; over(img,Image.fromarray(c,'RGBA'))
    inner=mask.filter(ImageFilter.MinFilter(min(int(h*.05*PX)|1,31))); shine=ImageChops.subtract(ImageChops.offset(inner,-int(.02*h*PX),-int(.03*h*PY)),inner).point(lambda v:v*3//5); paint(shine,(245,244,238))
def drips(img,rng,x0,x1,y,c,n):
    d=ImageDraw.Draw(img)
    for _ in range(n): x=rng.uniform(x0,x1)*PX; l=rng.exponential(.28); w=rng.uniform(1.5,5); q=y+rng.normal(0,.12); d.line([(x,(TOP-q)*PY),(x+rng.normal(0,2),(TOP-q+l)*PY)],fill=hx(c)+(int(rng.uniform(120,230)),),width=int(w)); d.ellipse([x-w*.8,(TOP-q+l)*PY-w,x+w*.8,(TOP-q+l)*PY+w],fill=hx(c)+(180,))
def tag(img,rng,x,y,s,c,w):
    """A quick scrawl: loops only."""
    d=ImageDraw.Draw(img); t=np.linspace(0,1,120); f=rng.uniform(2.5,5); a=rng.uniform(0,6.3,3); u=x+s*(t*1.6+.18*np.sin(f*6.28*t+a[0])+.08*np.sin(2*f*6.28*t+a[1])); v=y+s*(.30*np.sin(f*6.28*t+a[2])*(1-.5*t)+.15*np.sin(1.7*6.28*t)); d.line([(p*PX,(TOP-q)*PY) for p,q in zip(u,v)],fill=hx(c)+(225,),width=w,joint='curve')
def parasol(img,rng,x,y,r,lean):
    """White parasol with a small dark figure under it."""
    l=layer(); d=ImageDraw.Draw(l); c,s=math.cos(lean),math.sin(lean); T=lambda u,v:((x+u*c+v*s)*PX,(TOP-(y+v*c-u*s))*PY)
    fig=(38,36,38,255); d.line([T(0,-.02*r),T(0,-1.35*r)],fill=(70,66,62,255),width=5)
    d.ellipse([*T(-.34*r,-.55*r),*T(-.12*r,-.78*r)],fill=fig); d.polygon([T(-.36*r,-.80*r),T(-.08*r,-.80*r),T(.02*r,-1.62*r),T(-.52*r,-1.62*r)],fill=fig); d.line([T(-.14*r,-.92*r),T(0,-.86*r)],fill=fig,width=9)
    for k in (-.34,-.14): d.line([T(k*r,-1.6*r),T(k*r+.02*r,-2.05*r)],fill=fig,width=9)
    dome=[T(r*math.cos(a),r*.62*math.sin(a)) for a in np.linspace(0,math.pi,40)]; low=[T(r*u,-.07*r*abs(math.sin(u*math.pi*3))) for u in np.linspace(-1,1,40)]; d.polygon(dome+low,fill=(240,238,230,255))
    for u in np.linspace(-1,1,7)[1:-1]: d.line([T(0,.62*r)]+[T(u*r*math.sin(t*math.pi/2),.62*r*math.cos(t*math.pi/2)) for t in np.linspace(.1,1,9)],fill=(176,170,158,255),width=3)
    d.line(dome,fill=(110,104,98,255),width=4); d.line(low,fill=(110,104,98,255),width=4); d.line([T(0,.6*r),T(0,.78*r)],fill=(70,66,62,255),width=5); over(img,l)
def worn(img,bare,rng,amount,age):
    """Peeled, washed out, streaked: what the weather leaves of a coat."""
    p=np.asarray(img,float); a=p[...,3:]/255; n=smoothnoise(rng,W,H,26,5); f=smoothnoise(rng,W,H,220,2); y=np.linspace(TOP,0,H)[:,None]; peel=np.clip((n*.6+f*.45-(1.02-amount)-.10*np.exp(-y/.5)*-1)*14,0,1)[...,None]; grey=p[...,:3].mean(-1,keepdims=True); c=p[...,:3]*(1-age)+age*(grey*.5+.5*np.array([176,172,160])); tex=(bare/np.array([141.,138,130])).mean(-1,keepdims=True); c=c*(.72+.28*tex); k=a*(1-peel*.92)*.95; return bare*(1-k)+c*k
def weather(c,rng,sill=True):
    y=np.linspace(TOP,0,H)[:,None]; x=np.arange(W)[None]/PX; s=smoothnoise(rng,W,4,150,2)[1][None]; s2=smoothnoise(rng,W,4,40,3)[1][None]; n=smoothnoise(rng,W,H,40,4)
    q=np.zeros((H,W)); g=np.zeros((H,W))
    def runs(k,wide,long,where,start):
        o=np.zeros((H,W))
        for _ in range(k):       # each run with its own length, broad where it starts and thin at the end
            a=rng.uniform(*where); wd=rng.uniform(*wide)/2; ln=rng.exponential(long)+.35; bend=.04*np.sin(y*rng.uniform(1,3)+rng.uniform(0,6)); f=np.clip(start-y,0,9); o=np.maximum(o,np.exp(-((x-a-bend)/(wd*(.45+.55*np.exp(-f/ln))))**4)*np.exp(-(f/ln)**1.5)*rng.uniform(.4,1)*(y<start+.02))
        return o
    q=np.maximum(runs(26,(.03,.12),.8,(5,14.42),4.6),runs(15,(.10,.40),1.1,(5,14.42),4.6)); g=np.maximum(runs(12,(.10,.40),1.5,(5,14.42),4.6),runs(26,(.12,.45),1.6,(0,LONG),6.9)*((x<5)|(x>14.42)|(y>6.4)))
    ga=np.clip(g*(.35+1.1*n),0,1)[...,None]*.62; c=c*(1-ga)+ga*np.array(hx('#3F4430'))*(.75+.5*n[...,None])
    run=np.clip(q*(.55+.9*n),0,1); c=c*(1-run[...,None]*.74)+run[...,None]*.74*np.array(hx('#74432A'))*(.8+.45*n[...,None])
    wet=np.clip((s2-.5)*3,0,1)*np.exp(-np.clip(6.95-y,0,9)/1.2)*(~((x>5)&(x<14.42))|(y>6.6)); c=c*(1-.55*wet[...,None])+.55*wet[...,None]*np.array(hx('#3E3D36'))
    foot=np.clip(np.exp(-y/.42)*1.25*(.45+n),0,.92)[...,None]; c=c*(1-foot)+foot*np.array(hx('#59573F'))*(.7+.6*n[...,None]); moss=np.clip((n-.62)*6,0,1)*np.clip((y-5.6)/1.,0,1)*.5+np.clip((n-.66)*6,0,1)*.28; c=c*(1-moss[...,None])+moss[...,None]*np.array(hx('#6B7048'))
    im=Image.new('L',(W,H),0); d=ImageDraw.Draw(im)
    for _ in range(9):
        p=[(rng.uniform(0,W),rng.uniform(0,H*.9))]
        for _ in range(int(rng.integers(12,40))): p.append((p[-1][0]+rng.normal(0,11),p[-1][1]+rng.uniform(3,17)))
        d.line(p,fill=190,width=int(rng.integers(2,4)))
    k=(np.asarray(im.filter(ImageFilter.GaussianBlur(.9)),float)/255)[...,None]*.7; return c*(1-k)+k*np.array([46,43,38])
def field(img,rng,x0,x1,y0,y1,c,edge=.10,alpha=250):
    """A wall rolled over in one colour, with an uneven edge and roller marks."""
    m=Image.new('L',(W,H),0); d=ImageDraw.Draw(m); xs=np.arange(x0,x1+.12,.12); up=y1+edge*(smoothnoise(rng,400,4,16,3)[1][np.linspace(0,399,len(xs)).astype(int)]-.5)*2; lo=y0+edge*(smoothnoise(rng,400,4,16,3)[1][np.linspace(0,399,len(xs)).astype(int)]-.5)*2; side=rng.uniform(-.09,.09,2)
    d.polygon([(p*PX,(TOP-q)*PY) for p,q in zip(xs,up)]+[((p+side[0])*PX,(TOP-q)*PY) for p,q in zip(xs[::-1],lo[::-1])],fill=255); u9=np.arange(W)/PX; tone=(1+.20*(smoothnoise(rng,W,H,60,3)-.5)+.035*np.repeat(rng.uniform(-1,1,(1,int(LONG/.23)+2)),1,0)[:,((u9+.03*np.sin(u9*3))/.23).astype(int)])[...,None]; l=np.zeros((H,W,4),np.uint8); l[...,:3]=np.clip(np.array(hx(c))*tone,0,255); l[...,3]=np.asarray(m.filter(ImageFilter.GaussianBlur(1.2)),float)*alpha/255; over(img,Image.fromarray(l,'RGBA'))
def waves(img,rng,x0,y0,w,rows,r,colours,line):
    """Rows of round waves behind each other, each one of three rings, sprayed by a hand that does not measure."""
    l=layer(); d=ImageDraw.Draw(l)
    for j in range(rows-1,-1,-1):
        n=int(w/(1.86*r))
        for i in range(n+j%2):
            cx=x0+w*(i+.5-(.5 if j%2 else 0))/n+rng.normal(0,.03); y=y0+j*r*.62; wob=rng.uniform(0,6,2)
            if not x0-.1<cx<x0+w+.1: continue
            for k,q in enumerate((1.,.70,.40)):
                P=[((cx+r*q*math.cos(a)*(1+.03*math.sin(3*a+wob[0])))*PX,(TOP-y-r*q*math.sin(a)*(1+.04*math.sin(2*a+wob[1])))*PY) for a in np.linspace(0,math.pi,34)]; d.polygon(P,fill=hx(colours[(k+j)%len(colours)])+(250,)); d.line(P,fill=hx(line)+(245,),width=int(rng.uniform(.035,.055)*PX),joint='curve')
    over(img,l)
def sun(img,rng,x,y,r,fill,ray,line):
    """Half a sun with uneven rays."""
    l=layer(); d=ImageDraw.Draw(l); n=11
    for i in range(n):
        a=math.pi*(i+.5)/n; q=rng.uniform(1.45,1.85); e=.085; P=[(r*1.12*math.cos(a-e),r*1.12*math.sin(a-e)),(r*q*math.cos(a+rng.normal(0,.03)),r*q*math.sin(a)),(r*1.12*math.cos(a+e),r*1.12*math.sin(a+e))]; d.polygon([((x+u)*PX,(TOP-y-v)*PY) for u,v in P],fill=hx(ray)+(250,))
    P=[((x+r*math.cos(a)*(1+.02*math.sin(5*a)))*PX,(TOP-y-r*math.sin(a))*PY) for a in np.linspace(0,math.pi,60)]; d.polygon(P,fill=hx(fill)+(250,)); stroke(d,P,.08*PX,hx(line)+(255,)); over(img,l)
def spots(img,rng,x0,x1,y0,y1,n,r,c):
    l=layer(); d=ImageDraw.Draw(l)
    for _ in range(n): x,y,q=rng.uniform(x0,x1),rng.uniform(y0,y1),r*rng.uniform(.6,1.4); d.ellipse([(x-q)*PX,(TOP-y-q)*PY,(x+q)*PX,(TOP-y+q)*PY],fill=hx(c)+(235,))
    over(img,l)
def one():
    """Paint over paint: four coats and more up to the sill, the last one only a few years old."""
    rng=np.random.default_rng(318); bare=concrete(rng,'#8D8A82'); T,B,R,Y,O,P,V,K,L='#3FB7C4','#2F55B0','#C8344A','#E0C32F','#E8E6DF','#DD6A35','#5B3F96','#1F1C26','#A9C844'
    a=layer()       # the oldest: rolled fields, all around
    for x,w,c,y1 in ((-.3,4.4,'#6F93A0',4.3),(3.9,5.1,'#B9793F',4.5),(8.7,4.8,'#4E7F8C',4.4),(13.2,4.6,'#A7463E',4.45),(17.5,4.4,'#8E9A58',4.2),(21.6,4.2,'#6B5A94',4.35)): field(a,rng,x,x+w,-.1,y1,c,.16)
    for _ in range(12): tag(a,rng,rng.uniform(.3,23),rng.uniform(2.6,4.2),rng.uniform(.6,1.2),[O,K,Y][rng.integers(0,3)],int(rng.integers(6,12)))
    old=worn(a,bare,rng,.40,.30); b=layer()       # second and third coat: pieces low down, panels above
    for x,y,w,h,f,l,k,hi in ((.2,2.3,4.2,1.7,Y,K,V,O),(5.0,2.35,4.3,1.8,'#E08AA0',R,O,O),(9.6,2.5,4.6,1.7,V,K,Y,'#A37BC0'),(14.6,2.3,4.4,1.8,B,O,R,'#7FC0D0'),(19.4,2.4,5.6,1.6,L,K,B,Y)): piece(b,rng,x,y,w,h,f,l,k,hi); drips(b,rng,x,x+w,y+.2,l,int(w*3))
    mid=worn(b,old,rng,.30,.14); c=layer()       # fourth: turquoise all round at the foot, a panel of cells, big blocks, a white dome
    field(c,rng,-.3,15.6,.0,2.25,T,.10); field(c,rng,15.3,25.7,.0,1.7,'#2FA3B6',.14)
    waves(c,rng,5.3,2.2,6.2,3,.82,(B,O,T),K); sun(c,rng,13.4,2.35,1.05,Y,R,K); field(c,rng,.6,4.4,2.35,3.9,V,.12); spots(c,rng,.8,4.2,2.5,3.8,34,.09,Y); waves(c,rng,16.2,1.75,4.4,2,.95,(R,Y,O),K); field(c,rng,20.9,24.6,1.8,3.7,O,.14); spots(c,rng,21.1,24.4,2.0,3.5,18,.17,B)
    for x,y,w,h,f,l,k,hi in ((.3,.30,4.5,1.75,O,K,R,'#9FD6DE'),(5.3,.32,5.6,1.85,R,K,'#5B2A46','#EF7F8E'),(11.3,.30,4.0,1.8,Y,B,O,'#F1E48C'),(15.5,.25,4.6,1.55,'#E08AA0',V,O,O),(20.4,.28,4.6,1.5,B,O,K,'#6FA5E0')): piece(c,rng,x,y,w,h,f,l,k,hi); drips(c,rng,x,x+w,y+.25,l,int(w*3))
    spots(c,rng,5.4,10.9,.35,2.15,70,.035,O); drips(c,rng,0,15.5,2.2,T,24); drips(c,rng,5.4,11.4,2.4,B,14); drips(c,rng,20.9,24.6,1.95,O,8)
    for _ in range(16): tag(c,rng,rng.uniform(.2,23.6),[rng.uniform(.25,.6),rng.uniform(1.9,2.6),rng.uniform(3.7,4.4)][rng.integers(0,3)],rng.uniform(.45,.9),[K,V,O,R][rng.integers(0,4)],int(rng.integers(5,10)))
    return weather(worn(c,mid,rng,.20,.06),rng)
def two():
    rng=np.random.default_rng(313); bare=concrete(rng,'#8D8A82'); a=layer(); d=ImageDraw.Draw(a); G,R,A,O,K='#BFD2A8','#8E2F2E','#6FC0CB','#E8E6DF','#2D2B2C'
    field(a,rng,-.3,25.8,2.2,4.55,G,.06); field(a,rng,-.3,25.8,.0,2.12,'#8FB0AB',.05)
    # The red line was drawn by hand: it sags, and it has been painted over or has gone in several places.
    gone=[(3.1,4.3),(8.9,9.6),(13.4,15.0),(20.6,21.5)]; xs=np.linspace(0,LONG,900); low=2.22+.05*np.sin(xs*.9)+.03*np.sin(xs*2.7+1); l=layer(); q=ImageDraw.Draw(l)
    for i in range(len(xs)-1):
        if any(p<xs[i]<u for p,u in gone): continue
        h=.115+.03*math.sin(i*.13)+.008*math.sin(i*.41); q.polygon([(xs[i]*PX,(TOP-low[i]-h)*PY),(xs[i+1]*PX+1,(TOP-low[i+1]-h)*PY),(xs[i+1]*PX+1,(TOP-low[i+1]+h)*PY),(xs[i]*PX,(TOP-low[i]+h)*PY)],fill=hx(R)+(255,))
    over(a,l); drips(a,rng,0,LONG,2.15,R,40)
    for i in range(9): parasol(a,rng,1.5+i*2.8+rng.normal(0,.25),3.86+.16*math.sin(i*1.9)+rng.normal(0,.05),rng.uniform(.80,1.10),rng.normal(0,.14))       # 1.6 to 2.2 m across
    d=ImageDraw.Draw(a)
    for _ in range(90): x,y=rng.uniform(0,LONG),rng.uniform(2.5,4.5); d.line([(x*PX,(TOP-y)*PY),((x-.03)*PX,(TOP-y+.15)*PY)],fill=(240,240,232,150),width=3)
    old=worn(a,bare,rng,.40,.10); b=layer()
    for x,y,w,h,f,l,k,hi in ((.15,.2,4.6,1.65,O,K,'#C43A34',A),(5.0,.25,4.7,1.75,'#C43A34',O,K,'#E8A08E'),(9.9,.15,4.6,1.8,A,K,O,'#D9F0F0'),(14.8,.25,4.5,1.6,K,A,'#C43A34','#6A6467'),(19.6,.3,2.3,1.5,A,'#C43A34',O,O),(23.3,.25,1.9,1.4,O,K,A,'#C43A34')): piece(b,rng,x,y,w,h,f,l,k,hi); drips(b,rng,x,x+w,y+.2,l,int(w*3))
    for _ in range(12): tag(b,rng,rng.uniform(.3,23),rng.uniform(2.3,3.6),rng.uniform(.5,1.0),[K,'#C43A34',O,'#3FB7C4'][rng.integers(0,4)],int(rng.integers(5,10)))
    return weather(worn(b,old,rng,.34,.08),rng)
if __name__=='__main__':
    os.makedirs(OUT,exist_ok=True); im=Image.fromarray(np.clip(np.concatenate([one(),two()]),0,255).astype(np.uint8)); im=im.resize((2048,1024),Image.LANCZOS); im.save(OUT+'/mural.webp',quality=64,method=6); im.resize((1024,512),Image.LANCZOS).save(OUT+'/mural-s.webp',quality=60,method=6); print({f:os.path.getsize(OUT+'/'+f) for f in ('mural.webp','mural-s.webp')})
