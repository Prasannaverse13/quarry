// Picks the heading that agrees with the page title, then looks for a price near it.
const words = s => new Set(s.toLowerCase().split(/[^\p{L}\p{N}]+/u).filter(Boolean));
const overlap = (a, b) => { const A = words(a), B = words(b); let k = 0; for (const x of A) if (B.has(x)) k++; return A.size ? k / A.size : 0; };
function heading(doc) {
  let best = null, top = 0;
  for (const n of doc.select('h1, h2')) { const t = n.text; if (!t || t.length > 300) continue; const s = overlap(t, doc.title) + (n.tag === 'h1' ? 0.4 : 0); if (s > top) { top = s; best = n; } }
  return best;
}
function extract(doc) {
  const h = heading(doc), main = h ? h.text : doc.title.split(/\s[|–—-]\s/)[0];
  if (doc.kind === 'article') {
    const a = doc.first('a[rel=author], .author-name, .byline a, .author a');
    return { headline: main, author: a && a.text.length < 60 ? a.text : null };
  }
  let price = null;
  for (const n of doc.nodes.slice(h ? h.i : 0)) { const m = n.own.match(/(?:[$€£₹₴]|USD|EUR|kr|zł)\s?\d[\d.,]*|\d[\d.,]*\s?(?:[$€£₹₴]|USD|EUR|kr|zł)/); if (m) { price = m[0]; break; } }
  return { name: main, price };
}
