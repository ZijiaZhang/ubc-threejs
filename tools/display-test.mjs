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

async function check(aa,scale,high) {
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
  const max=Math.sqrt(8294400/(width*height)), expected=Math.min(max,ratio);
  if (scale!=='auto') assert.equal(display.limited,ratio>max);
  assert(w*h<=8294400 && Math.abs(w-width*expected)<=1 && Math.abs(h-height*expected)<=1);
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
  await check('off','50',true);
  assert.deepEqual(await position(),before,'Arrow keys moved the walker while editing');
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
} finally {
  await browser.close();
  if (server) await server.close();
}
