// A picture for a reflection is a few hundred points wide and is seen through ripples or dark glass. It cost half as much as the
// picture of the walk: blades of the lawn thinner than its points, every leaf of the trees at hand. Without the blades the ground
// below them shows its own grass, and the trees at hand carry as many leaves as they do in the shadow. ?lean=0: everything, as before.
// Between two of its pictures a reflection moves along with every step of the walker, see gpu-reflections.js. ?steadymirror=0: without.
export const moves=new URLSearchParams(location.search).get('steadymirror')!=='0'
const on=new URLSearchParams(location.search).get('lean')!=='0', hidden=[]
let deep=0
// Asked by gpu-parts.js.
export const isLean=()=>deep>0
// without: names of what this mirror never shows, asked of the children of the scene and of theirs.
export function lean(scene,run,without) {
  if (!on || deep) return run()
  deep++
  for (const o of scene.children) if (o.visible && o.name==='Sod') {
    o.visible=false
    hidden.push(o)
  }
  if (without) for (const a of scene.children) for (const o of a.isMesh ? [a] : a.children) if (o.visible && without.test(o.name)) {
    o.visible=false
    hidden.push(o)
  }
  try {return run()} finally {
    for (const o of hidden) o.visible=true
    hidden.length=0
    deep--
  }
}
