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

export const wallShader=/* glsl */ `
  uniform highp sampler2DArray wallAtlas;
  uniform int wallCount;
  uniform highp vec4 wallCenters[24],wallNormals[24],wallOrigins[24],wallSizes[24];

  vec3 wallRadiance(vec2 uv,float layer) {
    vec3 q=textureLod(wallAtlas,vec3(uv,layer),0.).rgb;
    return q*q/max(vec3(.0078),vec3(1.)-q*q);
  }
  vec3 wallEnvironment(vec3 R,vec3 P,vec3 origin,vec3 N,vec3 fallback) {
    if(wallCount==0) return fallback;
    vec2 layer=vec2(0.),weight=vec2(0.);
    float group=-1., best=0.;
    for(int i=0;i<24;i++){
      if(i>=wallCount) break;
      vec3 offset=origin-wallOrigins[i].xyz;
      // A third of a metre: crossing.js sets a building back by a hair while it changes.
      if(dot(offset,offset)>.1) continue;
      vec3 plane=wallNormals[i].xyz;
      vec3 delta=P-wallCenters[i].xyz;
      float alignment=abs(dot(N,plane));
      float gap=abs(dot(delta,plane));
      if(alignment<.96 || gap>2.0) continue;
      vec2 extent=wallSizes[i].xy*.5;
      vec3 tangent=dot(plane.xz,plane.xz)<1.e-12 ? vec3(1.,0.,0.) : normalize(vec3(-plane.z,0.,plane.x));
      vec2 outside=abs(vec2(dot(delta,tangent),dot(delta,cross(tangent,plane))))-extent;
      // Feather adjoining segments of a long wall. A parallel pane in a
      // different recess should keep its own probe, even at grazing angles.
      float edge=max(outside.x,outside.y);
      float mask=1.-smoothstep(-.35,1.65,edge);
      float w=wallCenters[i].w*mask*(1.-smoothstep(.23,2.,gap))*smoothstep(.96,.997,alignment);
      float score=w/(1.+8.*gap+3.*max(edge,0.));
      float id=wallSizes[i].z;
      if(score>best) {
        // Only two segments from the same fitted plane can crossfade.
        // Parallel walls of a double facade have distinct IDs.
        weight=vec2(w,id==group?weight.x:0.);
        layer=vec2(wallNormals[i].w,layer.x);
        group=id;
        best=score;
      } else if(id==group && w>weight.y) {
        weight.y=w;
        layer.y=wallNormals[i].w;
      }
    }
    if(weight.x<=0.) return fallback;
    vec2 uv=vec2(atan(R.z,R.x)*.1591549431,asin(clamp(R.y,-1.,1.))*.3183098862)+.5;
    vec3 a=wallRadiance(uv,layer.x);
    if(weight.y>.001) a=mix(a,wallRadiance(uv,layer.y),weight.y/(weight.x+weight.y));
    // The sun itself comes from the light, not from its picture.
    a*=min(1.,1.5/max(.001,max(a.r,max(a.g,a.b))));
    return mix(fallback,a,min(1.,weight.x+weight.y));
  }
`
