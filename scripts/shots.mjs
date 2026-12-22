// Browser check of the whole wallet flow: node scripts/shots.mjs  (server must be running on :8017)
// The wallet is a stand-in, but its signatures are real and the server checks them for real.
import { createRequire } from 'module';
import { execFileSync } from 'child_process';
import { fileURLToPath } from 'url';
const { chromium } = createRequire(new URL('../web/package.json', import.meta.url))('playwright-core');
const url = process.env.URL || 'http://127.0.0.1:8017', at = p => fileURLToPath(new URL(p, import.meta.url)), dir = at('../.cache/shots/');
const py = process.env.PY || at('../.venv/Scripts/python.exe'), sign = (...a) => execFileSync(py, [at('sign.py'), ...a]).toString().trim(), address = sign();
const b = await chromium.launch({ channel: 'chrome', args: ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist'] });
const errs = [], ok = (n, v) => { console.log(v ? 'ok  ' : 'FAIL', n); if (!v) process.exitCode = 1; };
const fakeWallet = address => { window.injectedWeb3 = { talisman: { enable: async () => ({
  accounts: { get: async () => [{ address, name: 'Test account', type: 'sr25519' }, { address: '0x00', name: 'Ethereum', type: 'ethereum' }] },
  signer: { signRaw: async ({ data }) => { if (window.refuse) throw new Error('Cancelled'); return { id: 1, signature: await window.pySign(data) }; } } }) } }; };
async function visit(name, viewport, wallet) {
  const c = await b.newContext({ viewport }), p = await c.newPage();
  p.on('console', m => m.type() === 'error' && errs.push(name + ': ' + m.text())); p.on('pageerror', e => errs.push(name + ': ' + e.message));
  if (wallet) { await p.exposeFunction('pySign', d => sign(d)); await p.addInitScript(fakeWallet, address); }
  const shot = async (s, wait = 900) => { await p.waitForTimeout(wait); await p.screenshot({ path: `${dir}${name}-${s}.jpeg`, quality: 78, type: 'jpeg' }); ok(`${name} ${s} fits the width`, await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth)); };
  return { c, p, shot, connect: () => p.getByRole('button', { name: 'Connect wallet' }).first().click() };
}
async function noWallet() {
  const { c, p, connect } = await visit('none', { width: 1000, height: 700 });
  await p.goto(url + '/dashboard'); await p.getByText('Connect to open your dashboard').waitFor(); ok('dashboard is locked', await p.locator('.dash').count() === 0);
  await connect(); ok('says no wallet found', await p.getByText('No wallet was found').isVisible()); await c.close();
}
async function full(name, viewport, tools) {
  const { c, p, shot, connect } = await visit(name, viewport, true);
  await p.goto(url); await shot('home', 3500); await connect(); await shot('wallets');
  await p.getByRole('button', { name: /Talisman/ }).click(); await p.getByRole('button', { name: /Test account/ }).waitFor();
  ok(name + ' hides non-Bittensor accounts', await p.getByText('Ethereum').count() === 0);
  await p.evaluate(() => { window.refuse = true; }); await p.getByRole('button', { name: /Test account/ }).click(); await p.getByText('You cancelled').waitFor(); await shot('cancelled', 200);
  await p.evaluate(() => { window.refuse = false; }); await p.getByRole('button', { name: /Test account/ }).click(); await p.waitForURL('**/dashboard');
  await p.getByText('Free balance, mainnet').waitFor({ timeout: 20000 }); await shot('extract', 1800);
  if (tools) {
    const fps = await p.evaluate(() => new Promise(r => { let n = 0, t = performance.now(); (function f() { n++; performance.now() - t < 1500 ? requestAnimationFrame(f) : r(Math.round(n / 1.5)); })(); })); console.log(name, 'dashboard fps', fps);
    await p.getByText('Try example pages').click(); await p.getByRole('link', { name: 'Subnets' }).click(); await shot('subnets');
    await p.getByRole('link', { name: 'Extract' }).click(); await p.waitForSelector('.after', { timeout: 45000 }); await shot('results');
    console.log((await p.locator('.results').innerText()).replace(/\n+/g, ' | ').slice(0, 500));
  }
  await p.getByRole('link', { name: 'Miner' }).click(); await p.waitForSelector('.cm-content');
  if (tools) { await p.getByText('Grade my extractor').click(); await p.waitForSelector('.big', { timeout: 45000 }); }
  await shot('miner'); await p.getByRole('link', { name: 'Leaderboard' }).click(); await shot('board', 2200);
  await p.reload(); await p.locator('.dash').waitFor(); ok(name + ' stays signed in after reload', true);
  await p.getByRole('button', { name: /Disconnect/ }).click(); await p.waitForURL(url + '/'); ok(name + ' disconnect returns home', await p.getByRole('button', { name: 'Connect wallet' }).first().isVisible());
  const code = await p.evaluate(() => fetch('/api/wallet').then(r => r.status)); ok(name + ' server refuses after disconnect', code === 401);
  await p.goto(url + '/dashboard'); await p.getByText('Connect to open your dashboard').waitFor(); await shot('locked', 1500); await c.close();
}
await noWallet();
await full('d', { width: 1440, height: 900 }, true);
await full('m', { width: 390, height: 844 }, false);
await b.close(); console.log('console errors', errs.filter(e => !/401/.test(e)));
