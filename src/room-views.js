import * as T from 'three'

// What the floors, the metal and the glass of a room mirror: one panorama per
// space from export_rooms.py, in the building's own frame. Four layers each:
// day, evening, night, and the light of the lamps on everything around.
export const LIMIT=12

export function roomViews({walk,view:[width,max],contact},bytes,floor) {
  const {spaces,turn}=walk, height=width/2, data=new Uint8Array(bytes)
  if (spaces.length>LIMIT || data.length!==spaces.length*4*4*width*height) throw Error('Unexpected room panorama size')
  const map=new T.DataArrayTexture(data,width,height,4*spaces.length)
  map.wrapS=T.RepeatWrapping
  map.magFilter=T.LinearFilter
  map.minFilter=T.LinearMipmapLinearFilter
  map.generateMipmaps=true
  map.needsUpdate=true
  const boxes=Array.from({length:3*LIMIT},()=>new T.Vector4())
  spaces.forEach(({box,eye},i)=>{
    boxes[3*i].fromArray([...box.slice(0,3),0])
    boxes[3*i+1].fromArray([...box.slice(3),0])
    boxes[3*i+2].fromArray([...eye,0])
  })
  // Seen from above, 4 cm a pixel: how open the ground floor is at its feet
  const [u,v,across,deep,step]=contact ?? [0,0,1,1,1], shade=contact ? new Uint8Array(floor) : new Uint8Array([255])
  if (shade.length!==across*deep) throw Error('Unexpected size of the floor shadows')
  const feet=new T.DataTexture(shade,across,deep,T.RedFormat)
  feet.unpackAlignment=1
  feet.magFilter=T.LinearFilter
  feet.minFilter=T.LinearMipmapLinearFilter
  feet.generateMipmaps=true
  feet.needsUpdate=true
  // The roughness below is in levels of a panorama of 128.
  boxes[0].w=Math.log2(width/128)
  const a=turn*Math.PI/180
  return {roomMap:{value:map},roomFeet:{value:feet},roomPlan:{value:new T.Vector4(u,v,1/(across*step),1/(deep*step))},roomBoxes:{value:boxes},
    roomFrame:{value:new T.Vector4(Math.cos(a),Math.sin(a),spaces.length,max)}}
}

