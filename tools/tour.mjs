import { chromium } from 'playwright-core';
import { mkdir } from 'node:fs/promises';
import { strict as assert } from 'node:assert';
import { preview } from 'vite';
import { lightingViews } from '../src/lighting-views.js';
import { sampleTerrace } from './terrace.mjs';

const server = !process.env.URL && await preview({preview:{host:'127.0.0.1',port:0}});
const prefix = process.env.URL || server.resolvedUrls.local[0];
const shots = process.argv.slice(2).map(Number);
const output = 'test-results';
await mkdir(output, { recursive:true });
const browser = await chromium.launch({
  channel: process.env.CHANNEL || 'chrome', headless:true,
  args:['--enable-webgl','--ignore-gpu-blocklist','--enable-unsafe-swiftshader','--disable-backgrounding-occluded-windows'],
});
const page = await browser.newPage({viewport:{width:1440,height:860}});
let errors = 0;
page.on('console', msg=>{
  if (['error','warning'].includes(msg.type())) {
    if (msg.type()==='error') errors++;
    if (errors<10) console.log(msg.type(),msg.text().slice(0,2500));
  }
});
page.on('pageerror', err=>{errors++;console.error(err);});
page.on('response', r=>{if (r.status()>=400) {errors++;console.log(r.status(),r.url());}});
async function ready() {
  await page.waitForFunction(()=>window.campus && !window.campus.state.busy && document.querySelector('#loading').hidden,
    null,{timeout:90000});
  await page.waitForTimeout(900);
}
async function capture(name) {
  // Non-finite radiance can spread across the bloom chain without
  // raising a WebGL error. Check actual pixels before saving each shot.
  const opaque=await page.evaluate(()=>{
    const {renderer,light}=window.campus;
    light.draw();
    const gl=renderer.getContext(), w=gl.drawingBufferWidth, h=gl.drawingBufferHeight;
    const line=new Uint8Array(w*4);
    gl.readPixels(0,h>>1,w,1,gl.RGBA,gl.UNSIGNED_BYTE,line);
    for(let i=3;i<line.length;i+=4) if(line[i]===0) return false;
    return gl.getError()===gl.NO_ERROR;
  });
  assert(opaque,'Invalid output at '+name);
  console.log(name,await page.evaluate(()=> {
    const {camera,renderer,view}=window.campus;
    const gl = renderer.getContext();
    return [camera.position.toArray(),view.yaw,view.pitch,view.surface,
      document.querySelector('#stats').textContent,gl.getParameter(gl.getExtension('WEBGL_debug_renderer_info')?.UNMASKED_RENDERER_WEBGL ?? gl.RENDERER)];
  }));
  await page.screenshot({path:output+'/'+name+'.jpg',quality:95,timeout:45000});
}
try {
  const target = new URL(prefix);
  target.searchParams.set('renderer','original');
  target.searchParams.set('inspect','1');
  if (shots.length) target.searchParams.set('place',shots[0]);
  const start = Date.now();
  await page.goto(target.href,{waitUntil:'domcontentloaded'});
  await ready();
  console.log('Ready including settling',Date.now()-start);
  await capture('place'+(shots[0] ?? 2));
  for (const i of shots.slice(1)) {
    await page.evaluate(i=>window.campus.go(window.campus.places[i]),i);
    await ready();
    await capture('place'+i);
    assert(await page.evaluate(i=>{
      const {places,view}=window.campus;
      return Math.hypot(view.position.x-places[i].x,view.position.z-places[i].z)<2;
    },i));
  }
  if (!shots.length) {
    const position = () => page.evaluate(()=>window.campus.view.position.toArray());
    const first = await position();
    await page.keyboard.down('Shift');
    await page.keyboard.down('w');
    await page.waitForTimeout(3000);
    await page.keyboard.up('w');
    await page.keyboard.up('Shift');
    await page.waitForTimeout(480);
    const after = await position();
    console.log('Walk',first,after);
    assert(Math.hypot(first[0]-after[0],first[2]-after[2])>7);
    assert(await page.evaluate(()=>window.campus.sound.ctx.state==='running'));
    await page.click('#audio');
    await page.waitForTimeout(250);
    assert(await page.evaluate(()=>window.campus.sound.ctx.state==='suspended'));
    await page.click('#audio');
    await page.mouse.move(700,450);
    await page.mouse.down();
    await page.mouse.move(950,490,{steps:14});
    await page.mouse.up();
    assert(await page.evaluate(()=>Math.abs(window.campus.view.yaw-window.campus.places[2].yaw)>.4));
    await page.keyboard.press('m');
    // The translated alias should still find the English destination.
    await page.fill('#search',await page.evaluate(()=>campus.places[1].zh));
    assert.equal(await page.textContent('#destinations button:first-child small'),'Buck Fountain');
    assert.doesNotMatch(await page.innerText('#destinations'),/\p{Script=Han}/u);
    await page.fill('#search','Fountain');
    await page.keyboard.press('Enter');
    await ready();
    await capture('fountain');
    assert.equal(await page.textContent('#name'),'Buck Fountain');
    const start = await position();
    await page.keyboard.down('Shift');
    await page.keyboard.down('w');
    await page.waitForTimeout(2600);
    await page.keyboard.up('w');
    await page.keyboard.up('Shift');
    const stopped=await position();
    const travel=Math.hypot(start[0]-stopped[0],start[2]-stopped[2]);
    console.log('Fountain stop',travel);
    assert(travel>1 && travel<10);
    await page.click('#sky');
    await ready();
    assert(await page.evaluate(()=>window.campus.state.gold));
    await capture('evening');
    await page.evaluate(()=>campus.go({...campus.places[1],yaw:2.56,pitch:.17}));
    await ready();
    await capture('backlight');
    const range = async (name,expected) => {
      await page.click('#options');
      await page.click('[data-range="'+name+'"]');
      await ready();
      const active=await page.evaluate(()=>{
        const {state,scene}=campus;
        return [state.range,state.high,state.distant,scene.fog.far,
          scene.children.find(node=>node.isSunLight).shadow.camera.far];
      });
      assert.deepEqual(active,[name,...expected]);
    };
    await range('standard',[true,false,555,175]);
    await range('auto',[true,true,745,240]);
    await page.click('#options');
    await page.click('#low');
    await ready();
    assert(await page.evaluate(()=>!window.campus.state.high));
    await page.setViewportSize({width:412,height:824});
    await page.keyboard.press('Home');
    await ready();
    await capture('portrait');
    await range('long',[false,true,745,240]);
    // Check the actual submitted instance transforms. Any missing tree or
    // billboard fallback in the southern loop must fail at its own LOD.
    const coverage=await page.evaluate(()=>{
      const {trees,camera,state}=campus
      const {group,trunks,radii}=trees.mall
      const eye=camera.position.clone()
      const tiers=group.children.filter(m=>m.name.startsWith('Red oak leaves '))
      const {map,normalMap}=tiers[0].material
      const matched=tiers.every(m=>m.material.map===map && m.customDepthMaterial.map===map
        && m.material.normalMap===normalMap && m.customDepthMaterial.alphaTest===m.material.alphaTest)
      const count=[]
      for(const high of [false,true]) {
        for(const [index,distance] of (high?[1,190,350]:[1,105,230]).entries()){
          let found=0
          for(const root of trunks) {
            trees.mall.update(eye.set(root.x+distance,root.y+1.66,root.z),high)
            for(const m of tiers){
              if(!m.visible || m.name!=='Red oak leaves '+(index+1)) continue
              const mat=m.instanceMatrix.array
              for(let i=0;i<m.count;i++) {
                if(mat[16*i+12]===root.x && mat[16*i+14]===root.z) found++
              }
            }
          }
          count.push(found)
        }
      }
      trees.mall.update(camera.position,state.distant)
      return {sites:radii.size,matched,count}
    })
    assert.deepEqual(coverage,{sites:214,matched:true,count:Array(6).fill(214)});
    const leaves=await page.evaluate(()=>{
      const {geometry:g,material:m,customDepthMaterial:d}=campus.trees.mall.group.getObjectByName('Red oak leaves 1')
      const a=m.map.image,b=m.normalMap.image
      const variants=new Set()
      const cells=g.getAttribute('leafCell')
      for(let i=0;i<cells.count;i++) variants.add(cells.getX(i)+2*cells.getY(i))
      return [a.width===b.width && a.height===b.height,variants.size,cells.count===g.attributes.position.count,
        m.map===d.map,m.alphaTest===d.alphaTest,m.map.premultiplyAlpha,!m.normalMap.flipY]
    });
    assert.deepEqual(leaves,[true,4,true,true,true,true,true]);
    await range('auto',[false,false,555,175]);
    const touch=await page.context().newCDPSession(page);
    await touch.send('Emulation.setTouchEmulationEnabled',{enabled:true,maxTouchPoints:2});
    const gesture=(type,touchPoints)=>touch.send('Input.dispatchTouchEvent',{type,touchPoints});
    const mobileStart=await position();
    await gesture('touchStart',[{x:110,y:510}]);
    await gesture('touchMove',[{x:110,y:440}]);
    await page.waitForTimeout(1300);
    await gesture('touchEnd',[]);
    const mobileEnd=await position();
    assert(Math.hypot(mobileStart[0]-mobileEnd[0],mobileStart[2]-mobileEnd[2])>1);
    await page.click('#options');
    await page.click('#high');
    await ready();
    assert(await page.evaluate(()=>window.campus.state.high));
    await page.click('#where');
    await page.fill('#search','IKB');
    await page.keyboard.press('Enter');
    await ready();
    await capture('search');
    assert.equal(await page.textContent('#local'),'IBLC');
    await page.evaluate(place=>window.campus.go(place),lightingViews.terrace);
    await ready();
    await capture('terrace');
    const terrace=await page.evaluate(sampleTerrace);
    console.log('Main Mall overlook',terrace);
    assert(terrace.distance>8.9);
    assert(terrace.min>89.33999 && terrace.max<89.34001);
    await page.evaluate(place=>campus.go(place),lightingViews.verge);
    await ready();
    await capture('verge');
    const verge=await page.evaluate(()=>{
      // Normal to the pavement at a corner where all three original
      // grass vertices were within 2 mm of a path, but the centre was not.
      const sample=d=>campus.ground.sample(108.914+.885*d,335.444-.466*d);
      const stone=sample(-.012),soil=sample(.012),grass=sample(.46);
      return {kinds:[stone.kind,soil.kind,grass.kind],rise:stone.y-soil.y,
        edge:soil.edgeDistance,bare:grass.edgeDistance<.20};
    });
    console.log('Pavement and lawn corner',verge);
    assert.deepEqual(verge.kinds,[17,5,5]);
    assert(verge.rise>.018 && verge.rise<.037);
    assert(verge.edge<.045 && !verge.bare);
  }
  assert.equal(errors,0);
} finally { await browser.close(); if (server) await server.close(); }
