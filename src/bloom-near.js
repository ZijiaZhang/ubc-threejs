// The flowers within a few metres of the eye as true shapes (strong computers only): bent petals, stamens, stalks, folded leaves, round twigs.
// `.blooms` holds, piece for piece, the same flowers as `.shoots`; the flat pictures were drawn from these shapes. So a flower pressed flat IS
// the flat form: towards `reach` every one is pressed into the plane of its picture, and there the two change place, shoot by shoot.
// The nearest shoots are drawn finely, the next coarsely, the last with two triangles to a petal, never more than MOST; `reach` shrinks where the crown is dense.
import * as T from 'three/webgpu'
import { attribute, cameraViewMatrix, cameraPosition, dFdx, dFdy, faceDirection, float, int, ivec2, mix, select, smoothstep, texture, textureLoad, time, uniform, varying, vec2, vec3, vec4, vertexIndex } from 'three/tsl'
import { airLight } from './tree-air.js'

export const MOST={full:550e3,coarse:450e3,plain:800e3,leaf:240e3,stick:220e3,spur:170e3}, FAR=5, FINE=1.7, MIDDLE=3.2      // triangles of each kind; metres
const SLIP=.03, spin=(q,v)=>v.add(q.xyz.cross(q.xyz.cross(v).add(v.mul(q.w))).mul(2))
const floats=(a,w,h)=>{const t=new T.DataTexture(a,w,h,T.RGBAFormat,T.FloatType);t.needsUpdate=true;return t}

// bits: the file. orders: for every kind of shoot, which piece of the file lies at which place of the page's own table (shootsOf in nitobe.js).
export function bloomNear({name,bits,sheet,orders,table,mine:isMine,extent,paler,much,tuftAt,petalOf,light:{Light,dye,lit,lift,skin,back,gain=1},ROWS=5}) {
  const long=new DataView(bits).getUint32(0,true), head=JSON.parse(new TextDecoder().decode(new Uint8Array(bits,4,long))), at=4+long, {quads,rows}=head
  const pieces=new Float32Array(bits,at+head.pieces,quads*rows*16), feet=new Float32Array(bits,at+head.foot,60)
  for (let r=0;r<rows;r++) orders[r].forEach((q,i)=>{const o=16*(r*quads+q);if (pieces[o+15]!==2) pieces[o+12]=i})      // light and dark from leaf to leaf hangs on that place
  const list=floats(pieces,4*quads,rows), foot=floats(new Float32Array([...feet,...Array(4).fill(0)]),16,1), classes=['flower','leaf','stick','spur'], of={}
  for (const c of classes) of[c]=Array.from({length:rows},(_,r)=>Array.from({length:quads},(_,q)=>q).filter(q=>pieces[16*(r*quads+q)+15]===classes.indexOf(c)))
  const reach=uniform(0), fine=uniform(0), middle=uniform(0), eye=uniform(new T.Vector3()), from=uniform(new T.Vector3()), group=new T.Group(), meshes={}
  group.name='Flowers at hand '+name
  for (const [what,part] of Object.entries(head.parts)) {
    const size=Math.floor(MOST[what]*3/part.corners), which=new Uint32Array(size), g=new T.InstancedBufferGeometry(), a=new T.InstancedBufferAttribute(which,1)
    a.gpuType=T.UnsignedIntType;a.setUsage(T.DynamicDrawUsage)
    g.setAttribute('position',new T.BufferAttribute(new Float32Array(3*part.points),3));g.setAttribute('which',a)
    g.setIndex(new T.BufferAttribute(new Uint16Array(bits.slice(at+part.index,at+part.index+2*part.corners)),1));g.instanceCount=0
    const shape=floats(new Float32Array(bits.slice(at+part.at,at+part.at+32*part.models*part.points)),2*part.points,part.models), m=new T.MeshLambertNodeMaterial({side:what==='stick'||what==='spur'?T.FrontSide:T.DoubleSide,alphaTest:what==='stick'||what==='spur'?0:.36})
    const flower=/^(full|coarse|plain)$/.test(what), stick=what==='stick'
    // the shoot, as in laidReady
    const word=attribute('which','uint'), slot=int(word.shiftRight(7)).mul(ROWS), piece=int(word.bitAnd(127)).mul(4), [A,B,C,E,F]=[0,1,2,3,4].map(k=>table.element(slot.add(k)).toVar())
    const whole=A.w.sub(.001).toVar(), kindSize=whole.sub(whole.div(256).floor().mul(256)).toVar(), kind=int(kindSize.div(8).floor()), size_=kindSize.sub(float(kind).mul(8)), base=A.xyz, turn=vec4(B.xyz,B.xyz.dot(B.xyz).oneMinus().max(0).sqrt()).toVar(), scale=vec3(F.w,F.z,F.w), big=size_.mul(F.w.mul(F.w).mul(F.z).pow(1/3)).toVar()
    const P=[0,1,2,3].map(k=>textureLoad(list,ivec2(piece.add(k),kind)).toVar()), gap=from.sub(base).length().toVar()
    const full=smoothstep(.72,.98,gap.div(reach.max(.01))).oneMinus().toVar(), limit=reach.sub(SLIP), split=fine.sub(SLIP), next=middle.sub(SLIP), there=gap.lessThan(limit).and(what==='full'?gap.lessThan(split):what==='coarse'?gap.greaterThanEqual(split).and(gap.lessThan(next)):what==='plain'?gap.greaterThanEqual(split.max(next)):true).and(tuftAt(base,F.x))
    const world=p=>base.add(spin(turn,p).mul(big)), way=v=>spin(turn,v).mul(scale).normalize(), v=int(vertexIndex).mul(2), model=stick?int(0):int(P[2].w), corner=textureLoad(shape,ivec2(v,model)).toVar(), second=textureLoad(shape,ivec2(v.add(1),model)).toVar()
    const flag=second.w.div(2).floor().toVar(), ao=varying(second.w.sub(flag.mul(2)))
    let place, normal, st=vec2(corner.w.mod(4096).div(4095),corner.w.div(4096).floor().div(4095)), run=null
    const round=(q,tangent,r,angle)=>{      // a tube whose seam looks away from nobody: its cross-section lies as the eye looks
      const c=world(q).toVar(), t=way(tangent).toVar(), side=t.cross(eye.sub(c)).normalize().toVar(), up=side.cross(t), o=side.mul(angle.cos()).add(up.mul(angle.sin()));return [c.add(o.mul(r).mul(big)),o]
    }
    if (stick) {
      const t=corner.x, t2=t.mul(t), t3=t2.mul(t), a_=P[0], b_=P[1], da=P[2].xyz, db=P[3].xyz
      const q=a_.xyz.mul(t3.mul(2).sub(t2.mul(3)).add(1)).add(da.mul(t3.sub(t2.mul(2)).add(t))).add(b_.xyz.mul(t2.mul(3).sub(t3.mul(2)))).add(db.mul(t3.sub(t2)))
      const d=a_.xyz.sub(b_.xyz).mul(t2.sub(t).mul(6)).add(da.mul(t2.mul(3).sub(t.mul(4)).add(1))).add(db.mul(t2.mul(3).sub(t.mul(2)))), s=P[2].w.add(t.mul(da.length()))
      // knots every few centimetres, where buds were
      const r=mix(a_.w,b_.w,t).mul(s.mul(150).sin().mul(.10).add(1))
      ;[place,normal]=round(q,d,r,corner.y.mul(Math.PI*2));run=varying(vec2(corner.y,s))
    } else {
      const q=P[1], press=vec3(1,1,flower?mix(.05,1,full):mix(.15,1,full)), sizeOf=P[0].w, put=p=>P[0].xyz.add(spin(q,p.mul(what==='spur'?1:press)).mul(sizeOf))
      const rigid=world(put(corner.xyz)).toVar(), n=way(spin(q,second.xyz)).toVar()
      place=rigid;normal=n
      if (flower) {
        const end=put(textureLoad(foot,ivec2(model,int(0))).xyz).toVar(), from=P[2].xyz, down=end.sub(P[0].xyz).normalize(), bend=end.add(down.mul(end.sub(from).length().mul(.48))).toVar(), s=corner.x, u=s.oneMinus()
        const line=from.mul(u.mul(u)).add(bend.mul(s.mul(u).mul(2))).add(end.mul(s.mul(s))), along=bend.sub(from).mul(u).add(end.sub(bend).mul(s))
        const [tube,tn]=round(line,along,mix(.00085,.0012,s.pow(4)),corner.y.mul(Math.PI*2))
        const strip=rigid.add(n.cross(eye.sub(rigid)).normalize().mul(second.w.sub(flag.mul(2)).mul(.018).mul(flag.sub(3).mul(2).sub(1))).mul(sizeOf).mul(big)), tubes=flag.equal(1), strips=flag.greaterThan(2.5)
        place=select(tubes,tube,select(strips,strip,rigid));normal=select(tubes,tn,select(strips,eye.sub(rigid).normalize(),n))
      }
    }
    const pos=select(there,place,base).toVar(), sway=pos.xz.dot(vec2(.32,.24)).add(time.mul(1.4)).sin().add(pos.y.mul(2.7).add(pos.x.mul(1.8)).add(time.mul(2.9)).sin().mul(.4))
    m.positionNode=pos.add(select(there,vec3(.014,.004,.009).mul(sway).mul(stick?0:.45).mul(smoothstep(0,3,B.w).add(.25)),vec3(0)))
    // colours and light of the flat form (leafMaterial), so that nothing changes when they change place
    const out=C.xyz.div(C.xyz.length()), card=way(spin(P[1],vec3(0,0,1))), lean=stick||what==='spur'?normal:card.mul(select(card.dot(out).lessThan(0),-.78,.78)).add(out.mul(.22)).normalize()
    const grain=base.x.mul(7.13).add(base.z.mul(3.7)).fract().mul(977).add(P[3].x.mul(78.233)).sin().mul(43758.5453).fract(), tone=C.w.mul(stick?.94:grain.mul(grain).mul(.72).add(.70)), both=varying(vec3(tone,tone.mul(C.xyz.length().sub(1)),out.dot(base.sub(eye).normalize()))), bright=both.x, hue=both.y, own=varying(petalOf(F.x,F.y,E.w))
    let tex
    if (stick) { const [bx,by,bw,bh]=head.bark, u=run.mul(vec2(1,1/.085)), c=vec2(u.x.mul(bw).add(bx),u.y.fract().mul(bh).add(by)), k=vec2(bw,bh);tex=texture(sheet,c).grad(dFdx(u).mul(k),dFdy(u).mul(k)) }
    else tex=texture(sheet,varying(st)).bias(-.8)
    const behind=flower?varying(select(flag.lessThan(.5),1,0)):null, wood=stick||what==='spur'
    m.colorNode=wood?vec4(tex.rgb.mul(bright.mul(.25).add(.44)).mul(ao.min(1)),1)
      :vec4(paler(tex.rgb,much).mul(vec3(...dye)).mul(own).mul(mix(.55,1,bright)).mul(vec3(1,.45,-.6).mul(hue.mul(.25)).add(1)).mul(ao.min(1)).mul(varying(mix(1,gain,full))).mul(behind?mix(vec3(1),vec3(...back),behind.mul(faceDirection.lessThan(0).select(1,0))):1),tex.a)
    const view=q=>varying(cameraViewMatrix.mul(vec4(q,0)).xyz).normalize(), k=varying(mix(.5,1,full))
    m.normalNode=wood?view(normal):view(lean).mul(k.oneMinus().add(.12)).add(view(normal).mul(faceDirection).mul(k)).normalize()
    const air=airLight(pos,E.xyz,null), L=wood?[1.1,0]:lit
    const c_=m.colorNode, thin=c_.g.div(c_.r.max(.01)).sub(.35).mul(1.9).clamp(.25,1)
    m.setupLightingModel=()=>new Light({flower:!wood,place:bright,behind:both.z,thin},vec3(1.10,.98,1.0),vec3(bright.mul(1.2).add(.2)).add(vec3(...lift)).mul(L[0]),float(.35),null,float(.05),{open:bright.mul(.3).add(.7),glow:float(L[1]),skin:wood?0:skin,air})
    const mesh=new T.Mesh(g,m);mesh.name=`${group.name} ${what}`;mesh.frustumCulled=false;mesh.castShadow=false;mesh.receiveShadow=true;mesh.visible=false
    group.add(mesh);meshes[what]={mesh,which,a,size}
  }
  // Which shoots: only when the eye has gone STEP metres or turned by five degrees. In between both forms go by the place where the list was
  // made (`from`), so that no shoot is in both or in none. Shoots are laid in rings of five centimetres, and a form ends where a ring does.
  const SPARE={full:0,coarse:700,plain:2400,leaf:0,stick:0,spur:0}, STEP=.12, RING=.05, RINGS=Math.ceil(FAR/RING), look=new T.Vector3(), faced=new T.Vector3(), places=new WeakMap(), stats={flowers:0,triangles:0,most:0,ms:0}
  const count=Object.fromEntries(Object.entries(of).map(([k,l])=>[k,l.map(a=>a.length)])), starts=new Uint32Array(RINGS+1), levels=['full','coarse','plain'], n={full:0,coarse:0,plain:0,leaf:0,stick:0,spur:0}
  for (const k in head.parts) stats.most+=MOST[k]
  let made=null, slots=new Uint32Array(4096), kinds=new Uint8Array(4096), gaps=new Float32Array(4096), order=new Uint32Array(4096)
  const hide=()=>{made=null;if (!reach.value) return;reach.value=fine.value=middle.value=0;for (const k in meshes) meshes[k].mesh.visible=false;stats.flowers=stats.triangles=0}
  const placesOf=(b,standsAt)=>{
    let at=places.get(b)
    if (at) return at
    const {data}=b.e.own, f=standsAt(b.q.row,b.e.feet.image.data,b.e.tall,b.e.wide/2), q=[0,0,0]
    at=new Float32Array(4*b.n)
    for (let i=0;i<b.n;i++) {const o=12*b.there[i];f(data[o],data[o+1],data[o+2],Math.floor(data[o+3]/20),q);at.set(q,4*i);at[4*i+3]=Math.floor(data[o+3]%20/2)}
    places.set(b,at)
    return at
  }
  const put=(what,i)=>{const m=meshes[what], l=of[levels.includes(what)?'flower':what][kinds[i]], base=slots[i]*128;if (!m) return;let k=n[what];if (k+l.length>m.size) {stats.lost=(stats.lost||0)+l.length;return};for (let j=0;j<l.length;j++) m.which[k++]=base+l[j];n[what]=k}
  function choose(lens,blocks,standsAt) {
    const c=lens.position, {x,y,z}=c
    eye.value=c      // the camera's own place, always up to date
    if (api.off) return hide()
    const most=extent(x,z)
    if (most<.4) return hide()
    let mine=null, key=most.toFixed(2)+'|'
    for (const b of blocks) if (isMine(b.q)&&Math.hypot(b.q.x-x,b.q.z-z)<b.e.wide*.75+FAR) {(mine??=[]).push(b);key+=b.at+':'+b.n+','}
    if (!mine) return hide()
    lens.getWorldDirection(faced)
    if (made===key&&from.value.distanceTo(c)<STEP&&look.dot(faced)>.996) return
    const began=performance.now(), e=lens.projectionMatrix.elements, wide=Math.atan(Math.hypot(1/e[0],1/e[5]))+.1, cos=Math.cos(Math.min(wide,1.5))
    made=key;from.value.copy(c);look.copy(faced);starts.fill(0)
    let all=0
    for (const b of mine) {
      const at=placesOf(b,standsAt)
      for (let i=0;i<b.n;i++) {
        const dx=at[4*i]-x, dy=at[4*i+1]-y, dz=at[4*i+2]-z, d2=dx*dx+dy*dy+dz*dz
        if (d2>=FAR*FAR) continue
        const d=Math.sqrt(d2)
        if (d>1&&dx*look.x+dy*look.y+dz*look.z<d*cos-.8) continue      // behind, or beside the picture by more than a shoot is long
        if (all===slots.length) {const more=(a,T_)=>{const t=new T_(2*a.length);t.set(a);return t};slots=more(slots,Uint32Array);kinds=more(kinds,Uint8Array);gaps=more(gaps,Float32Array);order=new Uint32Array(2*order.length)}
        slots[all]=b.at+i;kinds[all]=at[4*i+3];gaps[all]=d;starts[Math.min(RINGS-1,d/RING|0)+1]++;all++
      }
    }
    for (let r=0;r<RINGS;r++) starts[r+1]+=starts[r]
    const next=starts.slice()
    for (let i=0;i<all;i++) order[next[Math.min(RINGS-1,gaps[i]/RING|0)]++]=i
    for (const k in n) n[k]=0
    let F=FINE, G=MIDDLE, R=FAR, level=0
    const room=(what,more)=>!meshes[what]||n[what]+more<=meshes[what].size-SPARE[what]      // spare: for the shoots on a line between two forms, which are in both lists
    for (let r=0;r<RINGS;r++) {
      const sum={flower:0,leaf:0,stick:0,spur:0}, edge=r*RING
      for (let j=starts[r];j<starts[r+1];j++) {const k=kinds[order[j]];for (const w in sum) sum[w]+=count[w][k]}
      if (level===0&&(edge>=FINE-.001||!room('full',sum.flower))) {F=edge;level=1}
      if (level===1&&(edge>=MIDDLE-.001||!room('coarse',sum.flower))) {G=edge;level=2}
      if (edge>=most||!room('stick',sum.stick)||!room('spur',sum.spur)||!room('leaf',sum.leaf)||level===2&&!room('plain',sum.flower)) {R=edge;break}
      for (let j=starts[r];j<starts[r+1];j++) {const i=order[j];put(levels[level],i);put('stick',i);put('spur',i);put('leaf',i)}
    }
    F=Math.min(F,R);G=Math.min(G,R)
    for (const [line,what] of [[F,'coarse'],[G,'plain']]) for (let r=Math.max(0,Math.round(line/RING)-2),j=starts[r];j<starts[Math.min(RINGS,Math.round(line/RING))];j++) if (gaps[order[j]]>line-2*SLIP) put(what,order[j])
    reach.value=R;fine.value=F;middle.value=G;stats.triangles=0
    for (const k in meshes) {const {mesh,a}=meshes[k];mesh.geometry.instanceCount=n[k];mesh.visible=n[k]>0;a.clearUpdateRanges();a.addUpdateRange(0,n[k]);a.needsUpdate=true;stats.triangles+=n[k]*head.parts[k].corners/3}
    Object.assign(stats,{flowers:n.full+n.coarse+n.plain,reach:R,fine:F,middle:G,n:{...n},ms:+(performance.now()-began).toFixed(2)})
  }
  const api={group,choose,hide,stats,off:false,gone:base=>from.sub(base).length().lessThan(reach.sub(SLIP))}      // off: for comparing
  return api
}
