import { useState } from 'react';
import Glass from './Glass.jsx';
import { Lines, Mark, Rise, host } from './ui.jsx';

export default function Landing({ state, chain, down, me, enter }) {
  const go = <button className="go" onClick={enter}>{me ? 'Open dashboard' : 'Connect wallet'}</button>;
  return (
    <>
      <Glass as="header" className="nav" radius={32} bezel={22} depth={46} blur={9}>
        <a className="brand" href="#top"><Mark />Quarry</a>
        <nav aria-label="Main"><a href="#rounds">How it stays honest</a><a href="#kit">Developer kit</a><a href="#subnets">Subnets</a></nav>
        <span className="chain" title="Latest finalized Bittensor block, read through subnet 19">{chain ? <>Block <b key={chain.block}>{chain.block.toLocaleString('en')}</b></> : chain === null ? 'Chain offline' : ''}</span>
        {go}
      </Glass>
      <main>
        <section className="hero" id="top">
          <Lines as="h1">{['Turn any page', 'into clean data']}</Lines>
          <p className="lead rise in late">Miners on Bittensor compete to write the extractor. You paste a link and get a table, with a source for every cell.</p>
          <Glass className="door rise in later" radius={30} bezel={30} depth={76}>
            <p>{me ? 'Your wallet is connected.' : 'Your Bittensor wallet is your account. Signing in is free and moves no TAO.'}</p>
            {go}
          </Glass>
          {down && <p className="warn" role="status">Quarry’s server is not running. Start it with <code>python -m quarry serve</code></p>}
        </section>
        <Honest round={state?.round} />
        <Kit />
        <section className="network" id="subnets">
          <Lines>{['Five other subnets', 'do the rest']}</Lines>
          <ul>{(state?.subnets || []).map(s => <Rise as="li" key={s.id}><span className="num">{s.netuid}</span><b>{s.name}</b><span>{s.job}</span></Rise>)}</ul>
        </section>
        <section className="close">
          <Lines>{['The web is raw.', 'Quarry it.']}</Lines>
          <div className="closing">{go}</div>
          <footer><span className="brand"><Mark />Quarry</span>{state?.netuid && <span>Testnet NetUID {state.netuid}</span>}<a href="/api/docs">API reference</a><a href="https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon" target="_blank" rel="noreferrer noopener">2026 Bittensor Global Hackathon</a></footer>
        </section>
      </main>
    </>
  );
}

function Honest({ round }) {
  const swapped = (round?.samples || []).filter(s => s.mutated && s.want.price && s.credit.price === 1 && s.credit.name === 1), s = swapped[0];
  return (
    <section id="rounds" className="honest">
      <Lines>{['Nobody knows', 'which pages are next']}</Lines>
      <div className="acts">
        <Rise className="act"><h3>Miners lock in their code</h3><p>Each miner puts a fingerprint of its program on Bittensor. The program itself stays secret, and changing it later breaks the match.</p></Rise>
        <Rise className="act"><h3>A public dice roll picks the pages</h3><p>The next drand beacon chooses random slices of the open web{round && <>. Last round it was number <b>{round.drand_round.toLocaleString('en')}</b>, which landed on <b>{round.sites}</b> different sites</>}.</p></Rise>
        <Rise className="act"><h3>Some answers are swapped</h3><p>Validators quietly change the name and price on {round ? <b>{round.mutated} of those pages</b> : 'some pages'}. A program that reads the page gets it right. One that memorised it does not.</p></Rise>
      </div>
      {s && <Rise><Glass className="swap" radius={28} bezel={24} depth={60} blur={5}>
        <p>From the last round: <a href={s.url} target="_blank" rel="noreferrer noopener">{host(s.url)}</a> was edited to sell something it doesn’t. The leading extractor followed the page.</p>
        <dl><div><dt>The page now says</dt><dd>{s.want.name}</dd><dd className="num">{s.want.price}</dd></div><div><dt>The extractor returned</dt><dd>{s.got.name}</dd><dd className="num">{s.got.price}</dd></div></dl>
      </Glass></Rise>}
    </section>
  );
}

function Kit() {
  const [did, setDid] = useState(false), cmd = 'python -m quarry new my-subnet';
  return (
    <section id="kit" className="kit">
      <Lines>{['Build your own', 'code-writing subnet']}</Lines>
      <div className="split">
        <div>
          <p className="lead">The scoring engine knows nothing about web pages. Say how to draw a test and how to grade an answer, and the kit does the rest.</p>
          <ul className="plain"><li>A WebAssembly sandbox with no files, network or clock</li><li>Code fingerprints that rivals can’t steal</li><li>Copy detection that survives renaming and padding</li><li>A red team that fails your build if a cheater gets paid</li></ul>
        </div>
        <Rise><Glass className="term" radius={24} bezel={20} depth={44} blur={8}>
          <button className="quiet" onClick={() => navigator.clipboard?.writeText(cmd).then(() => { setDid(true); setTimeout(() => setDid(false), 1600); }, () => {})}>{did ? 'Copied' : 'Copy'}</button>
          <pre><code><b>{cmd}</b>{'\n'}<b>python my-subnet/task.py</b>{'\n\n'}example        score 1.00  weight 1.00  ok{'\n'}copycat        score 1.00  weight 0.00  copy{'\n'}disguised      score 1.00  weight 0.00  copy{'\n'}hash-thief     score 0.00  weight 0.00  bad-commit{'\n'}spinner        score 0.00  weight 0.00  below-baseline{'\n'}captured by attackers: 0</code></pre>
        </Glass></Rise>
      </div>
    </section>
  );
}
