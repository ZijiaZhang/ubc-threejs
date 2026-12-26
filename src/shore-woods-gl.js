// gpu-shore-woods.js for the original WebGL renderer. Keep both alike.
import * as T from 'three'
import { leafLighting } from './leaf-light.js'

const rows=/* glsl */ `
  attribute vec4 root, pose, more, low, mid, top, sunny;
`
const light=/* glsl */ `
  vec4 woodsLight(float part) {
    return mix(mix(low,mid,clamp((part-.30)/.32,0.,1.)),top,clamp((part-.62)/.30,0.,1.));
  }
  // No two trees have the same green: lighter and darker ones, bluer and
  // yellower ones, and one broadleaf in eight is olive.
  vec3 woodsEach(float tone, float own, float form) {
    float olive=step(.875,fract(own*7.3))*step(form,3.5);
    return mix(.84,1.13,tone)*mix(vec3(.94,1.,1.07),vec3(1.06,1.01,.94),fract(own*3.7))*mix(vec3(1.),vec3(1.05,1.02,.86),olive);
  }
  float woodsSun(float part) {
    return min(1.,1.15*mix(mix(sunny.x,sunny.y,clamp((part-.30)/.32,0.,1.)),sunny.z,clamp((part-.62)/.30,0.,1.)));
  }
`
const plantVertex=/* glsl */ `
  float woodsRise=position.y*pose.z;
  vec2 woodsAt=vec2(position.x*pose.x+position.z*pose.y,position.z*pose.x-position.x*pose.y)+more.xy*woodsRise;
  transformed=vec3(root.x+woodsAt.x,root.y+woodsRise,root.z+woodsAt.y);
`
const cardVertex=/* glsl */ `
  vec2 front=normalize((isOrthographic ? vec2(viewMatrix[0].z,viewMatrix[2].z) : cameraPosition.xz-root.xz)+vec2(.00001,0.));
  vec2 right=vec2(front.y,-front.x);
  int woodsForm=int(more.w+.5);
  vec4 box=spans[woodsForm];
  float woodsWide=length(pose.xy);
  vec2 m=vec2(front.x*pose.x-front.y*pose.y,front.x*pose.y+front.y*pose.x);
  // sides: painted sides of the picture, and which picture it is.
  float woodsSides=mod(box.w,8.), index=mod(floor(atan(m.x,m.y)*woodsSides/PI+.5)+2.*woodsSides,2.*woodsSides);
  bool woodsBack=index>=woodsSides;
  vec4 cell=cells[int(box.w/8.)*4+int((woodsBack ? index-woodsSides : index)+.5)];
  vec2 woodsUV=cell.xy+vec2(woodsBack ? 1.-uv.x : uv.x,uv.y)*max(cell.zw-vec2(2./2048.,2./1024.),0.)+vec2(1./2048.,1./1024.);
  float up=mix(box.y,box.z,position.y)*pose.z, out_=position.x*box.x*woodsWide;
  transformed=vec3(root.x+right.x*out_+more.x*up,root.y+up,root.z+right.y*out_+more.y*up);
`
// The wax of a leaf mirrors the sky from every side: this takes the harsh
// yellow out of the green, most of all in the shade.
const veil='const vec3 veil=vec3(.017,.018,.024);\n'
const cardUniforms=(cells,spans)=>`uniform vec4 cells[${cells.length}], spans[${spans.length}];\n`
const thin=/* glsl */ `
  vec2 woodsX=dFdx(vMapUv*woodsSize), woodsY=dFdy(vMapUv*woodsSize);
  float woodsLevel=clamp(.5*log2(max(dot(woodsX,woodsX),dot(woodsY,woodsY))),0.,5.);
`
// Every leaf of a far picture takes its shadow where the painted relief puts it.
const relief=T.ShaderChunk.lights_fragment_begin.replace('vDirectionalShadowCoord[ i ]','vDirectionalShadowCoord[ i ]+vec4(vForth*(.05+1.05*depth_*woodsBump.z)+vSide*.3*slope_.x+vUp*.35*slope_.y,0.)')
// Far leaves hide each other's gloss: a crown against the light stays dark,
// and no leaf turns white against the sun.
// Less light comes through a leaf than on the campus, and it is less yellow.
// The sky in the wax is not in the light of the sun: a sunny leaf is yellow green.
const matt=(source,leafy)=>source.replace('min(vec3(.19,.32,.11),diffuseColor.rgb*vec3(.63,.72,.37)',`min(vec3(.13,.22,.07),max(diffuseColor.rgb-veil*${leafy},0.)*vec3(.50,.60,.26)`)
  .replace('vec3(wax)','vec3(min(wax,.011)*(1.-.8*smoothstep(30.,150.,length(vViewPosition))))')
  .replace('irradiance * BRDF_Lambert( material.diffuseColor );',`irradiance * BRDF_Lambert( max(material.diffuseColor-veil*${leafy},0.)*mix(vec3(1.),vec3(.91,1.02,.60),${leafy}) );`)
// The camera trembles by less than a pixel while the picture is averaged over
// time; then the noise moves too and the dots melt.
const turning='#include <project_vertex>\n vTurn=abs(projectionMatrix[2].x)+abs(projectionMatrix[2].y)>0. ? turn : 0.;'
const dither=twigs=>/* glsl */ `
  #include <alphatest_fragment>
  ${twigs ? 'if (vTwig<-.5) discard;' : ''}
  float woodsNoise=fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715)))+vTurn);
  if (woodsNoise>=vFade.x || woodsNoise<vFade.y || woodsNoise>=smoothstep(.35,1.1,length(vViewPosition))) discard;
`

// At night eyes see little colour, and the sky keeps a crown from going black.
const nightly=own=>`
  diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.85,1.,.95)*dot(diffuseColor.rgb,vec3(.25,.60,.15)),.6*moon);
  totalEmissiveRadiance+=moon*vec3(.0024,.0037,.0033)*(${own});
`
// Past the shadow map the traced share of the sun takes over; between the
// leaves of one crown their own depth stands for what no map can resolve.
const open_=(own,depth)=>/* glsl */ `
  #include <lights_fragment_end>
  reflectedLight.indirectDiffuse*=(.40+.60*${own})*1.2;
  reflectedLight.directDiffuse*=mix(1.,vShare,smoothstep(shadowed.x,shadowed.y,vViewPosition.z))*mix(1.,pow(min(1.,${own}*1.25),.8),${depth});
`

export function woodsSkins({lowTone=[.9,.9,2.2],leaves,cells,spans,leafTones,barkTones,cardTones,sun,mobile,sheet:leafSheet}) {
  // The trees of the outer map have tones made for the node renderers. Here the
  // same leaf comes out darker and with less red. Those of the beaches keep theirs.
  if (!mobile) {
    const warm=new T.Vector4(1.26,1.14,1,1), own=leafTones.map(t=>t.w>0)
    leafTones=leafTones.map((t,i)=>own[i] ? t.clone().multiply(warm) : t)
    cardTones=cardTones.map((t,i)=>own[i] ? t.clone().multiply(warm) : t)
    lowTone=[lowTone[0]*1.35,lowTone[1]*1.15,lowTone[2]]
  }
  const window_=()=>({value:new T.Vector4(-2,-1,1e5,2e5)})
  const L0=window_(), L1=window_(), L2=window_(), Lcard=window_(), Lbrush=window_(), low0=window_(), low1=window_(), low2=window_()
  const sheet={value:new T.Vector2(55,75)}, clock={value:0}, toSun=new T.Vector3(), shadowed={value:new T.Vector2(140,225)}, turn={value:0}, moon={get value() { return sun?.userData.night ? 1 : 0 }}

  // Sun flecks: holes across the sun that go through every crown behind each
  // other, a tenth of the area, from a hand to more than a metre wide.
  const flecks=/* glsl */ `
    vec3 woodsU=normalize(cross(toSun,vec3(0.,1.,0.))), woodsV=cross(woodsU,toSun);
    vHole=vec3(dot(transformed,woodsU),dot(transformed,woodsV),HOLED);
  `, holes=/* glsl */ `
    #include <alphatest_fragment>
    if (vHole.z>.5) {
      vec2 q=vHole.xy;
      float hole=sin(q.x*2.1+1.7*sin(q.y*.83+.6))*sin(q.y*2.4+1.9*sin(q.x*.71))
        +.45*sin(q.x*6.3+q.y*2.1+2.*sin(q.y*1.9))*sin(q.y*5.7-q.x*1.3+1.4*sin(q.x*2.7))
        +.40*sin(q.x*.23+1.3*sin(q.y*.17))*sin(q.y*.29+1.1*sin(q.x*.13));
      if (hole>.72) discard;
    }
  `
  const sunward={get value() { return toSun.copy(sun.position).normalize() }}
  function depth(map,card) {
    const m=new T.MeshDepthMaterial({depthPacking:T.RGBADepthPacking,map,alphaTest:.45,side:T.DoubleSide})
    m.customProgramCacheKey=()=>'woods-depth-'+card
    m.onBeforeCompile=shader=>{
      shader.uniforms.cells={value:cells}
      shader.uniforms.spans={value:spans}
      shader.uniforms.toSun=sunward
      shader.vertexShader=rows+(card ? cardUniforms(cells,spans) : 'attribute vec4 leaf;\n')+'uniform vec3 toSun; varying vec3 vHole;\n'+shader.vertexShader
        .replace('#include <begin_vertex>','#include <begin_vertex>\n'+(card ? cardVertex+'vMapUv=woodsUV;' : plantVertex)+flecks.replace('HOLED',card ? '1.' : 'step(.25,leaf.w)'))
      shader.fragmentShader='varying vec3 vHole;\n'+shader.fragmentShader.replace('#include <alphatest_fragment>',holes)
    }
    return m
  }
  function base(map,key,patch) {
    const m=new T.MeshLambertMaterial({map,side:T.DoubleSide,alphaTest:.45})
    m.shadowSide=T.DoubleSide
    m.userData.vertexLight=true
    m.defines={LEAVES:1} // for the street lanterns, street-light.js
    const mine=shader=>patch(shader,m.onBeforeCompile!==mine)
    m.onBeforeCompile=mine
    m.customProgramCacheKey=()=>'woods-'+key
    return m
  }
  const flatNormal='float faceDirection=1.; vec3 normal=normalize(vNormal); vec3 nonPerturbedNormal=normal;'

  function plant(limit,wind,depth_=.45,low=false,fine=0) {
    const close=fine===1 || mobile && fine===2   // the nearest shape there is
    const m=base(leaves,'plant-'+wind+'-'+depth_+low+fine,(shader,bound)=>{
      Object.assign(shader.uniforms,{window_:limit,breeze:clock,turn,moon,shadowed,woodsSize:{value:new T.Vector2(leafSheet,leafSheet)},leafTones:{value:leafTones},barkTones:{value:barkTones}})
      shader.vertexShader=rows+`${low ? 'varying float vDull; ' : `varying float vNeedle; uniform vec4 leafTones[${spans.length}], barkTones[${spans.length}]; varying float vAlone;`} attribute vec4 leaf; uniform float turn; varying float vTurn; uniform vec4 window_; uniform float breeze; varying float vShare, vTwig; varying vec4 vLeaf; varying vec2 vFade; varying vec3 vShade;\n`+light+shader.vertexShader
        .replace('#include <beginnormal_vertex>',/* glsl */ `
          float across=dot(pose.xy,pose.xy);
          vec3 objectNormal=normalize(vec3((normal.x*pose.x+normal.z*pose.y)/across,normal.y/pose.z,(normal.z*pose.x-normal.x*pose.y)/across));
        `)
        .replace('#include <begin_vertex>',/* glsl */ `
          #include <begin_vertex>
          ${plantVertex}
          ${low ? '// Low plants keep the slope of the ground in the place of the sun.\n transformed.y+=dot(woodsAt,sunny.xy);' : ''}
          ${wind ? `transformed+=vec3(.020,.004,.010)*(sin(dot(transformed.xz,vec2(.32,.24))+breeze*1.4)
            +.45*sin(transformed.y*3.1+transformed.x*1.9+breeze*3.3))*leaf.z*${wind.toFixed(1)};` : ''}
          float woodsPart=position.y*more.z, woodsFar=length(cameraPosition.xz-root.xz);
          vFade=vec2(smoothstep(window_.x,window_.y,woodsFar),smoothstep(window_.z,window_.w,woodsFar));
          vLeaf=vec4(leaf.xyz,step(.25,leaf.w));
          ${low ? 'vDull=pose.w>1.5 && pose.w<2.5 ? 0. : .85;' : ''}
          vShare=${low ? '1.' : 'woodsSun(woodsPart)'};
          // Twigs end above the heads of people on a trail; a bough goes as a whole, and so does a tip that droops far from the trunk.
          vTwig=sunny.w<.05 ? 1. : leaf.w<.25 ? (${low ? 'false' : 'leaf.w>.1 && leafTones[int(more.w+.5)].w>.25'} ? position.y*pose.z-.05 : min(leaf.y*pose.z/more.z,${low ? 'false' : 'leafTones[int(more.w+.5)].w>0.'} && length(woodsAt)>.14*pose.z/more.z ? position.y*pose.z-.45 : 1e3))-sunny.w : (leaf.w*2.008-1.008)*pose.z/more.z-sunny.w+${low ? '.2-.9*fract(leaf.y*7.3)' : '(leafTones[int(more.w+.5)].w>.25 ? -.05-.45*fract(leaf.y*7.3) : .2-.9*fract(leaf.y*7.3))'};
          ${low ? 'float woodsDeep=leaf.y;' : 'vNeedle=uv.y>.2502 && uv.y<.4998 && leafTones[int(more.w+.5)].w>0. ? step(.25,leaf.w) : 0.; float woodsDeep=vNeedle>.5 ? .22+.62*leaf.y : leaf.y;'}
          vec3 shade=pow(mix(vec3(.62,.70,.74),vec3(1.08,1.06,1.02),woodsDeep)*woodsEach(clamp(pose.w,0.,1.),root.w,more.w)*mix(vec3(1.),vec3(.62,.95,1.02),clamp(-pose.w,0.,1.)),vec3(2.2))*(pose.w>3.5 ? vec3(1.12,1.03,1.65) : pose.w>2.5 ? vec3(1.30,.90,.66) : pose.w>1.5 ? mix(vec3(.95,.42,.36),vec3(2.5,1.0,.66),fract(leaf.y*5.3+root.w)) : vec3(1.));
          vec3 bark=mix(vec3(.72),vec3(1.1),clamp(pose.w,0.,1.))*mix(.62,1.,smoothstep(0.,.07,woodsPart));
          // Moss on the north side of every second trunk, as high as a man.
          bark*=mix(vec3(1.),vec3(.46,.74,.22),step(.5,fract(root.w*5.1))*smoothstep(-.1,.75,-objectNormal.z-.25*objectNormal.x+.35*sin(woodsRise*3.1+root.w*40.))*(1.-smoothstep(.9,2.6,woodsRise)));
          ${low ? `// Those of the park in measured leaf colours. The painted leaves are bluer than real ones.\n shade*=mix(uv.y>.5 && uv.y<.75 && pose.w<1.5 ? vec3(1.42,1.05,.82) : vec3(1.),vec3(${lowTone.map(v=>v.toFixed(3))}),more.w);` : '// The colours of a sort: purple plum and green cherry share their leaves.\n bark*=barkTones[int(more.w+.5)].xyz; shade*=leafTones[int(more.w+.5)].xyz; vAlone=leafTones[int(more.w+.5)].w*step(.25,leaf.w);'}
          vShade=mix(bark,shade,vLeaf.w);
        `)
        .replace('#include <project_vertex>',(bound ? 'vBakedLight=woodsLight(woodsPart); vBakedLight.a=pow(vBakedLight.a,.62);\n' : '')+turning)
      shader.fragmentShader=veil+(low ? 'const float vAlone=0.; varying float vDull; ' : 'varying float vAlone, vNeedle; ')+'uniform float moon; varying float vTurn, vShare, vTwig; varying vec4 vLeaf; varying vec2 vFade; varying vec3 vShade; uniform vec2 woodsSize, shadowed;\n'+matt(leafLighting(shader.fragmentShader
        .replace('#include <normal_fragment_begin>',flatNormal)
        .replace('#include <map_fragment>',thin+`
          ${fine ? `// A card of a conifer of the outer map shows sprays of half the size, further away of a third, else a bough reads as one big leaf. Those of cedars hang in strings, whole ones close by.
          bool woodsFine=vNeedle>.5, woodsFir=vMapUv.x>.5; vec2 woodsSet=woodsFir ? vec2(${Math.max(2,fine)}.) : vec2(${close ? '3.,1.' : '4.,2.'}), woodsCell=vMapUv*4., woodsSmall=woodsSet*fract(woodsCell), woodsAt_=vMapUv, woodsKeen=woodsFine ? ${fine===3 ? '.60' : fine===1 ? '.36' : '.48'}*woodsSet : vec2(.732);
          // Every other column is set half a spray lower, that no rows show. Past the first metres those of firs stand close, and the blurred outline of the one big spray keeps the shape of the bough.
          vec4 woodsBox=${fine>1 ? 'woodsFir ? vec4(.66,.93,.20,.05) : ' : ''}vec4(.97,.97,.015,.015);
          if (woodsFine) woodsAt_=(floor(woodsCell)+woodsBox.zw+woodsBox.xy*fract(woodsSmall+vec2(0.,${close ? '(woodsFir ? .5 : 0.)' : '.5'}*floor(woodsSmall.x))))/4.;
          vec4 texel=textureGrad(map,woodsAt_,dFdx(vMapUv)*woodsKeen,dFdy(vMapUv)*woodsKeen);
          if (woodsFine) woodsLevel=min(5.,woodsLevel+log2(woodsFir ? ${Math.max(2,fine)}. : ${close ? '1.7' : '3.'}));
          ${fine>1 ? 'if (woodsFine && woodsFir) texel.a*=smoothstep(.16,.40,textureLod(map,vMapUv,4.5).a);' : ''}` : 'vec2 woodsAt_=vMapUv; vec4 texel=texture2D(map,vMapUv,-.45);'}
          vec3 tint=texel.rgb*vShade;
          ${low ? '' : '// The foot of a spray lies in the shade of its needles.\n tint*=mix(1.,mix(1.24,.70,fract(woodsAt_.y*4.)),vNeedle);'}
          ${low ? '// The heads of cattails are dull brown, no glowing embers against the sun. Fallen leaves may be red.\n tint=mix(tint,vec3(.60,.42,.27)*dot(tint,vec3(.35,.5,.15)),smoothstep(1.5,2.4,tint.r/(tint.g+.001))*vDull);' : ''}
          // A card seen from its edge would smear into a streak: its leaves shrink away before. Boughs of conifers lie flat and stay longer.
          ${low ? 'const float woodsTurned=1.;' : `float woodsTurned=abs(dot(normalize(cross(dFdx(vViewPosition),dFdy(vViewPosition))),normalize(vViewPosition)));
          woodsTurned=mix(1.,vMapUv.y<.25 ? (fract(vMapUv.x*2.)>.5 ? smoothstep(.20,.62,woodsTurned) : smoothstep(.12,.46,woodsTurned)) : smoothstep(.05,.22,woodsTurned),vLeaf.w);`}
          diffuseColor=vec4(tint+veil*vLeaf.w,texel.a*(1.+(vMapUv.y>.75 && vMapUv.x<.5 ? .09 : ${low ? '.24' : `mix(.24,${fine===3 ? '.05' : fine===1 ? '.02' : '.07'},vNeedle)`})*woodsLevel)
            // Twigs of lone trees seen from their edge would stand against the sky as thin lines.
            *min(woodsTurned,mix(1.,smoothstep(.05,.24,abs(dot(normalize(cross(dFdx(vViewPosition),dFdy(vViewPosition))),normalize(vViewPosition)))),vAlone)));
          ${nightly('.25+vLeaf.x')}        `)
        .replace('#include <alphatest_fragment>',dither(true)),false),'(vLeaf.w*mix(.9,.3,smoothstep(20.,80.,length(vViewPosition))))')
        .replace('leafRoughness = .57','leafT*=vLeaf.w;\n leafRoughness = .57')
        .replace('#include <lights_fragment_end>',open_('vLeaf.x',depth_.toFixed(2)))
    })
    m.depth=depth(leaves,false)
    return m
  }

  function card({pictures,normals,size}) {
    const m=base(pictures,'card',(shader,bound)=>{
      Object.assign(shader.uniforms,{cells:{value:cells},spans:{value:spans},cardTones:{value:cardTones},window_:Lcard,brush:Lbrush,turn,moon,shadowed:mobile ? {value:new T.Vector2(-2,-1)} : shadowed,bump:{value:normals},toSun:{get value() { return toSun.copy(sun.position).normalize() }},woodsSize:{value:new T.Vector2(size[0],size[1])}})
      shader.vertexShader=rows+cardUniforms(cells,spans)+`uniform vec4 cardTones[${spans.length}];`+'uniform float turn; uniform vec4 window_, brush; varying float vShare, vTurn; varying vec2 vFade; varying vec3 vShade; varying vec4 vCard; varying float vBack;\n#if NUM_DIR_LIGHT_SHADOWS > 0\n uniform vec3 toSun; varying vec3 vForth, vSide, vUp;\n#endif\n'+light+shader.vertexShader
        .replace('#include <begin_vertex>',/* glsl */ `
          #include <begin_vertex>
          ${cardVertex}
          vMapUv=woodsUV;
          vCard=vec4(right,front);
          vBack=woodsBack ? -1. : 1.;
          vShare=woodsSun(up*more.z/pose.z);
          vec4 limit=woodsForm==${spans.length-1} ? brush : window_;
          float woodsFar=length(cameraPosition.xz-root.xz);
          vFade=vec2(smoothstep(limit.x,limit.y,woodsFar),smoothstep(limit.z,limit.w,woodsFar));
          vShade=pow(woodsEach(pose.w,root.w,more.w),vec3(2.2))*cardTones[woodsForm].xyz;
        `)
        .replace('#include <project_vertex>',(bound ? 'vBakedLight=woodsLight(up*more.z/pose.z); vBakedLight.a=pow(vBakedLight.a,.62);\n' : '')+turning)
        .replace('#include <shadowmap_vertex>',/* glsl */ `
          #include <shadowmap_vertex>
          #if NUM_DIR_LIGHT_SHADOWS > 0
            // Shadows fall on the crown and not on the flat picture.
            float woodsReach=woodsWide*box.x;
            // No crown lies in the shadow of its own picture that faces the sun.
            float woodsSunny=max(.2,length(toSun.xz));
            vec2 woodsRay=toSun.xz/woodsSunny;
            float woodsBehind=max(0.,-dot(right*out_,woodsRay))+(.25+1.1*max(0.,-dot(front,woodsRay)))*woodsReach;
            vDirectionalShadowCoord[0]+=directionalShadowMatrix[0]*vec4(toSun*(woodsBehind+2.2)/woodsSunny,0.);
            vForth=(directionalShadowMatrix[0]*vec4(front.x,0.,front.y,0.)).xyz*woodsReach;
            vSide=(directionalShadowMatrix[0]*vec4(right.x,0.,right.y,0.)).xyz*woodsReach;
            vUp=(directionalShadowMatrix[0]*vec4(0.,1.,0.,0.)).xyz*woodsReach;
          #endif
        `)
      shader.fragmentShader=veil+'#if NUM_DIR_LIGHT_SHADOWS > 0\n varying vec3 vForth, vSide, vUp;\n#endif\nvarying float vShare, vTurn; varying vec2 vFade; varying vec3 vShade; varying vec4 vCard; varying float vBack; uniform float moon; uniform sampler2D bump; uniform vec2 woodsSize, shadowed;\n'+matt(leafLighting(shader.fragmentShader
        .replace('#include <normal_fragment_begin>',/* glsl */ `
          vec3 woodsBump=texture2D(bump,vMapUv).rgb;
          vec2 slope_=woodsBump.xy*2.-1.;
          slope_.x*=vBack;
          float depth_=sqrt(max(.04,1.-dot(slope_,slope_)));
          float faceDirection=1.;
          vec3 normal=normalize((viewMatrix*vec4(vCard.x*slope_.x+vCard.z*depth_,slope_.y,vCard.y*slope_.x+vCard.w*depth_,0.)).xyz);
          vec3 nonPerturbedNormal=normal;
        `)
        .replace('#include <map_fragment>',thin+`
          vec4 texel=texture2D(map,vMapUv,-.5);
          diffuseColor=vec4(texel.rgb*vShade+veil*vec3(1.,1.12,1.40),texel.a*(1.+.22*woodsLevel));
          ${nightly('.25+texture2D(bump,vMapUv).b')}        `)
        .replace('#include <alphatest_fragment>',dither(false))
        .replace('#include <lights_fragment_begin>',relief)
        // The crowns still tell apart where the air has taken everything else.
        .replace('#include <fog_fragment>','vec3 woodsClear=gl_FragColor.rgb;\n#include <fog_fragment>\n gl_FragColor.rgb=mix(gl_FragColor.rgb,woodsClear,.22);'),false),'.3')
        .replace('leafRoughness = .57','leafT*=.42;\n leafRoughness = .57')
        .replace('#include <lights_fragment_end>',open_('woodsBump.z','.85'))
    })
    m.depth=depth(pictures,true)
    return m
  }

  const canopy=new T.MeshLambertMaterial({side:T.DoubleSide})
  canopy.customProgramCacheKey=()=>'woods-canopy'
  canopy.onBeforeCompile=shader=>{
    shader.uniforms.sheet=sheet
    shader.vertexShader='attribute float shade; uniform vec2 sheet; varying float vShown, vShade; varying vec3 vPlace;\n'+shader.vertexShader
      .replace('#include <begin_vertex>','#include <begin_vertex>\n vShade=shade; vPlace=position; vShown=smoothstep(sheet.x,sheet.y,length(cameraPosition.xz-position.xz));')
    shader.fragmentShader='varying float vShown, vShade; varying vec3 vPlace;\n'+shader.fragmentShader
      .replace('#include <map_fragment>',/* glsl */ `
        vec2 mottle=sin(vPlace.xz*.61+vPlace.y*.37);
        float speck=.5*mottle.x*mottle.y+.5*sin(vPlace.x*1.7+vPlace.y*2.3)*sin(vPlace.z*1.9-vPlace.y);
        diffuseColor.rgb=mix(vec3(.060,.080,.036),vec3(.120,.155,.062),speck*.5+.5)*(.8+.4*vShade);
        if (fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))))>=vShown) discard;
      `)
      // Seen from inside the wood it is as dark as leaves in shade, not black.
      .replace('#include <normal_fragment_begin>','#include <normal_fragment_begin>\n normal=normalize((viewMatrix*vec4(0.,1.,0.,0.)).xyz);')
      .replace('#include <lights_fragment_end>','#include <lights_fragment_end>\n reflectedLight.directDiffuse*=.2;')
  }
  const near=[plant(L0,1,.45,false,1),plant(L1,1,.45,false,2),plant(L2,0,.75,false,3)], under=[plant(low0,1.6,.9,true),plant(low1,0,.9,true),plant(low2,0,.9,true)]
  const caster=plant(L2,0,0)
  return {
    plant:k=>near[k],low:k=>under[k],caster,canopy,
    cards:atlas=>({card:card(atlas),sunCard:card(atlas)}),
    tick(seconds) {
      clock.value=seconds
      turn.value=(turn.value+.618034)%1
      const far=sun?.shadow?.camera?.far ?? 230
      shadowed.value.set(far*.62,far*.97)
    },
    reach([a,b,c],brush,[la,lb,lc],far) {
      // The coarse picture of a phone shows the dots of a crown halfway between two
      // shapes, so few crowns may stand there.
      const u=mobile ? .985 : .975, v=mobile ? 1.015 : 1.025
      if (a) L0.value.set(-2,-1,a*.97,a*1.025)
      a ? L1.value.set(a*.97,a*1.025,b*u,b*v) : L1.value.set(-2,-1,b*u,b*v)
      L2.value.set(b*u,b*v,c*u,c*v)
      Lcard.value.set(c*u,c*v,far*.97,far)
      Lbrush.value.set(brush[0],brush[1],far*.72,far*.80)
      la ? low0.value.set(-2,-1,la*.82,la*1.05) : 0
      la ? low1.value.set(la*.82,la*1.05,lb*.90,lb*1.05) : low1.value.set(-2,-1,lb*.90,lb*1.05)
      low2.value.set(lb*.90,lb*1.05,lc*.74,lc)
      sheet.value.set(Math.max(46,c*.72),Math.max(64,c*.95))
    },
  }
}
