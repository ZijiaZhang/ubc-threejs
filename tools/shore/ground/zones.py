"""Zone weights and borders of the shore on 1 m nodes -> A/zones.npz. Everything is wobbled: nothing out here has a straight edge.
forest cobble clay litter earth  u1  weights (ramps of 1 to 3 m, the shader thresholds them with its own noise)
sdA sdG sd5 sdL                     f4  signed distance (+ inside) to asphalt, gravel paths, mown lawn, rough grass; they split triangles into kinds 15, 10, 5, 2"""
from surface import *
def seg(P_,a,b): d=b-a; t=np.clip(((P_-a)@d)/max(1e-9,d@d),0,1); return np.hypot(*(P_-a-t[:,None]*d).T)
def sd_poly(polys,reach=8.):
    out=np.full((H,W),-99.,'f4')
    for q in polys:
        q=np.array([(p[0],p[-1]) for p in q],'f8'); lo=np.floor(q.min(0)-reach).astype(int); hi=np.ceil(q.max(0)+reach).astype(int); x,z=np.meshgrid(np.arange(lo[0],hi[0]+1),np.arange(lo[1],hi[1]+1)); p=np.c_[x.ravel(),z.ravel()].astype('f8')
        d=np.min([seg(p,q[i],q[(i+1)%len(q)]) for i in range(len(q))],0); from cdt import inside as ins_; e=np.c_[np.arange(len(q)),(np.arange(len(q))+1)%len(q)]; d=np.where(ins_(q,e,p+1e-6),d,-d); i=(z.ravel()-Z0,x.ravel()-X0); out[i]=np.maximum(out[i],d)
    return out
def sd_line(lines,reach=8.):
    out=np.full((H,W),-99.,'f4')
    for l,w in lines:
        q=every(np.array(l,'f8')[:,[0,-1]],.5); r,d,j=near(q,w/2+reach); out[r]=np.maximum(out[r],w/2-d)
    return out
def build():
    d,Hh=load(); S,ins,sea,rough,bare=d['S'],d['ins'],d['sea'],d['rough'],d['bare']; o=np.load(STUDY/'old.npz')
    n3,n8,n25=[noise((H,W),s,k,2) for s,k in((3.,51),(8.,52),(25.,53))]; log('noise')
    # ---- what lies where on the beach
    kind_of=lambda k:1. if 'cobble' in k or 'revetment' in k or 'boulder' in k else .72 if 'shingle' in k else .34 if 'gravel' in k else 0.
    beach=np.zeros((H,W),bool); cob=np.full((H,W),-1.,'f4'); 
    for i,z in enumerate(L.NZ):
        if i in(39,) or 40<=i<=56: continue
        m=mask([z['poly']]); w=1. if 'revetment' in z['name'] else .42 if i==38 else .36 if 'cobble' in z['name'] and z['kind'].startswith('loose sand') else kind_of(z['kind']); cob[m]=np.maximum(cob[m],w) if i!=38 else np.where(cob[m]<0,w,cob[m]); beach|=m
    for z in L.WEST['zones']:
        q=z.get('polygon') or z.get('poly')
        if not q: continue
        m=mask([q]); a=z['id']
        if a in('sand_dry','beach_face','low_tide_flat','cobble_step','cobble_band_north','spit_mud','tidal_flat_river','sand_court','oasis_sand','pocket_shore'): beach|=m
        if a in('cobble_step','cobble_band_north'): cob[m]=1.
        elif a=='pocket_shore': cob[m]=.45
        else: cob[m]=np.maximum(cob[m],0)
    # shingle from the logs to the water all along Tower Beach, below the Museum and below Cecil Green
    shing=mask([L.NZ[i]['poly'] for i in range(6,14)])|mask([L.NZ[38]['poly']])&((np.arange(W)[None]+X0)>-640)&((np.arange(W)[None]+X0)<405)&(np.arange(H)[:,None]+Z0<-380)&(S>-.75); shing=smooth((nd.gaussian_filter(nd.binary_closing(shing,iterations=3).astype('f4'),2.2)-.2)/.6)
    have=cob>=0; far,(j,i)=nd.distance_transform_edt(~have,return_indices=True); cob=np.where(have,cob,cob[j,i]*np.exp(-far/40)); cob=nd.gaussian_filter(cob,2.3); log('beach')
    stones=np.concatenate([every(np.array(b['line'])[:,[0,-1]]) for b in L.NORTH['built'] if b.get('type')=='rubble groyne']); r,dd,_=near(stones,9); cob[r]=np.maximum(cob[r],1-smooth((dd-4.5)/3))
    bw=np.array(L.WEST['breakwater'].get('centreline') or L.WEST['breakwater'].get('line')); r,dd,_=near(every(bw[:,[0,-1]] if bw.shape[1]!=3 else bw[:,[0,2]] if abs(bw[:,1]).max()<20 else bw[:,:2]),13); cob[r]=np.maximum(cob[r],1-smooth((dd-6)/3.5))
    cobble=np.clip(cob*(1+.22*n8)+.10*n3*(cob>.03)+.16*smooth((n25-.9)/.8)*(~sea),0,1)
    # sand shows there only in narrow streaks along the shore, above the common high water
    run=smooth((S-2.15-.12*n8)/.3)*smooth((np.sin(2*math.pi*(S/.52)+1.3*n25+.5*n8)-.62)/.3)*smooth((n25+.35)/.6); even=.955+.025*n8+.02*n3+.015*n25; cobble=np.clip(cobble*(1-shing)+shing*(even*(1-run)+.30*run),0,1)
    # winter logs of the west beach: gravel has gathered between them
    q=smooth((S-2.25)/.3)*(1-smooth((S-3.4)/.5))*smooth((np.arange(H)[:,None]+Z0-440)/25)*(1-smooth((np.arange(H)[:,None]+Z0-625)/25))*(np.arange(W)[None]+X0<-530); cobble=np.maximum(cobble,q*np.clip(.42+.22*n8+.16*n3,0,.8))
    # the studied beach ends at x 2262, the page goes on for 40 m: the same sand up to the edge, no leaf floor
    c_=np.kron(np.load(SHORE/'e/crowns.npz')['can'],np.ones((2,2),bool)); c_=np.pad(c_,((0,H-c_.shape[0]),(0,W-c_.shape[1])),mode='edge'); on_=((np.arange(W)[None]+X0)>2246)&(np.arange(H)[:,None]+Z0<-1100); beach|=on_&(S<3.55+.25*n8)&(S>.5)&~nd.binary_dilation(c_,iterations=1)
    # slits between two studied areas are sand as well: what is low, narrow and under no crown
    nb=~(beach|sea|(S<1.5)); e_=nd.distance_transform_edt(nb); core=nd.distance_transform_edt(~(e_>9))<=9.5; wide_=(np.abs(np.arange(W)[None]+X0+640)<45)&(np.abs(np.arange(H)[:,None]+Z0-735)<40); thin=nb&(~core|wide_&(S<2.6))&(S<3.9)&~nd.binary_dilation(c_,iterations=1); print('slits closed m2',int(thin.sum())); beach|=thin
    wade=sea|(S<1.5); sb=signed(beach|wade); log('signed beach')
    # ---- grounds behind the beach at Spanish Banks and Acadia
    A=sd_poly(L.nz(52,53,54,55,56)); road=np.isin(o['k'],(11,))&(o['paint']==0); tr=o['t'][road]; rm=np.isfinite(drape(tr)); rd=nd.distance_transform_edt(~rm)
    rr=np.argwhere(rm&(np.arange(H)[:,None]<500)); T_=cKDTree(rr[:,::-1]+[X0,Z0]); ent=[]
    for p in L.nz(52,53,54,55,56):                      # each car park has a mouth to the road near both ends
        q=np.array(p); q=q[:,[0,-1]]; cx=q[:,0]
        for x in(cx.min()+6,cx.max()-6):
            s=q[np.abs(cx-x).argsort()[:3]]; a=s[s[:,1].argmax()]; b=(rr[T_.query([x,a[1]])[1]][::-1]+[X0,Z0]); u=(b-[x,a[1]-3]); 
            if np.hypot(*u)<26: ent.append(([[x,a[1]-4],[x+u[0]*1.2,a[1]-3+u[1]*1.2]],7.))
    A=np.maximum(A,sd_line(ent)); A+=.16*n3+.10*n8
    if 'old_marine_drive' in L.wb: A=np.maximum(A,sd_line([(L.wb['old_marine_drive']['line'],5.)])+.35*n3+.25*n8)
    dbl=np.array(L.nb('Spanish Banks double path')['line'],'f8'); west=np.array(L.nb('Spanish Banks path, west part')['line'],'f8'); q=every(dbl,1.); t=np.gradient(q,axis=0); t/=np.hypot(*t.T)[:,None]; nn=np.c_[-t[:,1],t[:,0]]; two=q[:,0]<2030; seg_=q[two]; two_=nn[two]
    lanes=[(seg_+two_*2.25,3.),(seg_-two_*2.25,3.),(q[~two],5.),(west,5.),]
    G=np.maximum(sd_line(lanes),sd_poly(L.nz(51))); G+=.13*n3+.34*n8
    # the picnic path at Acadia starts at the car park; it and the yard at the top of Trail 6 are trodden grit with a loose edge, no gravel with a border
    ac=np.array(L.nb('Acadia picnic path')['line'],'f8')[:,[0,-1]]; ac=np.r_[[[891.,-1398.2],[882.,-1402.6]],ac]; way=smooth((sd_line([(ac,2.2)])+.18*n3+.22*n8+.6)/1.1)
    (mx,mz),(ux,uz),hl,hd_=L.YARD; vx,vz=np.arange(W)[None]+X0-mx,np.arange(H)[:,None]+Z0-mz; du,dv=np.abs(vx*ux+vz*uz)-hl+2.4,np.abs(-vx*uz+vz*ux)-hd_+2.4; Y_=2.4-np.hypot(np.maximum(du,0),np.maximum(dv,0))+np.minimum(np.maximum(du,dv),0)*-1*(np.maximum(du,dv)<0); way=np.maximum(way,np.where((np.abs(vx)<30)&(np.abs(vz)<30),smooth((Y_+.35*n8+.25*n3+.7)/1.5),0)); put(way=way.astype('f4'))
    # small islands that the ragged borders leave inside gravel are gravel too
    lab,k_=nd.label(~((G>0)|(A>0))); size_=np.bincount(lab.ravel()); size_[0]=0; isle=((size_<45)&(size_>0))[lab]; G=np.where(nd.binary_dilation(isle,iterations=1)&(A<=0),np.maximum(G,.6),G); print('islands in the gravel filled',int(((size_<45)&(size_>0)).sum()),'m2',int(isle.sum()))
    # lawn: from the path to the road, with the mapped lawns; a verge along the road everywhere
    path=np.r_[west,dbl]; path=path[np.argsort(path[:,0])]; xx=np.arange(W)+X0; pz=np.interp(xx,path[:,0],path[:,1]); zz=np.arange(H)[:,None]+Z0; band=(xx>1296)&(xx<2262)&(zz>pz)&(zz<-1140)&(rd<150)&(nd.distance_transform_edt(~rm)>0)
    north=np.zeros((H,W),bool); lab,_=nd.label(~rm[:460]); north[:460]=lab==lab[0,W//2+800]       # sea side of the road
    verge=north&(rd<4.6+1.2*n25)&(((xx>1222)&(xx<2262))|((xx>668)&(xx<1012)))
    # between the path and the sand there is rough grass where no trees stand, not the leaf floor of a wood
    can=np.kron(np.load(SHORE/'e/crowns.npz')['can'],np.ones((2,2),bool)); can=np.pad(can,((0,H-can.shape[0]),(0,W-can.shape[1])),mode='edge'); wood=nd.binary_dilation(can,iterations=2)
    open_=north&~wood&~(beach|wade)&(((xx>1222)&(xx<2262))|((xx>668)&(xx<1012)))&(S>2.4); open_=nd.binary_opening(open_,iterations=2)
    lawn=(band&north)|verge|open_|mask(L.nz(45,46,47,49,50)); was_=lawn.sum(); over=lawn&beach; lab,k_=nd.label(over); size_=np.bincount(lab.ravel()); size_[0]=0; over=(size_<900)[lab]&over; lawn&=~over; print('lawn on the beach m2',int((size_).sum()),'taken off',int(over.sum()),'largest',np.sort(size_)[-6:])
    Lw=np.where(nd.binary_dilation(lawn,iterations=9),signed(lawn),-99).astype('f4')+.55*n3+.45*n8
    M=sd_poly(L.nz(48))+.6*n3+.6*n8; log('grounds')
    # nested, so that a border inside a wider one is not cut twice
    G=np.maximum(G,A); F5=signed(mask(L.nz(45,46,47,49,50))).astype('f4'); F5=np.where(F5>-9,F5+.4*n3+.7*n8,-99)
    # mown grass nearly everywhere; it stays rough in a band beside paths, car parks and the road
    inner=np.minimum(np.where(Lw>-9,Lw,-99)-1.6,np.minimum(-G-1.3-.6*n8,rd-4.2-1.2*n25)); F5=np.maximum(np.maximum(F5,np.where(inner>-9,inner,-99)),G); Lw=np.maximum(Lw,F5); Lw=np.maximum(Lw,M); M=np.maximum(M,Lw)
    # the creek: no path, no lawn in it; rough grass hangs over the lip
    creek=np.asarray(d['creek']); lip=signed(creek>.09); in_=lip>-6; A=np.where(in_,np.minimum(A,-lip-1.2),A); G=np.where(in_,np.minimum(G,-lip-.9),G); F5=np.where(in_,np.minimum(F5,-lip-1.9+.6*n8),F5); Lw=np.where(in_,np.minimum(Lw,-lip+.5+.45*n3+.3*n8),Lw); ck=smooth((creek-.10)/.35)
    # ---- weights
    sf=-sb+1.1*n8+.5*n3; sf=np.where(ck>.02,sf*(1-ck)-3*ck,sf); forest=smooth((sf+1.7)/4.4)*(~sea)
    for a,w in(('dune_grass',.28),('marsh',.72),('reeds_river',.66),('reeds_oasis_south',.66),('reeds_strip',.66)):
        m=smooth(((signed(mask([L.wz[a]['polygon']])) if 'polygon' in L.wz[a] else sd_line([(L.wz[a]['line'],8.)]))+.8*n3+1)/2.5); forest=forest*(1-m)+w*m
    g=np.hypot(*np.gradient(nd.gaussian_filter(S,1.2))); cl=smooth((nd.gaussian_filter(can.astype('f4'),2.5)-.35)/.4); wild=(.75-.35*cl)*smooth((g-1.0-.35*cl+.16*n8+.10*n3)/.35)*forest; clay=np.maximum(np.clip(rough*(1.12+.16*n3),0,1)*np.where(bare>.5,1.,.9+.35*n8),wild)
    clay=np.where(sea,0,np.clip(np.where(bare>.6,np.maximum(clay,.94),clay),0,1)); clay*=smooth((S-1.8)/1.6); whole=forest; forest=forest*(1-np.clip(clay*1.15,0,1))
    # under closed crowns a steep face is brown soil and roots, not pale clay; pale is only what lies open
    was=(clay>.45)&(cl>.5); clay=np.where(bare>.6,clay,np.minimum(clay,1-.6*cl)); soil=cl*smooth((g-.85+.16*n8+.10*n3)/.4)*(forest>.2)*(bare<.6); print('clay under crowns ha',was.sum()/1e4,'now',((clay>.45)&(cl>.5)).sum()/1e4)
    # and what shows between the leaves there is soil, never sand: the cover stays whole until the clay really takes over
    forest=np.maximum(forest,whole*cl*(1-smooth((clay-.5)/.3)))
    # the big slide north of the breakwater: bare to y 43, bushes only on the terrace at y 18 to 24 (e plants the same band), loose sand at the foot
    xx_=np.arange(W)[None]+X0; zz_=np.arange(H)[:,None]+Z0; box=(xx_<-694)&(xx_>-775)&(zz_>62)&(zz_<206); slide=smooth((signed(box&(S<43)&~sea)+1.5*n8)/5); ledge=smooth((S-17+.9*n3)/1.5)*smooth((25-S+.9*n3)/1.5)
    chg,face_,fan_,tong=(np.asarray(d[n]) for n in('schange','sface','sfan','stongue'))
    green=ledge*smooth((.55*n8+.45*n3+.55)/.7)*(1-chg); loose=1-smooth((S-2.6-1.2*n8)/4.2)
    # between the fans of loose sand lie tongues of old slope with grass and low bushes, and here and there a tuft hangs on a ledge
    tg=smooth((tong*1.25-.47+.30*n8+.18*n3+.10*n25)/.45)*smooth((S-3.6-1.5*n8-.5*n3)/1.4)*smooth((tong-.05)/.3); tuft=.5*chg*face_*smooth((S-22)/4)*smooth((n3*.9+.2*n8-1.95)/.4); green=np.maximum(green,np.maximum(tg*chg,tuft)); np.savez(A_/'slide-mask.npz',x0=-775,z0=48,tongue=np.rint(255*(tg*chg)[48-Z0:216-Z0,-775-X0:-680-X0]).astype('u1'),fan=np.rint(255*fan_[48-Z0:216-Z0,-775-X0:-680-X0]).astype('u1'),face=np.rint(255*face_[48-Z0:216-Z0,-775-X0:-680-X0]).astype('u1')); m=(chg>.5)&(S>3)&(S<16); print('tongues: share of the ground between y 3 and 16',round(float((tg[m]>.5).mean()),2))
    loose=loose*(1-chg)+chg*np.maximum(loose,.75*fan_); slide=np.maximum(slide,chg*smooth((S-2.)/1.5)*(~sea))
    forest=forest*(1-slide)+slide*np.clip(green,0,1)*np.where(chg>.5,.66+.10*n8,.92); clay=clay*(1-slide)+slide*np.clip(1-1.1*green,0,1)*(1-.72*loose)*smooth((S-1.6)/1.2); clay=np.where(chg>.02,clay*(1-chg)+chg*np.clip(np.maximum(clay*(.5+.5*face_),.97*face_*(1-tuft)),0,1),clay); cobble=cobble*(1-slide*smooth((S-2.3-.5*n8)/1.4))
    # the creek: stones on the bed and up its banks, pale soil where the bank is steep, sand towards the mouth
    zc=np.arange(H)[:,None]+Z0; up_=smooth((creek-.5)/.7); cs=np.clip(.80+.14*n3+.08*n8,0,1)*smooth((-zc-1286)/2)*(1-.35*smooth((-zc-1338)/8)); clay=clay*(1-ck)+ck*np.clip(.34*(1-up_)+.10*n3,0,1); forest=forest*(1-ck); cobble=cobble*(1-ck)+ck*cs*(.45+.55*up_)
    # sand lies among the blocks at the landward end of the breakwater and on the beach half of the groynes, not leaves
    bl=every(bw[:,[0,-1]] if bw.shape[1]!=3 else bw[:,[0,2]] if abs(bw[:,1]).max()<20 else bw[:,:2]); bl=bl[(bl[:,1]>690)&(bl[:,1]<812)]
    for l_,w_,top in((bl,14.,5.2),(stones,8.,4.4)):
        r,dd,_=near(l_,w_+6); q=(1-smooth((dd-w_+3-1.6*n8[r])/4.))*(1-smooth((S[r]-top-.4*n8[r])/1.4)); forest[r]*=1-q; clay[r]*=1-q; sf[r]=np.minimum(sf[r],sf[r]*(1-q)-3*q); print('sand among blocks',len(l_),'m2',int((q>.5).sum()),'S there',np.percentile(S[r][q>.5],[5,50,95]).round(1) if (q>.5).any() else '')
    # the low steep bank behind the beach is soil, roots and leaves with sand showing in places, no wall of beach stones
    bank=smooth((g-.50)/.28)*smooth((S-2.5-.3*n8)/.8)*(1-slide)*(1-smooth((bare-.3)/.3))*(~sea)*(1-ck); leafy=bank*smooth((.62*n8+.38*n3+.95)/.75); print('bank m2',int((bank>.5).sum()),'of it leafy',int((leafy>.5).sum()))
    forest=np.maximum(forest,leafy*.96*(1-np.clip(clay*1.15,0,1))); clay=np.maximum(clay,(bank-leafy)*.62*(clay<.5)); cobble=cobble*(1-.94*bank); soil=np.maximum(soil,.7*leafy)
    h=S+.13*n8+.05*n3; line=lambda y,w:np.exp(-((h-y)/w)**2); sand=(~sea)*(1-forest)*(1-clay)
    wrack=sand*np.clip((.95*line(1.55,.10)+.75*line(2.05,.13)+.40*line(1.15,.07))*(.75+.45*n25),0,1); back=sand*smooth((sf+7)/6)*.55*np.clip(.8+.5*n8,0,1.3)
    litter=np.clip(np.maximum.reduce([wrack,back,forest*(.62+.24*n8+.12*n3),clay*.18*np.clip(n8,0,1)]),0,1); bottom=sea*np.clip(.30+.5*n25,0,1)*np.clip(cobble*1.4,0,1); litter=np.where(sea,bottom,litter)
    earth=np.clip(.10+.14*n8+(.72+.22*n3)*smooth((1.5-np.abs(G))/1.5)*(G<0)+.6*smooth((1.3-np.abs(A))/1.3)*(A<0)+.75*smooth((1.7-rd)/1.5),0,.85)
    earth=np.maximum(earth,np.clip(.78*soil*(1+.25*n3),0,.9))
    tb=[b['pos'] for b in L.NORTH['built'] if b.get('type') in('picnic table','bench')]; r,dd,_=near(np.array(tb)[:,[0,2]],3.5); earth[r]=np.maximum(earth[r],.8*(1-smooth((dd-1.2)/2.)))
    # where the old ground beside the strip is rough grass, my floor starts as the same grass and turns to earth and leaves within some metres
    pk=np.zeros(len(o['t']),bool); pk[np.load(A_/'sel.npz')['face']]=True; g_=np.flatnonzero(~pk&np.isin(o['k'],(0,2,3,4,5,7,8))&(o['paint']==0)); dg=nd.distance_transform_edt(~np.isfinite(drape(o['t'][g_])))
    F=np.where((forest>.25)|(clay>.3)&(S>8),5.2-dg+(2.6*n25+1.5*n8+.4*n3)*smooth((np.asarray(d['dl'])-.5)/4),-99.); F=np.where(S>4,F,-99.); belt=smooth((dg-1.+1.3*n8)/3.6)*(dg<30)*(Lw<.5)*forest; Lw=np.maximum(Lw,F)
    earth=np.maximum(earth,np.clip(belt*1.1,0,1))
    # paths that nobody planned: from the car parks straight to the beach
    for x in(1510,1560,1600,1790,1850,1895,2060,2115,2190):
        z0_=np.interp(x,path[:,0],path[:,1]); r_=rr[np.abs(rr[:,1]+X0-x)<2]; z1_=r_[:,0].min()+Z0-9 if len(r_) else z0_+30; l=every(np.array([[x-4,z0_],[x+2,(z0_+z1_)/2+3],[x+3,z1_]]),.5); r,dd,_=near(l,2.6); earth[r]=np.maximum(earth[r],.62*(1-smooth((dd-.3)/1.3)))
    # lawn that ends at the wood ends in soil, not on a line; the shader paints bare places under closed crowns as soil, by a path as its grit
    far=smooth((-G-1.)/1.5)*smooth((-A-1.)/1.5); turf=np.maximum(F5,Lw); rim=smooth((turf+4)/1.5)*smooth((2.3+.45*n3+.25*n8-turf)/1.2)
    wood=far*np.maximum(cl,forest*smooth((3.6-turf)/1.2)); earth=np.maximum(earth,.97*rim*far); earth=np.maximum(earth,.97*smooth((.95+.28*n3+.15*n8+G)/.6))
    u=lambda q:np.rint(255*np.clip(q,0,1)).astype('u1'); put(wood=u(wood),forest=u(forest),cobble=u(cobble),clay=u(clay),litter=u(litter),earth=u(earth),soil=u(soil*(1+.3*n3)*(.75+.35*n8)*(forest>.3)),sdA=A.astype('f4'),sdG=G.astype('f4'),sd5=F5.astype('f4'),sdL=Lw.astype('f4'),dg=dg.astype('f4'),rd=rd.astype('f4')); log('saved')
if __name__=='__main__': build()
