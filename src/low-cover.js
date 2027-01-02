// The low cover of the beds: ivy, salal, periwinkle, kinnikinnick, low mounds of small leaves. Grown by the card like the lawn and the tall
// grass: a leaf is a handful of numbers, its place on the twig, its fold, colour and wind come from formulas. Twigs fill the room under a
// skin of low mounds, dark inside and light at their tips; soil shows between them where a bed is open. They stand only on the parts of a
// square that are soil (low-cover-data.js), so nothing grows on paving or walls.
import * as T from 'three/webgpu'
import { attribute, cameraPosition, cameraViewMatrix, float, int, mat3, mix, positionGeometry, referenceAttribute, select, smoothstep, uint, varying, vec2, vec3, vec4 } from 'three/tsl'
import { uniformArray } from './gpu-uniform.js'
import { LeafLight } from './gpu-plants.js'
import { mobile } from './device.js'
import { air, windAt } from './wind.js'
import { bedTint, greenTint, seasons } from './season.js'
import { REACH, coverOn, squares } from './low-cover-data.js'

// length of a leaf (m), half width at a third and at two thirds of it, how far a twig lies over | length of a twig, share of the twigs it needs, gloss,
// how much leaves point upwards | green | new leaves
const KINDS=[
  [[.055,.50,.25,.85],[.20,1.0,.030,.10],[.027,.058,.017],[.070,.112,.030]],     // 0 ivy
  [[.074,.31,.25,.50],[.22,.80,.026,.34],[.040,.076,.020],[.092,.124,.034]],     // 1 salal
  [[.040,.24,.18,.75],[.20,1.0,.022,.28],[.030,.068,.021],[.060,.108,.030]],     // 2 periwinkle
  [[.030,.24,.25,.80],[.17,1.0,.016,.30],[.046,.072,.026],[.088,.104,.036]],     // 3 kinnikinnick
  [[.047,.28,.21,.38],[.19,1.0,.006,.48],[.066,.112,.026],[.128,.166,.040]],     // 4 spiraea, potentilla: mounds of small light leaves
  [[.082,.23,.19,.38],[.24,.82,.024,.42],[.028,.058,.019],[.066,.104,.030]],     // 5 low laurel, viburnum davidii: dark
]
const NEAR=mobile ? 2.2 : 4, POWER=1.2, END=REACH[1], STEPS=mobile ? [0,5,12] : [0,4.5,11,26], TWIGS=mobile ? 150 : 400, LEAVES=mobile ? 9 : 12
const share=d=>Math.min(1,(NEAR/Math.max(d,.01))**POWER)

// A square of a metre full of twigs. fine: 2 eight triangles a leaf, 1 four, 0 two.
function square(fine) {
  let s=90210
  const random=()=>((s=Math.imul(s,1664525)+1013904223>>>0)/4294967296), p=[], twig=[], leaf=[], index=[], cuts=[], all=[]
  for (let i=0;i<TWIGS;i++) all.push({rank:(i+.5)/TWIGS,x:((i*.7548776662)%1)-.5,z:((i*.5698402909)%1)-.5,a:[random(),random(),random(),random()]})
  for (const o of all) {
    for (let k=0;k<LEAVES;k++) {
      const along=(k+.6)/LEAVES, hue=random(), point=(t,w)=>{p.push(o.x,o.rank,o.z);twig.push(...o.a);leaf.push(t,w,along,hue);return p.length/3-1}
      const foot=point(0,0), tip=point(1,0)
      if (fine===2) {
        const [a,b,c]=[-1,0,1].map(w=>point(.34,w)), [d,e,f]=[-1,0,1].map(w=>point(.68,w))
        index.push(foot,a,b,foot,b,c,a,d,b,d,e,b,b,e,f,b,f,c,d,tip,e,e,tip,f)
      } else if (fine) {const a=point(.42,-1), b=point(.5,0), c=point(.42,1);index.push(foot,a,b,foot,b,c,a,tip,b,b,tip,c)}
      else {const a=point(.45,-1), c=point(.45,1);index.push(foot,a,tip,foot,tip,c)}
    }
    // The stem: from the soil up to the first leaf and on to the tip.
    if (fine) for (let j=0,was;j<3;j++) {const now=[-1,1].map(w=>{p.push(o.x,o.rank,o.z);twig.push(...o.a);leaf.push(j/2,w,j/2,-1);return p.length/3-1});if (j) index.push(was[0],now[0],was[1],was[1],now[0],now[1]);was=now}
    cuts.push([o.rank,index.length])
  }
  const g=new T.BufferGeometry(), n=p.length/3
  g.setAttribute('position',new T.BufferAttribute(new Float32Array(p),3))
  g.setAttribute('normal',new T.BufferAttribute(new Int8Array(4*n).map((_,i)=>i%4===1?127:0),4,true))
  g.setAttribute('twig',new T.BufferAttribute(Uint8Array.from(twig,v=>v*255),4,true))
  g.setAttribute('leaf',new T.BufferAttribute(new Float32Array(leaf),4))
  g.setIndex(new T.BufferAttribute(n<65536 ? new Uint16Array(index) : new Uint32Array(index),1))
  return {g,upTo:d=>cuts.findLast(([k])=>k<=share(d)*1.1)?.[1] ?? cuts.at(-1)[1]}
}

function leaves() {
  const m=new T.MeshLambertNodeMaterial({side:T.DoubleSide}), q=positionGeometry, rank=q.y, stem=attribute('leaf','vec4').w.lessThan(-.5), M=referenceAttribute('instanceMatrix','mat4'), twig=attribute('twig','vec4'), leaf=attribute('leaf','vec4')
  const table=uniformArray(KINDS.flatMap(([a,b,c,d])=>[new T.Vector4(...a),new T.Vector4(...b),new T.Vector4(...c,0),new T.Vector4(...d,0)]))
  // The sixteen numbers of a matrix: slope x z, edge at the corners, kinds | height, how closed, turn | the mask in four parts | place.
  const facts=M.element(0), form=M.element(1), mask=M.element(2), middle=M.element(3).xyz
  // Eight ways to lay the same square, so that none repeats beside itself.
  const quarter=form.z.mod(4).mul(Math.PI/2), cs=quarter.cos(), sn=quarter.sin(), flip=select(form.z.greaterThan(3.5),-1,1)
  const spun=v=>{const x=v.x.mul(flip);return vec2(x.mul(cs).sub(v.y.mul(sn)),x.mul(sn).add(v.y.mul(cs)))}
  const own=spun(q.xz).clamp(-.4999,.4999).toVar(), foot=vec3(middle.x.add(own.x),middle.y.add(own.dot(facts.xy)),middle.z.add(own.y)).toVar()
  const cell=own.add(.5).mul(8).floor().toVar(), word=select(cell.x.lessThan(2),mask.x,select(cell.x.lessThan(4),mask.y,select(cell.x.lessThan(6),mask.z,mask.w)))
  const soil=uint(word).shiftRight(uint(cell.x.mod(2).mul(8).add(cell.y))).bitAnd(uint(1)).equal(uint(1))
  const corner=k=>facts.z.div(16**k).floor().mod(16).div(15), at=own.add(.5), rim=mix(mix(corner(0),corner(1),at.y),mix(corner(2),corner(3),at.y),at.x)
  // Waves that cost nothing: a mound every pace, a drift of one kind every few metres.
  const X=foot.x, Z=foot.z, mound=X.mul(5.3).add(Z.mul(2.1).sin().mul(1.3)).sin().mul(Z.mul(4.7).add(X.mul(1.9).sin().mul(1.4)).sin()).mul(.5).add(.5).toVar()
  const drift=X.mul(.83).add(Z.mul(1.27)).add(Z.mul(.71).sin().mul(1.7)).sin().mul(.3).add(X.mul(1.31).sub(Z.mul(.94)).add(X.mul(.57).sin().mul(1.9)).sin().mul(.2)).add(.5)
  const gap=X.mul(3.7).add(Z.mul(1.9)).add(Z.mul(5.1).sin().mul(.8)).sin().mul(.3).add(Z.mul(3.3).sub(X.mul(2.3)).add(X.mul(4.4).sin().mul(.9)).sin().mul(.2)).add(.5)
  const first=facts.w.mod(8), second=facts.w.div(8).floor().mod(8), part=facts.w.div(64).floor().div(15), kind=int(select(drift.add(twig.w.sub(.5).mul(.12)).lessThan(part),second,first)).mul(4).toVar()
  const A=table.element(kind), B=table.element(kind.add(1)), green=table.element(kind.add(2)).xyz, young=table.element(kind.add(3)).xyz
  const d=foot.sub(cameraPosition).length().toVar(), left=float(NEAR).div(d.max(NEAR)).pow(POWER).mul(B.y).toVar(), closed=form.y.mul(1.1).add(twig.x.sub(.5).mul(.14))
  const stands=smoothstep(left.mul(.84),left.mul(1.02),rank).oneMinus().mul(smoothstep(END*.72,END*.98,d).oneMinus()).mul(select(soil.and(gap.lessThan(closed)),1,0)).toVar()
  const wide=float(NEAR).div(d.max(NEAR)).pow(-POWER*.43).toVar()
  // The skin of the bed, lower at its edge and round a gap; the tip of each twig somewhere under it, most of them close to it.
  const thin=smoothstep(.0,.22,closed.sub(gap)).mul(.4).add(.6), skin=form.x.mul(mound.mul(.42).add(.66)).mul(rim.mul(.62).add(.38)).mul(thin).toVar(), up=twig.y.pow(.55).mul(.84).add(.16), top=skin.mul(up)
  const turn=twig.x.mul(6.2832), lie=A.w.mul(twig.z.mul(.5).add(.72)).min(1.1), out=vec3(turn.cos().mul(lie.sin()),lie.cos(),turn.sin().mul(lie.sin()))
  const k=leaf.z, t=leaf.x, w=leaf.y, hue=leaf.w.max(0), long=B.x.min(top.mul(1.3).add(.05)).mul(wide.sub(1).mul(.35).add(1))
  // Leaves go round the twig; those at its end are new, smaller and steeper.
  const way=turn.add(k.mul(2.4*LEAVES)).add(hue.sub(.5).mul(.9)), steep=B.w.add(k.mul(.5)).add(hue.sub(.5).mul(.7)), a=vec3(way.cos().mul(steep.cos()),steep.sin(),way.sin().mul(steep.cos())), side=vec3(way.sin().negate(),0,way.cos()), face=a.cross(side).negate()
  const size=A.x.mul(mobile ? 1.35 : 1).mul(hue.mul(.55).add(.72)).mul(k.mul(-.28).add(1.10)).mul(wide).toVar(), half=select(t.lessThan(.4),A.y,select(t.lessThan(.6),A.y.add(A.z).mul(.52),A.z)), across=w.mul(half).mul(size)
  const joint=vec3(0,top,0).add(out.mul(long).mul(k.sub(1))).add(a.mul(size.mul(.18)))
  const reach=out.mul(long), stalk=select(t.lessThan(.25),vec3(reach.x.mul(-1.5),0,reach.z.mul(-1.5)),vec3(0,top,0).add(reach.mul(t.mul(2).sub(2)))).add(vec3(turn.sin(),0,turn.cos().negate()).mul(w.mul(wide).mul(.0016)))
  const grownLeaf=joint.add(a.mul(size.mul(t))).add(side.mul(across)).add(face.mul(w.abs().mul(half).mul(.42).sub(t.mul(t).mul(.20)).mul(size))), body=select(stem,stalk,grownLeaf).toVar()
  const here=windAt(foot.xz), moves=here.z.mul(air.x.min(4)), high=body.y.max(0)
  const sway=air.z.mul(1.6).add(here.w).add(foot.x.mul(1.1)).sin().mul(.6).add(air.z.mul(3.1).add(foot.z.mul(2.3)).add(turn).sin().mul(.4)).add(.5).mul(moves).mul(high).mul(.030)
  const shake=air.z.mul(6.3).add(hue.mul(40)).sin().mul(moves).mul(t).mul(size).mul(.045)
  const flat=spun(body.xz).toVar(), lifted=body.y.add(shake).add(flat.dot(facts.xy)).max(.004)
  m.positionNode=foot.add(vec3(flat.x.add(here.x.mul(sway)),lifted,flat.y.add(here.y.mul(sway))).mul(stands)).sub(vec3(0,stands.oneMinus().mul(.05),0))
  // The side that is seen: the two halves are folded, and the bed as a whole has a skin that looks up.
  const bent=face.add(side.mul(w.mul(-.42))).add(a.mul(t.sub(.4).mul(.45))), turned=spun(bent.xz), n=vec3(turned.x,bent.y,turned.y), eye=cameraPosition.sub(foot).normalize(), seen=n.mul(select(n.dot(eye).greaterThan(0),1,-1))
  m.normalNode=varying(mat3(cameraViewMatrix).mul(seen.normalize().add(vec3(0,1,0).mul(smoothstep(4,26,d).mul(.9).add(.30))).normalize()))
  const fresh=smoothstep(.42,1.05,k.mul(.55).add(up.mul(.35)).add(twig.z.mul(.30)).sub(.12)), old=hue.mul(7.7).add(turn).fract()
  const tone=hue.mul(.44).add(.76).mul(twig.w.mul(.30).add(.86)).mul(drift.mul(.22).add(.90)).mul(select(w.abs().lessThan(.5),t.mul(.10).add(1.06),.96))
  const colour=mix(mix(green,young,fresh.mul(.85)),vec3(.150,.095,.030),select(old.lessThan(.018),.85,0)).mul(tone)
  // Evergreens: new shoots in spring, duller in autumn; the small-leaved mounds (spiraea) turn, a drift at a time.
  const dated=seasons ? colour.mul(select(kind.equal(16),bedTint(foot.xz,twig.w,drift.clamp(0,1)),greenTint(foot.xz))) : colour
  const bark=mix(vec3(.060,.040,.022),young,t.mul(.45))
  m.colorNode=vec4(varying(select(stem,bark,dated)),1)
  // Little light reaches the inside and the foot; the mounds are light on top.
  const inside=varying(body.y.div(skin.max(.03)).clamp(0,1.1).pow(1.25).mul(.86).add(.14).mul(mound.mul(.24).add(.82))), gloss=varying(B.z.mul(smoothstep(10,40,d).oneMinus().mul(.7).add(.3)))
  m.setupLightingModel=()=>new LeafLight(inside.mul(.92).add(.10),null,float(.42),gloss,{open:inside.mul(.85).add(.15)})
  m.userData.campusLight=m.userData.lowSway=true
  return m
}

export function createLowCover(scene,camera) {
  if (!coverOn || !squares) return
  const S=squares, m=leaves(), made=(mobile ? [1,0] : [2,1,0]).map(square)
  m.name='Low cover'
  const steps=STEPS.map((from,k)=>{
    const {g,upTo}=made[mobile ? Math.min(k,1) : [0,1,1,2][k]], shape=k ? g.clone() : g, mesh=new T.InstancedMesh(shape,m,64)
    shape.setDrawRange(0,upTo(from))
    Object.assign(mesh,{name:'Low cover '+k,count:0,visible:false,frustumCulled:false,receiveShadow:true,castShadow:false,matrixAutoUpdate:false})
    scene.add(mesh)
    return {mesh,list:[]}
  })
  const look=new T.Vector3(), last=new T.Vector3(Infinity,0,0), before=new T.Vector3()
  function write(mesh,i,at) {
    const r=S.recipe(i), h=(S.x[i]*7+S.z[i]*13+(S.x[i]*S.z[i]%5))%8, out=mesh.instanceMatrix.array, b=k=>S.mask[k*S.n+i], o=16*at
    out[o]=S.sx[i]/64;out[o+1]=S.sz[i]/64;out[o+2]=S.edge[i];out[o+3]=r[0]+8*r[1]+64*Math.round(15*r[2])
    out[o+4]=r[3];out[o+5]=r[4];out[o+6]=h;out[o+7]=0
    for (let k=0;k<4;k++) out[o+8+k]=b(2*k)+256*b(2*k+1)
    out[o+12]=S.X+S.x[i]+.5;out[o+13]=S.y[i]/256-50;out[o+14]=S.Z+S.z[i]+.5;out[o+15]=1
  }
  return eye=>{
    camera.getWorldDirection(look)
    if (last.distanceToSquared(eye)<.25 && before.dot(look)>.994) return
    last.copy(eye);before.copy(look)
    for (const s of steps) s.list.length=0
    // Everything in a cone round the view, wider than the picture; at hand all round.
    const p=camera.projectionMatrix.elements, edge=Math.cos(Math.min(1.5,Math.atan(Math.hypot(1/p[0],1/p[5]))+.16))
    for (const [from,to,x,z] of S.blocks.values()) {
      if (Math.abs(x-eye.x)>END+8 || Math.abs(z-eye.z)>END+8) continue
      for (let i=from;i<to;i++) {
        const a=S.X+S.x[i]+.5-eye.x, b=S.y[i]/256-50-eye.y, c=S.Z+S.z[i]+.5-eye.z, far=Math.hypot(a,b,c), d=far-.9
        if (d>END || d>3 && a*look.x+b*look.y+c*look.z<far*edge-1.2 || S.recipe(i)[4]<=0) continue
        steps[Math.max(0,STEPS.findLastIndex(s=>d>=s))].list.push(i)
      }
    }
    for (const {mesh,list} of steps) {
      if (list.length>mesh.instanceMatrix.count) {mesh.dispose();mesh.instanceMatrix=new T.InstancedBufferAttribute(new Float32Array(16*Math.ceil(list.length*1.5)),16)}
      list.forEach((i,at)=>write(mesh,i,at))
      mesh.count=list.length
      mesh.visible=list.length>0
      if (list.length) {mesh.instanceMatrix.clearUpdateRanges();mesh.instanceMatrix.addUpdateRange(0,16*list.length);mesh.instanceMatrix.needsUpdate=true}
    }
  }
}
