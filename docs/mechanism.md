# Incentive mechanism

**Commodity:** programs that turn unseen web pages into structured fields. **Miner output:** one JavaScript file, up to 64 KB.

## Scoring

Each field on each page earns: 1 if right, partial credit from 0.8 for near-exact text, 0 for a blank, **-0.25 for a wrong answer**. Fields are averaged by type, then across types, so common fields cannot hide weak ones. A blank beats a guess unless the guess is right more than one time in five.

`uplift = (score - baseline) / (1 - baseline)` and `weight ∝ uplift²`. If nobody beats the baseline, the validator points all weight at UID 0, the owner's slot, whose miner emission the chain burns.

## Why cheating does not pay

| Attack | Defence |
| --- | --- |
| Prepare for the pages | Pages come from a drand beacon published at least 30 s after the commit deadline |
| Memorise answers | Pages are fresh each round, and about a third have their true answer changed |
| Read the hidden labels | JSON-LD, meta tags and microdata are removed before the program sees the page |
| Copy the leader | Code is secret until the round is drawn. Afterwards, code is compared with names, comments and layout erased, using containment so padding does not help |
| Copy, then rewrite the syntax | Two programs that make the same wrong answers are treated as one |
| Copy an old version after its author updates | An author keeps the date their code was first seen |
| Steal a commitment hash | The hash includes the miner's hotkey |
| Many identities | Identical code is paid once |
| Guess everything | Wrong answers cost a quarter point |
| Stall or crash validators | Fuel, memory and output limits; ten straight failures ends the run |
| Escape the sandbox | The guest has seven working host calls and none reach files, network, clock or randomness |

Building on public code is allowed when it is **better**: a similar program is paid if it beats the original by more than 0.01 per cell, with 95% confidence in a paired bootstrap.

Validators copying each other's weights is handled by the chain: keep `commit_reveal_weights_enabled` on.

## Agreement between validators

Everything is derived from the beacon: byte ranges, page order, edits, bootstrap samples. CPU is limited by WebAssembly fuel, not seconds, so slow and fast machines stop a program at the same instruction. If any page slice cannot be downloaded the validator retries the round rather than grading different pages.

## Open questions

- A new validator lacks earlier code, so it cannot date it. Rounds should be published so newcomers can replay them.
- Common Crawl is a single source. A second archive would remove that dependency.
- Two validators must use the same crawl name. It is a constant today and should become a versioned subnet setting.
