# Pitch

**Quarry turns any product or article page into clean data, with programs that get better through open competition.**

## Problem

Companies and AI agents need data from web pages. Hand-written scrapers break when a site changes. Asking a language model to read every page works, but you pay for a model on every page.

## Product

A small program that reads pages it has never seen. Miners compete to improve it every round. Models on other subnets fill the gaps and check the answers, so you only pay a model for the hard cells.

The program is cheap to run: our best miner takes a median of 63 ms per page (mean 107 ms) on a laptop, inside the sandbox, across 40 practice pages. It needs no GPU.

## Market

Mordor Intelligence puts web scraping at [USD 1.83 billion in 2027, growing to USD 4.03 billion by 2032](https://www.mordorintelligence.com/industry-reports/web-scraping-market). Price and competitor monitoring, our first use case, is the fastest-growing use it tracks (18% a year).

| | What you get | List price per 1,000 pages |
| --- | --- | --- |
| [Diffbot Extract](https://www.diffbot.com/pricing/) | Structured fields | $1.20 on the $299 plan, $0.90 on the $899 plan |
| [Firecrawl](https://www.firecrawl.dev/pricing) | Basic scrape of one page | $0.99 on the $99 plan |
| Quarry (planned) | Structured fields, with a source for every cell | $0.50, or free if you run it yourself |

Prices were read on 29 December 2026. The two services also fetch the page, and Diffbot covers more page types than we do today.

**What is different.** You own the extractor: it is open source and runs on your own machine. Every score comes from unseen pages that anyone can draw again. Each answer has a receipt.

## Why Bittensor

Extraction is hard to do well and cheap to check. The publisher's own labels are a free answer key, so the best program can be picked automatically, with no human judges. Many people can attack the problem in different ways, and a better program can replace the leader in one round, which is about 72 minutes.

**Next to existing subnets.** Data Universe (SN13) pays miners to collect and store data. Desearch (SN22) finds pages. Quarry pays for the program that reads them. We use Desearch in our app, and any subnet that handles web pages could use our extractor.

## Go to market

1. **Now to mainnet: developers who maintain scrapers.** The free app and open-source extractor are the way in. We publish every round's results and add adapters for common scraping tools.
2. **Then: price-monitoring teams.** They read the same kinds of pages daily and feel every breakage. We offer a private round on their sites as the paid pilot.
3. **Then: AI agent builders,** through the API and the other Bittensor subnets.

## Revenue beyond emissions

- **API:** pay per page.
- **Private rounds:** a customer supplies labelled pages from the sites they care about and pays miners directly for the best program.
- API revenue buys back the subnet's token, which supports miner pay as emissions fall.

**Scaling.** Miners submit code, not servers, so joining needs only a laptop. A validator runs each program once per round on a CPU, and copies are paid nothing.

## Status

Registered on Bittensor testnet as NetUID 800. The first scored round ran at block 8,767,440: two miners committed code, the validator drew 120 unseen sites, ran both programs and set weights on chain. We ran all three programs ourselves, on one laptop. No outside miners have joined yet. The best miner scored 0.56 against a free baseline of 0.33.

## Roadmap

| When | What |
| --- | --- |
| Q1 2027 | Testnet rounds with outside miners and a second validator |
| Q2 2027 | Jobs, events and recipes; pages that need JavaScript; a hand-labelled test set for sites without built-in labels |
| Q3 2027 | Paid pilots, then mainnet |
