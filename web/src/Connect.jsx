import { useEffect, useRef, useState } from 'react';
import Glass from './Glass.jsx';
import { short } from './ui.jsx';
import { GET, open, signIn, wallets } from './wallet.js';

// Pick a wallet, pick an account, sign. The numbered try lets "Back" ignore a wallet popup that answers late.
export default function Connect({ onClose, onDone }) {
  const box = useRef(null), turn = useRef(0), [found, setFound] = useState(wallets), [step, setStep] = useState({ at: 'wallet' }), [err, setErr] = useState('');
  useEffect(() => {
    box.current.showModal();
    const t = setInterval(() => setFound(w => { const n = wallets(); return n.length === w.length ? w : n; }), 400);     // extensions can load after the page
    return () => { clearInterval(t); turn.current++; };
  }, []);
  const attempt = async (next, work, back) => {
    const me = ++turn.current; setErr(''); setStep(next);
    try { const r = await work(); if (me === turn.current) return r; }
    catch (e) { if (me === turn.current) { setStep(back); const m = String(e?.message || e || ''); setErr(/cancel|reject|denied/i.test(m) ? 'You cancelled the request in your wallet.' : m || 'The wallet did not respond.'); } }
  };
  const pick = async w => {
    const r = await attempt({ at: 'wait', say: `Approve Quarry in ${w.name}` }, () => open(w.id), { at: 'wallet' });
    if (!r) return;
    if (!r.accounts.length) { setStep({ at: 'wallet' }); setErr(`${w.name} shared no Bittensor account. Create one there, or allow it for this site.`); return; }
    setStep({ at: 'account', w, ...r });
  };
  const sign = async a => {
    const from = step, who = await attempt({ at: 'wait', say: `Sign the message in ${from.w.name}`, from }, () => signIn(from.ext, a.address), from);
    if (who) onDone(who);
  };
  const back = () => { turn.current++; setErr(''); setStep(step.from || { at: 'wallet' }); };
  return (
    <dialog ref={box} className="connect" aria-labelledby="cw" onClose={onClose} onClick={e => e.target === box.current && box.current.close()}>
      <Glass radius={30} bezel={26} depth={60} blur={12}>
        <div className="chead"><h2 id="cw">{step.at === 'account' ? 'Choose an account' : step.at === 'wait' ? 'Check your wallet' : 'Connect your wallet'}</h2>
          <button className="x" aria-label="Close" onClick={() => box.current.close()}><svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path d="m3 3 10 10M13 3 3 13" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" /></svg></button></div>
        {step.at === 'wallet' && (found.length ? <ul className="picks">{found.map(w => <li key={w.id}><button onClick={() => pick(w)}><b>{w.name}</b><span>Installed</span></button></li>)}</ul>
          : <><p>No wallet was found in this browser. Install one, create an account in it, then reload this page.</p>
            <ul className="picks">{GET.map(([n, u]) => <li key={n}><a href={u} target="_blank" rel="noreferrer noopener"><b>{n}</b><span>Get it</span></a></li>)}</ul>
            <button className="go" onClick={() => location.reload()}>Reload page</button></>)}
        {step.at === 'account' && <ul className="picks">{step.accounts.map(a => <li key={a.address}><button onClick={() => sign(a)}><b>{a.name || 'Account'}</b><span className="mono">{short(a.address)}</span></button></li>)}</ul>}
        {step.at === 'wait' && <div className="wait" role="status"><i aria-hidden="true" /><p>{step.say}</p></div>}
        {err && <p className="warn" role="alert">{err}</p>}
        {step.at !== 'wallet' ? <button className="quiet" onClick={back}>Back</button> : <p className="fine">You sign one message to prove the wallet is yours. Quarry never asks for your recovery phrase.</p>}
      </Glass>
    </dialog>
  );
}
