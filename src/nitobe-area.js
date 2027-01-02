import { gone } from './zone-gone.js'
// The new trees of the whole campus; ?trees=old: only the scanned ones round the Nest and in the garden.
export const newTrees=new URLSearchParams(location.search).get('trees')!=='old'
export const nitobe=new URLSearchParams(location.search).get('nitobe')!=='0'
export const fence=[[-378,62],[-371.5,75],[-369.5,86],[-385,104],[-412,118],[-440,133],[-461,140],[-463,100],[-463,60],[-457,0],[-447,-14],[-426,-14],[-411,14.5],[-402,30],[-396.6,33.3],[-391.4,43]]
const region=[[-472,-25],[-424,-25],[-400,8],[-384,37],[-371,60],[-357,90],[-345,118],[-338,150],[-468,152]]
const inside=ring=>(x,z)=>{
  if (!nitobe || x<-475 || x>-335 || z<-26 || z>153) return false
  return within(ring,x,z)
}
function within(ring,x,z) {
  let odd=false
  for (let i=0,j=ring.length-1;i<ring.length;j=i++) {
    const [a,b]=ring[i],[c,d]=ring[j]
    if ((b>z)!==(d>z) && x<(c-a)*(z-b)/(d-b)+a) odd=!odd
  }
  return odd
}
export const inGarden=inside(fence)
// The student Nest, same trial: ?nest=0 shows the old trees there.
export const nest=new URLSearchParams(location.search).get('nest')!=='0'
const around=[[150,-74],[180,-84],[215,-92],[300,-112],[345,-112],[345,-50],[332,90],[376,98],[376,146],[312,150],[304,160],[268,160],[262,145],[200,145],[200,60],[186,45],[186,31],[168,31],[164,12],[150,12]]
// Main Mall, the library and the west side, same trial: every census tree there is drawn anew (the default since 2026-12-31, ?trees=old: as before;
// ?zone=0 shows the old ones). The list holds the places of the old trees that go.
export const zone=nest && newTrees && new URLSearchParams(location.search).get('zone')!=='0'
const going=new Set()
if (zone) for (let i=0;i<gone.length;i+=2) going.add(Math.round(gone[i]*2)+','+Math.round(gone[i+1]*2))
const goes=(x,z)=>{const a=Math.round(x*2), b=Math.round(z*2);for (let i=-1;i<2;i++) for (let j=-1;j<2;j++) if (going.has((a+i)+','+(b+j))) return true;return false}
// The planted woods of the beach keep off the new trees: none within about 4 m, and none in the birch grove on
// NW Marine Drive (street view, August 2024: slender birches over open ground).
const held=new Set()
if (zone) for (let i=0;i<gone.length;i+=2) held.add(Math.floor(gone[i]/2)+','+Math.floor(gone[i+1]/2))
export const crowded=(x,z)=>{
  if (!zone) return false
  if (Math.hypot(x+484,z-278)<36) return true
  if (Math.hypot(x-282.5,z+434.5)<2) return true      // a maple of the beach list in the crown of the big fir before Iona
  const a=Math.floor(x/2), b=Math.floor(z/2)
  for (let i=-2;i<3;i++) for (let j=-2;j<3;j++) if (held.has((a+i)+','+(b+j))) return true
  return false
}
const garden=inside(region)
export const cleared=(x,z)=>garden(x,z) || (zone && goes(x,z)) || (nest && x>=150 && x<=376 && z>=-112 && z<=160 && within(around,x,z))
