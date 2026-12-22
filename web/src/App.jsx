import { Component, lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react';
import Connect from './Connect.jsx';
import Dashboard from './Dashboard.jsx';
import Landing from './Landing.jsx';
import { api } from './ui.jsx';

const Scene = lazy(() => import('./Scene.jsx'));
const onDash = () => location.pathname.replace(/\/$/, '') === '/dashboard';

export default function App() {
  const [state, setState] = useState(null), [chain, setChain] = useState(), [down, setDown] = useState(false), busy = useRef(false);
  const [me, setMe] = useState(), [dash, setDash] = useState(onDash), [ask, setAsk] = useState(false);     // me: undefined until the server answers
  const go = useCallback(path => { if (location.pathname !== path) history.pushState(null, '', path); setDash(onDash()); scrollTo({ top: 0, behavior: 'instant' }); }, []);
  useEffect(() => {
    const load = () => fetch('/api/state').then(r => { if (!r.ok) throw 0; return r.json(); }).then(s => { setState(s); setDown(false); }).catch(() => setDown(true));
    const tick = () => fetch('/api/chain').then(r => r.json()).then(c => setChain(c.chain)).catch(() => setChain(null));
    const who = () => api('/api/auth/me').then(r => r.json()).then(d => setMe(d.address)).catch(() => setMe(m => m ?? null));
    who(); load(); tick();
    const t = setInterval(() => { load(); tick(); }, 30000), pop = () => setDash(onDash()), out = () => setMe(null);
    addEventListener('popstate', pop); addEventListener('quarry:signedout', out); addEventListener('focus', who);      // focus: another tab may have disconnected
    return () => { clearInterval(t); removeEventListener('popstate', pop); removeEventListener('quarry:signedout', out); removeEventListener('focus', who); };
  }, []);
  useEffect(() => { document.title = dash ? 'Dashboard: Quarry' : 'Quarry: turn any web page into clean data'; }, [dash]);
  const inside = dash && me;
  const disconnect = async () => { await api('/api/auth/logout', {}); setMe(null); go('/'); };
  return (
    <>
      <div className="backdrop"><Suspense fallback={null}><Boundary><Scene busy={busy} dash={!!inside} /></Boundary></Suspense></div>
      {inside ? <Dashboard key={me} {...{ state, chain, down, me, busy, disconnect }} home={e => { e.preventDefault(); go('/'); }} />
        : dash && me === undefined ? null
        : dash ? <main className="gate"><h1>Connect to open your dashboard</h1><p className="lead">Your Bittensor wallet is your account.</p><div><button className="go" onClick={() => setAsk(true)}>Connect wallet</button><a href="/" onClick={e => { e.preventDefault(); go('/'); }}>Back to home</a></div></main>
        : <Landing {...{ state, chain, down, me }} enter={() => me ? go('/dashboard') : setAsk(true)} />}
      {ask && <Connect onClose={() => setAsk(false)} onDone={a => { setMe(a); setAsk(false); go('/dashboard'); }} />}
    </>
  );
}

class Boundary extends Component { state = { bad: false }; static getDerivedStateFromError() { return { bad: true }; } render() { return this.state.bad ? null : this.props.children; } }
