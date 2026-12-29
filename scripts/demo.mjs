// Record the demo video from the real app: node scripts/demo.mjs  (server on :8017, FFMPEG=path to ffmpeg)
// The wallet is a throwaway test account and the video says so. Everything else is live.
import { createRequire } from 'module';
import { execFileSync } from 'child_process';
import { mkdirSync, rmSync, writeFileSync } from 'fs';
import { tmpdir } from 'os';
import { join } from 'path';
import { fileURLToPath } from 'url';
const { chromium } = createRequire(new URL('../web/package.json', import.meta.url))('playwright-core');
const url = process.env.URL || 'http://127.0.0.1:8017', at = p => fileURLToPath(new URL(p, import.meta.url)), out = process.env.OUT || at('../.cache/demo.mp4');
const py = process.env.PY || at('../.venv/Scripts/python.exe'), sign = (...a) => execFileSync(py, [at('sign.py'), ...a]).toString().trim(), address = sign();
const tmp = join(tmpdir(), 'quarry-demo'); rmSync(tmp, { recursive: true, force: true }); mkdirSync(tmp);

// The kit scene shows the real output of these two commands.
const root = at('..'), kit = join(tmp, 'demo'), env = { ...process.env, PYTHONPATH: root, PYTHONIOENCODING: 'utf-8' };
const term = [['quarry new demo', execFileSync(py, ['-m', 'quarry', 'new', kit], { cwd: root, env }).toString().split(kit).join('demo').split('.')[0] + '.py'],
  ['python demo/task.py', execFileSync(py, [join(kit, 'task.py')], { cwd: root, env }).toString().trim()]];

const b = await chromium.launch({ channel: 'chrome', args: ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist'] });
const c = await b.newContext({ viewport: { width: 1280, height: 656 }, deviceScaleFactor: 1.5 }), p = await c.newPage(), wait = ms => p.waitForTimeout(ms);
await p.exposeFunction('pySign', d => sign(d));
await p.addInitScript(address => {
  window.injectedWeb3 = { talisman: { enable: async () => ({ accounts: { get: async () => [{ address, name: 'Test account', type: 'sr25519' }] }, signer: { signRaw: async ({ data }) => ({ id: 1, signature: await window.pySign(data) }) } }) } };
}, address);
const caps = [], cap = t => { caps.push([(Date.now() - t0) / 1000, t]); console.log(caps.at(-1)[0].toFixed(0) + 's', t); };
const say = async (t, ms) => { cap(t); await wait(ms ?? 1400 + t.length * 58); };
const scroll = (sel, ms = 1600) => p.evaluate(([sel, ms]) => new Promise(done => { const el = document.querySelector(sel), from = scrollY, to = from + el.getBoundingClientRect().top - 60, s = performance.now(); (function f() { const k = Math.min(1, (performance.now() - s) / ms), e = k < .5 ? 2 * k * k : 1 - (2 - 2 * k) ** 2 / 2; scrollTo(0, from + (to - from) * e); k < 1 ? requestAnimationFrame(f) : done(); })(); }), [sel, ms]);

await p.goto(url); await wait(3000);
const frames = [], cdp = await c.newCDPSession(p);
cdp.on('Page.screencastFrame', f => { const n = join(tmp, `${String(frames.length).padStart(5, '0')}.jpg`); writeFileSync(n, Buffer.from(f.data, 'base64')); frames.push([n, f.metadata.timestamp]); cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {}); });
await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 88, maxWidth: 1920, maxHeight: 984 });
const t0 = Date.now();

await say('Quarry turns web pages into clean data. It is a Bittensor subnet, a developer kit and an app.');
await say('Scrapers break when a site changes. Paying an AI model to read every page adds up.');
await scroll('#rounds'); await say('Miners compete to write a better extractor, tested on real pages nobody could know in advance.');
await say('We even change true answers on some pages, so memorising does not help.');
await scroll('#kit'); await say('The scoring, sandbox and attack tests are a kit anyone can use to build a subnet.');
await p.evaluate(() => scrollTo({ top: 0, behavior: 'smooth' })); await wait(900);

await p.getByRole('button', { name: 'Connect wallet' }).first().click();
await say('Sign in with a Bittensor wallet. This recording uses a throwaway test account.', 3200);
await p.getByRole('button', { name: /Talisman/ }).click(); await wait(1300);
await p.getByRole('button', { name: /Test account/ }).click(); await p.waitForURL('**/dashboard'); await wait(1200);
await say('Signing one message opens the dashboard. No transaction is sent.', 3600);

await p.locator('#q').pressSequentially('https://www.sparkfun.com/raspberry-pi-5-8gb.html', { delay: 14 }); await p.keyboard.press('Shift+Enter');
await p.locator('#q').pressSequentially('https://www.adafruit.com/product/5813', { delay: 14 });
cap('The same Raspberry Pi at two shops. The extractor has no code written for either site.');
await p.getByRole('button', { name: 'Extract data' }).click(); await p.waitForSelector('.after', { timeout: 60000 });
await scroll('.results', 900); await wait(3200);
await say('Blanks stay blank. Quarry says “not found” instead of guessing.');
await say('Evidence is stored on Hippius (SN75) and stamped with a live block from blockmachine (SN19).');

await p.evaluate(() => scrollTo(0, 0)); await p.getByRole('link', { name: 'Leaderboard' }).click(); await wait(1700);
await say('Quarry is live on testnet as NetUID 800. Miners published code fingerprints before the pages were drawn.');
await say('The validator drew the pages, scored both programs and set weights on chain.');
await scroll('.foes'); await wait(700); await say('We also attack our own scoring with 15 cheating programs. None of them was paid.');

await p.evaluate(() => scrollTo(0, 0)); await p.getByRole('link', { name: 'Miner', exact: true }).click(); await p.waitForSelector('.cm-content'); await wait(900);
cap('Miners write plain JavaScript. Edit it here and grade it on 40 real pages. No GPU is needed.');
await p.getByRole('button', { name: 'Grade my extractor' }).click(); await wait(3500); await p.waitForSelector('.big', { timeout: 60000 }); await wait(2500);
await say('You see the score for each field, and the pages it got wrong.');

await p.evaluate(() => scrollTo(0, 0)); await p.getByRole('link', { name: 'Subnets' }).click(); await wait(1200);
await say('The app connects to five Bittensor subnets, and shows the real status of each one.');
await p.getByRole('button', { name: /Disconnect/ }).click(); await p.waitForURL(url + '/'); await say('Disconnecting locks the dashboard again.', 2600);

const page = body => `<body style="margin:0;height:100vh;background:#0b0c10;color:#e9e7e1;font:17px/1.5 Consolas,monospace;display:grid;place-items:center"><div style="width:1040px;padding:0">${body}</div></body>`;
await p.evaluate(h => { document.documentElement.innerHTML = h; }, page('<pre id="t" style="margin:0;white-space:pre-wrap"></pre>'));
cap('The kit: one command creates your own code-competition subnet, with attack tests built in.');
for (const [cmd, text] of term) {
  await p.evaluate(() => { document.getElementById('t').textContent += '$ '; });
  for (const ch of cmd) { await p.evaluate(ch => { document.getElementById('t').textContent += ch; }, ch); await wait(38); }
  await wait(450); await p.evaluate(x => { document.getElementById('t').textContent += '\n' + x + '\n\n'; }, text); await wait(2200);
}
await wait(2600); cap('');
await p.evaluate(() => { document.body.innerHTML = '<div style="text-align:center;font:400 27px/1.6 system-ui,sans-serif"><div style="font-size:76px;letter-spacing:-.03em;margin-bottom:14px">Quarry</div>Bittensor testnet, NetUID 800<br>github.com/Prasannaverse13/quarry</div>'; });
await wait(4000);
const end = Date.now(); await cdp.send('Page.stopScreencast'); await b.close();
const list = join(tmp, 'list.txt'), ass = join(tmp, 'caps.ass'), clock = s => new Date(Math.max(0, s) * 1000).toISOString().slice(12, 22), lead = t0 / 1000 - frames[0][1];
writeFileSync(list, frames.map(([n, t], i) => `file '${n.replace(/\\/g, '/')}'\nduration ${Math.max(.001, (frames[i + 1]?.[1] ?? t + 4) - t).toFixed(4)}`).join('\n'));
writeFileSync(ass, `[Script Info]
PlayResX: 1920
PlayResY: 1080
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, BackColour, Bold, Alignment, MarginL, MarginR, MarginV
Style: C,Segoe UI,42,&H00FFFFFF,&H00000000,0,2,40,40,20
[Events]
Format: Layer, Start, End, Style, Text
` + caps.map(([s, t], i) => t && `Dialogue: 0,${clock(s + lead)},${clock((caps[i + 1]?.[0] ?? (end - t0) / 1000) + lead)},C,${t}`).filter(Boolean).join('\n'));
execFileSync(process.env.FFMPEG || 'ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', list, '-vf', 'fps=30,scale=1920:984,pad=1920:1080:0:0:color=0x08090c,subtitles=caps.ass,format=yuv420p', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-movflags', '+faststart', out], { cwd: tmp });
rmSync(tmp, { recursive: true, force: true });
console.log(`${frames.length} frames, ${((end - t0) / 1000).toFixed(0)}s -> ${out}`);
