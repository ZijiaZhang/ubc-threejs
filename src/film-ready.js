// Is the place in front of the camera complete, in every way that shows?
//
// The film's first picture waits behind the title card until this says yes,
// and the slow pass counts only frames during which nothing was arriving. The answer is
// read from the walk's own counters once a frame (stage, main.js). It imports
// nothing and needs no page: tools/film-run-test.mjs runs it in node.
//
// Two kinds of unrest:
//   loading   something is on its way: the area around the camera, scene
//             files (models and textures), light pages (fetched, decoded or
//             waiting for the graphics card), sheets and layers of the glass
//             walls, the reflection map of the place.
//   settling  everything is there and the picture still changes: a reflection
//             map or a glass wall fading in, page light spreading outward (a
//             phone lights a place from the camera outward as pages come in),
//             a live reflection being captured, the sun's shadows drawn again
//             because something arrived, a long frame (a shader, an upload).
// A phone keeps only what the current view needs, so all of this happens again
// wherever the camera comes to: the pass says how much of it arrived on the way.
const sum=list=>list.reduce((a,b)=>a+b,0)
// atlas-light.js: the states in which a light page is being worked on.
const WORKING=new Set(['Indexing','UVs','Textures','Queued'])

export const LOADING={area:'the area',files:'scene files',light:'light pages',walls:'glass walls',maps:'the reflection map'}
export const SETTLING={fade:'the reflection map fading in',wallfade:'glass walls fading in',pages:'page light spreading',range:'page light spreading',
  glass:'reflections being captured',shadow:'shadows being drawn again',stall:'long frames'}
// How long each must have been quiet, ms. A load has the time of two rounds of
// the walk's search for what is in view (170 ms each, and a phone asks for a
// facade only when it has been in view for 240 ms); a fade its own length.
const REST={fade:100,wallfade:100,pages:300,range:100,glass:450,shadow:100,stall:150}
export const STALL=120             // ms: a frame this long behind the card means work was done in it

export function watcher(stage) {
  const quiet=stage.phone ? 600 : 350
  const seen=new Map()             // reason → when it was last true
  let frames=0, calm=0, before=null, moved=0, tally=''
  const rest=reason=>reason in LOADING ? quiet : REST[reason]

  function read(now,{still=false,gap=0}={}) {
    const loading=[], settling=[]
    const queue=stage.traffic?.(), light=stage.atlasTraffic?.(), stats=stage.renderStats?.() ?? {}
    const walls=stage.walls?.(), map=stage.panorama?.(), range=stage.lightRange?.() ?? null
    if (stage.pending) loading.push('area')
    if (queue && sum(queue.active)+sum(queue.waiting)) loading.push('files')
    if (light && light.active+light.waiting || WORKING.has(stats.phase)) loading.push('light')
    if (walls && (walls.loading || walls.missing)) loading.push('walls')
    if (map && !map.failed && map.wanted>=0 && map.current!==map.wanted) loading.push('maps')
    if (map && (map.wanted<0 ? map.current>=0 : map.current===map.wanted && map.fade<1)) settling.push('fade')
    if (walls?.fading) settling.push('wallfade')
    if (before) {
      if (stats.pages!==before.pages) settling.push('pages')
      // Six metres a second: the last three metres of a range of sixty and more.
      if (range!=null && before.range!=null && gap>0 && Math.abs(range-before.range)>.006*gap) settling.push('range')
      if (stats.glass!==before.glass) settling.push('glass')
    }
    // With ?fast=1 on a computer the live reflection is first prepared beside
    // the walk and nothing is captured meanwhile (gpu-renderer.js). Without the
    // switch this is never set.
    if (stage.light?.display?.().reflectionsPending && !settling.includes('glass')) settling.push('glass')
    // Only a camera at rest says something with these two: a moving one draws
    // its shadows again as it goes, and its long frames are its own.
    if (still && stage.light?.display?.().shadowUpdated && frames>1) settling.push('shadow')
    if (still && gap>=STALL && frames>1) settling.push('stall')
    before={pages:stats.pages,glass:stats.glass,range}
    for (const reason of loading) seen.set(reason,now)
    for (const reason of settling) seen.set(reason,now)
    frames++
    calm=loading.length || settling.length ? 0 : calm+1
    // Does the loading get anywhere? Bytes unpacked, a shorter queue, a light
    // page or a wall in place, another step of the work, another thing waited for.
    const next=[queue?.decoded,queue && sum(queue.active)+sum(queue.waiting),light && light.active+light.waiting,stats.phase,stats.pages,
      walls?.active,walls?.pages,walls?.missing,map?.current,...loading].join()
    if (next!==tally) {
      tally=next
      moved=now
    }
    return {loading,settling}
  }
  const last=(now,names)=>Math.max(-Infinity,...Object.keys(names).map(reason=>seen.get(reason) ?? -Infinity))
  // What is not quiet for long enough yet, loads first.
  function open(now) {
    const out=[]
    for (const names of [LOADING,SETTLING])
      for (const reason of Object.keys(names)) if (seen.has(reason) && now-seen.get(reason)<rest(reason)) out.push(reason)
    return out
  }
  return {
    quiet,read,open,
    // Another place: nothing counts that was true of the last one. The area
    // around a new place is asked for in the frame after the camera got there.
    reset(now) {
      seen.clear()
      seen.set('area',now)
      frames=calm=0
      before=null
      moved=now
      tally=''
    },
    // Nothing on its way for long enough (the files are there).
    loaded:now=>now-last(now,LOADING)>=quiet,
    // And nothing changes any more, for a few frames.
    complete:now=>frames>=4 && calm>=3 && !open(now).length,
    sinceLoad:now=>now-last(now,LOADING),
    sinceProgress:now=>now-moved,
  }
}

export const label=reason=>LOADING[reason] ?? SETTLING[reason] ?? reason
// 'light pages and glass walls'
export function listed(reasons) {
  const words=[...new Set(reasons.map(label))]
  return words.length>1 ? words.slice(0,-1).join(', ')+' and '+words.at(-1) : words[0] ?? ''
}
