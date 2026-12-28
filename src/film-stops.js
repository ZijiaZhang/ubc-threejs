// Houses on the way of a film (film-inside.js): what the player does for a rail
// that goes in at one door and out at another. No page and no three.js here;
// film.js asks once a frame, and everything it needs of the walk comes with
// stage (main.js playFilm).
//
// The walk opens every ground floor within 120 m of its visitor. The film names
// the few it shows instead, each with the second from which it is fetched and the
// second at which it is let go, so that two or three are there at a time and each
// arrives while the camera is somewhere else. A stop is
//
//   {name,           as the result writes it
//    house,          code of the ground floor the camera goes into ('ALUM'), 'BETY'
//                    for the Beaty museum, nothing for one that is drawn with the
//                    street (the bookstore)
//    rooms,          codes of all ground floors that are there for it, [house] if
//                    not given; one that is only seen through its glass may be here
//    tiles,          files of the street that must be there when the camera is
//                    ('props/0_2_1'); they stay for as long as the stop does
//    fetch,in,out,drop   seconds of the take: fetched from, through the door in,
//                    through the door out, let go. in and out are what the walk
//                    takes for being indoors: eye, floor mirror, sound
//                    (tools/film-rail-test.mjs checks them against the doors)
//    haste,          how much faster the eye gets used to the light within two
//                    seconds after both doors, 1.2 if not given, 0: as on a walk
//    open}           door leaves that stand shut in the model: [{tile|shell, box}],
//                    box [x0,y0,z0,x1,y1,z1] in the world. What lies wholly inside
//                    it is not drawn while the film runs
//
// Should a house be late all the same, the camera eases off in front of its door,
// for a few seconds at most, and goes on by itself.
const roomsOf=stop=>stop.rooms ?? (stop.house ? [stop.house] : [])
export const housesAt=(take,t)=>[...new Set(take.stops.filter(stop=>t>=stop.fetch && t<stop.drop).flatMap(roomsOf))]
export const inside=(take,t)=>take.stops.find(stop=>t>=stop.in && t<stop.out)

const BRAKE=5                      // seconds before the door from which a camera eases off for a house that is late
const CREEP=.1                     // the share of its pace it keeps at the door itself
const PATIENCE=10000               // ms it does so at most, for one house
const HASTE=1.2, AFTER=2           // the eye behind a door
const FIRST=15                     // seconds: what the camera reaches by then has to be there before the film begins

// Take the faces away that lie wholly inside a box, by drawing their corners
// together: the order of corners and faces, which the baked light of the mesh
// goes by, stays as it is. Returns what puts them back.
export function clearAway(mesh,boxes) {
  const g=mesh.geometry, position=g.attributes.position, p=position.array, ids=g.index?.array
  if (!p || !ids || position.itemSize!==3) return null
  const {x,y,z}=mesh.position, n=position.count, within=new Uint8Array(n), kept=new Uint8Array(n)
  for (let i=0;i<n;i++) {
    const a=p[3*i]+x, b=p[3*i+1]+y, c=p[3*i+2]+z
    if (boxes.some(([x0,y0,z0,x1,y1,z1])=>a>=x0 && a<=x1 && b>=y0 && b<=y1 && c>=z0 && c<=z1)) within[i]=1
  }
  const all=[]
  for (let i=0;i<ids.length;i+=3) {
    if (within[ids[i]] && within[ids[i+1]] && within[ids[i+2]]) all.push(i)
    else kept[ids[i]]=kept[ids[i+1]]=kept[ids[i+2]]=1
  }
  if (!all.length) return null
  const moved=new Map(), first=ids[all[0]], home=[p[3*first],p[3*first+1],p[3*first+2]]
  const move=(i,to)=>{
    if (!moved.has(i)) moved.set(i,[p[3*i],p[3*i+1],p[3*i+2]])
    p.set(to,3*i)
  }
  for (const at of all) {
    const corners=[ids[at],ids[at+1],ids[at+2]], stays=corners.find(i=>kept[i])
    const to=stays===undefined ? home : [p[3*stays],p[3*stays+1],p[3*stays+2]]
    for (const i of corners) if (!kept[i]) move(i,to)
  }
  position.needsUpdate=true
  return ()=>{
    // The arrays may be others by now: a light map that came in adds corners behind these.
    const now=g.attributes.position
    if (!now?.array) return
    for (const [i,from] of moved) now.array.set(from,3*i)
    now.needsUpdate=true
  }
}

export function stopsOf(stage,take,at) {
  const list=take.stops, facts=list.map(()=>({ready:null,waited:0,missing:null}))
  let held=null, asked=0, looked=0, share=1, windowed=-Infinity
  const doors=new Map()              // mesh → what puts its leaves back
  const missing=stop=>[...(stage.phone ? [stop.house ?? []].flat() : roomsOf(stop)).filter(code=>!stage.houseReady(code)),...(stop.tiles ?? []).filter(name=>!stage.tileMesh(name))]
  // Everything along the way is made ready behind the title card and stays (take.whole, computers only).
  const whole=!!take.whole && !stage.phone
  let street=[]
  const point=t=>{
    const {x,z}=at(Math.min(t,take.seconds))
    return {x,z}
  }

  // What should be there at this second is asked for, once a second again as
  // long as something of it is not. A phone has room for the one it goes into.
  const near=t=>list.filter(stop=>stop.house && t>=Math.max(stop.fetch,stop.in-12) && t<stop.out+1).map(stop=>stop.house).slice(-1)
  function fetch(t,now) {
    const codes=stage.phone ? near(t) : housesAt(take,t), key=codes.join()
    if (key===held && (now<asked+1000 || codes.every(code=>stage.houseReady(code)))) return
    held=key
    asked=now
    stage.houses(codes)
  }
  function look(t,now) {
    if (now<looked+200) return
    looked=now
    list.forEach((stop,i)=>{
      const fact=facts[i]
      if (fact.ready==null && t>=stop.fetch && t<stop.drop && !missing(stop).length) fact.ready=t
      for (const {tile,shell,box} of stop.open ?? []) {
        const mesh=tile ? stage.tileMesh(tile) : stage.shellMesh(shell)
        if (!mesh || doors.has(mesh)) continue
        const boxes=stop.open.filter(row=>row.tile===tile && row.shell===shell).map(row=>row.box)
        doors.set(mesh,clearAway(mesh,boxes))
      }
    })
    // Ground and files of the street along the next part of the rail.
    if (t>=windowed+take.window/3 || t<windowed) {
      windowed=t
      const rail=[]
      for (let s=whole ? 0 : t-3;s<=(whole ? take.seconds : t+take.window);s+=.5) rail.push(point(Math.max(0,s)))
      stage.aimGround(rail,take.ground)
      stage.keepStreet([...new Set([...street,...list.filter(stop=>t>=stop.fetch && t<stop.drop).flatMap(stop=>stop.tiles ?? [])])],true)
    }
  }
  return {
    whole,
    // Behind the title card, before the way is looked over.
    gather() {
      const way=[]
      for (let s=0;s<=take.seconds;s+=.5) way.push(point(s))
      street=stage.streetAlong?.(way) ?? []
      windowed=-Infinity
    },
    loaded:()=>list.flatMap(roomsOf).every(code=>stage.houseLoaded(code)),
    // The share of the street that is there.
    street:()=>street.length ? 1-street.filter(name=>!stage.tileMesh(name)).length/street.length : 1,
    begin(t=0) {
      const rail=[]
      for (let s=t;s<=take.seconds;s+=1) rail.push(point(s))
      stage.ahead(rail,list.filter(stop=>stop.fetch<=t).flatMap(stop=>stop.tiles ?? []),3)
      windowed=-Infinity
      // What was seen behind the title card is not on the film's clock.
      for (const fact of facts) fact.ready=null
    },
    // Every frame: loads, doors, and what the walk is told of being indoors.
    tick(t,now) {
      fetch(t,now)
      look(t,now)
      const stop=inside(take,t)
      const haste=Math.max(0,...list.flatMap(({in:from,out,haste=HASTE})=>[from,out].map(door=>t>=door && t<door+AFTER ? haste : 0)))
      stage.hurryEyes(haste)
      return stop ? {indoors:!!stop.house,museum:stop.house==='BETY'} : {indoors:false,museum:false}
    },
    // The share of its pace the camera keeps, while the next house is not there.
    pace(t,ms) {
      let goal=1
      const i=list.findIndex(stop=>stop.in>t)
      if (i>=0 && list[i].in-t<BRAKE && facts[i].waited<PATIENCE) {
        const open=missing(list[i])
        if (open.length) {
          goal=CREEP+(1-CREEP)*Math.max(0,(list[i].in-t-.4)/BRAKE)**.8
          facts[i].waited+=ms*(1-share)
          facts[i].missing=open
        }
      }
      share+=(goal-share)*(1-Math.exp(-ms/350))
      if (goal===1 && share>.995) share=1
      return share
    },
    // Is what the camera reaches first there?
    first:(t=0)=>list.every(stop=>stop.fetch>t || stop.in>t+FIRST || !missing(stop).length),
    waiting:t=>list.filter(stop=>t>=stop.fetch && t<stop.drop).flatMap(missing),
    again() {
      facts.forEach(fact=>Object.assign(fact,{ready:null,waited:0,missing:null}))
      share=1
      held=null
    },
    // For the result: how long before its door each house was there.
    report:t=>list.map((stop,i)=>({name:stop.name,door:stop.in,reached:t>=stop.in,ready:facts[i].ready,waited:facts[i].waited/1000,missing:facts[i].missing})),
    release() {
      for (const back of doors.values()) back?.()
      doors.clear()
      stage.hurryEyes(0)
      stage.houses(null)
    },
  }
}
