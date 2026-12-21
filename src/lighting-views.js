import { beatyPoint } from './beaty-walk.js';

// Fixed, walkable cameras shared with the indirect-light comparison page.
export const lightingViews = {
  'ikb-pavers': {x:42.662,z:-43.91,yaw:.183,pitch:-.688,name:'Irving K. Barber Learning Centre',zh:'图书馆广场'},
  'ikb-lamp': {x:47.646572,z:-52.510471,landing:88,yaw:-1.012,pitch:-.062,name:'Irving K. Barber Learning Centre',zh:'巴伯学习中心西门'},
  'ladner-steps': {x:.41725,z:-38.42132,landing:83.69,yaw:-.3804,pitch:-1.11,name:'Ladner Clock Tower',zh:'拉德纳钟楼'},
  'ladner-seat': {x:5.490616,z:-55.004874,landing:86.7,yaw:2.52,pitch:-.69,name:'Ladner Clock Tower',zh:'拉德纳钟楼'},
  beaty: {...(globalThis.innerWidth<globalThis.innerHeight
    ? beatyPoint(-3.86,-37.79,0,2.73,.063) : beatyPoint(-4.2,-35.81,0,2.65,.055)),name:'Beaty Biodiversity Museum',zh:'蓝鲸展厅'},
  'beaty-door': {...beatyPoint(3.51,5.8,0,.245),name:'Beaty Biodiversity Museum',zh:'比蒂生物多样性博物馆'},
  'beaty-window': {x:188.1418,z:412.8529,yaw:-1.0821,pitch:.124,name:'Beaty Biodiversity Museum',zh:'比蒂生物多样性博物馆'},
  'beaty-gallery': {...beatyPoint(.22,-16.64,-4.1,-.002,.271),name:'Beaty Biodiversity Museum',zh:'地下展厅'},
  verge: {x:110.42,z:338.63,yaw:.84,pitch:-.795,name:'Neville Scarfe Building',zh:'斯卡夫教学楼'},
  cairn: {x:224.03,z:522.60,yaw:-.423,pitch:-.11,name:'Engineering Cairn',zh:'工程学院纪念碑'},
  scarfe: {x:116.93,z:332.71,yaw:.04633,pitch:-.09846,name:'Neville Scarfe Building',zh:'斯卡夫教学楼'},
  boxwood: {x:-194.9413,z:-287.0452,yaw:-1.47,pitch:-.485,name:'Rose Garden',zh:'玫瑰园'},
  steps: {x:131.23,z:704.89,yaw:.065,pitch:-.58,name:'Orchard Commons',zh:'果园宿舍'},
  portal: {x:42,z:-53,yaw:-1.08,pitch:.17,name:'Irving K. Barber Learning Centre',zh:'巴伯学习中心'},
  railing: {x:51.7,z:-57.38,landing:88,yaw:3.055,pitch:-.29,name:'Irving K. Barber Learning Centre',zh:'巴伯学习中心西门玻璃护栏'},
  terrace: {x:-63.8502,z:-33.5121,yaw:-1.363,pitch:-.352,name:'Main Mall',zh:'图书馆花园平台'},
  dlam: {x:-39.19,z:155.34,yaw:.48869,pitch:-.065,name:'DLAM',zh:'背光墙角'},
  aerl: {x:243.12,z:335.48,yaw:2.05949,pitch:-.13,name:'AERL',zh:'门廊'},
  angle: {x:89.88,z:-12.16,yaw:.48869,pitch:-.12,name:'Irving K. Barber Learning Centre',zh:'巴伯学习中心'},
  brick: {x:32.43,z:73.42,yaw:-1.0821,pitch:-.04,name:'Chemistry',zh:'化学楼'},
  facade: {x:-51.62,z:87.88,yaw:.733,pitch:.07983,name:'Main Mall',zh:'主街花坛'},
  oak: {x:-78,z:-75.4,yaw:-2.31,pitch:-.15,name:'Main Mall',zh:'校园主轴'},
  leaves: {x:85.086,z:294.151,yaw:-1.3635,pitch:.195,name:'Main Mall',zh:'红橡低枝'},
  canopy: {x:-113.436,z:-154.688,yaw:2.1775,pitch:.218,name:'Main Mall',zh:'美术馆前的红橡'},
  veins: {x:-116.72,z:-152.60,yaw:2.19,pitch:.205,name:'Main Mall',zh:'逆光叶脉'},
  lowbranch: {x:-115.05,z:-151.45,yaw:2.30,pitch:.18,name:'Main Mall',zh:'树下夕光'},
  southrow: {x:358.228,z:742.6,yaw:.21039,pitch:.18,name:'Main Mall',zh:'南段林荫道'},
  southloop: {x:373.69,z:841.973,yaw:.59935,pitch:.15,name:'Main Mall',zh:'南端环路'},
}
