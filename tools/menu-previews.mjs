// Run after npm run build. Rebuild afterwards to publish the new menu views.
// Pass one time key, e.g. node tools/menu-previews.mjs night, to update only that set.
// Then python tools/menu-small.py makes the small copies for the row of places.
import { strict as assert } from 'node:assert';
import { mkdir, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';
import { preview } from 'vite';

const times = ['sun', 'gold', 'night'];
const selected = process.argv[2];
if (selected) assert(times.includes(selected), 'Expected sun, gold or night');
const root = fileURLToPath(new URL('../', import.meta.url));
const output = new URL('../public/menu/', import.meta.url);
await mkdir(output, { recursive: true });
const server = await preview({ root, preview: { host: '127.0.0.1', port: 0 } });
let browser;
try {
  browser = await chromium.launch({
    channel: process.env.CHANNEL || 'chrome',
    headless: true,
    args: ['--enable-webgl', '--ignore-gpu-blocklist', '--disable-backgrounding-occluded-windows'],
  });
  const page = await browser.newPage({
    viewport: { width: 1536, height: 864 },
    deviceScaleFactor: 1.25,
  });
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('response', r => {
    if (r.status() >= 400) errors.push(r.status() + ' ' + r.url());
  });
  page.on('console', msg => {
    if (msg.type() === 'error') errors.push(msg.text());
  });
  const url = new URL(server.resolvedUrls.local[0]);
  url.search = '?renderer=original&inspect=1&place=2&quality=high&range=long';
  if (selected) url.searchParams.set('light', selected);
  // Leave a little more sky above the Main Mall banner, keeping the
  // viewpoint and the avenue's vanishing point close to the walking view.
  url.searchParams.set('yaw', '-148.5');
  url.searchParams.set('pitch', '4.4');
  await page.goto(url.href, { waitUntil: 'domcontentloaded' });

  async function settle() {
    await page.waitForFunction(() => window.campus && !campus.state.busy &&
      document.querySelector('#loading').hidden, null, { timeout: 90000 });
    await page.evaluate(() => { document.querySelector('#hud').hidden = true; });
    await page.waitForTimeout(1550);
    assert.deepEqual(errors, []);
  }

  let total = 0, count = 0;
  async function capture(i) {
    await settle();
    const frame = await page.evaluate(index => {
      const { renderer, light, state, view, places } = window.campus;
      const expected = places[index];
      if (Math.hypot(view.position.x - expected.x, view.position.z - expected.z) > 2)
        throw new Error('Unexpected landing at ' + expected.name);
      if (!state.high || !state.distant || !state.baked)
        throw new Error('Expected full-quality mode');
      const gl = renderer.getContext();
      const canvas = renderer.domElement;
      light.draw();
      // Read inside this same task before WebGL discards the drawing buffer.
      const data = canvas.toDataURL('image/webp', .82);
      const line = new Uint8Array(4 * canvas.width);
      gl.readPixels(0, canvas.height >> 1, canvas.width, 1, gl.RGBA, gl.UNSIGNED_BYTE, line);
      if (gl.isContextLost() || gl.getError() !== gl.NO_ERROR ||
          line.some((value, j) => j % 4 === 3 && !value))
        throw new Error('Invalid framebuffer at ' + expected.name);
      return {
        name: expected.name, time: state.light, data,
        width: canvas.width, height: canvas.height, count: places.length,
      };
    }, i);
    count = frame.count;
    assert.equal(frame.width, 1920);
    assert.equal(frame.height, 1080);
    assert.match(frame.data, /^data:image\/webp;base64,/);
    const bytes = Buffer.from(frame.data.split(',')[1], 'base64');
    assert.equal(bytes.toString('ascii', 8, 12), 'WEBP');
    assert(bytes.length > 18000, 'Suspiciously small preview for ' + frame.name);
    assert(selected ? frame.time === selected : times.includes(frame.time));
    const file = frame.time + '-' + i + '.webp';
    await writeFile(new URL(file, output), bytes);
    console.log(file, frame.name, bytes.length, 'bytes');
    total += bytes.length;
    return frame.time;
  }

  // Reuse the loaded geometry for all three light presets. Start each new
  // location with the previous sky to avoid one extra switch per stop.
  const length = await page.evaluate(() => window.campus.places.length);
  for (const i of [2, 0, 1, ...Array.from({ length: length - 3 }, (_, n) => n + 3)]) {
    if (i !== 2) await page.evaluate(index => campus.go(campus.places[index]), i);
    const seen = new Set([await capture(i)]);
    if (selected) continue;
    for (let j = 1; j < times.length; j++) {
      await page.evaluate(() => document.querySelector('#sky').click());
      seen.add(await capture(i));
    }
    assert.deepEqual(seen, new Set(times));
  }
  console.log(count * (selected ? 1 : times.length), 'previews, 1920 × 1080,', total, 'bytes');
} finally {
  await browser?.close();
  await server.close();
}
