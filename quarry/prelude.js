// Host glue plus the small DOM that every extractor gets.
// Input page: {title, nodes: [[parent, tag, attrs, ownText], ...]} in document order.
class Node {
  constructor(doc, i) { this.doc = doc; this.i = i; const n = doc.raw[i]; this.tag = n[1]; this.attrs = n[2] || {}; this.own = n[3] || ''; }
  get id() { return this.attrs.id || ''; }
  get cls() { return this.attrs.class || ''; }
  get parent() { const p = this.doc.raw[this.i][0]; return p < 0 ? null : this.doc.at(p); }
  get end() { return this.doc.ends[this.i]; }
  get text() {
    if (this._t === undefined) { let s = ''; for (let k = this.i; k < this.end; k++) { const o = this.doc.raw[k][3]; if (o) s += ' ' + o; } this._t = s.replace(/\s+/g, ' ').trim(); }
    return this._t;
  }
  attr(k) { return this.attrs[k] || ''; }
  up(n = 1) { let x = this; while (n-- > 0 && x) x = x.parent; return x; }
  select(q) { return this.doc.query(q, this.i + 1, this.end); }
  first(q) { return this.select(q)[0] || null; }
  within(q) { const ps = parseSel(q); let x = this.parent; while (x) { if (ps.some(p => p.length === 1 && hit(x, p[0]))) return true; x = x.parent; } return false; }
}
const SEL = new Map();
function parseSel(q) {
  let v = SEL.get(q); if (v) return v;
  v = q.split(',').map(s => s.trim().split(/\s+(?![^\[]*\])/).map(part => {
    const r = { tag: '', id: '', cls: [], at: [] };
    part.replace(/^[a-z][a-z0-9-]*/i, m => { r.tag = m.toLowerCase(); return ''; })
      .replace(/#([\w-]+)|\.([\w-]+)|\[([\w-]+)(?:([*^$]?=)"?([^\]"]*)"?)?\]/g, (_, id, c, k, op, val) => { if (id) r.id = id; else if (c) r.cls.push(c); else r.at.push([k, op, (val || '').toLowerCase()]); return ''; });
    return r;
  }));
  SEL.set(q, v); return v;
}
function hit(n, p) {
  if (p.tag && n.tag !== p.tag) return false;
  if (p.id && n.id !== p.id) return false;
  if (p.cls.length) { const c = ' ' + n.cls + ' '; for (const x of p.cls) if (!c.includes(' ' + x + ' ')) return false; }
  for (const [k, op, val] of p.at) {
    const a = n.attrs[k]; if (a === undefined) return false; const s = String(a).toLowerCase();
    if (op === '=' && s !== val || op === '*=' && !s.includes(val) || op === '^=' && !s.startsWith(val) || op === '$=' && !s.endsWith(val)) return false;
  }
  return true;
}
class Doc {
  constructor(p) {
    this.kind = p.kind; this.title = p.title || ''; this.raw = p.nodes; this.cache = new Array(p.nodes.length);
    const ends = this.ends = new Array(p.nodes.length); for (let i = p.nodes.length - 1; i >= 0; i--) { ends[i] = Math.max(ends[i] || 0, i + 1); const q = p.nodes[i][0]; if (q >= 0) ends[q] = Math.max(ends[q] || 0, ends[i]); }
  }
  at(i) { return this.cache[i] || (this.cache[i] = new Node(this, i)); }
  query(q, from = 0, to = this.raw.length) {
    const ps = parseSel(q), out = [];
    for (let i = from; i < to; i++) { const n = this.at(i); if (ps.some(p => { if (!hit(n, p[p.length - 1])) return false; let k = p.length - 2, x = n.parent; while (k >= 0 && x) { if (hit(x, p[k])) k--; x = x.parent; } return k < 0; })) out.push(n); }
    return out;
  }
  select(q) { return this.query(q); }
  first(q) { return this.query(q)[0] || null; }
  get nodes() { return this.raw.map((_, i) => this.at(i)); }
}
function __quarry_main(src) {
  const emit = print, read = std.in, J = JSON.stringify, P = JSON.parse, ev = (0, eval);
  const input = P(read.readAsString());
  for (const k of ['std', 'os', 'print', 'console', 'bjson', 'scriptArgs', 'performance', 'navigator', 'argv0', 'execArgv', '__quarry_main']) { try { delete globalThis[k]; } catch (e) {} globalThis[k] = undefined; }
  let msg;
  try { ev(src + '\n;globalThis.__x = typeof extract === "function" ? extract : null;'); if (!globalThis.__x) throw new Error('no extract() defined'); msg = J({ v: globalThis.__x(input && input.nodes ? new Doc(input) : input) ?? null }); }
  catch (e) { msg = J({ e: String(e && e.message || e).slice(0, 300) }); }
  emit(msg);
}
