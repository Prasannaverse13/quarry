# Quarry

**Turn any web page into clean data.** Quarry is a Bittensor subnet where miners compete to write the best web data extractors, a developer kit for building subnets like it, and an app that puts the winning extractor to work.

Built for the [2026 Bittensor Global Hackathon](https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon). All code was written during the hackathon.

| Track | What is here |
| --- | --- |
| Build a Subnet | `quarry/extraction.py`, `miner.py`, `validator.py`, `chain.py`. Mechanism: [docs/mechanism.md](docs/mechanism.md) |
| Developer Tools | `quarry/kit.py`, `redteam.py`, `sandbox.py`. Guide: [docs/kit.md](docs/kit.md) |
| Build with Subnets | `quarry/app.py`, `services.py`, `web/`. Uses SN22, SN64, SN53, SN75 and SN19 |

**Status:** live on Bittensor testnet as **NetUID 800**. The first scored round ran at block 8,767,440, with both miners and the validator run by us on one laptop. No outside miners have joined yet. See [Testnet](#testnet).

## Run it

Python 3.10+ and Node 22+.

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
(cd web && npm ci && npm run build)
python -m quarry practice                         # download 40 practice pages, about a minute
python -m quarry serve                            # http://127.0.0.1:8000, then Connect wallet
```

The home page explains the project. The tools live at `/dashboard` and open once you connect a Bittensor wallet extension such as Talisman or SubWallet. Your wallet signs one message to prove you own the address; no transaction is sent. The command line needs no wallet.

Pasting links works with no keys. Copy `.env.example` to `.env` to switch on the other subnets.

## How a round works

1. **Commit.** A miner publishes `sha256(hotkey + code)` on chain. The code stays private.
2. **Draw.** The next drand beacon picks random slices of Common Crawl. Every validator derives the same pages; nobody can know them earlier.
3. **Strip.** Publishers label their own pages with JSON-LD. Validators remove those labels and keep them as the answer key. On about a third of pages they also change the true answer.
4. **Run.** Validators fetch each miner's code, check it against the commitment, and run it in a WebAssembly sandbox.
5. **Pay.** Weight follows improvement over a free baseline, squared. Copies earn nothing.

## Results

**On testnet**, block 8,767,440, drand round 35250083, 120 sites:

| | Score | Weight |
| --- | --- | --- |
| assayer (UID 2) | 0.562 | 82% |
| scout (UID 1) | 0.440 | 18% |
| Free baseline | 0.331 | |

Commitments, scores and weights are in `data/testnet.json`.

**Off chain, with attackers added.** `python -m quarry round` runs all of this on real pages and writes `data/round.json`. The committed file is drand round 35041450, 120 sites:

| | Score |
| --- | --- |
| assayer (our best miner) | 0.715 |
| scout | 0.449 |
| Free baseline | 0.332 |
| Rewards captured by 15 attackers | 0% |

Scores move between rounds because the pages do: assayer has scored between 0.56 and 0.72 across five rounds. The miner was improved between some of the earlier ones.

## Commands

| | |
| --- | --- |
| `quarry score FILE` | Grade an extractor on real pages |
| `quarry attack [FILE]` | Red-team the scoring; exits 1 if a cheater is paid |
| `quarry round` | Full local round seeded by the newest drand beacon |
| `quarry new NAME` | Scaffold your own code-submission subnet |
| `quarry doctor` | Check readiness for testnet |
| `quarry miner`, `quarry validator` | Run on chain |

Use `python -m quarry ...` if the script is not on your path.

## Testnet

Quarry is **NetUID 800** on Bittensor testnet. Check it with `btcli query weights --netuid 800 --network test`. Miners there are only reachable while we run them, and their recorded address is on our home network. To register your own copy:

Needs Linux, macOS or WSL, plus about 1 test TAO for the subnet and a little for each miner. To be scored by other people's validators, a miner needs a port reachable from the internet. `scripts/publish_round.py` turns a validator's saved round into `data/testnet.json`.

```bash
pip install -e ".[chain]"
scripts/testnet.sh wallets      # then ask for test TAO in the Bittensor Discord
scripts/testnet.sh create
scripts/testnet.sh join NETUID
```

## Tests

```bash
pytest                        # offline, about a minute
bash scripts/check_linux.sh   # real Bittensor signatures and testnet reads
node scripts/shots.mjs        # wallet flow in Chrome; needs the server on port 8017
node scripts/demo.mjs         # record the demo video; also needs FFMPEG=path/to/ffmpeg
```

## Known limits

- The answer key comes from sites that publish JSON-LD. Accuracy on sites without it is not measured yet.
- Extractors see HTML as served. Pages that build themselves with JavaScript often come back incomplete.
- Copy detection is a heuristic. A full rewrite of someone's idea counts as original work.

MIT licensed. Bundles [QuickJS-ng](https://github.com/quickjs-ng/quickjs) (MIT).
