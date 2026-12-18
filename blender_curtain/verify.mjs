import puppeteer from 'puppeteer-core';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const cache = path.join(os.homedir(), '.cache/puppeteer/chrome');
const exe = path.join(cache, fs.readdirSync(cache)[0], 'chrome-linux64', 'chrome');
const url = process.argv[2];
const out = '/workspaces/Pally-repo/blender_curtain/verify';
fs.mkdirSync(out, { recursive: true });

const browser = await puppeteer.launch({ executablePath: exe, headless: 'new', args: ['--no-sandbox', '--disable-dev-shm-usage', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'] });
const errors = [];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function run(label, viewport) {
  const page = await browser.newPage();
  page.on('pageerror', (e) => errors.push(label + ' pageerror: ' + e.message));
  page.on('console', (m) => { if (m.type() === 'error') errors.push(label + ' console: ' + m.text()); });
  await page.setViewport(viewport);
  await page.goto(url, { waitUntil: 'load', timeout: 45000 });
  const t0 = Date.now();
  let ready = false;
  while (Date.now() - t0 < 20000) {
    const s = await page.evaluate(() => window.__state ? window.__state() : null);
    if (s && s.allLoaded) { ready = true; break; }
    await sleep(200);
  }
  await sleep(700);
  const snap = async (name) => {
    const s = await page.evaluate(() => ({
      state: window.__state(),
      stageOn: document.getElementById('stage').classList.contains('on'),
      stageOpacity: getComputedStyle(document.getElementById('stage')).opacity,
      hintHidden: document.getElementById('hint').hidden,
      err: document.getElementById('err').textContent,
      canvas: [document.querySelector('canvas').width, document.querySelector('canvas').height]
    }));
    await page.screenshot({ path: `${out}/${label}-${name}.png` });
    console.log(label, name, JSON.stringify(s));
    return s;
  };
  console.log(label, 'ready', ready, 'loadMs', Date.now() - t0);
  await snap('t0');
  const cx = Math.round(viewport.width / 2), cy = Math.round(viewport.height / 2);
  await page.mouse.click(cx, cy);
  await sleep(1200);
  await snap('mid');
  await sleep(1700);
  await snap('open');
  await page.mouse.click(cx, cy);
  await sleep(2800);
  await snap('reclosed');
  await page.close();
}

await run('wide', { width: 1280, height: 720, deviceScaleFactor: 1 });
await run('phone', { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
console.log('ERRORS', JSON.stringify(errors));
await browser.close();
console.log('done');
