// Draw a video's page and join it with the voice, using the Chrome of this computer and ffmpeg.
//
//   node export_mp4.mjs VIDEO --sheet      out/<name>-sheet-N.jpg: a picture every 2 seconds, 15 on a sheet
//   node export_mp4.mjs VIDEO --at=3,41.5  out/<name>-at-<seconds>.jpg: these moments, full size
//   node export_mp4.mjs VIDEO              out/<name>.mp4: 1920x1080, 30 frames a second
//
// It does not use HyperFrames' own renderer, which downloads a browser of its own. Needs puppeteer-core, which npm installs
// with hyperframes. CHROME_PATH names another browser, WORKERS how many draw at the same time (4).
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import fs from 'node:fs';
import { createRequire } from 'node:module';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const [folder, option = ''] = process.argv.slice(2);
if (!folder || (option && option !== '--sheet' && !/^--at=[\d.]+(,[\d.]+)*$/.test(option))) {
  console.error('node export_mp4.mjs VIDEO [--sheet | --at=SECONDS,...]');
  process.exit(2);
}
const video = path.resolve(folder), page0 = path.join(video, 'page', 'index.html');
if (!fs.existsSync(page0)) { console.error(`no ${page0}: run build_page.py first`); process.exit(1); }
const { name } = JSON.parse(fs.readFileSync(path.join(video, 'plan.json'), 'utf8'));
const out = path.join(video, 'out', name), FPS = 30, WORKERS = +process.env.WORKERS || Math.min(4, os.cpus().length);
fs.mkdirSync(path.dirname(out), { recursive: true });

let puppeteer;
try { puppeteer = (await import(pathToFileURL(createRequire(path.join(video, 'x.js')).resolve('puppeteer-core')))).default; }
catch { console.error('puppeteer-core is not installed: run npm install in the videos folder'); process.exit(1); }

const run = args => {
  const p = spawn(process.env.FFMPEG || 'ffmpeg', ['-y', '-v', 'error', ...args], { stdio: ['pipe', 'inherit', 'inherit'] });
  p.done = new Promise((ok, no) => { p.on('error', no); p.on('close', code => code ? no(Error('ffmpeg stopped with ' + code)) : ok()); });
  p.stdin.on('error', () => {}); // p.done says why it stopped
  return p;
};
const feed = async (p, picture) => { if (!p.stdin.write(picture)) await Promise.race([once(p.stdin, 'drain'), p.done]); };

async function open() {
  const browser = await puppeteer.launch({ headless: true,
    ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : { channel: 'chrome' }),
    args: ['--allow-file-access-from-files', '--hide-scrollbars', '--force-color-profile=srgb'] });
  const page = await browser.newPage();
  await page.setViewport({ width: 1920, height: 1080 });
  await page.goto(pathToFileURL(page0).href, { waitUntil: 'load' });
  const info = await page.evaluate(async () => {
    await document.fonts.ready;
    const num = (e, k) => parseFloat(e.dataset[k]);
    window.clips = [...document.querySelectorAll('#root [data-start]')].map(e => ({ e, from: num(e, 'start'), to: num(e, 'start') + num(e, 'duration') }));
    await Promise.all(clips.filter(c => c.e.tagName === 'VIDEO').map(async ({ e }) => {
      e.preload = 'auto'; e.pause();
      if (e.readyState < 2) await new Promise((ok, no) => {
        e.addEventListener('loadeddata', ok, { once: true });
        e.addEventListener('error', () => no(Error('cannot play ' + e.src)), { once: true });
        e.load();
      });
    }));
    const tl = Object.values(window.__timelines)[0];
    window.show = async t => {
      tl.seek(t, false);
      await Promise.all(clips.map(({ e, from, to }) => {
        if (e.tagName === 'AUDIO') return;
        const on = t >= from - 1e-6 && t < to - 1e-6;
        e.style.visibility = on ? 'visible' : 'hidden';
        if (!on || e.tagName !== 'VIDEO') return;
        // A little into the source frame, so that rounding never lands on the one before.
        const at = Math.min(Math.max(t - from, 0) + 0.004, Math.max(e.duration - 0.02, 0));
        if (Math.abs(e.currentTime - at) < 1e-4) return;
        return new Promise(ok => { e.addEventListener('seeked', ok, { once: true }); e.currentTime = at; });
      }));
      await new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(ok)));
    };
    return { length: num(document.querySelector('#root'), 'duration'),
      voices: clips.filter(c => c.e.tagName === 'AUDIO').map(c => ({ src: c.e.getAttribute('src'), from: c.from, long: c.to - c.from })) };
  });
  const shot = async t => {
    await page.evaluate(t => show(t), t);
    return Buffer.from(await page.screenshot({ type: 'jpeg', quality: 96, optimizeForSpeed: true }));
  };
  return { browser, info, shot };
}

async function sheets({ browser, info, shot }) {
  const dir = path.dirname(out);
  for (const old of fs.readdirSync(dir)) if (old.startsWith(name + '-sheet-')) fs.rmSync(path.join(dir, old));
  const p = run(['-f', 'image2pipe', '-c:v', 'mjpeg', '-framerate', '1', '-i', '-', '-vf', 'scale=640:-1,tile=3x5:padding=6:color=white',
    '-q:v', '3', `${out}-sheet-%d.jpg`]);
  for (let t = 1; t < info.length; t += 2) await feed(p, await shot(t));
  p.stdin.end(); await p.done; await browser.close();
  console.log(`${out}-sheet-N.jpg: from left to right 1 s, 3 s, 5 s and so on, 30 s a sheet`);
}

async function moments({ browser, info, shot }) {
  for (const t of option.slice(5).split(',')) {
    if (+t >= info.length) throw Error(`${t} s is after the end: the video is ${info.length} s long`);
    fs.writeFileSync(`${out}-at-${t}.jpg`, await shot(+t));
    console.log(`${out}-at-${t}.jpg`);
  }
  await browser.close();
}

async function film(first) {
  const { length, voices } = first.info, frames = Math.round(length * FPS), part = Math.ceil(frames / WORKERS);
  const t0 = Date.now(), took = () => Math.round((Date.now() - t0) / 1000);
  let drawn = 0;
  const parts = await Promise.all(Array.from({ length: WORKERS }, async (_, w) => {
    const { browser, shot } = w ? await open() : first, file = `${out}.part${w}.mp4`;
    const p = run(['-f', 'image2pipe', '-c:v', 'mjpeg', '-framerate', `${FPS}`, '-i', '-', '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
      '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', file]);
    for (let f = w * part; f < Math.min(frames, (w + 1) * part); f++) {
      await feed(p, await shot(f / FPS));
      if (++drawn % 500 === 0) console.log(`${drawn} of ${frames} frames, ${took()} s`);
    }
    p.stdin.end(); await p.done; await browser.close();
    return file;
  }));
  const list = out + '.parts.txt';
  fs.writeFileSync(list, parts.map(p => `file '${p.replaceAll('\\', '/').replaceAll("'", "'\\''")}'`).join('\n'));
  const mix = voices.map((v, i) => `[${i + 1}:a]atrim=0:${v.long},aresample=48000,adelay=${Math.round(v.from * 1000)}:all=1[a${i}];`).join('')
    + voices.map((_, i) => `[a${i}]`).join('') + `amix=inputs=${voices.length}:normalize=0:duration=longest,apad,atrim=0:${length}[a]`;
  await run(['-f', 'concat', '-safe', '0', '-i', list, ...voices.flatMap(v => ['-i', path.join(video, 'page', v.src)]), '-filter_complex', mix,
    '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ac', '2', '-movflags', '+faststart', out + '.mp4']).done;
  for (const f of [...parts, list]) fs.rmSync(f);
  console.log(`${out}.mp4: ${(fs.statSync(out + '.mp4').size / 1048576).toFixed(1)} MB, made in ${took()} s`);
}

try {
  await (option === '--sheet' ? sheets : option ? moments : film)(await open());
  process.exit(0);
} catch (e) {
  console.error(String(e.message || e));
  process.exit(1); // puppeteer closes its browsers when this process ends
}
