import * as T from 'three';
import { registerAtlas } from './atlas-uv.js';
import { paverEdges, paverWear } from './paver-edges.js';
import { paverShader } from './paver-finish.js';
import { reflectionShader } from './reflections.js';
import { wallShader } from './wall-reflections.js';
import { json, roomFile, unpack, unpackMesh, promote, promoteMesh, geometry as decode, finishMap, inView, staticUpload, refine } from './assets.js';
import { mobile } from './device.js';
import { packPositions, decodePosition } from './position-pack.js';
import { features } from './features.js';
import { note } from './frame-notes.js';
import { gate } from './arrival.js';
import { keeps, shelve, unshelve, shelved, lanes } from './film-shelf.js';
import { createCrossing } from './crossing.js';
import { projects, sunSlices } from './props.js';
import { levels } from './lod.js';
import { behindCrest, shadesNobody } from './shore-crest.js';
import { entranceLight, vestibuleLight } from './entrances.js';
import { nightGlazing, separatePanels, setAside } from './glazing.js';
import { buildingWater } from './building-water.js';
import { dressShader, noiseShader } from './outer-skins.js';
import openGlazing from './open-glazing.json' with {type:'json'};
import roomCodes from './rooms.json' with {type:'json'};
import windowFinishes from './window-finishes.json' with {type:'json'};
import { offer, standIn } from './kinds.js';

const finishes = './finishes/';
const structures = './buildings/';
// Walking always takes priority over optional facade upgrades.
const mobileTriangles = 180000, entranceRadius = 34;
const mobileFacadeRadius = 68;
function facadeBudget() {
  if (!mobile || !levels) return mobileTriangles;
  // Keep the default near 240k. Even at full range a dense block should
  // not make every facade resident, or displace the entrance geometry.
  const metres=levels.facade;
  return Math.round(metres<=mobileFacadeRadius
    ? T.MathUtils.mapLinear(metres,entranceRadius,mobileFacadeRadius,mobileTriangles,240000)
    : T.MathUtils.mapLinear(metres,mobileFacadeRadius,300,240000,600000));
}
const skylineRadius = 275, skylineGrace = 1600, mobilePacketBytes = 8*1024*1024;

function scans(name, renderer) {
  return Promise.all([0,1,2,3].map(i=>finishMap(renderer,name+i)));
}

// Masonry and granite scans have matching 256 px previews and matching
// full-resolution scans. Share one texture unit without coupling downloads:
// either material can upgrade independently when first seen close up.
function pairedScans(a,b) {
  const maps=[a,b], uniform={value:null};
  function upload(changed) {
    const size=Math.max(a.image.width,b.image.width);
    const replace=uniform.value?.image.width!==size;
    if (replace) {
      uniform.value?.dispose();
      const tex=new T.DataArrayTexture(new Uint8Array(8*size*size),size,size,2);
      tex.colorSpace=a.colorSpace;
      tex.wrapS=tex.wrapT=T.RepeatWrapping;
      tex.minFilter=T.LinearMipmapLinearFilter;
      tex.magFilter=T.LinearFilter;
      tex.generateMipmaps=true;
      tex.anisotropy=a.anisotropy;
      uniform.value=tex;
    }
    const tex=uniform.value;
    const canvas=document.createElement('canvas');
    canvas.width=canvas.height=size;
    const ctx=canvas.getContext('2d',{willReadFrequently:true});
    ctx.setTransform(1,0,0,-1,0,size);
    for (let i=0;i<2;i++) {
      if (!replace && changed!==i) continue;
      // Match TextureLoader's Y flip. A pending preview is temporarily
      // enlarged to the common array size, then replaced at native size.
      ctx.drawImage(maps[i].image,0,0,size,size);
      tex.image.data.set(ctx.getImageData(0,0,size,size).data,i*4*size*size);
      tex.addLayerUpdate(i);
    }
    canvas.width=canvas.height=0;
    tex.needsUpdate=true;
  }
  upload();
  maps.forEach((map,i)=>{
    const original=map.loadOriginal;
    map.loadOriginal=refine(async priority=>{
      await original(priority);
      upload(i);
    });
  });
  return uniform;
}

// Coordinates stay in metres across the separate wings of a building.
// The fourth byte selects glass, metal, roof, masonry, timber, granite or, in
// 12 and 13, single stones with a rough or a dressed face.
async function facade(renderer, reflection) {
  const [base, normal, means, wear] = await Promise.all([
    scans('base', renderer), scans('normal', renderer), json(finishes + 'scans.json'), paverWear(renderer)
  ]);
  const paired=pairedScans(normal[1],normal[3]);
  // Leave one more sampler free for reflections and the PCF depth texture
  // in the shared TSL material, including its WebGL 2 backend.
  const colors=renderer.backend && pairedScans(base[1],base[3]);
  const material = new T.MeshStandardMaterial({ side:T.DoubleSide, roughness:.79 });
  material.userData.atlasLight = true;
  material.userData.wallFoot = true;
  material.onBeforeCompile = function(shader) {
    this.defaultAttributeValues={...this.defaultAttributeValues,paverEdge:[0,0,0,0],positionBits:[0]};
    Object.assign(shader.uniforms, {
      paverWear:{value:wear},
      ...(colors && {pairedColors:colors}),
      albedoScans:{value:base}, detailScans:{value:[normal[0],normal[2]]}, pairedScans:paired,
      averages:{value:means.map(c => new T.Vector3(...c))},
      ...reflection.uniforms,
      ...reflection.walls?.uniforms,
      evening:reflection.evening, nightMode:reflection.night ?? {value:0},
      barber:{value:!!this.userData.barber}, course:{value:this.userData.course ?? new T.Vector3()},
    });
    const vary = 'varying vec3 vCampus, vFace, vLocal; varying vec4 vFinish, vPaverEdge; varying float vRoom;\n';
    shader.vertexShader = vary + 'attribute vec4 finish, paverEdge; uniform float nightMode;\n' + shader.vertexShader.replace(
      '#include <begin_vertex>', `
      #include <begin_vertex>
      vCampus = (modelMatrix * vec4(transformed,1.)).xyz;
      vPaverEdge = paverEdge*.0001;
      vLocal = transformed;
      vFace = normal;
      // Decode the night-only flag before the sill and head values interpolate.
      // vRoom keeps it at any hour: a dark room has curtains and blinds too.
      float tag = floor(finish.a*255.+.5);
      vRoom = tag>15. && mod(tag,16.)==2. ? tag-1. : tag;
      if (tag>15. && mod(tag,16.)==2.) tag = nightMode>0. ? tag-1. : 1.;
      if ((tag==8. || tag==10.) && nightMode>0.) tag = 1.;
      vFinish = vec4(pow(finish.rgb, vec3(2.2)),tag);`);
    decodePosition(shader);
    shader.fragmentShader = vary + `
      uniform sampler2D albedoScans[4], detailScans[2];
      uniform highp sampler2DArray pairedScans;
      uniform vec3 averages[4];
      ${paverShader}
      ${reflectionShader}
      ${reflection.walls ? wallShader : ''}
      uniform float evening, nightMode;
      uniform bool barber;
      uniform vec3 course;
      ${entranceLight}
      ${vestibuleLight}
      ${nightGlazing}
      ${noiseShader}
      // What stands opposite a pane of the campus that no stored view reaches, a row
      // of trees 24 m from the wall and ground before them. See gpu-reflections.js.
      vec3 opposite(vec3 P,vec3 N,vec3 side,vec3 R,vec3 sky,float evening,float pixel) {
        float away=24./max(abs(dot(R,N)),.09), feet=min(cameraPosition.y-1.65,P.y-1.);
        vec2 q=vec2(dot(side,P)+dot(R,side)*away+N.x*37.,P.y-feet+R.y*away);
        float blur=pixel*away*.35;
        vec2 clumps=mix(skinNoise(q*vec2(.45,.6)),vec2(.5),smoothstep(.8,3.,blur)), leaves=mix(skinNoise(q*1.7),vec2(.5),smoothstep(.2,.8,blur));
        float top=2.5+11.*skinNoise(vec2(q.x*.11,N.z*2.+3.5)).x+(clumps.x-.5)*2.6+(leaves.x-.5)*1.2;
        vec3 low=mix(mix(vec3(.022,.030,.014),vec3(.105,.125,.060),(.4+.9*clumps.y)*leaves.y),vec3(.19,.195,.17),1.-smoothstep(0.,blur+.5,q.y));
        return mix(low*mix(vec3(1.),vec3(.52,.40,.31),smoothstep(0.,.5,evening)),sky,smoothstep(top-.2-blur,top+.2+blur,q.y));
      }
      float cell(vec2 a) {
        vec3 p = fract(a.xyx * vec3(.1031,.1030,.0973));
        p += dot(p,p.yzx + 33.33);
        return fract((p.x+p.y)*p.z);
      }
    ` + shader.fragmentShader.replace('#include <normal_fragment_maps>', `
      bool occupied = vFinish.a > 15.;
      int kind = occupied ? 1 : int(round(vFinish.a));
      bool channelPane = kind==8 || kind==10;
      if(channelPane) kind-=8;
      vec3 N = normalize(vFace);
      bool walked = (kind==0 || kind==4) && N.y>.9 && isPoured(vFinish.rgb);
      vec3 T = abs(N.y) > .88 ? vec3(1.,0.,0.) : normalize(vec3(N.z,0.,-N.x));
      vec3 B = normalize(cross(N,T));
      vec2 st = vec2(dot(T,vCampus),dot(B,vCampus));
      float distanceM = length(vViewPosition);
      float vision = 0.;
      float code = vRoom, footShare = 0.;
      // Three windows of four keep their lamp for the night, see markWindows.
      bool taken = code>15.;
      float roomId = floor((code-9.)/32.), height = clamp((code-17.-32.*roomId)/16.,0.,1.);
      // From sill to head the byte rises by 16. No blind in a glass door.
      float low = 1.-smoothstep(1.9,2.1,fwidth(vCampus.y)*16./max(fwidth(code),.00001));
      vec2 turn = taken ? (vec2(fract(roomId*.618+.24),fract(roomId*.391+.29))-.5)*.026+vec2(0.,.012*(height-.5)) : vec2(0.);
      diffuseColor.rgb = vFinish.rgb;
      if(kind == 1) {
        // Glazing spans both small individual lights and continuous walls.
        // Keep every actual frame, with a slight rolling distortion in the glass.
        vec2 pane = vec2(dot(T,vLocal),dot(B,vLocal));
        vec2 warp = sin(pane*vec2(3.3,1.9)+.21*sin(pane.yx*3.));
        roughnessFactor = (opacity<1. ? .072 : .117) + .024*warp.x*warp.y;
        metalnessFactor = opacity<1. ? 0. : .26;
        diffuseColor.rgb *= vec3(.55,.65,.68);
        normal = normalize(normal + mat3(viewMatrix)*(T*warp.x+B*warp.y)*.004);
        float vestibule = 0.;
        if(opacity==1. && abs(N.y)<.15 && (distanceM<290. || occupied)) {
          // Project through the glass to a recessed shade and a deeper wall.
          // Broad, low-contrast folds avoid imposing synthetic window divisions.
          // gpu-architecture.js has the same in behindGlass, keep them together.
          vec3 eye = normalize(cameraPosition-vCampus);
          float facing = abs(dot(N,eye));
          vec2 ray = vec2(dot(T,eye),dot(B,eye))/max(facing,.22);
          vec2 back = pane - ray*2.35;
          float own = float(taken);
          vec2 shade = pane - ray*.34 + vec2(2.3*roomId*own,0.);
          float wall = .5+.5*sin(back.x*1.46+.41*sin(back.y*1.9));
          float curtain = smoothstep(.15,.87,sin(shade.x*1.81+.56*sin(shade.x*.65)))*(taken ? 1. : .4);
          float folds = .82+.18*sin(31.*shade.x+.32*sin(26.*shade.x)+.15*shade.y)
                            *(1.-smoothstep(16.,46.,distanceM))*float(taken);
          // Three of seven kinds of room have a blind close to the glass, down
          // to where its cord was let go. It is darker towards the sill, and no two in
          // a row have the same grey.
          float phase = fract(roomId*.391+.29);
          float slats = 1.-.34*smoothstep(.62,.95,fract(pane.y/.05))*(1.-smoothstep(6.,18.,distanceM));
          slats *= .92+.16*height+.17*sin(.9*pane.x+1.1*pane.y+2.4*roomId);
          float soft = .008+.0008*distanceM;
          float blind = own*low*step(.63,fract(roomId*.618+.24))*
                        smoothstep(-soft,soft,height-.04*ray.y-1.+fract(phase*7.3));
          vec3 room = mix(diffuseColor.rgb*.54,vec3(.054,.047,.039),wall);
          room = mix(room,vec3(.099,.093,.083)*folds*(taken ? .8+1.4*fract(phase*3.1) : 1.),curtain*.72);
          room = mix(room,vec3(.17,.168,.163)*slats,blind);
          float transmission = smoothstep(.22,.76,facing)*(1.-smoothstep(42.,95.,distanceM));
          // Only a pale blind still shows from further off, under the sky in the glass.
          float seen = max(transmission,smoothstep(.22,.76,facing)*blind*(1.-smoothstep(190.,290.,distanceM)));
          diffuseColor.rgb = mix(diffuseColor.rgb,room,(.68+(.25-.45*smoothstep(20.,70.,distanceM))*blind)*seen);
          if (barber && distanceM<95.) {
            // The west door has a solid wooden back only centimetres
            // behind its panes. Project the lobby inside the frame.
            vec3 lobby = barberLobby(vCampus,eye);
            float near = 1.-smoothstep(48.,95.,distanceM);
            vestibule = step(.0001,lobby.r)*near;
            totalEmissiveRadiance += lobby*vestibule*
                mix(vec3(.36,.42,.52),vec3(1.),nightMode);

            // The side wings have 3.23 m vision lights on a 4.10 m
            // pitch. Their dark backing is part of the sealed building
            // shell. Trace to a recessed ceiling and shelving, keeping
            // the opaque spandrels between storeys free of room detail.
            float depth = dot(vCampus.xz-vec2(52.461,-58.547),vec2(.882948,-.469472));
            float level = mod(vCampus.y-87.22,4.1);
            float wing = float(depth>8. && depth<12.5 && vCampus.y>87.6 && vCampus.y<103.18)
                       * smoothstep(.40,.43,level)*(1.-smoothstep(3.64,3.67,level));
            vision = max(vestibule,wing*near);
            metalnessFactor *= 1.-vision;
            if (wing>0.) {
              float hit = min(4.6,min((3.78-level)/max(.01,-ray.y),level/max(.01,ray.y)));
              vec2 local = vec2(pane.x,level) - hit*ray;
              float roof = smoothstep(3.65,3.76,local.y);
              float desk = (1.-smoothstep(.78,.89,local.y))*smoothstep(.1,.26,local.y);
              float aisle = smoothstep(.14,.23,abs(fract(local.x*.227)-.5));
              float shade = mix(.035,.078,aisle)*(1.-.68*desk);
              float tiles = .17+.09*smoothstep(.14,.26,abs(fract(local.x*.45)-.5));
              vec3 lining = mix(vec3(1.,.77,.56)*shade,vec3(.91,.94,1.)*tiles,roof);
              lining = mix(lining,vec3(.13,.129,.116)*folds,curtain*.76);
              totalEmissiveRadiance += lining*transmission*wing*(1.-nightMode);
            }
          }
          if (occupied && evening>0.) {
            // Each pane carries one room choice plus its sill-to-head height.
            // Project the ceiling behind the glass, keeping blinds in front.
            float ceiling = smoothstep(.74,.98,height-.61*ray.y);
            if (nightMode>0.) {
              // Keep the same room colours on the skyline. At street level
              // trace the eye ray to the ceiling and the back of the room.
              float bay = fract(roomId*.618+.24);
              vec3 tone = mix(vec3(1.,.55,.275),vec3(.93,.88,.84),
                              smoothstep(.16,1.,bay));
              float farLight = (.104+.095*height)*(.42+phase);
              float roomLight = farLight;
              if (distanceM<90.) {
                float depth = (1.-height)*2.16/max(-ray.y,.015);
                float along = pane.x-depth*ray.x+bay*3.7;
                float diffuser = abs(fract(along/3.7)-.5)*3.7;
                float strip = (1.-smoothstep(.46,.60,diffuser))*
                              (1.-smoothstep(.115,.22,abs(depth-1.75)))*
                              smoothstep(.02,.16,-ray.y);
                float backHeight = height-ray.y;
                float low = smoothstep(.04,.23,backHeight+.055*sin(back.x*3.2));
                float shadeMask = max(curtain*.88,blind);
                float surface = (.053+.16*wall)*(.41+.59*low) + ceiling*(.10+.22*wall);
                float indoor = mix(surface + .97*strip,.072*mix(folds,slats,blind),shadeMask)*(.48+phase);
                roomLight = mix(indoor,farLight,smoothstep(34.,90.,distanceM));
              }
              float through = mix(.34,1.,smoothstep(.05,.64,facing));
              totalEmissiveRadiance += tone*(.012+.78*roomLight)*through*(1.-vestibule);
            } else {
              float dimmer = clamp((evening-phase*.43)*1.8,0.,1.)*(.72+phase*.43);
              vec3 lamp = mix(vec3(1.,.812,.613),vec3(1.,.527,.245),step(3.,roomId));
              float interior = .045+.062*wall + ceiling*(.05+.117*wall);
              float light = mix(interior,.030*mix(folds,slats,blind),max(curtain*.94,blind));
              totalEmissiveRadiance += lamp*mix(.045+.075*height,light,seen)*dimmer*1.8;
            }
          }
        }
        if (nightMode>0. && !occupied) {
          totalEmissiveRadiance += nightGlass(vCampus,N,normalize(cameraPosition-vCampus),
                                             distanceM,opacity<1.)*(1.-vestibule);
        }
      } else if((kind==11 && N.y>.88) || walked) {
        weatherPaver(vCampus,vPaverEdge,albedoScans[0],detailScans[0],averages[0],
                     diffuseColor.rgb,normal,roughnessFactor);
        if (walked) pouredPaving(vFinish.rgb,kind==0,normal,diffuseColor.rgb);
      } else if(kind == 2) {
        metalnessFactor = .54;
        roughnessFactor = .315;
      } else {
        bool block = kind==12 || kind==13;
        int layer = kind==4 || block ? 1 : (kind==5 ? 2 : (kind==6 ? 3 : 0));
        vec2 uv = st / (layer==1 ? 3.55 : layer==2 ? 1.8 : layer==3 ? 2.65 : 4.);
        if(kind==7) uv = st/.91;
        // A stone that is modelled has its own joints. It takes the one large
        // face of the masonry scan, folded back at its edges.
        vec2 fold = mod(uv/vec2(.28,.13),2.);
        vec2 turn = block ? vec2(fold.x<1. ? 1. : -1.,fold.y<1. ? 1. : -1.) : vec2(1.);
        if(block) uv = vec2(.385,.488)+vec2(.28,.13)*(1.-abs(1.-fold));
        float proximity = 1.-smoothstep(90.,290.,distanceM);
        vec3 tint = vec3(1.);
        vec3 detail = vec3(.5,.5,.81);
        // WebGL sampler arrays require constant subscripts.
        ${[0,1,2,3].map(i => `
        if(layer==${i}){
          tint = texture2D(albedoScans[${i}],uv).rgb/averages[${i}];
          detail = ${i%2 ? `texture(pairedScans,vec3(uv,${i>>1}.))` : `texture2D(detailScans[${i>>1}],uv)`}.rgb;
        }`).join('')}
        detail.rg = .5+(detail.rg-.5)*turn;
        if(block) tint *= vec3(.994,.983,.975);
        float amount = layer==0 ? .41 : kind==13 ? .4 : layer==1 ? .81 : .66;
        // The brown faces of a house whose courses are modelled, see courses.
        bool brown = course.z>.5 && (kind==0 || kind==4) && vFinish.r-vFinish.b>.06 && abs(N.y)<.5;
        bool laid = brown && (course.z<1.5 || vFinish.b<.11);
        if(brown) amount *= kind==4 ? .15 : .35;
        // Close raking light picks up pores below the scale of the main scan.
        if(distanceM<26. && kind!=3) {
          float fine = 1.-smoothstep(8.,26.,distanceM);
          vec3 grain;
          if(kind==5) grain = texture2D(detailScans[1],st/vec2(.52,1.23)).rgb;
          else grain = texture2D(detailScans[0],st.yx/.57).grb;
          detail.rg += (grain.rg-.5)*(.46*fine);
          detail.b += (grain.b-.8)*(.22*fine);
        }
        diffuseColor.rgb *= mix(vec3(1.), clamp(tint,.22,2.4), amount*proximity);
        if(kind==7) {
          // Running bond. Measure both joints in metres and filter before
          // offsetting alternate courses so their edges don't smear.
          vec2 pitch = vec2(.228,.079);
          vec2 aa = max(.5*fwidth(st),vec2(.0001));
          vec2 grid = st/pitch;
          grid.x += .5 * mod(floor(grid.y),2.);
          vec2 brick = (fract(grid)-.5)*pitch;
          vec2 d = .5*pitch-abs(brick)+clamp(tint.g-1.,-.5,.5)*.0018;
          vec2 coverage = 1.-smoothstep(vec2(.0045)-aa,vec2(.0045)+aa,d);
          coverage *= min(vec2(1.),.0045/aa);
          float mask = 1.-smoothstep(.014,.039,max(aa.x,aa.y));
          float joint = max(coverage.x,coverage.y)*mask;
          vec2 bevel = sign(brick)*(1.-coverage)*(1.-smoothstep(vec2(.0045),vec2(.009)+aa,d));
          detail.rg += bevel*(.72*mask);
          detail.b = mix(detail.b,.94,joint);
          float fired = cell(floor(grid))-.5;
          diffuseColor.rgb *= 1.+vec3(.27,.36,.42)*fired*mask;
          diffuseColor.rgb *= 1.-.16*length(bevel)*mask;
          diffuseColor.rgb = mix(diffuseColor.rgb,vec3(.29,.264,.224),joint*.76);
        }
        if(laid) {
          // Upright joints between the modelled courses, mortar in the level ones, which a flat
          // pier has only from here, and that no two bricks are alike.
          float aa = max(.5*fwidth(st.x),.0001), ab = max(.5*fwidth(vLocal.y),.0001), wide = max(aa,ab);
          float course1 = (vLocal.y-course.y)/course.x+.043, row = floor(course1);
          vec2 place = vec2(st.x/.228+.5*mod(row,2.),row);
          float upright = 1.-smoothstep(.0045-aa,.0045+aa,(.5-abs(fract(place.x)-.5))*.228);
          float level = min(1.,.0035/ab)*(1.-smoothstep(.0035-ab,.0035+ab,(.5-abs(fract(course1)-.5))*course.x));
          float joint = max(upright,level)*(1.-smoothstep(.01,.04,wide));
          diffuseColor.rgb *= 1.+vec3(.27,.36,.42)*(cell(floor(place))-.5)*(1.-smoothstep(.014,.039,wide));
          diffuseColor.rgb = mix(diffuseColor.rgb,vec3(.29,.264,.224),joint*.76);
        }
        // Dark window frames are bronzed metal, not black, and have no grain of concrete.
        float dark = kind==0 && abs(N.y)<.5 ? 1.-smoothstep(.022,.045,max(vFinish.r,max(vFinish.g,vFinish.b))) : 0.;
        diffuseColor.rgb = mix(diffuseColor.rgb,max(diffuseColor.rgb,vec3(.014,.0144,.0149)),dark);
        normal = normalize(normal + mat3(viewMatrix) * (T*(detail.r-.5)+B*(detail.g-.5))*amount*proximity*(1.-dark));
        // Linear B shares the normal's UVs and mip chain. Preserve satin
        // timber by centring the raw wood scan (mean .891) on its finish.
        float scanned = layer==2 ? .55 + (detail.b-.891) : detail.b;
        roughnessFactor = mix(clamp(scanned,.32,1.), layer==2 ? .55 : .81,
                              smoothstep(35.,138.,distanceM));
        roughnessFactor = mix(roughnessFactor,.6,dark);
        // Walls that have stood outside, see weatherWall in gpu-architecture.js.
        float outside = (1.-smoothstep(.35,.6,abs(N.y)))*(1.-smoothstep(150.,290.,distanceM));
        if(outside>.004) {
          const vec2 far=vec2(2.7,19.), wide=vec2(11.3,9.1);
          vec2 dx=dFdx(st), dy=dFdy(st);
          float run=textureGrad(paverWear,st/far,dx/far,dy/far).g;
          float field=textureGrad(paverWear,st/wide+.37,dx/wide,dy/wide).g;
          float wet=smoothstep(.47,.74,.66*run+.34*field);
          // From far off only the fields are left, the runs would repeat. Paint is cleaner.
          outside *= mix(1.,.7,smoothstep(.35,.5,max(vFinish.r,max(vFinish.g,vFinish.b))));
          diffuseColor.rgb *= 1.-outside*(.13*wet*(1.-smoothstep(50.,140.,distanceM))+.24*(field-.45))*vec3(.96,1.,1.08);
          // The dirt at the foot comes with the height of the ground, in irradiance.js.
          footShare = outside*(.45+.9*run);
        }
      }
    `).replace('#include <opaque_fragment>', `
      if (evening>0.) {
        outgoingLight += evening*diffuseColor.rgb*entranceSpill(vCampus,(vec4(normal,0.)*viewMatrix).xyz);
      }
      /*glass*/
      // A closed window by day or at sunset always mirrors something.
      bool closed = kind==1 && !channelPane && opacity>=1. && nightMode==0.;
      if((kind==1 ${reflection.walls?'|| channelPane':''}) &&
         (closed || hasReflection>0. || nightMode>0. || opacity<1. ${reflection.walls?'|| wallCount>0':''})){
        vec3 V = normalize(vViewPosition);
        vec3 R = transformDirectionByInverseViewMatrix(reflect(-V,normalize(normal+mat3(viewMatrix)*(T*turn.x+B*turn.y))),viewMatrix);
        // When the cubemap is disabled or being captured, use the same
        // night horizon and dark ground as the sky, including on mobile.
        vec3 reflected;
        if (nightMode>0.)
          reflected = mix(vec3(.003,.005,.008),vec3(.015,.032,.07),smoothstep(-.18,.14,R.y));
        else reflected = mix(vec3(.065,.055,.043),mix(vec3(.30,.46,.70),vec3(.58,.36,.21),
                              evening),smoothstep(-.16,.23,R.y));
        float fresnel = pow(max(0.,1.-abs(dot(V,normal))),4.);
        if (nightMode==0. && opacity>=1.) reflected=outgoingLight;
        #ifdef USE_ENVMAP
        if (closed) {
          // The sky as it is drawn, not dimmed as it is for light.
          vec3 above = radiance*mix(2.6,3.7,min(1.,evening*2.));
          above *= min(1.,.95/max(.001,max(above.r,max(above.g,above.b))));
          above = mix(above,vec3(dot(above,vec3(.3,.6,.1))),.25);
          reflected = opposite(vCampus,N,T,R,above,evening,.0016*distanceM);
          outgoingLight -= reflectedLight.indirectSpecular;
        }
        #endif
        reflected=localEnvironment(R,9.5*roughnessFactor,reflected);
        ${reflection.walls?'reflected=wallEnvironment(R,vCampus,vCampus-vLocal,N,reflected);':''}
        float amount = channelPane ? .06+.14*fresnel : mix(.18,.067,vision)+.54*fresnel;
        if (closed) amount = mix(.14+.86*pow(max(0.,1.-abs(dot(V,normal))),3.2),amount,vision);
        outgoingLight = mix(outgoingLight,reflected,amount);
        if(opacity<1.) diffuseColor.a = mix(opacity,.85,fresnel);
      }
      /*end of glass*/
      #include <opaque_fragment>`);
  };
  return material;
}

// The export preserves split normals and triangle pairs. Only mark complete,
// free-standing rectangular panes. Leave glass rails, fanlights, roofs and
// curtain walls spanning several storeys alone. A room keeps its light as
// tiles stream in and out. No extra GPU attribute or texture is required.
export function markWindows(g, origin, count=g.index.count) {
  const ids = g.index.array, {position,finish,normal} = g.attributes;
  const p = position.array, f = finish.array;
  const uses = new Uint8Array(position.count);
  for (let i=0;i<count;i++) uses[ids[i]]++;
  for (let i=0;i+5<count;i+=3) {
    const a=ids[i], b=ids[i+1], c=ids[i+2], d=ids[i+5];
    if (f[4*a+3]!==1 || ids[i+3]!==a || ids[i+4]!==c ||
        uses[a]!==2 || uses[c]!==2 || uses[b]!==1 || uses[d]!==1 || normal.array[3*a+1]!==0) continue;
    const h = p[3*c+1]-p[3*a+1];
    // Koerner's reading rooms have 4.55 m lights behind the fritted screen.
    // Allow these taller single-storey panes at night, leaving dusk unchanged.
    if (Math.abs(h)<1.14 || Math.abs(h)>4.62) continue;
    const tall = Math.abs(h)>4.5;
    const near = p[3*b+1]===p[3*a+1] ? d : b, far = near===b ? d : b;
    if (p[3*a]!==p[3*near] || p[3*a+2]!==p[3*near+2] || p[3*near+1]!==p[3*c+1] ||
        p[3*c]!==p[3*far] || p[3*c+2]!==p[3*far+2] || p[3*far+1]!==p[3*a+1]) continue;
    const width2 = (p[3*c]-p[3*a])**2+(p[3*c+2]-p[3*a+2])**2;
    if (width2<.42**2 || width2>4.8**2) continue;
    // Group neighbouring panes in the same bay. Seed from absolute metres,
    // independent of draw order, camera position and the current time.
    const x=Math.floor((origin[0]+.5*(p[3*c]+p[3*a]))/4.6);
    const y=Math.floor((origin[1]+.5*(p[3*c+1]+p[3*a+1]))/2.65);
    const z=Math.floor((origin[2]+.5*(p[3*c+2]+p[3*a+2]))/4.6);
    let seed=Math.imul(x,73856093)^Math.imul(y,19349663)^Math.imul(z,83492791);
    seed = Math.imul(seed^(seed>>>16),0x45d9f3b);
    // Dusk keeps its original subset. At night every complete pane has
    // a room, including the tall reading-room lights at Koerner.
    const atDusk = !tall && (seed&3)===0;
    if (tall) seed = Math.imul(seed^(seed>>>15),0x45d9f3b);
    // A low nibble of 1 is an evening pane, 2 is night only. Both use the
    // upper nibble for seven lamp presets and interpolated sill-to-head height.
    const code=(atDusk ? 17 : 18)+32*((seed>>>2)%7);
    f[4*a+3]=f[4*far+3]=code+(h<0 ? 16 : 0);
    f[4*c+3]=f[4*near+3]=code+(h<0 ? 0 : 16);
    i+=3;
  }
}

// Three authored glazing materials were packed as plaster or metal. Keep
// their daytime BRDF, and use the diffuse glass treatment only at night.
const channelGlass = new Map(Object.entries(windowFinishes.channel).map(([code,hex])=>[code,parseInt(hex,16)]));
export function markChannelGlass(g,code) {
  const key = channelGlass.get(code);
  if (!key) return;
  const f = g.attributes.finish.array;
  const ink = new DataView(f.buffer,f.byteOffset,f.byteLength);
  for (let j=0;j<f.length;j+=4) if (ink.getUint32(j)===key) f[j+3] |= 8;
}

// These entrance slabs belong to the shell, not the site export. The
// original material swatches are unique per building on upward faces.
const pavingInk = {
  VBL10066:[0x898c8e00], VBL10080:[0x9a989400], VBL10110:[0x8b8c8d00],
  VBL10148:[0x91897e00,0x69575000,0x6b615a00], VBL10342:[0x8f8f8d00],
  VBL10079:[0x807e7a00], VBL10098:[0x807e7a00], VBL10121:[0x807e7a00],
  VBL10122:[0x807e7a00], VBL10215:[0x807e7a00],
};
function entrancePaving(g, uid) {
  const keys=pavingInk[uid];
  if (!keys) return;
  const f=g.attributes.finish.array;
  const ink=new DataView(f.buffer,f.byteOffset,f.byteLength);
  for(let i=0;i<f.length;i+=4) if (keys.includes(ink.getUint32(i))) f[i+3]=11;
  paverEdges(g);
}

// The brick courses of these houses are modelled: height of one, and the foot of the
// first in the house's own metres. The shader adds the upright joints between them.
// 2: the palest brown of the house is plaster.
const courses = Object.fromEntries(Object.entries(windowFinishes.courses).map(([code,[pitch,foot,kind=1]])=>[code,new T.Vector3(pitch,foot,kind)]));

function meshFor(row, buffer, material, full, siteMaterial) {
  const geometry = decode(buffer);
  const marks = full && row.room?.slice();
  // Separate genuine see-through sheets from simulated rooms at both LODs.
  let opaque = geometry.index.count, counts;
  if (row.panes) {
    counts = row.glazing?.map(group => 3*group[full ? 1 : 2]) ?? [];
    opaque -= counts.reduce((a,b)=>a+b,0);
    if (row.clear) {
      // Ranges are half-open triangle numbers for this exact LOD. Keep
      // Koerner's pre-separated frit sheets ahead of the new clear group.
      const count = separatePanels(geometry,row.clear,opaque,row.ranges?.[full ? 0 : 1],marks || undefined);
      counts.push(count);
      opaque -= count;
    }
  }
  const water=buildingWater(geometry,row,opaque,siteMaterial,marks || undefined);
  if (water) opaque-=water.geometry.attributes.position.count;
  if (row.panes) {
    geometry.addGroup(0,opaque,0);
    let offset = opaque;
    counts.forEach((count,i)=>{
      if (count) geometry.addGroup(offset,count,i+1);
      offset += count;
    });
    material = [material,...row.panes];
  }
  // The exporter retains pane pairs on distant meshes, so the same room
  // stays lit when switching to the proxy or turning on a mobile device.
  markChannelGlass(geometry,row.code);
  markWindows(geometry,row.origin,opaque);
  if (full) entrancePaving(geometry,row.uid);
  // The panes and walls that openRoom takes away once the interior is there.
  if (full && row.room) {
    if (3*row.room.length===geometry.index.count) geometry.userData.shell=setAside(geometry,marks);
    else console.warn('Keeping the windows of',row.code,'closed. The room was made for another shell.');
  }
  geometry.boundingSphere = row.box.getBoundingSphere(new T.Sphere());
  staticUpload(geometry);
  const mesh = new T.Mesh(geometry, material);
  if (mobile) {
    mesh.layers.enable(2);
    mesh.intersectsFrustum=row.intersects;
  }
  mesh.name = row.code;
  if (courses[row.code]) mesh.userData.course = courses[row.code];
  mesh.position.fromArray(row.origin);
  mesh.castShadow = mesh.receiveShadow = true;
  if (water) {
    // Keep the pool hidden while the parent becomes a shadow-only proxy.
    water.layers=mesh.layers;
    mesh.add(water);
  }
  if (row.panes) {
    // The depth pass otherwise turns the entire greenhouse roof opaque.
    // Only the frames and solids should shadow the benches and plants.
    let visible;
    mesh.onBeforeShadow = ()=>{
      visible=geometry.drawRange.count;
      const [start,kept,all]=geometry.userData.casting ?? [0,opaque,opaque];
      geometry.setDrawRange(start,visible===geometry.userData.shell ? kept : all);
    };
    mesh.onAfterShadow = ()=>geometry.setDrawRange(0,visible);
  }
  mesh.matrixAutoUpdate = false;
  mesh.updateMatrix();
  return mesh;
}

// A single facade can occupy over 20 MiB. On iOS keep only triangles
// eligible for the walking patch after the render buffers are uploaded.
// Count first to avoid a second large scratch array. Local coordinates are
// already Float32, so the world-space additions retain their original precision.
const minStepArea=.008;
function stairPositions(mesh) {
  const {index,attributes:{position,normal}}=mesh.geometry;
  const {x:ox,z:oz}=mesh.position;
  function collect(out) {
    let size=0;
    for (let i=0;i<index.count;i+=3) {
      const a=index.array[i], b=index.array[i+1], c=index.array[i+2];
      if (normal.getY(a)<.65) continue;
      const ax=position.getX(a)+ox,bx=position.getX(b)+ox,cx=position.getX(c)+ox;
      const az=position.getZ(a)+oz,bz=position.getZ(b)+oz,cz=position.getZ(c)+oz;
      if (Math.abs((bx-ax)*(cz-az)-(bz-az)*(cx-ax))<minStepArea) continue;
      if (out) for (let j=0;j<3;j++) {
        const k=index.array[i+j]*3;
        for (let t=0;t<3;t++) out[size+3*j+t]=position.array[k+t];
      }
      size+=9;
    }
    return size;
  }
  const positions=new Float32Array(collect());
  collect(positions);
  return new T.BufferAttribute(positions,3);
}

// Some entrance stairs and plazas belong to the building bank. Keep a
// small patch of upward-facing triangles around the walker's current feet,
// those within four metres of their height.
function stairPatch(rows,x,z,level) {
  const patch = [];
  for (const {mesh,world,full,treads} of rows) {
    if (!mesh || !full || x<world.min.x-3 || x>world.max.x+3 || z<world.min.z-3 || z>world.max.z+3) continue;
    const {index,attributes} = mesh.geometry;
    const position=treads??attributes.position, count=treads?treads.count:index.count;
    const ox=mesh.position.x, oy=mesh.position.y, oz=mesh.position.z;
    for (let i=0;i<count;i+=3) {
      const a=treads?i:index.array[i], b=treads?i+1:index.array[i+1], c=treads?i+2:index.array[i+2];
      if ((!treads && attributes.normal.getY(a)<.65) || Math.abs(position.getY(a)+oy-level)>4) continue;
      const ax=position.getX(a)+ox,bx=position.getX(b)+ox,cx=position.getX(c)+ox;
      if (Math.min(ax,bx,cx)>x+3 || Math.max(ax,bx,cx)<x-3) continue;
      const az=position.getZ(a)+oz,bz=position.getZ(b)+oz,cz=position.getZ(c)+oz;
      if (Math.min(az,bz,cz)>z+3 || Math.max(az,bz,cz)<z-3) continue;
      const det=(bx-ax)*(cz-az)-(bz-az)*(cx-ax);
      if (Math.abs(det)<minStepArea) continue;
      const ay=position.getY(a)+oy;
      patch.push([ax,az,ay,bx-ax,bz-az,position.getY(b)+oy-ay,cx-ax,cz-az,position.getY(c)+oy-ay,det]);
    }
  }
  return {x,z,level,patch};
}

const shellLayout={position:'f32x3',finish:'u8x4n',normal:'i8x3n'};

export async function createBuildings(scene, renderer, reflection, camera) {
  const [rows, material, walls, blocks] = await Promise.all([
    json(structures+'index.json?v=level4'), facade(renderer,reflection), json(finishes+'walls.json'),
    json(structures+'horizon/index.json?v=level4'),
  ]);
  // Houses of the outer map wear the same skin and some of their own, lit per
  // vertex. The clone is made before irradiance.js binds the original, or it
  // would get its light twice.
  const outerMaterial=material.clone(), facadeShader=material.onBeforeCompile;
  outerMaterial.onBeforeCompile=function(shader) {
    facadeShader.call(this,shader);
    dressShader(shader);
  };
  outerMaterial.customProgramCacheKey=()=>'outer-skins';
  outerMaterial.userData={vertexLight:true,outer:true};
  if (reflection.walls) reflection.wallRows=rows;
  // A single decompressed packet can exceed 5 MiB. Keep outstanding
  // transfers shared independently of the completed packet cache.
  const cache=new Map(), transfers=new Map();
  let cacheBytes=0;
  // The far versions of tools/lod/buildings.mjs. Give the two tables above and
  // the packets a new name together: the table holds the places in the packets.
  const horizon=key=>structures+'horizon/'+key+'.bin?v=level4';
  const shell=row=>structures+row.uid+'.bin?v=level4';
  const windows=row=>roomCodes[row.code]===row.uid ? roomFile(row.code.toLowerCase()+'/shell.bin') : null;
  async function silhouette(row,priority) {
    const [key,start,end]=blocks[row.uid];
    const hit=cache.get(key);
    if (hit) {
      cache.delete(key);
      cache.set(key,hit);
      return hit.slice(start,end);
    }
    let pending=transfers.get(key);
    if (!pending) {
      pending=unpack(horizon(key),priority)
        .then(buffer=>{
          cache.set(key,buffer);
          cacheBytes+=buffer.byteLength;
          while (cache.size>(mobile ? 4 : 24) || (mobile && cacheBytes>mobilePacketBytes)) {
            const oldest=cache.keys().next().value;
            cacheBytes-=cache.get(oldest).byteLength;
            cache.delete(oldest);
          }
          return buffer;
        }).finally(()=>transfers.delete(key));
      transfers.set(key,pending);
    } else promote(horizon(key),priority);
    return (await pending).slice(start,end);
  }
  // A building casts into a cascade when its box, swept down the light to
  // the ground, meets the part of the view that samples it. A fixed triangle
  // budget dropped the very building in front of a low sun, depending on
  // where the walker stood and looked.
  const light=features.shadows && scene.children.find(o=>o.isSunLight), sun=light?.shadow;
  const near=sun?.getFrustum(0), far=sun?.getFrustum(1);
  const slices=sun && sunSlices(sun), above=new T.Frustum();
  function shades(row,slice,view) {
    const {min,max}=row.world, dir=light.position;
    // The ground can fall away from the foot of the building, so follow the
    // shadow three metres below its base or the walker's feet.
    const low=Math.min(min.y,view.position.y-1.7)-3;
    return projects(row.world,slice.planes,dir,(max.y-low)/Math.max(.1,dir.y));
  }
  if (sun) {
    const fitCascades=sun.updateMatrices;
    sun.updateMatrices=function(source,view) {
      fitCascades.call(this,source,view);
      if (!view) return;
      slices.fit(view);
      const dir=source.position, camera=this.getCamera(0);
      const ceiling=dir.dot(camera.position)-camera.near, distant=this.getCamera(1).layers.mask!==0;
      let lift=0;
      for (const row of rows) {
        // On a phone the far version throws the shadow of a near facade, and
        // some of its faces lie a hand before the wall they stand for. Moved
        // down the light its shadow falls where it fell, but not on that wall.
        // Not while one still sees it go, see crossing.js.
        if (row.shadowMesh && !crossing.has(row.shadowMesh)) {
          row.shadowMesh.position.fromArray(row.origin).addScaledVector(dir,-.3);
          row.shadowMesh.updateMatrix();
          row.shadowMesh.updateMatrixWorld();
        }
        row.casting=row.mesh ? shades(row,slices.close,view)+2*(distant && shades(row,slices.far,view)) : 0;
        if (!row.casting) continue;
        const {min,max}=row.world;
        lift=Math.max(lift,dir.x*(dir.x>0?max.x:min.x)+dir.y*max.y+dir.z*(dir.z>0?max.z:min.z)-ceiling);
      }
      // SunLight starts one shadow range up the light. At sunset a tower
      // beyond that still shades the view, so start above its roof.
      if (!lift) return;
      for (let i=0;i<2;i++) {
        const cascade=this.getCamera(i);
        cascade.position.addScaledVector(dir,lift+1);
        cascade.far+=lift+1;
        cascade.updateProjectionMatrix();
        cascade.updateMatrixWorld();
        // Phones keep culling trees and fittings against the lower box.
        this._updateMatrix(cascade,this.getMatrix(i),mobile ? above : this.getFrustum(i),this.getViewport(i));
      }
    };
  }
  const panes = new Map();
  for (const row of rows) {
    row.box = new T.Box3(new T.Vector3().fromArray(row.bounds),new T.Vector3().fromArray(row.bounds,3));
    row.world = row.box.clone().translate(new T.Vector3(...row.origin));
    if (mobile) row.intersects=frustum=>{
      // The sun has already chosen. Cull the main view and each mirror
      // against the same tight world bounds independently of one another.
      if (sun && frustum===near) return !!(row.casting&1);
      if (sun && frustum===far) return !!(row.casting&2);
      return frustum.intersectsBox(row.world);
    };
    // Limit each swatch to its surveyed building. Several opaque spandrels
    // share the exact colour of the laminated stair guards elsewhere.
    const clear = openGlazing[row.code];
    if (row.glazing || clear) {
      const opacities = row.glazing?.map(([opacity])=>opacity) ?? [];
      if (clear) {
        row.clear = new Set(clear.colours.map(hex=>parseInt(hex,16)));
        row.ranges = clear.ranges && [clear.ranges[0],row.farPanes ?? clear.ranges[1]];
        opacities.push(clear.opacity);
      }
      row.panes = opacities.map(opacity=>{
        if (panes.has(opacity)) return panes.get(opacity);
        const pane = material.clone();
        pane.onBeforeCompile = material.onBeforeCompile;
        pane.transparent = true;
        pane.depthWrite = false;
        pane.opacity = opacity;
        panes.set(opacity,pane);
        return pane;
      });
    }
    const chart = walls.faces[row.uid];
    if (chart || courses[row.code]) {
      // Only the chart transforms and the brick courses vary by building. Share the
      // shader and textures, and keep the proxy mesh on the campus field at long range.
      row.lit = material.clone();
      row.lit.onBeforeCompile = material.onBeforeCompile;
      row.lit.userData.barber = row.code==='IBLC';
      row.lit.userData.course = courses[row.code];
      if (chart) row.lit.userData.facadeLight = chart.map(rect=>new T.Vector4(...rect));
    }
  }
  const seen=mobile ? {also:2} : {};
  offer('facade',kind=>{
    const layout=kind==='paver' ? {...shellLayout,paverEdge:'u16x4'} : shellLayout;
    const list=[standIn('Facade '+kind,material,layout,{casts:true,lit:true,...seen})];
    // The silhouette that throws the shadow of a full facade, see place().
    if (mobile && features.shadows && kind!=='paver') list.push(standIn('Facade shadow',material,layout,{casts:true,receives:false,layer:1}));
    return list;
  });
  // They share one shader, but three.js writes its text for each material.
  offer('pane',()=>[...panes].map(([opacity,pane])=>standIn('Pane '+opacity,pane,shellLayout,{casts:true,lit:true,...seen})));
  offer('outer-house',()=>[standIn('Outer house',outerMaterial,{position:'f32x3',normal:'i8x4n',finish:'u8x4n',bakedLight:'u8x4n'},{casts:true})]);
  const crossing = await createCrossing(scene);
  function disposeMesh(mesh) {
    crossing.end(mesh);
    scene.remove(mesh);
    const drop=()=>mesh.traverse(part=>{
      part.geometry.dispose();
      part.dispose();
    });
    // The near and the far version of a house may be wanted again, see film-shelf.js.
    if (keeps() && mesh.userData.version) shelve(mesh.userData.version,mesh,drop,mesh);
    else drop();
  }
  const versionOf=(row,full)=>'house/'+row.uid+(full ? '/near' : '/far');
  function remove(row) {
    if (row.shadowMesh) {
      disposeMesh(row.shadowMesh);
      row.shadowMesh=null;
    }
    if (row.mesh) {
      disposeMesh(row.mesh);
      row.mesh = null;
      row.treads = null;
    }
  }
  let stairs, dirty=false, running=0;
  const wanted=[];
  function visible(view,row) {
    const {min,max}=row.world;
    return inView(view,min.x,min.z,max.x,max.z,18);
  }
  function selectMobile(view,now,turning,initial=false,jump=false) {
    let left=facadeBudget();
    const radius=levels?.facade ?? mobileFacadeRadius;
    const candidates=[];
    for (const row of wanted) {
      row.front=visible(view,row);
      row.fullTarget=row.d<entranceRadius;
      if (row.fullTarget) {
        // Keep stair collision available even behind the eye.
        left-=row.triangles;
        continue;
      }
      const resident=row.mesh && row.full;
      // Keep the existing skyline mesh instead of upgrading distant walls
      // during each turn. Leave the resident shell a short exit margin.
      if (!features.facades || row.d>radius*(row.reach ?? 1)+(resident ? 15 : 0)) continue;
      if (row.front) {
        row.lastSeen=now;
        if (turning) row.visibleSince=null;
        else row.visibleSince??=now;
        if (!initial && !resident && (turning || now-row.visibleSince<240)) continue;
      } else {
        row.visibleSince=null;
        if (initial || !resident || now-row.lastSeen>850) continue;
      }
      candidates.push(row);
    }
    // Spend spare capacity on the last view only after the visible rows.
    // A stable order keeps the same selection as individual downloads land.
    candidates.sort((a,b)=>b.front-a.front || a.d-b.d);
    for (const row of candidates) {
      if (row.triangles>left) continue;
      row.fullTarget=true;
      left-=row.triangles;
    }
    // A quick look away should reuse the skyline. At a new destination,
    // release hidden proxies before decoding the next set. Never touch a
    // pending replacement, an entrance, or a full shell (handled above).
    for (const row of wanted) {
      if (row.front || row.d<=skylineRadius || row.shades && !jump) {
        row.hiddenSince=null;
        continue;
      }
      if (jump) row.hiddenSince=now-skylineGrace;
      row.hiddenSince??=now;
      if (!row.mesh || row.pending || row.full || row.fullTarget || now-row.hiddenSince<skylineGrace) continue;
      remove(row);
      dirty=true;
    }
  }
  async function fullBuffer(row,priority) {
    const [buffer,marks]=await Promise.all([
      unpackMesh(shell(row),priority),
      windows(row) && !row.room
        ? unpack(windows(row),priority).catch(error=>{
          console.warn('Keeping the windows of',row.code,'closed',error);
        }) : null,
    ]);
    if (marks) row.room=new Uint8Array(marks);
    return buffer;
  }
  async function fetchRow(row,full,priority) {
    if (row.mesh && row.full===full) return;
    if (row.pending) {
      // The view asked for it, and now the area around the visitor waits for
      // it: from the back of the line to the front. The next request for the
      // area begins only when this one ends.
      promoteMesh(shell(row),priority);
      for (const url of [windows(row),horizon(blocks[row.uid][0])]) promote(url,priority);
      await row.pending;
      if (!row.wanted || row.mesh && row.full===row.fullTarget) return;
    }
    if (!row.wanted || (full && !row.fullTarget)) return;
    // Downgrading restores the exact mesh that cast the shadows. Its
    // window groups, packed positions and material bindings are still live.
    if (!full && row.shadowMesh && !row.fullTarget) {
      const proxy=row.shadowMesh, old=row.mesh;
      crossing.end(old);
      row.shadowMesh=row.mesh=row.treads=null;
      proxy.position.fromArray(row.origin);
      proxy.updateMatrix();
      proxy.layers.set(0);
      proxy.layers.enable(2);
      proxy.castShadow=proxy.receiveShadow=true;
      proxy.name=row.code;
      row.mesh=proxy;
      row.full=false;
      crossing.begin(old,proxy,row.world,()=>disposeMesh(old));
      stairs=null;
      dirty=true;
      return;
    }
    const useProxy=mobile && features.shadows && full && row.triangles>5000 && row.proxy<row.triangles;
    if (shelved(versionOf(row,full))) return place(unshelve(versionOf(row,full)),null,true);
    const task=full ? fullBuffer(row,priority) : silhouette(row,priority);
    const extra=useProxy && !row.mesh ? silhouette(row,priority).catch(error=>{
      // Missing shadow data should not prevent walking into the building.
      console.warn('Could not load the building shadow proxy',row.code,error);
    }) : null;
    row.pending=Promise.all([task,extra]).then(([buffer,shadowBuffer])=>{
      const stale=()=>!row.wanted || full&&!row.fullTarget || !full&&row.mesh&&row.fullTarget;
      if (stale()) return;
      const since=performance.now();
      const mesh=meshFor(row,buffer,full && row.lit ? row.lit : material,full,reflection.siteMaterial);
      note('house',since);
      // With ?fast=1 the building changes once the shaders of the new mesh are
      // there, see arrival.js. Until then it stands as it stood.
      const shaders=gate(mesh,{lit:full});
      if (shaders) return shaders.then(()=>{
        if (stale()) mesh.geometry.dispose();
        else place(mesh,shadowBuffer);
      });
      place(mesh,shadowBuffer);
    }).finally(()=>{row.pending=null;});
    function place(mesh,shadowBuffer,again=false) {
      const since=performance.now(), old=row.mesh;
      mesh.userData.version=versionOf(row,full);
      if (again) mesh.visible=true;
      if (old) crossing.end(old);
      row.mesh=row.treads=null;
      let proxy=useProxy ? old : null; // Keep the existing silhouette on the GPU.
      if (!proxy && shadowBuffer) {
        proxy=meshFor(row,shadowBuffer,material,false,reflection.siteMaterial);
        packPositions(proxy);
        scene.add(proxy);
      }
      remove(row);
      const shadowOnly=()=>{
        proxy.layers.set(1);
        proxy.name=row.code+' shadow';
        proxy.receiveShadow=false;
        // The sun's map once more, now that it may be moved down the light.
        dirty=true;
      };
      if (proxy) {
        if (!old) shadowOnly();
        row.shadowMesh=proxy;
        mesh.castShadow=false;
      }
      if (full) {
        if (mobile) row.treads=stairPositions(mesh);
        // A UV seam may need the original arrays after upload. Repeat
        // the same panel sorting and paving tags only for that operation.
        // Not for the houses with modelled courses: their pages are greener than
        // the light behind them, and a wall of which one page was there and the
        // next was not stood in two bricks with a hard line between them.
        if (!courses[row.code] && !again) registerAtlas(mesh,'buildings/'+row.uid,{
          restore:async()=>meshFor(row,await fullBuffer(row,2),row.lit??material,true,reflection.siteMaterial).geometry
        });
      }
      if (mobile) packPositions(mesh);
      row.mesh=mesh;
      row.full=full;
      scene.add(mesh);
      if (old) crossing.begin(old,mesh,row.world,proxy ? shadowOnly : ()=>disposeMesh(old));
      stairs=null;
      dirty=true;
      note('house',since);
    }
    return row.pending;
  }
  const lens = {position:null, rotation:{y:0}, projectionMatrix:camera.projectionMatrix};
  return {
    outerMaterial,
    // For the film: the detailed shell of a house, once it is there.
    shell(uid) {
      const row=rows.find(r=>r.uid===uid);
      return row?.full ? row.mesh : null;
    },
    step(x,z,base,previous) {
      const level = previous ?? base;
      if (level == null) return;
      // An arrival asks at the same spot for a deck and for the ground far
      // below it.
      if (!stairs || Math.abs(stairs.x-x)>2.95 || Math.abs(stairs.z-z)>2.95 || Math.abs(stairs.level-level)>3)
        stairs=stairPatch(rows,x,z,level);
      let result = base ?? -Infinity;
      for (const [ax,az,ay,u,v,h,s,t,k,det] of stairs.patch) {
        const p=((x-ax)*t-(z-az)*s)/det, q=((z-az)*u-(x-ax)*v)/det;
        if (p<0 || q<0 || p+q>1) continue;
        const y=ay+p*h+q*k;
        // Never offer a rise that walk.js refuses. It would hold the visitor
        // in place, since every point nearby returns the same ledge.
        if (y>result && y<level+.36 && y>=level-.55) result=y;
      }
      if (Number.isFinite(result)) return result;
    },
    // Take the painted windows off a detailed shell, or put them back.
    // Returns whether the shell now shows the room behind it.
    // On a phone, shade casts the sun's shadows meanwhile instead of the
    // coarse shell, whose windows are walls.
    openRoom(uid,open,shade) {
      const row=rows.find(r=>r.uid===uid);
      const g=row?.full && row.mesh?.geometry, kept=g && g.userData.shell;
      if (row?.shadowMesh) row.shadowMesh.castShadow=!(kept && open && shade);
      if (!kept) return false;
      if (shade) shade.intersectsFrustum=row.intersects;
      g.setDrawRange(0,open ? kept : g.userData.dry ?? Infinity);
      return open;
    },
    async update(position, high) {
      const immediate=[];
      const radius=levels?.facade ?? (high ? 300 : 155);
      const jump=mobile && lens.position && Math.hypot(position.x-lens.position.x,position.z-lens.position.z)>=24;
      lens.position=position;
      lens.rotation.y=position.yaw;
      wanted.length=0;
      for (const row of rows) {
        const { min, max } = row.world;
        const d = row.d = Math.hypot(Math.max(0,min.x-position.x,position.x-max.x),
          Math.max(0,min.z-position.z,position.z-max.z));
        row.wanted=d <= (high ? 780 : 590) + (row.mesh ? 60 : 0);
        if (!row.wanted) {
          if (row.mesh) {remove(row); stairs=null; dirty=true;}
          continue;
        }
        // iOS selects again on each turn. Only desktop decides here, so its
        // preset range cannot restrict a longer mobile facade selection.
        if (!mobile) {
          row.fullTarget=features.facades ? d < radius*(row.reach ?? 1) + (row.full && row.mesh ? 35 : 0)
                                         : d < entranceRadius;
          if (row.mesh && row.full===row.fullTarget) continue;
        }
        wanted.push(row);
      }
      if (mobile || !features.facades) {
        if (mobile) selectMobile(lens,performance.now(),false,true,jump);
        // Release the old destination before decoding the new one. Keep
        // its silhouette visible even when the two walking disks overlap.
        const old=wanted.filter(row=>row.mesh && row.full && !row.fullTarget);
        await Promise.all(old.map(row=>fetchRow(row,false,0)));
      }
      for (const row of wanted) {
        if (row.mesh && row.full===row.fullTarget) continue;
        const d=row.d, front=mobile ? row.front : visible(lens,row);
        // Start iOS on the skyline proxy outside the walkable entrance
        // radius. Upgrade the visible facades after the first frame.
        const full=row.fullTarget && (mobile ? d<entranceRadius : d<76 || (front && d<128));
        if (full || (!row.mesh && (front || d<180))) immediate.push({row,full});
      }
      immediate.sort((a,b)=>a.row.d-b.row.d);
      await Promise.all(immediate.map(({row,full})=>fetchRow(row,full,0)));
    },
    stream(view,distant,turning) {
      const now=performance.now();
      const batch=[];
      // A tower behind the walker can still shade the ground ahead.
      if (sun) slices.fit(view);
      for (const row of wanted) row.shades=sun && row.d>skylineRadius
        && (shades(row,slices.close,view) || shades(row,slices.far,view));
      // Houses behind the crest of the cliff whose shadows fall elsewhere.
      for (const row of rows) if (row.mesh) {
        const {min,max}=row.world, x=(min.x+max.x)/2, z=(min.z+max.z)/2, wide=Math.hypot(max.x-min.x,max.z-min.z)/2;
        row.mesh.visible=!(behindCrest(x,z,max.y,wide) && shadesNobody(x,z,wide));
      }
      if (mobile) selectMobile(view,now,turning);
      const changed=dirty;
      dirty=false;
      let available=facadeBudget();
      for (const row of wanted) {
        const front=mobile ? row.front : visible(view,row);
        const resident=mobile && row.mesh && row.full;
        if (mobile && (resident || row.pending && row.fullTarget)) available-=row.triangles;
        if (row.pending || row.retryAt>now || row.mesh && row.full===row.fullTarget) continue;
        if (!front && row.d>skylineRadius && !resident && !row.shades) continue;
        const full=row.fullTarget && (front || row.d<=(mobile ? entranceRadius : 245));
        const priority=resident ? 0 : front ? 1 : 2;
        batch.push({row,full,priority});
      }
      batch.sort((a,b)=>a.priority-b.priority||a.row.d-b.row.d);
      for (const {row,full,priority} of batch) {
        if (running>=(mobile ? 2 : lanes(5))) break;
        // A downgrade still owns its full geometry until the proxy arrives.
        // Count those buffers and in-flight upgrades on every turn.
        if (mobile && full) {
          if (row.d>=entranceRadius && row.triangles>available) continue;
          available-=row.triangles;
        }
        running++;
        fetchRow(row,full,Math.max(1,priority)).catch(error=>{
          row.retryAt=performance.now()+10000;
          console.warn('Could not load the building. Retrying later.',row.code,error);
        }).finally(()=>running--);
      }
      return changed;
    },
  };
}
