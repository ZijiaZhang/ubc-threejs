import { wallStream } from './wall-stream.js'

// A fixed, shared set of probes. Match in world space so a facade and its
// silhouette use the same plane even when their vertex and pane IDs differ.
export function wallReflections(renderer,camera) {
  const table=()=>({value:new Float32Array(24*4)})
  const uniforms={
    wallAtlas:{value:null}, wallCount:{value:0},wallCenters:table(),
    wallNormals:table(),wallOrigins:table(),wallSizes:table(),
  }
  return {uniforms,...wallStream(renderer,camera,uniforms)}
}

