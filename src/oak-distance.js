import * as T from 'three'

// Four orthographic views of the same surveyed oak. Mirror the back four
// azimuths. The depth pass selects its view from the sun, not the walker.
export function distantOak(map,eye,shadowOnly) {
  const limits=new T.Vector4()
  const geometry=new T.PlaneGeometry(13,13).translate(0,5,0)
  const material=new T.MeshLambertMaterial({
    map,alphaTest:.36,shadowSide:T.DoubleSide,vertexColors:false,
  })
  const open=1.54 // as canopyShader in oaks.js has it for the near leaves
  material.userData.crown={open}
  const depth=shadowOnly ? new T.MeshDepthMaterial({depthPacking:T.RGBADepthPacking}) : null
  return {card:true,tier:4,first:shadowOnly?3:4,last:shadowOnly?4:5,
    geometry,material,depth,limits,shadowOnly}
}
