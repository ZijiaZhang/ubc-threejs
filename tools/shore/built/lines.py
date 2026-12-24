"""The course of every stair of the shore: a smooth centre line, a walking profile and the place of each riser.

    python tools/shore/built/lines.py      writes S/shore/d/stairs.json (for the builder) and S/shore/d/stair-ground.json (for package a)

Source: line_xyz and lines of the two beach.json studies (park trail data on our survey). The survey line is noisy, so the course is smoothed by
about a metre, the profile by about two, and no part is steeper than two risers per tread allow."""
import json,os
import numpy as np
S=os.environ.get('SHORE') or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','..','..'))      # the folder beside the working copy
E=S+'/../edge/beach'
base=np.load(E+'/ground/S-all.npz')['S']         # the study's surface: the stairs do not follow their own trench
def ground(x,z,H=base):
    u=np.clip(np.asarray(x,float)+1280,0,H.shape[1]-1.001); v=np.clip(np.asarray(z,float)+1536,0,H.shape[0]-1.001); i=u.astype(int); j=v.astype(int); s,t=u-i,v-j
    return H[j,i]*(1-s)*(1-t)+H[j,i+1]*s*(1-t)+H[j+1,i]*(1-s)*t+H[j+1,i+1]*s*t
W=json.load(open(E+'/west/beach.json',encoding='utf8')); N=json.load(open(E+'/north/beach.json',encoding='utf8'))
west={b['id']:b for b in W['built']}; north={b['name']:b for b in N['built']}
STEP=.25
def blur(v,sigma):
    k=int(4*sigma/STEP); g=np.exp(-.5*(np.arange(-k,k+1)*STEP/sigma)**2); g/=g.sum()
    pad=np.r_[2*v[0]-v[k:0:-1],v,2*v[-1]-v[-2:-k-2:-1]]      # mirrored through the ends: they stay where they are
    return np.convolve(pad,g,'valid')
def resample(p):
    d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p[:,:2],axis=0),axis=1))]; n=max(2,int(round(d[-1]/STEP))+1); s=np.linspace(0,d[-1],n)
    return s,np.stack([np.interp(s,d,p[:,k]) for k in range(p.shape[1])],1)
def down(y):
    """Nearest profile that never rises (pool adjacent violators)."""
    v=[];w=[]
    for q in y:
        v.append(q);w.append(1)
        while len(v)>1 and v[-2]<v[-1]:
            a=(v[-2]*w[-2]+v[-1]*w[-1])/(w[-2]+w[-1]); w[-2:]=[w[-2]+w[-1]]; v[-2:]=[a]
    return np.repeat(v,w)
def ease(y,top):
    """Slope at most top: a few hundred passes that share the excess between neighbours."""
    y=y.copy(); m=top*STEP
    for _ in range(4000):
        d=np.diff(y); e=np.clip(np.abs(d)-m,0,None)*np.sign(d)
        if np.abs(e).max()<1e-4: break
        q=np.zeros(len(y)); q[:-1]+=e*.45; q[1:]-=e*.45; q[0]=q[-1]=0; y+=q
    return y
def course(xz,y=None,sxz=.9,sy=1.6,top=.52,falling=False,half=1.,riser=.15,from_=.13):
    p=np.asarray(xz,float); s,q=resample(np.c_[p,np.zeros(len(p)) if y is None else np.asarray(y,float)])
    x,z=blur(q[:,0],sxz),blur(q[:,1],sxz); s,q=resample(np.c_[x,z,q[:,2]]); x,z=q[:,0],q[:,1]
    g=ground(x,z); h=g if y is None else .5*(q[:,2]+g)
    h=blur(h,sy)
    if falling: h=down(h); h=blur(h,.8); h=down(h)
    h=ease(h,top); h=blur(h,.6)
    # Risers wherever the profile falls (or rises) by one step inside a stretch steeper than from_.
    slope=blur(np.gradient(h,STEP),1.2); steep=np.abs(slope)>from_
    # close small gaps, drop lonely bits
    def runs(m):
        e=np.flatnonzero(np.diff(np.r_[0,m.astype(int),0])); return e.reshape(-1,2)
    for a,b in runs(~steep):
        if (b-a)*STEP<1.6 and a>0 and b<len(steep): steep[a:b]=True
    for a,b in runs(steep):
        if (b-a)*STEP<2.: steep[a:b]=False
    flights=[]
    for a,b in runs(steep):
        b=min(b,len(h)-1); rise=h[b]-h[a]; n=max(1,int(round(abs(rise)/riser))); r=rise/n
        k=h[a]+r*(np.arange(n)+.5); seq=h[a:b+1] if rise>0 else -h[a:b+1]; seq=np.maximum.accumulate(seq+np.arange(len(seq))*1e-7)
        at=np.interp(k if rise>0 else -k,seq,s[a:b+1])
        # neighbours at least .27 m apart
        for _ in range(200):
            d=np.diff(at); e=np.clip(.27-d,0,None)
            if not len(d) or e.max()<1e-4: break
            at[:-1]-=e*.3; at[1:]+=e*.3
        at=np.clip(at,s[a],s[b])
        flights.append(dict(a=float(s[a]),b=float(s[b]),y0=float(h[a]),riser=float(r),at=at.round(3).tolist()))
        h[a:b+1]=np.interp(s[a:b+1],np.r_[s[a],at,s[b]],np.r_[h[a],h[a]+r*(np.arange(n)+.5),h[b]])      # what one walks on
    return dict(s=s,x=x,z=z,y=h,half=half,flights=flights)
def tread(c,s):
    """Height of the step surface at arc length s (level treads)."""
    y=np.interp(s,c['s'],c['y'])
    for f in c['flights']:
        m=(s>=f['a'])&(s<=f['b']); y=np.where(m,f['y0']+f['riser']*np.searchsorted(f['at'],s),y)
    return y
def all_courses():
    out={}
    l=np.array(west['trail6_stairs']['line_xyz'],float)
    out['trail6']=course(l[:,[0,2]],l[:,1],falling=True,half=1.)
    l=np.array(west['trail7']['line_xyz'],float); out['trail7']=course(l[:,[0,2]],l[:,1],half=.75,riser=.18)
    a=north['Trail 3']['line']; l=np.array(a[1][:-1]+a[0],float); out['trail3']=course(l,half=.9,riser=.18)
    l=np.array(north['Trail 4']['line'][0],float); out['trail4']=course(l,half=.8,top=.56,riser=.18)
    l=np.array([[862.7,-1410.1],[860.6,-1418.2],[858.6,-1425.6],[856.6,-1433.2]]); out['acadia']=course(l,half=.9,top=.5,sxz=.5,sy=1.,falling=True,riser=.17)
    return out
if __name__=='__main__':
    C=all_courses(); far={}; near={}
    for n,c in C.items():
        steps=sum(len(f['at']) for f in c['flights']); g=ground(c['x'],c['z']); d=c['y']-g; sl=np.abs(np.diff(c['y']))/STEP
        print(f"{n:8s} {c['s'][-1]:6.1f} m, y {c['y'][0]:.1f} to {c['y'][-1]:.1f}, {len(c['flights'])} flights, {steps} steps, steepest {sl.max():.2f}, off the survey p95 {np.percentile(abs(d),95):.2f} max {abs(d).max():.2f}")
        near[n]=dict(half=c['half'],s=c['s'].round(3).tolist(),x=c['x'].round(3).tolist(),y=c['y'].round(3).tolist(),z=c['z'].round(3).tolist(),flights=c['flights'])
        # Ground: under the inner corners of the steps, 6 cm deeper; on plain stretches the walking height itself.
        s=np.arange(0,c['s'][-1]+.01,.5); y=np.interp(s,c['s'],c['y']); t=tread(c,s); on=np.zeros(len(s),bool)
        for f in c['flights']: on|=(s>f['a']-.3)&(s<f['b']+.3)
        low=np.where(on,y-.075-.12,y)
        far[n]=dict(half=c['half']+.35,points=np.c_[np.interp(s,c['s'],c['x']),low,np.interp(s,c['s'],c['z'])].round(3).tolist(),steps=on.astype(int).tolist())
    json.dump(near,open(S+'/d/stairs.json','w')); json.dump(far,open(S+'/d/stair-ground.json','w'))
