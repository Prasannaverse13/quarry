import { useEffect, useRef, useState } from 'react';

export const host = u => { try { return new URL(u).hostname.replace(/^www\./, ''); } catch { return u; } };
export const pct = x => `${Math.round(x * 100)}%`;
export const short = a => `${a.slice(0, 6)}…${a.slice(-6)}`;

// Every call to our own server. A 401 anywhere means the session ended, so the app returns to the sign-in screen.
export async function api(path, body, signal) {
  let r;
  try { r = await fetch(path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal } : { signal }); }
  catch (e) { if (e.name === 'AbortError') throw e; throw new Error('Quarry’s server is not reachable. Start it with: python -m quarry serve'); }
  if (r.ok) return r;
  if (r.status === 401 && !path.startsWith('/api/auth/')) dispatchEvent(new Event('quarry:signedout'));
  const d = await r.json().catch(() => ({}));
  throw new Error(typeof d.detail === 'string' ? d.detail : 'The server could not handle that request.');
}

export function useSeen() {
  const ref = useRef(null), [seen, set] = useState(false);
  useEffect(() => {
    const el = ref.current; if (!el || !('IntersectionObserver' in window)) { set(true); return; }
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { set(true); io.disconnect(); } }, { rootMargin: '0px 0px -12% 0px' });
    io.observe(el); return () => io.disconnect();
  }, []);
  return [ref, seen];
}
export function Lines({ as: T = 'h2', children, className = '' }) {
  const [ref, seen] = useSeen();
  return <T ref={ref} className={`lines ${seen ? 'in' : ''} ${className}`}>{children.map((l, i) => <span className="ln" key={i}><span style={{ '--i': i }}>{l} </span></span>)}</T>;
}
export function Rise({ children, className = '', as: T = 'div', ...p }) { const [ref, seen] = useSeen(); return <T ref={ref} className={`rise ${seen ? 'in' : ''} ${className}`} {...p}>{children}</T>; }

export function Mark() { return <svg viewBox="0 0 32 32" width="24" height="24" aria-hidden="true"><path d="M16 2 28 10 24 27 9 30 3 14zM16 2l-1 15L28 10M15 17l9 10M15 17 3 14M15 17 9 30" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" /></svg>; }
