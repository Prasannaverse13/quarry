// Scores every candidate on several weak signals and abstains when none is convincing.
const words = s => s.toLowerCase().split(/[^\p{L}\p{N}]+/u).filter(Boolean);
const cover = (a, b) => { const A = words(a), B = new Set(words(b)); return A.length ? A.filter(x => B.has(x)).length / A.length : 0; };
const near = n => { let s = '', x = n; for (let k = 0; k < 4 && x; k++) { s += ' ' + x.cls + ' ' + x.id + ' ' + x.attr('data-testid'); x = x.parent; } return s.toLowerCase(); };
const NOISE = /related|recommend|upsell|cross-?sell|similar|carousel|sidebar|footer|cart|basket|menu|nav\b|recent|popular|widget|newsletter|cookie|modal|review/;

function heading(doc) {
  const parts = doc.title.split(/\s+[|–—·»-]\s+|\s*\|\s*/).filter(Boolean);
  let best = null, top = 0.45;
  for (const n of doc.select('h1, h2, h3, [class*=title]')) {
    const t = n.text; if (t.length < 3 || t.length > 250) continue;
    let s = cover(t, doc.title) * 0.9 + (n.tag === 'h1' ? 0.7 : n.tag === 'h2' ? 0.15 : 0);
    if (parts.some(p => p.toLowerCase() === t.toLowerCase())) s += 0.5;
    const c = near(n);
    if (NOISE.test(c)) s -= 0.6;
    if (/logo|site-?title|brand/.test(c)) s -= 0.6;
    if (words(t).length === 1 && doc.kind === 'article') s -= 0.4;
    s -= n.i / doc.raw.length * 0.25;
    if (s > top) { top = s; best = n; }
  }
  return { node: best, text: best ? best.text : parts.sort((a, b) => b.length - a.length)[0] || doc.title };
}

const CUR = '(?:[$€£₹₴₽¥₺₪₫฿]|US\\$|USD|EUR|GBP|CHF|AUD|CAD|INR|PLN|SEK|NOK|DKK|CZK|HUF|RON|UAH|BRL|R\\$|Rs\\.?|kr\\.?|zł|Kč|Ft|lei|лв|грн|руб|₸|S\\/|Lt|KM|RSD|TL)';
const NUM = '\\d{1,3}(?:[ \\u00a0.,\']\\d{3})*(?:[.,]\\d{1,2})?|\\d+(?:[.,]\\d{1,2})?';
const MONEY = new RegExp(`${CUR}\\s?(${NUM})(?!\\d)|(${NUM})\\s?${CUR}(?![a-z])`, 'gi');
function price(doc, h) {
  const at = h ? h.i : 0, list = [];
  for (const n of doc.nodes) {
    if (!n.own && !/price|amount/.test(n.cls)) continue;
    const t = n.own && n.own.length < 160 ? n.own : (n.text.length < 60 ? n.text : ''); if (!t) continue;
    MONEY.lastIndex = 0; let m;
    while ((m = MONEY.exec(t))) list.push([n, m[1] || m[2]]);
    if (!/[^\d.,\s\u00a0]/.test(t) && /price|amount/.test(near(n)) && /\d/.test(t)) list.push([n, t]);
  }
  let best = null, top = 0.2;
  for (const [n, v] of list) {
    const c = near(n); let s = 0.3;
    if (/price|amount|cost/.test(c)) s += 0.45;
    if (/sale|current|special|final|now|actual/.test(c)) s += 0.3;
    if (/old|was|regular|compare|strike|list-price|original|before|msrp|saving|discount-|unit-price|shipping|installment/.test(c)) s -= 0.45;
    if (n.within('del, s, strike') || n.tag === 'del' || n.tag === 's') s -= 0.8;
    if (NOISE.test(c) || n.within('nav, footer, header, aside')) s -= 0.7;
    if (/^0+([.,]0+)?$/.test(v)) s -= 1;
    const d = n.i - at; s += d >= 0 ? 0.6 * Math.exp(-d / 60) : 0.15 * Math.exp(d / 30);
    if (s > top) { top = s; best = v; }
  }
  return best;
}
function brand(doc, h) {
  for (const n of doc.select('[class*=brand], [class*=vendor], [class*=manufacturer], a[href*="/brand"], a[href*="/vendors"], a[href*="/manufacturer"]')) {
    if (NOISE.test(near(n)) || n.within('nav, footer, header')) continue;
    const t = n.text.replace(/^(brand|vendor|by|marke|marca|marque|producent|бренд|виробник)\s*:?\s*/i, '').trim();
    if (t && t.length < 40 && !/brands?$/i.test(t)) return t;
  }
  for (const n of doc.nodes) { const m = n.own.match(/^(?:brand|vendor|manufacturer|marke|marca|marque|бренд|виробник)\s*:?\s*(.{0,40})$/i); if (m) { if (m[1].trim()) return m[1].trim(); const p = n.parent, t = p && p.text.replace(m[0], '').trim(); if (t && t.length < 40) return t; } }
  const site = doc.title.split(/\s+[|–—]\s+|\s*\|\s*/).pop().trim();
  return site && site !== doc.title && site.length < 28 && words(site).length <= 3 ? site : null;
}
const NOT_NAME = /about|comment|share|read|more|posted|admin|\d{3}|@|http|min\b|updated|published|subscribe|follow/i;
function author(doc, h) {
  let best = null, top = 0.35;
  const clean = t => t.replace(/^\s*(written by|posted by|published by|by|author|von|par|por|di|автор|door|av|autor)\s*:?\s+/i, '').replace(/\s*[|•·,].*$/, '').replace(/\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d.*$/i, '').trim();
  for (const n of doc.select('[rel=author], [class*=author], [class*=byline], a[href*="/author/"], a[href*="/authors/"], [class*=fn]')) {
    const t = clean(n.text); if (t.length < 3 || t.length > 45 || NOT_NAME.test(t)) continue;
    const w = t.split(/\s+/); let s = 0.35;
    if (n.attr('rel') === 'author' || /\/authors?\//.test(n.attr('href'))) s += 0.4;
    if (w.length >= 2 && w.length <= 4) s += 0.25;
    if (w.every(x => /^\p{Lu}/u.test(x))) s += 0.15;
    if (/name|\bfn\b/.test(n.cls)) s += 0.15;
    if (NOISE.test(near(n))) s -= 0.4;
    s += 0.3 * Math.exp(-Math.abs(n.i - (h ? h.i : 0)) / 80);
    if (s > top) { top = s; best = t; }
  }
  if (!best) for (const n of doc.nodes) { const m = n.own.match(/^(?:by|von|par|por|written by|posted by)\s+(\p{Lu}[\p{L}.'-]+(?:\s+\p{Lu}[\p{L}.'-]+){1,3})$/u); if (m) return m[1]; }
  return best;
}
function extract(doc) {
  const h = heading(doc);
  return doc.kind === 'article' ? { headline: h.text, author: author(doc, h.node) } : { name: h.text, price: price(doc, h.node), brand: brand(doc, h.node) };
}
