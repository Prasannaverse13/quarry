// Redraw docs/images/architecture.png from its HTML: node scripts/diagram.mjs
import { createRequire } from 'module';
import { fileURLToPath } from 'url';
const { chromium } = createRequire(new URL('../web/package.json', import.meta.url))('playwright-core');
const dir = new URL('../docs/images/', import.meta.url), b = await chromium.launch({ channel: 'chrome' });
const p = await b.newPage({ viewport: { width: 1200, height: 870 }, deviceScaleFactor: 2 });
await p.goto(new URL('architecture.html', dir).href); await p.evaluate(() => document.fonts.ready);
await p.screenshot({ path: fileURLToPath(new URL('architecture.png', dir)) }); await b.close();
