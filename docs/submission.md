# Submission text

Copy and paste for the HackQuest form.

**Project name:** Quarry

**Track:** Build a Subnet

**One line:** Turn any product or article page into clean data, with extractors that improve through open competition.

**Testnet NetUID:** 800

**Repository:** https://github.com/Prasannaverse13/quarry

**Live app:** https://quarry-lime.vercel.app

**Demo video:** https://youtu.be/H9arIwDALsA

**Description**

Quarry is a Bittensor subnet where miners write small programs that turn web pages into structured data. Each round, a public random beacon picks fresh pages after miners have locked in their code. Validators remove the answers publishers embed in those pages, change some of the facts, and grade each program in a sandbox. Better programs earn more. Copies, memorised answers and guesses earn nothing.

The scoring engine is also a kit: one command creates a new code-competition subnet with 15 attack programs to test it against. An app puts the best extractor to work and connects to five live subnets: Desearch (22), Chutes (64), engy (53), Hippius (75) and blockmachine (19).

**What works today**

- **Testnet round:** at block 8,767,440 on NetUID 800, two miners committed code fingerprints, then the validator drew 120 unseen sites, ran both programs and set weights on chain. The best miner scored 0.56, the second 0.44 and the free baseline 0.33. We ran all three programs ourselves, on one laptop.

- **App:** online with Bittensor wallet sign-in, extraction from links, blockmachine timestamps and miner grading. Desearch topic search and Hippius storage work in a local copy with keys.
- **Attack test:** in a separate off-chain round on 120 other sites, 15 cheating programs earned nothing. The best miner scored 0.71 there; scores move with the pages.

**What does not work yet**

- No outside miners or validators have joined.
- The app's Chutes and engy steps are built, but have not completed a live call because those accounts have no credit.
- Accuracy on sites without built-in labels is not measured yet.

**Pitch and go-to-market:** https://github.com/Prasannaverse13/quarry/blob/main/docs/pitch.md

**Mechanism:** https://github.com/Prasannaverse13/quarry/blob/main/docs/mechanism.md

**Pre-existing work:** None. All code was written during the hackathon.
