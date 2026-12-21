import cabinets from './beaty-cabinets.json' with {type:'json'};

// Museum-local metres, measured from the northern entrance. Positive local
// Y is towards Main Mall's north end. Heights are relative to the vestibule.
const north=28*Math.PI/180;
const a=Math.cos(north), b=Math.sin(north);
const originX=193.6621117, originZ=379.1004846, ground=93.106;
const basement=ground-4.10, landing=ground-2.10;

export function beatyPoint(x,y,z=0,yaw=0,pitch=0) {
  const angle=north-Math.PI+yaw;
  return {
    x:originX+a*x-b*y, z:originZ-b*x-a*y, landing:ground+z,
    yaw:Math.atan2(Math.sin(angle),Math.cos(angle)), pitch,
  };
}

// X/Y limits in the museum's own frame. The 71 drawer and cabinet bounds
// in beaty-cabinets.json group the projected plinths of SM_Beaty_Stacks
// and SM_Beaty_Cases into contiguous banks, preserving the cross aisles.
const lobby=[
  [-2.72,-40.90,.85,-39.99], [-3.06,-42.40,1.12,-42.15], // admissions
  [-1.98,-37.85,1.44,-36.95], [-2.62,-35.59,1.59,-35.11], // tables
  [-6.4,-43.27,-5.79,-36.73], [5.74,-43.04,6.4,-38.11],
  [5.79,-14.92,6.4,-12.32], [5.79,-25.66,6.4,-23.06], // seats
];
const theatre=[
  [-4.50,-35.02,-4.16,-34.66], [3.62,-35.02,3.96,-34.66], // columns
  [-6.12,-37.56,-3.52,-37.21], [-1.72,-37.56,3.92,-37.12],
  [5.71,-37.56,6.12,-37.21], // two open doors
  [-.8,-38.39,3.10,-37.45], [-4.28,-51.16,-3.98,-39.82],
  [-2.21,-49.14,4.51,-40.10], [-2.42,-52.81,4.72,-51.86],
];
const benches=[-9.62,-17.21,-24.62].map(y=>[-1.79,y-1.3,-1.10,y+1.3]);
function obstructed(boxes,x,y,r) {
  for(const [left,bottom,right,top] of boxes)
    if(x>left-r && x<right+r && y>bottom-r && y<top+r) return true;
  return false;
}

function gallery(x,y,r) {
  if(y< -54.93+r || y> -2.79-r || x< -6.12+r || x>73.30-r) return null;
  if(y< -33.32+r && x>6.12-r) return null;
  if(y> -31.62-r && x< -2.21+r || y> -34.63-r && x< -4.17+r) return null;
  if(obstructed(cabinets,x,y,r) || obstructed(benches,x,y,r) || obstructed(theatre,x,y,r))
    return null;
  return basement+(y< -37.52 ? .018 : 0);
}

function upper(x,y,r) {
  // Outer doors are centred on the apron, the inner door is offset east.
  if(y> -.18-r && (x<3.55+r || x>5.38-r)) return null;
  if(y> -2.46+r) return ground;
  if(y> -2.60-r && x<5.14+r) return null;
  if(y> -34.70-r && x<3.84+r) return null;
  if(y< -47.35+r || obstructed(lobby,x,y,r)) return null;
  return ground;
}

// A point above the east wing may be in the outdoor courtyard. Only enter
// that wing from its own floor, including explicit basement arrival hints.
// Undefined delegates to campus terrain. Null means a museum obstruction.
export function beatyFloor(worldX,worldZ,previous,r) {
  const dx=worldX-originX, dz=worldZ-originZ;
  if(dx< -7 || dx>82 || dz< -36 || dz>54) return;
  const x=a*dx-b*dz, y=-b*dx-a*dz;
  if(y< -55.36 || y>.624 || x< -6.59 || x>73.44) return;
  if(previous!=null && previous<basement+.4 && (x> -2.25 || y< -31.65-r))
    return gallery(x,y,r);
  if(x>6.6 || y>.26 && (x<3.55 || x>5.38)) return;
  if(x< -6.12+r || x>6.12-r) return null;

  // The switchback has two walks separated by a concrete divider.
  // Extend their end platforms to the edge of the adjoining corridors.
  if(x< -2.58-r && x> -6.10+r) {
    if(y> -4.46 && y< -2.65-r) return landing;
    if(y<= -4.46 && x< -4.60-r && y>= -34.70-r)
      return landing+2.10*Math.min(1,(-4.46-y)/28.37);
    if(y<= -4.46 && x> -4.09+r && y>= -31.66-r)
      return landing-2*Math.min(1,(-4.46-y)/26.84);
  }
  return upper(x,y,r);
}
