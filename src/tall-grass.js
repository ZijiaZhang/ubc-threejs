// Tall fine grass with red heads, grown by the card: a leaf or a stem is only a handful of numbers, its curve, wind and colour come from
// formulas (sod.js does the same for the lawn). tall/tall.json lists the half metre squares it fills (fix/tallgrass/make.py). ?tall=0: without.
import * as T from 'three/webgpu'
import { attribute, cameraPosition, cameraViewMatrix, float, mat3, mix, positionGeometry, referenceAttribute, select, smoothstep, time, varying, vec2, vec3, vec4 } from 'three/tsl'
import { SodLight } from './sod-gpu.js'
import { mobile } from './device.js'
import { air, waveOver, windAt } from './wind.js'
import { cornerNoise } from './gpu-ground.js'

export const tallOn=new URLSearchParams(location.search).get('tall')!=='0'
// All stand up to NEAR metres, then fewer and wider ones; the squares are drawn in four steps, each without the leaves that are gone by then.
const NEAR=mobile ? 2.2 : 4.5, POWER=1.25, END=mobile ? 70 : 150, STEPS=mobile ? [0,6,14,30] : [0,8,18,45], LEAVES=mobile ? 90 : 150, STEMS=mobile ? 20 : 36, SIZE=.30
const share=d=>Math.min(1,(NEAR/Math.max(d,.01))**POWER)

function square() {
  let s=90210
  const random=()=>((s=Math.imul(s,1664525)+1013904223>>>0)/4294967296), p=[], b=[], f=[], rank=[], index=[], cuts=[], all=[]
  for (let i=0;i<LEAVES+STEMS;i++) {
    const stem=i>=LEAVES, k=stem ? (i-LEAVES+.5)/STEMS : (i+.5)/LEAVES
    all.push({stem,rank:k,x:(((i*.7548776662)%1)-.5)*2*SIZE,z:(((i*.5698402909)%1)-.5)*2*SIZE,turn:random(),tall:random(),lean:random(),hue:random()})
  }
  all.sort((a,c)=>a.rank-c.rank)
  // form: half width, kind (0 leaf, 1 stem, 2 twig of the head), how far out on the twig, its direction
  const point=(o,t,w,kind=0,out=0,way=0)=>{p.push(o.x,t,o.z);b.push(o.turn,o.tall,o.lean,o.hue);f.push(w,kind,out,way);rank.push(o.rank);return rank.length-1}
  for (const o of all) {
    const line=(list,kind)=>{let last=null;for (const [t,w] of list) { const v=w ? [point(o,t,-w,kind),point(o,t,w,kind)] : [point(o,t,0,kind)]
      if (last) index.push(...(w ? [last[0],last[1],v[0],v[0],last[1],v[1]] : [last[0],last[1],v[0]]));last=v }}
    if (o.stem) {
      line([[0,.5],[.45,.45],[.8,.35],[1,0]],1)
      for (let k=0;k<(mobile ? 8 : 24);k++) {
        const t=.66+.33*(k+random()*.8)/(mobile ? 8 : 24), way=random()*6.2832
        index.push(point(o,t,0,2,0,way),point(o,t,-1,2,.62,way),point(o,t,1,2,1,way))
      }
    } else line([[0,.8],[.3,1],[.62,.8],[.85,.45],[1,0]],0)
    cuts.push([o.rank,index.length])
  }
  const g=new T.BufferGeometry(), n=rank.length
  g.setAttribute('position',new T.BufferAttribute(new Float32Array(p),3))
  g.setAttribute('normal',new T.BufferAttribute(new Int8Array(4*n).map((_,i)=>i%4===1?127:0),4,true))
  g.setAttribute('blade',new T.BufferAttribute(new Uint8Array(b.map(v=>Math.round(v*255))),4,true))
  g.setAttribute('form',new T.BufferAttribute(new Float32Array(f),4))
  g.setAttribute('rank',new T.BufferAttribute(new Float32Array(rank),1))
  g.setIndex(new T.BufferAttribute(new Uint16Array(index),1))
  return {g,upTo:d=>cuts.findLast(([k])=>k<=share(d)*1.1)?.[1] ?? cuts.at(-1)[1]}
}

function grass() {
  const m=new T.MeshLambertNodeMaterial({side:T.DoubleSide}), q=positionGeometry, matrix=referenceAttribute('instanceMatrix','mat4'), b=attribute('blade','vec4'), form=attribute('form','vec4'), rank=attribute('rank','float')
  const foot=matrix.mul(vec4(q.x,0,q.z,1)).xyz.toVar(), t=q.y, kind=form.y, leaf=kind.lessThan(.5), twig=kind.greaterThan(1.5), turn=b.x, tall=b.y, lean=b.z, hue=b.w
  const d=foot.sub(cameraPosition).length().toVar(), part=float(NEAR).div(d.max(NEAR)).pow(POWER), stands=smoothstep(part.mul(.86),part.mul(1.1),rank).oneMinus(), wide=part.pow(-.85)
  // What a hand's breadth and a metre have in common: height, colour, the way the wind laid it.
  const swell=foot.x.mul(.9).add(foot.z.mul(.6)).sin().mul(.5).add(foot.x.mul(2.3).sub(foot.z.mul(3.1)).sin().mul(.5))
  // A fourth number in the list: how high the square grows, as a share. Low ones are a meadow with straw-coloured heads.
  const lift=matrix.mul(vec4(0,1,0,0)).y, wild=smoothstep(.75,.95,lift).oneMinus()
  const way=turn.mul(6.2832).add(swell.mul(.8)), out=vec2(way.cos(),way.sin()), dir=out.add(vec2(.25,.12)), high=select(leaf,tall.mul(.34).add(.48),tall.mul(.30).add(.86)).mul(swell.mul(.10).add(1)).mul(stands,lift)
  const bow=select(leaf,lean.mul(.62).add(.16),lean.mul(.22).add(.05)).mul(high), at=vec2(dir.x,dir.y).mul(bow.mul(t.pow(1.9)))
  const here=windAt(foot.xz), gust=air.z.mul(1.5).sub(foot.xz.dot(vec2(.83,.42))).sin().mul(.6).add(air.z.mul(2.9).add(foot.x.mul(1.7)).add(turn.mul(4)).sin().mul(.4)).add(smoothstep(1,3,air.x).mul(1.1)).mul(here.z.mul(air.x.min(4))).mul(t.mul(t)).mul(.032).mul(lift.min(1))
  const wave=mobile ? float(0) : waveOver(foot.xz,cornerNoise), laying=high.mul(t.pow(1.5)).mul(wave).mul(air.z.mul(4.1).add(foot.x.mul(1.3)).sin().mul(.16).add(.9)).mul(.75)
  const eye=cameraPosition.xz.sub(foot.xz).div(d.max(.05)), own=turn.mul(23.7).fract().mul(6.2832), flat=mix(vec2(own.cos(),own.sin()),vec2(eye.y.negate(),eye.x),smoothstep(2,10,d)).normalize()
  const side=vec3(flat.x,0,flat.y), half=select(leaf,.0034,.0013).mul(wide).mul(form.x)
  // A twig leaves the stem upwards and out; longest at the foot of the head.
  const a=form.w.add(turn.mul(6.2832)), long=t.oneMinus().mul(.20).add(.018).mul(wide.sub(1).mul(.35).add(1)).mul(form.z,lift), spread=vec3(a.cos().mul(.46),.88,a.sin().mul(.46)).mul(long).add(side.mul(form.x).mul(.0021).mul(wide))
  const body=vec3(at.x,high.mul(t).mul(lean.mul(lean).mul(-.16).add(1)),at.y).add(vec3(here.x,0,here.y).mul(gust.add(laying)).sub(vec3(0,laying.mul(.35),0))).add(select(twig,spread.mul(stands),side.mul(half)))
  m.positionNode=foot.add(body).sub(vec3(0,stands.oneMinus().mul(.1),0))
  const facing=vec3(flat.y.negate(),0,flat.x), toward=select(facing.xz.dot(eye).greaterThan(0),1,-1)
  m.normalNode=varying(mat3(cameraViewMatrix).mul(vec3(0,1,0).add(facing.mul(toward).mul(.75)).normalize()))
  const green=mix(vec3(.075,.140,.030),vec3(.140,.180,.050),hue).mul(tall.mul(.3).add(.85)), dry=vec3(.27,.21,.10), blade=mix(mix(green,dry,smoothstep(.62,1,t).mul(hue.mul(.55).add(.15))),dry,select(hue.mul(5.3).add(turn).fract().lessThan(.07),1,0))
  const red=mix(mix(vec3(.200,.070,.050),vec3(.300,.150,.095),hue.mul(tall)),vec3(.20,.18,.085),wild), stalk=mix(vec3(.10,.115,.035),vec3(.20,.11,.055),t)
  m.colorNode=vec4(varying(select(leaf,blade,select(twig,red,stalk))),1)
  // Dark at the foot, where the others stand in the light.
  const depth=varying(select(leaf,t.mul(.85).add(.12),t.mul(.55).add(.45))), close=varying(smoothstep(6,22,d).oneMinus())
  m.setupLightingModel=()=>new SodLight(depth,close,float(1.5))
  m.userData.campusLight=true
  return m
}

export async function createTallGrass(scene) {
  if (!tallOn) return
  const spots=await (await fetch('./tall/tall.json')).json(), {g,upTo}=square(), m=grass(), o=new T.Object3D()
  const steps=STEPS.map((from,k)=>{
    const shape=k ? g.clone() : g, mesh=new T.InstancedMesh(shape,m,spots.length)
    shape.setDrawRange(0,upTo(from))
    Object.assign(mesh,{name:'Tall grass '+k,count:0,visible:false,frustumCulled:false,receiveShadow:true,castShadow:k<2&&!mobile,matrixAutoUpdate:false})
    scene.add(mesh)
    return mesh
  })
  const rows=spots.map(([x,y,z,s=1],i)=>{o.position.set(x,y,z);o.scale.y=s;o.rotation.y=(i*7%4)*Math.PI/2;o.updateMatrix();return {x,y,z,m:o.matrix.toArray()}})
  let last=null
  return at=>{
    if (last && Math.hypot(at.x-last.x,at.y-last.y,at.z-last.z)<.5) return
    last={x:at.x,y:at.y,z:at.z}
    const n=steps.map(()=>0)
    for (const r of rows) {
      // Nearest corner of the square: a leaf at its rim must not be missing.
      const d=Math.hypot(at.x-r.x,at.y-r.y,at.z-r.z)-.9
      if (d>END) continue
      const k=STEPS.findLastIndex(s=>d>=s), i=k<0?0:k
      steps[i].instanceMatrix.array.set(r.m,16*n[i]++)
    }
    steps.forEach((mesh,k)=>{mesh.count=n[k];mesh.visible=n[k]>0;if (n[k]) mesh.instanceMatrix.needsUpdate=true})
  }
}
