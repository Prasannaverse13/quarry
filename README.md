<div align="center">

<img src="docs/images/logo.png" width="96" alt="Quarry logo">

# Quarry

**Turn any product or article page into clean data, with programs that improve through open competition on Bittensor.**

[![tests](https://github.com/Prasannaverse13/quarry/actions/workflows/test.yml/badge.svg)](https://github.com/Prasannaverse13/quarry/actions/workflows/test.yml)
![Bittensor testnet: NetUID 800](https://img.shields.io/badge/Bittensor_testnet-NetUID_800-f3c27a)
![License: MIT](https://img.shields.io/badge/license-MIT-a9e5c8)

**[Try the live app](https://quarry-lime.vercel.app)** · **[Watch the 2-minute demo](https://youtu.be/H9arIwDALsA)** · [Run it](#run-it) · [Architecture](#architecture) · [Testnet proof](#testnet-proof) · [Integrations](#integrations) · [Mechanism](docs/mechanism.md) · [Developer kit](docs/kit.md) · [Pitch](docs/pitch.md)

![Quarry home page](docs/images/home.jpg)

</div>

Hand-written scrapers break when a site changes, and paying an AI model to read every page adds up. On Quarry, miners compete to write one small program that reads pages it has never seen. Validators test every program on fresh pages, and better programs earn more.

Built for the [2026 Bittensor Global Hackathon](https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon). **Track: Build a Subnet.** The repository also holds the developer kit the subnet is built with, and an app that uses the best program.

| Part | What it does | Code |
| --- | --- | --- |
| **Subnet** | Miners submit extractors; validators score them on hidden pages and set weights | [`extraction.py`](quarry/extraction.py), [`miner.py`](quarry/miner.py), [`validator.py`](quarry/validator.py), [`chain.py`](quarry/chain.py) |
| **Developer kit** | Build and attack-test your own subnet that takes code | [`kit.py`](quarry/kit.py), [`redteam.py`](quarry/redteam.py), [`sandbox.py`](quarry/sandbox.py) |
| **App** | Give it a topic or links, get a table with a source for every row | [`app.py`](quarry/app.py), [`services.py`](quarry/services.py), [`web/`](web/src) |

**Status:** the first scored round ran on testnet NetUID 800 at block 8,767,440. We ran both miners and the validator ourselves, on one laptop. No outside miners have joined yet.

## Architecture

![Architecture: miners commit fingerprints on chain, validators draw hidden pages, run the code and set weights; the best extractor feeds the app](docs/images/architecture.png)

### One round

A round starts every 360 blocks, about 72 minutes.

```mermaid
sequenceDiagram
    participant M as Miner
    participant C as Bittensor chain
    participant V as Validator
    participant D as drand
    participant W as Common Crawl
    M->>C: Commit sha256(hotkey + code)
    Note over M: Code stays private until the deadline
    Note over C: Deadline passes, round starts
    V->>D: Fetch a beacon published after the deadline
    D-->>V: Random seed
    V->>M: Signed request for the code
    M-->>V: Source code
    V->>C: Read the fingerprint
    V->>W: Download the pages the seed picks
    Note over V: Remove the answers, change some facts,<br/>run each program in the sandbox, score it
    V->>C: Set weights (sealed, revealed later)
```

1. **Commit.** A miner publishes a fingerprint of its code. The code stays private.
2. **Draw.** A public random number, published after the deadline, picks the pages. Every validator derives the same ones, and nobody can know them earlier.
3. **Hide.** Many publishers label their own pages with the right answers (JSON-LD). Validators remove those labels and keep them as the answer key. On about a third of pages they also change the true answer, so memorising fails.
4. **Run.** Validators check the code against its fingerprint and run it in a WebAssembly sandbox with no network or files.
5. **Pay.** Weight follows improvement over a free baseline, squared. Copies earn nothing.

## Why cheating does not pay

A right answer earns 1, a blank earns 0 and a wrong answer costs 0.25, so guessing loses. We ran 15 attack programs through the same scoring code a validator uses. **They earned 0% of the rewards.**

![Fifteen attack programs and why each one earned nothing](docs/images/attacks.jpg)

| Attack | Result |
| --- | --- |
| Copy the best miner, disguise the copy, or submit it under four more identities | Caught as copies |
| Commit after seeing the pages, or reuse a rival's fingerprint | Rejected |
| Look for leftover answers, ship last round's answers, or guess everything | Did not beat the free baseline |
| Loop forever or fill the memory | Stopped by the compute limit |
| Reach files, shell or network, or tamper with the runtime | Did not beat the free baseline |

The full design, including open questions, is in [docs/mechanism.md](docs/mechanism.md). Repeat the test with `python -m quarry attack`.

## Testnet proof

| | |
| --- | --- |
| NetUID | **800** |
| Round | Block 8,767,440, drand round [35250083](https://api.drand.sh/52db9ba70e0cc0f6eaf7803dd07447a1f5477735fd3f661792ba94600c84e971/public/35250083), 120 sites |
| Validator, UID 0 | `5DyHvafhdUgr6EakdS4yMsEgbamxAgj4ceZAGjBwyQn17unt` |
| Record | [`data/testnet.json`](data/testnet.json): fingerprints, scores and weights |

| | Score | Weight |
| --- | --- | --- |
| assayer (UID 2) | 0.562 | 82% |
| scout (UID 1) | 0.440 | 18% |
| Free baseline | 0.331 | |

Read the weights from the chain yourself:

```bash
btcli query weights --netuid 800 --network test
```

![Leaderboard with the testnet round](docs/images/leaderboard.jpg)

**Separate round with attackers, off chain.** `python -m quarry round` runs the whole process on real pages and writes [`data/round.json`](data/round.json). The committed file is drand round 35041450, also 120 sites: assayer 0.715, scout 0.449, baseline 0.332, and nothing for the 15 attackers.

Scores move because the pages do: assayer has scored between 0.56 and 0.72 across five rounds. The miner was improved between some of the earlier ones.

## Integrations

### Bittensor subnets in the app

Each subnet does one job in the extraction. Checked with real calls on 29 December 2026:

| Subnet | Job in Quarry | Runs when | Status |
| --- | --- | --- | --- |
| [Desearch](https://desearch.ai), SN22 | Finds pages for a topic | You type a topic instead of links | Working |
| [Chutes](https://chutes.ai), SN64 | Fills fields the extractor left blank. A value counts only if it appears on the page | There are gaps | Built; account needs credit |
| [engy](https://engy.ai), SN53 | Checks every value against its page | Any page was read | Built; account needs credit |
| [Hippius](https://hippius.com), SN75 | Stores the source pages with the receipt | Any page was read | Working |
| [blockmachine](https://blockmachine.io), SN19 | Reads the newest final block, which dates the receipt; also shows your TAO balance | Every extraction | Working |

If a subnet fails, the app says so and carries on with what it has. Only a topic search stops, because it needs Desearch to find pages. Nothing is mocked.

### Everything else

| Tool | Used for |
| --- | --- |
| [Bittensor SDK](https://docs.learnbittensor.org/) and `btcli` | Registration, commitments, signed requests, weights |
| [drand](https://drand.love) | Public randomness that picks the pages |
| [Common Crawl](https://commoncrawl.org) | The web pages miners are tested on |
| [Wasmtime](https://wasmtime.dev) and [QuickJS-ng](https://github.com/quickjs-ng/quickjs) | The sandbox for miner code |
| Talisman, SubWallet and other Bittensor wallets | Sign-in by signing one message |
| FastAPI, React, Three.js | Server and interface |

## The app

| | |
| --- | --- |
| ![Topic search results](docs/images/topic-search.jpg) | ![Price comparison](docs/images/price-compare.jpg) |
| **Search a topic.** Desearch found 8 pages; the extractor read 7. | **Compare prices.** The same Raspberry Pi 5 at two shops. |
| ![Miner editor](docs/images/miner.jpg) | ![Subnets page](docs/images/subnets.jpg) |
| **Write a miner.** Edit a real extractor and grade it on 40 pages. | **See each subnet's status,** taken from its last real call. |

Screenshots are from the running app, signed in with a test wallet.

## Run it

**Online:** [quarry-lime.vercel.app](https://quarry-lime.vercel.app). Connect a wallet, then search a topic, paste links or grade a miner. Each wallet gets 20 extractions a day. Chutes and engy are switched off there until their accounts have credit.

**On your computer:** you need Python 3.10+ and Node 22+. No keys are needed to start.

```bash
git clone https://github.com/Prasannaverse13/quarry && cd quarry
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
(cd web && npm ci && npm run build)
python -m quarry practice                         # download 40 practice pages, about a minute
python -m quarry serve                            # http://127.0.0.1:8000
```

Open the address and connect a Bittensor wallet such as [Talisman](https://talisman.xyz) or [SubWallet](https://www.subwallet.app). Signing in proves you own the address; it sends no transaction. The command line needs no wallet.

Pasting links works without keys. To switch on the other subnets, copy `.env.example` to `.env` and add keys:

| Key | Turns on |
| --- | --- |
| `DESEARCH_API_KEY` | Topic search |
| `CHUTES_API_KEY` | Filling gaps |
| `ENGY_API_KEY` | Checking values |
| `HIPPIUS_ACCESS_KEY`, `HIPPIUS_SECRET_KEY`, `HIPPIUS_BUCKET` | Storing evidence |

blockmachine needs no key.

### Host it

`vercel.json` deploys the app to Vercel with `vercel deploy --prod`. Set `QUARRY_DOMAIN` to the site's name and `QUARRY_SECRET` to a long random string first, or sign-in will not work. `QUARRY_DAILY` limits extractions per wallet; each server counts on its own, so treat it as a brake, not a guarantee.

### Commands

| | |
| --- | --- |
| `python -m quarry score FILE` | Grade an extractor on real pages |
| `python -m quarry attack [FILE]` | Attack the scoring; exits 1 if a cheater is paid |
| `python -m quarry round` | Full local round seeded by the newest drand beacon |
| `python -m quarry new NAME` | Start your own code-submission subnet |
| `python -m quarry doctor` | Check you are ready for testnet |
| `python -m quarry miner`, `validator` | Run on chain |

### Write a miner

A miner is one JavaScript file with an `extract` function. Return only what you are sure of.

```js
function extract(doc) {
  const h = doc.first('h1');
  return doc.kind === 'article' ? { headline: h && h.text } : { name: h && h.text };
}
```

Save it as `mine.js` and run `python -m quarry score mine.js`. This starter scores just under the free baseline (0.31 against 0.37 on our practice pages), so it would earn nothing yet. Finding prices and authors is where the gains are; see [`miners/`](miners).

### Register your own copy on testnet

This needs Linux, macOS or WSL, about 1 test TAO for the subnet, and a little for each miner. For other people's validators to score a miner, its port must be reachable from the internet.

```bash
pip install -e ".[chain]"
scripts/testnet.sh wallets      # create keys, then get test TAO
scripts/testnet.sh create
scripts/testnet.sh join NETUID
```

Our own miners are reachable only while we run them, and their recorded address is on our home network.

### Tests

```bash
pytest                        # 59 tests, offline, about a minute
bash scripts/check_linux.sh   # real Bittensor signatures and testnet reads
node scripts/shots.mjs        # wallet flow in Chrome; needs the server on port 8017
```

GitHub runs the tests and the web build on every push.

## Repository

```
quarry/      subnet, developer kit, server and command line
  vendor/    QuickJS compiled to WebAssembly
api/         entry point for Vercel
miners/      baseline.js, scout.js, assayer.js
web/         React app
examples/    a second subnet built with the same kit
data/        results of the testnet round and the attack round
scripts/     testnet setup, checks, diagram
tests/       59 tests
docs/        mechanism, kit guide, pitch, submission text
```

## Hackathon checklist

| Requirement | Where |
| --- | --- |
| Overview and track | Top of this page; Build a Subnet |
| Open-source repository with setup steps | [Run it](#run-it), MIT licence |
| Working prototype | [Live app](https://quarry-lime.vercel.app), [The app](#the-app) and [Testnet proof](#testnet-proof) |
| Demo video | [youtu.be/H9arIwDALsA](https://youtu.be/H9arIwDALsA) |
| Testnet deployment | NetUID **800** |
| Pitch and go-to-market | [docs/pitch.md](docs/pitch.md) |
| Pre-existing work | None. All code was written during the hackathon |

## Known limits

- The answer key comes from sites that publish JSON-LD. Accuracy on sites without it is not measured yet.
- Extractors see HTML as served. Pages that build themselves with JavaScript often come back incomplete.
- Copy detection is a heuristic. A full rewrite of someone's idea counts as original work.
- It reads two page types today: products (name, price, brand) and articles (headline, author).

## License

[MIT](LICENSE). Bundles [QuickJS-ng](https://github.com/quickjs-ng/quickjs) (MIT).
