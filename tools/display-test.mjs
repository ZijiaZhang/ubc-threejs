import assert from 'node:assert/strict';
import { mkdir } from 'node:fs/promises';
import { chromium } from 'playwright-core';
import { preview } from 'vite';

await mkdir('test-results', {recursive:true});
const server = !process.env.URL && await preview({preview:{host:'127.0.0.1',port:0}});
const url = new URL(process.env.URL || server.resolvedUrls.local[0]);
url.searchParams.set('renderer','original');
url.searchParams.set('inspect','1');
const browser = await chromium.launch({
  channel:process.env.CHANNEL || 'chrome', headless:true,
  args:['--enable-webgl','--ignore-gpu-blocklist','--enable-unsafe-swiftshader'],
});
const page = await browser.newPage({viewport:{width:800,height:480},deviceScaleFactor:1.5});
const errors = [];
page.on('pageerror', e=>errors.push(e.message));
page.on('console', m=>{ if (m.type()==='error') errors.push(m.text()); });
page.on('response', r=>{ if (r.status()>=400) errors.push(r.status()+' '+r.url()); });
const panel = page.locator('#preferences');
async function ready() {
  await page.waitForFunction(()=>window.campus && !campus.state.busy && document.querySelector('#loading').hidden,
    null,{timeout:90000});
  if (!await panel.isVisible()) await page.click('#options');
}
const capture = name=>page.screenshot({path:'test-results/display-'+name+'.jpg',quality:92});

async function check(aa,scale,high,budget=8294400) {
  assert(await panel.isVisible(),'Display controls unexpectedly closed');
  const result = await page.evaluate(async()=>{
    await new Promise(requestAnimationFrame);
    const {renderer,light,state} = campus;
    light.draw();
    const gl=renderer.getContext(), w=gl.drawingBufferWidth, h=gl.drawingBufferHeight;
    const pixels=new Uint8Array(w*4);
    gl.readPixels(0,h>>1,w,1,gl.RGBA,gl.UNSIGNED_BYTE,pixels);
    let lit=0;
    for (let i=0;i<pixels.length;i+=4) {
      if (pixels[i+3] && pixels[i]+pixels[i+1]+pixels[i+2]>24) lit++;
    }
    const $=id=>document.getElementById(id);
    return {
      w,h,lit,error:gl.getError(),display:light.display(),label:$('render-size').textContent,
      state:[state.aa,state.scale,state.high], controls:[$('antialias').value,$('resolution').value],
      dpr:devicePixelRatio, width:innerWidth, height:innerHeight,
    };
  });
  const {w,h,lit,error,display,label,state,controls,dpr,width,height}=result;
  console.log(high?'high':'low',aa,scale,display);
  assert.deepEqual(state,[aa,scale,high]);
  assert.deepEqual(controls,[aa,scale]);
  const fallback = {auto:'off',taa:'fxaa','taa-smaa':'smaa'};
  assert.equal(display.aa, high ? (aa==='auto'?'taa':aa) : (fallback[aa] ?? aa));
  assert.deepEqual([display.width,display.height],[w,h]);
  assert(label.includes(String(w)) && label.includes(String(h)),label);
  // This viewport uses DPR 1.5, distinguishing CSS pixels from native pixels.
  const ratio=scale==='auto' ? (high?dpr:1) : dpr*Number(scale)/100;
  const max=Math.sqrt(budget/(width*height)), expected=Math.min(max,ratio);
  if (scale!=='auto') assert.equal(display.limited,ratio>max);
  assert(w*h<=budget && Math.abs(w-width*expected)<=1 && Math.abs(h-height*expected)<=1);
  assert.equal(error,0,'WebGL error');
  assert(lit>w*.05,'Black or transparent WebGL output');
}

try {
  await page.goto(url.href,{waitUntil:'domcontentloaded'});
  await ready();
  await check('auto','auto',true);
  const position=()=>page.evaluate(()=>[campus.view.position.x,campus.view.position.z]);
  const before=await position();
  for (const id of ['antialias','resolution']) await page.locator('#'+id).press('ArrowDown',{delay:100});
  await check('off','25',true);
  assert.deepEqual(await position(),before,'Arrow keys moved the walker while editing');
  await page.selectOption('#resolution','50');
  await check('off','50',true);
  await page.keyboard.press('Escape');
  await panel.waitFor({state:'hidden',timeout:2000});
  await page.click('#options');
  for (const aa of ['fxaa','smaa','taa','taa-smaa']) {
    await page.selectOption('#antialias',aa);
    await check(aa,'50',true);
  }
  await page.selectOption('#resolution','100');
  await check('taa-smaa','100',true);
  await capture('high');
  if (await page.evaluate(()=>document.fullscreenEnabled)) {
    await page.click('#full');
    await page.waitForFunction(()=>document.fullscreenElement!==null,null,{timeout:4000});
    await ready();
    await check('taa-smaa','100',true);
    await page.click('#full');
    await page.waitForFunction(()=>document.fullscreenElement===null,null,{timeout:4000});
    await ready();
  }
  await page.click('#low');
  await ready();
  await check('taa-smaa','100',false);
  await page.selectOption('#antialias','taa');
  await check('taa','100',false);
  await page.selectOption('#antialias','auto');
  for (const scale of ['auto','75','125','150','175','200']) {
    await page.selectOption('#resolution',scale);
    await check('auto',scale,false);
  }
  await page.setViewportSize({width:1600,height:900});
  await check('auto','200',false);
  await capture('limit');
  // A chosen limit takes the place of the automatic one.
  for (const [pixels,budget] of [['0.7',655360],['1',983040],['1.3',1310720],['2.5',2457600],['4',4147200],['8.3',8294400]]) {
    await page.selectOption('#pixels',pixels);
    await check('auto','200',false,budget);
  }
  await page.selectOption('#resolution','auto');
  await page.selectOption('#pixels','0.7');
  await check('auto','auto',false,655360);
  await page.selectOption('#pixels','auto');
  await page.setViewportSize({width:360,height:760});
  await page.selectOption('#antialias','smaa');
  await page.selectOption('#resolution','75');
  await check('smaa','75',false);
  assert(await panel.evaluate(el=>{
    const {left,right}=el.getBoundingClientRect();
    return left>=0 && right<=innerWidth && el.scrollWidth<=el.clientWidth+1;
  }),'Preferences overflow the narrow screen');
  await capture('mobile');
  await page.reload({waitUntil:'domcontentloaded'});
  await ready();
  await check('smaa','75',await page.evaluate(()=>campus.state.high));
  assert.deepEqual(errors,[]);

  // A computer with the settings of a phone
  await page.setViewportSize({width:1600,height:900});
  for (const renderer of ['original','webgpu']) {
    const query={renderer,inspect:1,quality:'high',range:'standard',lod:'low',aa:'fxaa',scale:'auto',pixels:'0.7',shadow:'768',
      reach:'near',textures:'small',reflection:'baked'};
    await page.goto(new URL('?'+new URLSearchParams(query),url).href,{waitUntil:'domcontentloaded'});
    await ready();
    const row=await page.evaluate(()=>{
      const {light,renderer,scene,state}=campus, {width,height,aa,shadow}=light.display(), {domElement:c}=renderer;
      return {size:[width,height],canvas:[c.width,c.height],aa,shadow,map:scene.children.find(o=>o.isSunLight).shadow.mapSize.x,
        chosen:[state.pixels,state.reach,state.textures,state.reflection],mark:localStorage.getItem('ubc-walk.demanding.v1')};
    });
    const small=[1600,900].map(v=>Math.floor(v*Math.sqrt(655360/1440000)));
    console.log(renderer,row);
    assert.deepEqual(row,{size:small,canvas:small,aa:'fxaa',shadow:768,map:768,chosen:['0.7','near','small','baked'],mark:null});
    // Nothing is above what a computer can do, so it gets no hint.
    await page.selectOption('#pixels','8.3');
    await page.selectOption('#shadow-size','4096');
    await page.selectOption('#antialias','taa-smaa');
    assert(await panel.locator('.demanding').isHidden());
  }
  assert.deepEqual(errors,[]);
} finally {
  await browser.close();
  if (server) await server.close();
}
