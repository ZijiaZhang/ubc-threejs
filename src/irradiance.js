import * as T from 'three';
import { fieldStream, FLAGS } from './field-stream.js';
import { W,H,WIDTH,HEIGHT,COLS,CELLS,BASE,GROUND,WALL,DEPTH,GROUND_WIDTH,GROUND_COLS,BAND_PAGES } from './field-pages.js';
import { patchSun } from './penumbra.js';
import { streetShader } from './street-light.js';
import { groundDetailShader } from './ground-detail.js';
import { receiverLight } from './receiver-light.js';
import { atlasLight, atlasFragment, atlasVertex, atlasUniforms } from './atlas-light.js';
import { mobile } from './device.js';
import { features } from './features.js';
import { hideCovered } from './light-version.js';

const fallback=mobile ? 0 : BASE;

// Each building has four elevation charts. Reproject in the same street
// frame as the bake and check distance to the recorded surface. A recessed
// wall behind a balcony must not inherit the light on the railing.
const wallLight = /* glsl */ `
  vec3 flatFace = normalize(vFace);
  if (dot(flatFace,n)<0.) flatFace *= -1.;
  vec2 axes = vec2(dot(flatFace.xz,chartFrame.xy),dot(flatFace.xz,chartFrame.zw));
  bool major = abs(axes.x)>abs(axes.y);
  float side = major ? axes.x : axes.y;
  int index = (major ? 0 : 2)+(side>0. ? 0 : 1);
  vec4 rect = elevationRect[index];
  vec2 right = major ? chartFrame.zw : chartFrame.xy;
  vec2 outward = (major ? chartFrame.xy : chartFrame.zw)*sign(side);
  float eligible = smoothstep(.54,.84,abs(side))*(1.-smoothstep(.32,.52,abs(flatFace.y)));
  eligible *= bakeAmount*(1.-smoothstep(98.,150.,length(vViewPosition)));
  eligible*=fieldWeight(chartIndex);
  if (eligible>.001) {
    vec2 uv = vec2(dot(p.xz,right),p.y)*chartScale+rect.xy;
    int chartPage;
    vec4 zPair = samplePage(fieldCoord(uv,${DEPTH},${COLS},chartPage));
    vec2 z = rect.w<.5 ? zPair.xy : zPair.zw;
    float front = z.x*255.+z.y;
    float error = abs(rect.z-dot(p.xz,outward)-front);
    float weight = eligible*(1.-smoothstep(.085,.32,error));
    vec4 incident = samplePage(fieldCoord(uv,${WALL}+int(rect.w)*${CELLS},${COLS},chartPage));
    access=mix(access,.09+.84*incident.a,weight);
    // Blend the complete radiance term, including height attenuation of
    // the fallback, so the upper storeys retain their own baked light.
    indirect=mix(indirect,.5*incident.rgb*incident.rgb,weight);
  }
`;

// One array sampler holds hemispheres, ground, wall charts and their depths.
export function irradiance(scene, lighting, renderer) {
  const materials = new WeakSet();
  const atlas=features.atlas ? atlasLight(renderer) : null;
  const uniforms = {
    ...lighting, ...atlasUniforms,
    receiverMap:{value:null}, receiverActive:{value:0},
    groundDetailPages:{value:null}, campusField:{value:null}, fieldCoverage:{value:null}, campusGrid:{value:new T.Vector4()}, campusBounce:atlasUniforms.atlasBounce,
    pavementGrid:{value:new T.Vector4()}, bakeAmount:{value:1},
    // 1: covered ground and slabs keep the light they have without a page, see the shader below.
    // Switched in light-version.js.
    coveredGround:{value:hideCovered ? 1 : 0},
    chartFrame:{value:new T.Vector4()},chartScale:{value:1},
  };
  if (mobile) uniforms.fieldSlots={value:null};

  const pages=fieldStream(uniforms,renderer), receivers=receiverLight(uniforms);
  let revision=0;
  function attach(m) {
    if (!m || materials.has(m) || !(m.isMeshStandardMaterial || m.isMeshLambertMaterial)) return;
    materials.add(m);
    const compile = m.onBeforeCompile;
    const key = m.customProgramCacheKey();
    // Surface light was traced just above the terrain, with benches, steps
    // and other props as occluders. Only the terrain and its thin paving
    // overlays can receive it. Elevated meshes use the hemispherical probes.
    const paving = m.userData.surfaceLight==='paving';
    if (paving) m.defaultAttributeValues={...m.defaultAttributeValues,receiverUV:[0,0,0]};
    const ground = m.userData.surfaceLight===true || paving;
    const fineGround = ground && features.groundLight;
    const wall = m.userData.facadeLight;
    const vertexLight = m.userData.vertexLight===true;
    // Outdoors some sky reaches every corner. A room is lit by its bake,
    // stored with finer steps in the dark. A rest of the sky in the gloss
    // would turn black things blue there.
    const sealed = m.userData.sealed===true;
    // Plain walls have theirs on pages, read by the material itself.
    const paged = vertexLight && m.userData.paged===true;
    const charted = !vertexLight && atlas && (ground || m.userData.atlasLight===true);
    if (charted) m.defaultAttributeValues={...m.defaultAttributeValues,atlasUV:[0,0,0]};
    m.customProgramCacheKey = () => key+'-irradiance'+(paving?'-paving':ground?'-ground':wall?'-wall':'')+(m.userData.wallFoot===true?'-foot':'')+(vertexLight?paged?'-page':sealed?'-room':'-vertex':charted?'-atlas':'');
    m.onBeforeCompile = function(shader, renderer) {
      compile.call(this,shader,renderer);
      Object.assign(shader.uniforms,uniforms);
      if (vertexLight && !paged) {
        // Decode the same radiance and sky mask as the atlas, but before
        // interpolation. No second UV stream or probe lookup is needed.
        shader.vertexShader=`
          attribute vec4 bakedLight;
          varying vec4 vBakedLight;
        `+shader.vertexShader.replace('#include <begin_vertex>',`
          #include <begin_vertex>
          vBakedLight=bakedLight*bakedLight;
          vBakedLight=vec4(.25*vBakedLight.rgb${sealed ? '*vBakedLight.rgb,vBakedLight.a' : ',.08+.92*bakedLight.a'});
        `);
        shader.fragmentShader='varying vec4 vBakedLight;\n'+shader.fragmentShader;
      } else if (charted) {
        // Use a flat base so interpolation cannot change large page IDs.
        shader.vertexShader=`
          attribute vec3 atlasUV;
          varying highp vec3 vAtlasUV;
          flat varying highp float vAtlasBase;
        `+shader.vertexShader.replace('#include <begin_vertex>',`
          #include <begin_vertex>
          ${atlasVertex}
        `);
        shader.fragmentShader=atlasFragment+shader.fragmentShader;
      }
      if (paving) {
        shader.vertexShader='attribute vec3 receiverUV; varying vec3 vReceiver;\n'+shader.vertexShader.replace(
          '#include <begin_vertex>', '#include <begin_vertex>\n vReceiver=receiverUV;');
        shader.fragmentShader='varying vec3 vReceiver; uniform sampler2D receiverMap; uniform float receiverActive;\n'+shader.fragmentShader;
      }
      if (wall) {
        shader.uniforms.elevationRect={value:wall};
        shader.uniforms.chartIndex={value:pages.chart(wall[0])};
      }
      // Match the circular streaming footprint, including at wide screen edges.
      shader.fragmentShader = shader.fragmentShader.replace('#include <fog_fragment>',
        T.ShaderChunk.fog_fragment.replace('-vAirRay.z', 'length(vAirRay)'));
      shader.fragmentShader = streetShader + `
        uniform highp sampler2DArray campusField;
        uniform vec4 campusGrid, pavementGrid;
        uniform vec3 campusBounce;
        uniform float bakeAmount, coveredGround;
        uniform vec4 fieldCoverage[${FLAGS}];
        ${mobile ? `uniform vec4 fieldSlots[${BASE/4}];` : ''}
        const vec2 fieldSize=vec2(${WIDTH}.,${HEIGHT}.);
        const vec2 pageSize=vec2(${W}.,${H}.);
        ${fineGround ? groundDetailShader : ''}
        float fieldWeight(int id) {
          return fieldCoverage[id>>2][id&3];
        }
        vec4 samplePage(vec3 loc) {
          ${mobile ? `
            int id=int(loc.z);
            loc.z=fieldSlots[id>>2][id&3];
          ` : ''}
          return texture(campusField,loc);
        }
        vec3 fieldCoord(vec2 pixel, int firstLayer, int cols, out int tile) {
          vec2 extent=vec2(float(cols)*pageSize.x,fieldSize.y);
          vec2 coord=clamp(pixel,vec2(.5),extent-.5);
          vec2 page=floor(coord/pageSize);
          tile=int(page.x)+int(page.y)*cols;
          return vec3((coord-page*pageSize+1.)/(pageSize+2.),float(firstLayer+tile));
        }
        void sampleField(vec2 uv, out vec4 upper, out vec4 lower) {
          int tile;
          vec3 loc=fieldCoord(uv*fieldSize,0,${COLS},tile);
          float amount=fieldWeight(tile);
          upper=samplePage(loc);
          lower=samplePage(loc+vec3(0.,0.,${CELLS}.));
          if (amount<1.) {
            vec2 low=(clamp(uv*pageSize,vec2(.5),pageSize-.5)+1.)/(pageSize+2.);
            upper=mix(texture(campusField,vec3(low,${fallback}.)),upper,amount);
            lower=mix(texture(campusField,vec3(low,${fallback+1}.)),lower,amount);
          }
        }
        ${wall ? 'uniform vec4 elevationRect[4], chartFrame; uniform float chartScale; uniform int chartIndex;' : ''}
      ` + patchSun(shader.fragmentShader).replace('#include <lights_fragment_end>', `
        #include <lights_fragment_end>
        {
          vec3 p = cameraPosition - (vec4(vViewPosition,0.) * viewMatrix).xyz;
          vec3 n = (vec4(geometryNormal,0.) * viewMatrix).xyz;
          ${vertexLight ? `
          float access=mix(1.,${paged?'pageLight':'vBakedLight'}.a,bakeAmount);
          vec3 indirect=${paged?'pageLight':'vBakedLight'}.rgb*bakeAmount;
          ` : `
          // Bias towards the exterior cell on walls. Offset fades along the
          // horizontal to keep bumpy paving from modulating the lookup.
          vec2 cellUV = (p.xz${paving?'':' + n.xz*(1.-abs(n.y))*1.5'} - campusGrid.xy)*campusGrid.zw;
          vec4 upper, lower;
          sampleField(cellUV,upper,lower);
          float reach = 1.-smoothstep(2.,17.,p.y-(lower.a*127.5-8.));
          vec2 edge = min(cellUV, 1.-cellUV);
          reach *= bakeAmount*smoothstep(0.,.005,min(edge.x,edge.y));
          float access = mix(1.,.16+.84*upper.a,reach);
          vec3 light = mix(lower.rgb*lower.rgb,upper.rgb*upper.rgb,n.y*.5+.5)*.5;
          ${ground ? `
            vec2 mapMetres=mat2(.88294759,-.46947156,.46947156,.88294759)
              * (p.xz*vec2(1.,-1.)-vec2(10.44009164,55.54872128))+vec2(79.63,0.);
            vec2 coord=(mapMetres-pavementGrid.xy)*pavementGrid.z;
            vec2 extent=vec2(${GROUND_WIDTH}.,fieldSize.y);
            float stride=extent.y-2.;
            vec2 remaining=vec2(extent.x,stride*pavementGrid.w)-coord;
            vec2 margin=min(coord,remaining);
            float blend=smoothstep(0.,44.,min(margin.x,margin.y));
            float aboveGrade=abs(p.y-(lower.a*127.5-8.));
            ${paving ? `
              // Heights in the probe texture are quantised in half metres.
              // Reject the sides of tiles and any raised/decorative use.
              if (tag!=9 && tag!=11) blend=0.;
              else blend*=smoothstep(.60,.88,vPlane.y)*(1.-smoothstep(.25,.48,aboveGrade));
            ` : 'blend*=1.-smoothstep(.55,2.75,aboveGrade);'}
            if (blend>.001) {
              float band=floor(coord.y/stride);
              int pavementTile;
              int first=int(band)*${BAND_PAGES};
              vec3 st=fieldCoord(vec2(coord.x,1.+coord.y-band*stride),${GROUND}+first,${GROUND_COLS},pavementTile);
              blend*=fieldWeight(${CELLS}+first+pavementTile);
              vec4 texel=samplePage(st);
              ${fineGround ? 'texel=localIrradiance(mapMetres-pavementGrid.xy,length(vViewPosition),texel);' : ''}
              float sky=.08+.92*texel.a;
              access=mix(access,mix(1.,sky,reach),blend);
              light=mix(light,texel.rgb*texel.rgb*.25,blend);
            }
          ` : ''}
          vec3 indirect = light*reach;
          ${wall ? wallLight : ''}
          ${charted ? `
            // The surface chart replaces both light terms. Applying its
            // sky mask on top of the probe mask would darken contact twice.
            vec4 surface;
            float coverage=sampleAtlas(length(vViewPosition),surface)*bakeAmount;
            ${ground && !paving ? `
              // Ground that the bake found under a slab or a court of pavers
              // has neither sky nor bounce on its page. It shows only while the
              // street tile above it is late, and was black then. With a film
              // on the page it keeps the light it has without a page.
              coverage*=mix(1.,max(smoothstep(1.5/255.,4./255.,surface.a),
                smoothstep(6./255.,14./255.,max(surface.r,max(surface.g,surface.b)))),coveredGround);
            ` : ''}
            access=mix(access,.08+.92*surface.a,coverage);
            indirect=mix(indirect,surface.rgb*surface.rgb*.25,coverage);
          ` : ''}
          ${paving ? `
            if (receiverActive>.5 && vReceiver.z>.9999 && vPlane.y>.94 && length(vViewPosition)<44.) {
              vec4 receiver=texture2D(receiverMap,vReceiver.xy);
              // A slab that was hidden when the light was baked keeps the
              // light it has without a chart, like the ground above.
              float weight=(1.-smoothstep(32.,44.,length(vViewPosition)))*mix(1.,max(smoothstep(1.5/255.,4./255.,receiver.a),
                smoothstep(6./255.,14./255.,max(receiver.r,max(receiver.g,receiver.b)))),coveredGround);
              access=mix(access,mix(1.,.08+.92*receiver.a,reach),weight);
              indirect=mix(indirect,receiver.rgb*receiver.rgb*.25*reach,weight);
            }
          ` : ''}
          `}
          ${paving ? 'access*=jointShade; indirect*=jointShade;' : ''}
          #ifdef SMALL_THING
          // No bake knows these: see openness in small-sheet.js.
          access*=.54+.46*n.y;
          #endif
          reflectedLight.indirectDiffuse *= access;
          reflectedLight.indirectSpecular *= ${sealed?'access':'mix(1.,access,.48)'};
          reflectedLight.indirectDiffuse += material.diffuseColor*campusBounce*indirect;
          ${m.userData.wallFoot===true && !vertexLight ? `
          // A wall is splashed from the ground, see weatherWall in gpu-architecture.js.
          float near = max(0.,p.y-(lower.a*127.5-8.));
          vec3 clean = 1.-footShare*(.20*exp(-2.*near)+.05*(1.-smoothstep(.5,2.2,near)))*vec3(.96,1.,1.08);
          reflectedLight.directDiffuse *= clean;
          reflectedLight.indirectDiffuse *= clean;
          ` : ''}
          if (afterDark>.5 && length(vViewPosition)<340.) {
            vec3 lens;
            vec3 energy=streetLight(p,n,material.diffuseColor,lens);
            reflectedLight.directDiffuse += (energy+lens)*(1.-smoothstep(235.,340.,length(vViewPosition)));
          }
        }
      `).replace('#include <opaque_fragment>', `
        // A degenerate imported vertex normal or UV derivative can yield
        // a non-finite BRDF. Keep it out of all HDR buffers, including
        // the environment probe and the reflected camera.
        if (any(isnan(outgoingLight)) || any(isinf(outgoingLight))) {
          outgoingLight = clamp(diffuseColor.rgb,0.,1.)*.22;
          if (any(isnan(outgoingLight))) outgoingLight = vec3(.06);
        }
        #include <opaque_fragment>
      `);
    };
  }
  return {
    enabled(value) {
      uniforms.bakeAmount.value=value ? 1 : 0;
      atlas?.enabled(!!value);
    },
    async select(key,point) {
      const id=++revision;
      const field=await pages.select(key,point);
      if (id===revision) {
        atlas?.select(key,point);
        receivers.select(key,point);
      }
      return field;
    },
    update(point) {
      atlas?.near(point);
      receivers.near(point);
      return pages.update(point);
    },
    stream(camera,distant) {
      const changed=atlas?.stream(camera) ?? false;
      const receiverChanged=receivers.stream(camera.position);
      return pages.stream(camera,distant) || receiverChanged || changed;
    },
    setSun(sun,range=1) {
      uniforms.campusBounce.value.copy(sun.color).multiplyScalar(sun.intensity*range/Math.PI);
    },
    attach,
    bind() {
      scene.traverse(o => {
        if (!o.isMesh) return;
        if (Array.isArray(o.material)) o.material.forEach(attach);
        else attach(o.material);
      });
    },
  };
}
