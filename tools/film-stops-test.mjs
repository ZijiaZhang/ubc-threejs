// What a film does for the houses on its way (src/film-stops.js), without a browser:
//   node tools/film-stops-test.mjs
// tools/film-rail-test.mjs --film inside checks the film itself, tools/film-look.mjs --play how it loads.
import assert from 'node:assert/strict'
import {clearAway,housesAt,inside,stopsOf} from '../src/film-stops.js'

const stops=[
  {name:'One',house:'AAA',fetch:0,in:10,out:20,drop:25},
  {name:'Two',house:'BETY',rooms:['BETY','CCC'],tiles:['props/0_1_1'],fetch:15,in:30,out:40,drop:41},
]
const take={seconds:45,window:12,ground:44,stops}
// ready: what is there, name → the second of real time from which it is.
function walk(ready={}) {
  const stage={now:0,asked:[],kept:[],haste:0,
    there:name=>stage.now>=(ready[name] ?? 0),
    houseReady:code=>stage.there(code),tileMesh:name=>stage.there(name) ? {geometry:{attributes:{position:{}}}} : null,shellMesh:()=>null,
    houses(codes) { stage.asked.push(codes) },aimGround() {},ahead() {},keepStreet(names) { stage.kept=names },hurryEyes(value) { stage.haste=value }}
  return stage
}
// Runs the clock of the film from 0 to its end at 60 pictures a second.
function run(ready) {
  const stage=walk(ready), stopped=stopsOf(stage,take,()=>({x:0,z:0})), seen=[]
  stopped.begin(0)
  let t=0, slowest=1
  while (t<take.seconds) {
    const share=stopped.pace(t,1000/60)
    slowest=Math.min(slowest,share)
    t+=share/60
    stage.now+=1/60
    seen.push({t,...stopped.tick(t,1000*stage.now),haste:stage.haste})
    assert.ok(stage.now<120,'the film does not stand')
  }
  return {stage,seen,slowest,took:stage.now,report:stopped.report(take.seconds),end:()=>stopped.release()}
}

assert.deepEqual(housesAt(take,5),['AAA'])
assert.deepEqual(housesAt(take,16),['AAA','BETY','CCC'])
assert.deepEqual(housesAt(take,26),['BETY','CCC'])
assert.equal(inside(take,9.9),undefined)
assert.equal(inside(take,12).name,'One')

// Everything in time: the camera keeps its pace, each house is asked for once and let go.
{
  const {stage,seen,slowest,took,report,end}=run()
  assert.equal(slowest,1)
  assert.ok(Math.abs(took-45)<.1)
  assert.deepEqual(stage.asked,[['AAA'],['AAA','BETY','CCC'],['BETY','CCC'],[]])
  const at=t=>seen.find(row=>row.t>=t)
  assert.deepEqual([at(5),at(12),at(35)].map(({indoors,museum})=>[indoors,museum]),[[false,false],[true,false],[true,true]])
  assert.ok(at(10.5).haste>0 && at(14).haste===0 && at(20.5).haste>0,'the eye makes haste behind both doors, and there alone')
  assert.ok(report.every(row=>row.waited===0 && row.ready<row.door-9))
  end()
  assert.equal(stage.asked.at(-1),null,'the walk chooses its rooms again')
  assert.equal(stage.haste,0)
}
// The second house comes six seconds late: the camera eases off before its door and goes in when it is there.
{
  const {seen,slowest,took,report,stage}=run({CCC:34})
  assert.ok(slowest<.5 && slowest>=.1)
  assert.ok(took>47 && took<52,took.toFixed(1)+' s')
  assert.ok(report[1].ready<report[1].door,'it was not empty: ready at '+report[1].ready.toFixed(1))
  assert.ok(report[1].waited>1)
  assert.ok(stage.asked.filter(codes=>codes?.includes('CCC')).length>5,'asked for once a second as long as it is missing')
  let share=1
  seen.slice(1).forEach((row,i)=>{ const now=(row.t-seen[i].t)*60; assert.ok(Math.abs(now-share)<.06,'without a jerk'); share=now })
}
// One that never comes holds the camera up for ten seconds at most.
{
  const {took,report}=run({BETY:1e9})
  assert.ok(took>50 && took<56.5,took.toFixed(1)+' s')
  assert.ok(report[1].ready==null && report[1].missing.includes('BETY'))
}
// A door leaf that stands shut: its faces are gone, the corner it shares with the frame stays, and all of it comes back.
{
  const corners=[0,0,0, 1,0,0, 1,2,0, 0,2,0, 3,0,0], before=[...corners]
  const mesh={position:{x:10,y:0,z:0},geometry:{index:{array:[0,1,2, 0,2,3, 1,4,2]},attributes:{position:{array:Float32Array.from(corners),count:5,itemSize:3}}}}
  const back=clearAway(mesh,[[9.9,-1,-1,11.1,3,1]]), p=mesh.geometry.attributes.position.array
  const area=(a,b,c)=>{const u=[0,1,2].map(k=>p[3*b+k]-p[3*a+k]), v=[0,1,2].map(k=>p[3*c+k]-p[3*a+k]);return Math.hypot(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0])/2}
  assert.equal(area(0,1,2),0)
  assert.equal(area(0,2,3),0)
  assert.equal(area(1,4,2),2,'the face beside it is as it was')
  back()
  assert.deepEqual([...p],before)
  assert.equal(clearAway(mesh,[[50,0,0,51,1,1]]),null)
}
console.log('ok   the houses on a film’s way')
