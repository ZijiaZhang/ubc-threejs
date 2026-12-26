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

export const roomViewShader=/* glsl */ `
  uniform highp sampler2DArray roomMap;
  uniform vec4 roomBoxes[${3*LIMIT}], roomFrame;
  uniform float roomKey;
  uniform sampler2D roomFeet;
  uniform vec4 roomPlan;
  // To u, v and height, the axes of GroundRooms.py
  vec3 roomAxes(vec3 p) {
    return vec3(roomFrame.x*p.x-roomFrame.y*p.z,-roomFrame.y*p.x-roomFrame.x*p.z,p.y);
  }
  vec3 roomWorld(vec3 q) {
    return vec3(roomFrame.x*q.x-roomFrame.y*q.y,q.z,-roomFrame.y*q.x-roomFrame.x*q.y);
  }
  // Spaces are blended where they meet. A place in none of them, a niche or a
  // stair, takes the nearest, whose walls move back behind it.
  vec3 roomView(vec3 p,vec3 ray,float lod) {
    vec3 total=vec3(0.);
    float sum=0.,best=-1.e9;
    int nearest=0;
    lod+=roomBoxes[0].w;
    ray+=vec3(1.e-5);
    for (int k=0;k<=${LIMIT};k++) {
      bool beyond=float(k)>=roomFrame.z;
      if (beyond&&sum>0.) break;
      int i=beyond?nearest:k;
      vec3 lo=roomBoxes[3*i].xyz,hi=roomBoxes[3*i+1].xyz;
      vec3 inside=min(p-lo,hi-p);
      float least=min(inside.x,min(inside.y,inside.z));
      if (least>best) { best=least; nearest=i; }
      float weight=beyond?1.:smoothstep(-.6,.5,least);
      if (weight<=0.) continue;
      lo=min(lo,2.*p-lo);
      hi=max(hi,2.*p-hi);
      // The mirrored ray ends on the walls of the space.
      vec3 start=clamp(p,lo+.01,hi-.01);
      vec3 far=(mix(lo,hi,step(vec3(0.),ray))-start)/ray;
      vec3 d=normalize(start+ray*min(far.x,min(far.y,far.z))-roomBoxes[3*i+2].xyz);
      vec2 uv=vec2(atan(d.y,d.x)*.1591549431,asin(clamp(d.z,-1.,1.))*.3183098862)+.5;
      vec4 sky=textureLod(roomMap,vec3(uv,float(4*i)+roomKey),lod);
      vec3 own=textureLod(roomMap,vec3(uv,float(4*i+3)),lod).rgb;
      sky.rgb*=sky.rgb; own*=own;
      total+=weight*(roomFrame.w*(sky.rgb*sky.rgb+lamps*own*own)+lens*sky.a*vec3(1.,.87,.68));
      sum+=weight;
    }
    return total/sum;
  }
  // How much more light a bump gets than the wall it is on, from the brightness
  // of the room in the two directions
  float roomRelief(vec3 p,vec3 wall,vec3 bump) {
    vec3 k=vec3(.2126,.7152,.0722);
    float a=dot(roomView(p,wall,5.),k),b=dot(roomView(p,bump,5.),k);
    return clamp((b+.0004)/(a+.0004),.35,2.2);
  }
  // Darkness under furniture and along walls, for the ground floor and what
  // lies below the 18 mm from which export_rooms.py traced it
  float roomContact(vec3 p,float up) {
    float open=texture2D(roomFeet,(p.xy-roomPlan.xy)*roomPlan.zw).r;
    return abs(p.z)<.018&&up>.9?open:1.;
  }
  // Split-sum fit for the share of the surroundings a surface mirrors
  vec3 mirrored(vec3 f0,float rough,float nv) {
    vec4 r=rough*vec4(-1.,-.0275,-.572,.022)+vec4(1.,.0425,1.04,-.04);
    float a=min(r.x*r.x,exp2(-9.28*nv))*r.x+r.y;
    return f0*(r.z-1.04*a)+r.w+1.04*a;
  }
  // How much of its surroundings a surface mirrors. Cloth has a glow at its rim
  // instead, from the ends of its fibres. All directions point away from the
  // surface, in the axes of the room.
  vec3 roomShare(vec3 n,vec3 eye,vec3 f0,vec3 sheen,float rough,float gloss) {
    float nv=clamp(dot(n,eye),0.,1.);
    return gloss*mirrored(f0,rough,nv)+sheen*pow(1.-nv,3.);
  }
  // What it mirrors, sharper the smoother it is. The panorama knows nothing of
  // what hides a window from this place, and the rougher the surface, the more
  // of that light would be lost.
  vec3 roomSeen(vec3 p,vec3 ray,float rough) {
    vec3 seen=roomView(p,ray,clamp(7.*rough-.4,0.,5.));
    return seen/(1.+2.5*rough*rough*dot(seen,vec3(.2126,.7152,.0722)));
  }
`
