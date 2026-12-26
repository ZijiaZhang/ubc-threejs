import * as T from 'three'
import { gpuMode } from './gpu-mode.js'
import { crownLighting } from './leaf-light.js'

// Four orthographic views of the same surveyed oak. Mirror the back four
// azimuths. The depth pass selects its view from the sun, not the walker.
export function distantOak(map,eye,shadowOnly) {
  const limits=new T.Vector4()
  const geometry=new T.PlaneGeometry(13,13).translate(0,5,0)
  const material=new T.MeshLambertMaterial({
    map,alphaTest:.36,shadowSide:T.DoubleSide,vertexColors:false,
  })
  const open=1.54 // as canopyShader in oaks.js has it for the near leaves
  if (gpuMode) material.userData.crown={open}
  const depth=shadowOnly ? new T.MeshDepthMaterial({depthPacking:T.RGBADepthPacking}) : null
  const pass=depth??material
  pass.customProgramCacheKey=()=> 'mall-oak-impostor'
  pass.onBeforeCompile=shader=>{
    shader.uniforms.oakEye={value:eye}
    shader.uniforms.oakLimits={value:limits}
    shader.vertexShader=/* glsl */ `
      uniform vec3 oakEye;
      uniform vec4 oakLimits;
      varying vec2 coverage;
    `+shader.vertexShader.replace('#include <uv_vertex>',`
      vec3 root=instanceMatrix[3].xyz;
      float d=length(oakEye.xz-root.xz);
      coverage=vec2(smoothstep(oakLimits.x,oakLimits.y,d),smoothstep(oakLimits.z,oakLimits.w,d));
      vec2 v=isOrthographic ? vec2(viewMatrix[0].z,viewMatrix[2].z) : cameraPosition.xz-root.xz;
      vec2 front=normalize(v+vec2(1.e-6,0.));
      vec2 side=vec2(front.y,-front.x);
      vec2 bx=instanceMatrix[0].xz, bz=instanceMatrix[2].xz;
      float a=atan(dot(front,bx),dot(front,bz));
      float k=mod(floor(a*1.27323954+.5),8.);
      vec2 cell=vec2(mod(k,2.),floor(mod(k,4.)*.5));
      vMapUv=.5*(cell+vec2(k>=4.?1.-uv.x:uv.x,1.-uv.y));
    `).replace('#include <defaultnormal_vertex>',`
      vec2 n=side*(uv.x-.5)*1.7+front*.58;
      vec3 transformedNormal=mat3(viewMatrix)*vec3(n.x,(uv.y-.43)*1.85,n.y);
    `).replace('#include <project_vertex>',`
      vec2 xz=position.x*length(bx)*side;
      vec3 p=root+vec3(xz.x,position.y*instanceMatrix[1].y,xz.y);
      vec4 worldPosition=vec4(p,1.);
      vec4 mvPosition=viewMatrix*worldPosition;
      gl_Position=projectionMatrix*mvPosition;
    `).replace('#include <worldpos_vertex>','')
    shader.fragmentShader='varying vec2 coverage;\n'+shader.fragmentShader
      .replace('#include <clipping_planes_fragment>',`
        #include <clipping_planes_fragment>
        float mask=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));
        if(mask>=coverage.x || mask<coverage.y) discard;
      `).replace('#include <map_fragment>',`
        vec4 crown=texture2D(map,vMapUv,-.55);
        crown.rgb/=max(crown.a,.01);
        diffuseColor*=sRGBTransferEOTF(crown);
      `)
    if (!depth) crownLighting(shader,open,'xz')
  }
  return {card:true,tier:4,first:shadowOnly?3:4,last:shadowOnly?4:5,
    geometry,material,depth,limits,shadowOnly}
}
