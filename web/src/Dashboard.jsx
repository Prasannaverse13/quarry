import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react';
import Glass from './Glass.jsx';
import { Mark, Rise, api, host, pct, short, useSeen } from './ui.jsx';

const Editor = lazy(() => import('./Editor.jsx'));
const FIELDS = { product: ['name', 'price', 'brand'], article: ['headline', 'author'] };
const EXAMPLES = {
  product: ['https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html', 'https://www.sparkfun.com/raspberry-pi-5-8gb.html', 'https://books.toscrape.com/catalogue/sapiens-a-brief-history-of-humankind_996/index.html'],
  article: ['https://taodaily.io/bittensor-subnet-ideathon-reveals-the-next-wave-of-tao-subnets/', 'https://blog.cloudflare.com/workers-ai/'],
};
const looksLikeLinks = s => s.trim().split(/\s+/).every(w => /^(https?:\/\/)?[\w-]+(\.[\w-]+)+(\/\S*)?$/.test(w));

const icon = d => <svg viewBox="0 0 20 20" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"><path d={d} /></svg>;
const TABS = [
  ['extract', 'Extract', 'Extract data', 'Paste page links and get a table. The current top extractor reads each page.', icon('M3 4h14v12H3zM3 8.5h14M8 8.5V16')],
  ['miner', 'Miner', 'Write a miner', 'This is a real miner. Change it and grade it on 40 real pages, in the same sandbox the validators use.', icon('m7 6-4 4 4 4M13 6l4 4-4 4')],
  ['board', 'Leaderboard', 'Leaderboard', 'The last round, scored on sites no miner had seen.', icon('M4 16v-5M10 16V4M16 16V8')],
  ['subnets', 'Subnets', 'Subnets', 'The other Bittensor subnets that work on every extraction.', icon('M10 3v5M10 12l-5 4M10 12l5 4M10 8a2 2 0 1 0 0 4 2 2 0 0 0 0-4z')],
];
const current = () => TABS.some(t => t[0] === location.hash.slice(1)) ? location.hash.slice(1) : 'extract';

export default function Dashboard({ state, chain, down, me, busy, home, disconnect }) {
  const [tab, setTab] = useState(current);
  useEffect(() => { const f = () => { setTab(current()); scrollTo(0, 0); }; addEventListener('hashchange', f); return () => removeEventListener('hashchange', f); }, []);
  const body = { extract: <Extract busy={busy} subnets={state?.subnets} />, miner: <Write />, board: state && <Board round={state.round} testnet={state.testnet} />, subnets: <Network subnets={state?.subnets} netuid={state?.netuid} /> };
  return (
    <div className="dash">
      <Glass as="header" className="side" radius={28} bezel={22} depth={46} blur={9}>
        <a className="brand" href="/" onClick={home}><Mark />Quarry</a>
        <nav aria-label="Dashboard">{TABS.map(([id, label, , , svg]) => <a key={id} href={`#${id}`} aria-current={tab === id ? 'page' : undefined}>{svg}<span>{label}</span></a>)}</nav>
        <Wallet me={me} disconnect={disconnect} />
      </Glass>
      <main>
        {down && <p className="warn" role="status">Quarry’s server is not running. Start it with <code>python -m quarry serve</code></p>}
        {/* Every panel stays mounted, so a running extraction or edited code survives switching tabs. */}
        {TABS.map(([id, , title, intro]) => <section key={id} hidden={tab !== id} aria-label={title}>
          <div className="top"><h1>{title}</h1><span className="chain">{chain ? <>Block <b key={chain.block}>{chain.block.toLocaleString('en')}</b></> : chain === null ? 'Chain offline' : ''}</span></div>
          <p className="intro">{intro}</p>
          {body[id]}
        </section>)}
      </main>
    </div>
  );
}

function Wallet({ me, disconnect }) {
  const [tao, setTao] = useState(), [did, setDid] = useState(false), [off, setOff] = useState(false), [err, setErr] = useState('');
  useEffect(() => { let on = true; setTao(undefined); api('/api/wallet').then(r => r.json()).then(d => on && setTao(d.tao)).catch(() => on && setTao(null)); return () => { on = false; }; }, [me]);
  const copy = () => navigator.clipboard?.writeText(me).then(() => { setDid(true); setTimeout(() => setDid(false), 1600); }, () => {});
  return (
    <div className="wallet">
      <button className="addr" onClick={copy} title={`${me} (click to copy)`} aria-label={`Copy wallet address ${me}`}><i aria-hidden="true" /><span aria-live="polite">{did ? 'Address copied' : short(me)}</span></button>
      <p className="bal"><span className="num">{tao == null ? '–' : tao.toLocaleString('en', { maximumFractionDigits: 4 })} TAO</span><small>{tao === undefined ? 'Reading the chain' : tao === null ? 'Balance unavailable' : 'Free balance, mainnet'}</small></p>
      <button className="leave" disabled={off} onClick={() => { setOff(true); setErr(''); disconnect().catch(e => { setErr(e.message); setOff(false); }); }}>{off ? 'Disconnecting' : 'Disconnect'}<span className="sr"> wallet</span></button>
      {err && <p className="warn" role="alert">{err}</p>}
    </div>
  );
}

function Extract({ busy, subnets }) {
  const [kind, setKind] = useState('product'), [text, setText] = useState(''), [job, setJob] = useState(null), abort = useRef(null);
  useEffect(() => () => abort.current?.abort(), []);      // leaving or disconnecting stops the run
  const run = useCallback(async (value, k) => {
    value = value.trim(); if (!value || busy.current) return;
    const links = looksLikeLinks(value), body = { kind: k, urls: links ? value.split(/\s+/).slice(0, 8) : [], query: links ? '' : value };
    busy.current = true; abort.current = new AbortController();
    let j = { kind: k, rows: {}, steps: {}, order: [], on: true }; setJob(j);
    const put = f => { j = f(j); setJob(j); };
    try {
      const r = await api('/api/run', body, abort.current.signal);
      const rd = r.body.pipeThrough(new TextDecoderStream()).getReader(); let buf = '';
      for (;;) {
        const { done, value: chunk } = await rd.read(); if (done) break;
        buf += chunk; const parts = buf.split('\n\n'); buf = parts.pop();
        for (const p of parts) {
          const ev = JSON.parse(p.slice(6));
          if (ev.type === 'step') put(s => ({ ...s, order: s.order.includes(ev.id) ? s.order : [...s.order, ev.id], steps: { ...s.steps, [ev.id]: ev } }));
          if (ev.type === 'row') put(s => ({ ...s, rows: { ...s.rows, [ev.row.i]: ev.row } }));
          if (ev.type === 'error') put(s => ({ ...s, error: ev.message }));
          if (ev.type === 'done') put(s => ({ ...s, done: ev }));
        }
      }
    } catch (e) { if (e.name !== 'AbortError') put(s => ({ ...s, error: e.message })); }
    finally { busy.current = false; put(s => ({ ...s, on: false })); }
  }, [busy]);
  const topicOn = subnets?.find(s => s.id === 'desearch')?.on;
  return (
    <>
      <Glass as="form" className="ask" radius={30} bezel={30} depth={76} onSubmit={e => { e.preventDefault(); run(text, kind); }}>
        <div className="seg" role="radiogroup" aria-label="Page type">
          {[['product', 'Products'], ['article', 'Articles']].map(([k, l]) => <label key={k} className={kind === k ? 'on' : ''}><input type="radio" name="kind" checked={kind === k} onChange={() => setKind(k)} />{l}</label>)}
        </div>
        <label className="sr" htmlFor="q">Page links{topicOn ? ' or a topic' : ''}</label>
        <textarea id="q" rows="2" value={text} onChange={e => setText(e.target.value)} placeholder={topicOn ? 'Paste page links, or describe what you want' : 'Paste one or more page links'} onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); run(text, kind); } }} spellCheck="false" />
        <div className="ask-foot">
          <button type="button" className="quiet" onClick={() => { const v = EXAMPLES[kind].join('\n'); setText(v); run(v, kind); }}>Try example pages</button>
          <button className="go" disabled={!text.trim() || job?.on}>{job?.on ? 'Extracting' : 'Extract data'}</button>
        </div>
      </Glass>
      {job && <Results job={job} subnets={subnets} />}
    </>
  );
}

const STEP = { quarry: 'Quarry', desearch: 'Desearch', chutes: 'Chutes', engy: 'engy', hippius: 'Hippius', blockmachine: 'blockmachine' };
const DOING = { quarry: 'Running the top extractor', desearch: 'Finding pages', chutes: 'Filling gaps', engy: 'Checking answers', hippius: 'Storing evidence', blockmachine: 'Timestamping' };
function Results({ job, subnets }) {
  const f = FIELDS[job.kind], rows = Object.values(job.rows).sort((a, b) => a.i - b.i), receipt = job.done?.receipt;
  const save = (name, type, body) => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([body], { type })); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); };
  const csv = () => { const q = v => { let s = String(v ?? ''); if (/^[=+\-@\t\r]/.test(s)) s = "'" + s; return `"${s.replace(/"/g, '""')}"`; }; save('quarry.csv', 'text/csv;charset=utf-8', '\ufeff' + [['url', ...f], ...rows.map(r => [r.url, ...f.map(k => r.cells?.[k]?.value)])].map(r => r.map(q).join(',')).join('\r\n')); };
  return (
    <div className="results" aria-live="polite">
      <ol className="steps">{job.order.map(id => { const s = job.steps[id]; return <li key={id} className={s.state}><i aria-hidden="true" /><b>{STEP[id]}</b><span>{s.state === 'run' ? DOING[id] : s.note}</span></li>; })}</ol>
      {job.error && <p className="warn">{job.error}</p>}
      {rows.length > 0 && <Glass className="sheet" radius={26} bezel={22} depth={50} blur={7}>
        <div className="scroll"><table>
          <thead><tr>{f.map(k => <th key={k} scope="col">{k[0].toUpperCase() + k.slice(1)}</th>)}<th scope="col">Page</th></tr></thead>
          <tbody>{rows.map(r => <tr key={r.i} style={{ '--i': r.i }}>
            {r.error ? <td colSpan={f.length} className="dim">Couldn’t read this page: {r.error}</td> : f.map(k => { const c = r.cells[k]; return <td key={k}>{c ? <span className={`cell ${c.checked === false ? 'bad' : ''}`}>{c.value}{c.by === 'chutes' && <em title="Filled by a model on Chutes, and found word for word on the page">Chutes</em>}{c.checked === false && <em title="A second model on engy disagreed">disputed</em>}{c.checked === true && <svg className="tick" viewBox="0 0 12 12" role="img" aria-label="Confirmed by engy"><path d="M2 6.5 5 9.5 10 3" /></svg>}</span> : <span className="dim">not found</span>}</td>; })}
            <td><a href={r.url} target="_blank" rel="noreferrer noopener">{host(r.url)}</a></td>
          </tr>)}</tbody>
        </table></div>
      </Glass>}
      {job.done && rows.length > 0 && <div className="after">
        <p>{rows.length} {rows.length === 1 ? 'page' : 'pages'} in {job.done.seconds}s{receipt.anchor && <>, stamped with Bittensor block {receipt.anchor.block.toLocaleString('en')}</>}.{subnets?.some(s => !s.on) && <> Add keys in <code>.env</code> to switch on {subnets.filter(s => !s.on).map(s => s.name).join(', ')}.</>}</p>
        <div><button className="go" onClick={csv}>Download CSV</button><button className="quiet" onClick={() => save('quarry-receipt.json', 'application/json', JSON.stringify(receipt, null, 2))}>Download receipt</button></div>
      </div>}
    </div>
  );
}

const WHY = { copy: 'Caught copying', 'late-commit': 'Too late', 'bad-commit': 'Wrong fingerprint', 'below-baseline': 'No better than the free baseline', rejected: 'Rejected' };
function Testnet({ t }) {
  const [ref, seen] = useSeen();
  return (
    <>
      <h2>On testnet, NetUID {t.netuid}</h2>
      <p className="intro">Round at block {t.block.toLocaleString('en')}, on {t.sites} unseen sites. We ran both miners and the validator ourselves, on one laptop.</p>
      <Glass className="panel" radius={26} bezel={22} depth={50} blur={7}><div ref={ref} className={`bars ${seen ? 'in' : ''}`}>
        {[...t.miners.map(m => ({ ...m, key: m.uid, note: `UID ${m.uid}, ${pct(m.weight)} of the weight` })), { key: 'base', name: 'baseline', score: t.baseline, note: 'Free to everyone, earns nothing', base: true }].map((m, i) =>
          <div className={`bar ${m.base ? 'base' : ''}`} key={m.key} style={{ '--i': i, '--w': Math.max(0, m.score) }}><b>{m.name}</b><div><i /></div><span className="num">{m.score.toFixed(2)}</span><small>{m.note}</small></div>)}
      </div>
      <p className="fine">Each miner published its code’s fingerprint before the pages were drawn. Check it yourself: <code>btcli query weights --netuid {t.netuid} --network test</code></p></Glass>
      <h2>Our own round, with attackers added</h2>
    </>
  );
}

function Board({ round, testnet }) {
  const [ref, seen] = useSeen();
  if (!round) return <p className="lead">No round has been run yet. Run one with <code>python -m quarry round</code>.</p>;
  const paid = round.rows.filter(r => !r.attack), bad = round.rows.filter(r => r.attack);
  return (
    <div className="board">
      {testnet && <Testnet t={testnet} />}
      <Glass className="panel" radius={26} bezel={22} depth={50} blur={7}><div ref={ref} className={`bars ${seen ? 'in' : ''}`}>
        {[...paid.map(r => ({ ...r, note: `${pct(r.weight)} of rewards` })), { label: 'baseline', score: round.baseline, note: 'Free to everyone, earns nothing', base: true }].map((r, i) =>
          <div className={`bar ${r.base ? 'base' : ''}`} key={r.label} style={{ '--i': i, '--w': Math.max(0, r.score) }}><b>{r.label}</b><div><i /></div><span className="num">{r.score.toFixed(2)}</span><small>{r.note}</small></div>)}
      </div>
      <p className="fine">Score is the average across five fields on {round.sites} unseen sites: 1 is perfect, blanks score 0, wrong answers cost 0.25. This round ran on our own machine, off chain.</p></Glass>
      <h2>{bad.length} ways to cheat, {round.captured === 0 ? 'none of them paid' : `${pct(round.captured)} of rewards lost`}</h2>
      <p className="intro">We attack our own scoring every round. These are real programs run through the same code a validator uses.</p>
      <Glass className="panel" radius={26} bezel={22} depth={50} blur={7}><ul className="foes">{bad.map((r, i) => <Rise as="li" key={r.uid} style={{ '--i': i % 5 }}><b>{r.label}</b><span>{r.attack}</span><em>{r.errors?.fuel > 60 ? 'Stopped by the compute limit' : r.errors?.memory > 60 ? 'Stopped by the memory limit' : WHY[r.status] || 'Paid'}</em></Rise>)}</ul></Glass>
    </div>
  );
}

function Write() {
  const [src, setSrc] = useState(''), [res, setRes] = useState(null), [on, setOn] = useState(false), [err, setErr] = useState(''), [ref, seen] = useSeen();
  useEffect(() => { if (seen && !src) api('/api/miner/scout').then(r => r.json()).then(d => setSrc(d.source)).catch(() => setErr('The starter code could not be loaded. Is the server running?')); }, [seen]);
  const go = async () => {
    setOn(true); setErr('');
    try { setRes(await (await api('/api/score', { source: src })).json()); }
    catch (e) { setErr(e.message); } finally { setOn(false); }
  };
  const broke = res && Object.entries(res.errors)[0];
  return (
    <div className="write" ref={ref}>
      <div className="bench">
        <Glass className="editor" radius={24} bezel={18} depth={36} blur={9}><Suspense fallback={<p className="dim pad">Loading the editor</p>}>{seen && <Editor value={src} onChange={setSrc} />}</Suspense></Glass>
        <Glass className="panel verdict" radius={24} bezel={18} depth={36} blur={9}>
          <button className="go" onClick={go} disabled={on || !src.trim()}>{on ? 'Grading 40 pages' : 'Grade my extractor'}</button>
          {err && <p className="warn" role="alert">{err}</p>}
          {res ? <div aria-live="polite">
            <p className="big num">{res.score.toFixed(2)}</p>
            <p className="dim">{res.score > res.baseline ? `Beats the ${res.baseline.toFixed(2)} baseline, so it would earn` : `The baseline is ${res.baseline.toFixed(2)}, so it would not earn yet`}</p>
            {broke && <p className="warn">{broke[1]} pages failed: {{ fuel: 'ran out of compute', memory: 'ran out of memory', crash: 'the program crashed', output: 'too much output', 'bad-json': 'unreadable output' }[broke[0]]}.</p>}
            <dl className="cells">{Object.entries(res.cells).map(([k, v]) => <div key={k}><dt>{k.replace('.', ' ')}</dt><dd className="num">{v.toFixed(2)}</dd></div>)}</dl>
            {res.misses.length > 0 && <details><summary>See what it missed</summary><ul>{res.misses.map((m, i) => <li key={i}><b>{m.field.replace('.', ' ')}</b> on {host(m.url)}<br />wanted “{m.want}”, got {m.got ? `“${String(m.got).slice(0, 90)}”` : 'nothing'}</li>)}</ul></details>}
          </div> : !err && <p className="dim">You’ll see a score for each field, and the pages it got wrong.</p>}
        </Glass>
      </div>
    </div>
  );
}

function Network({ subnets, netuid }) {
  return <Glass className="panel" radius={26} bezel={22} depth={50} blur={7}><ul className="nets">{(subnets || []).map(s => <li key={s.id}><span className="num">{s.netuid}</span><b>{s.name}</b><span>{s.job}</span>{!s.on ? <em>Add <code>{s.needs[0]}</code> to .env</em> : s.works ? <em className="on">Working</em> : s.works === false ? <em className="bad">{s.problem[0].toUpperCase() + s.problem.slice(1)}</em> : <em>Ready, not used yet</em>}</li>)}</ul>{netuid && <p className="fine">Quarry’s own subnet is NetUID {netuid} on Bittensor testnet.</p>}</Glass>;
}
