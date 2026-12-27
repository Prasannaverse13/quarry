# Pitch

**Problem.** Companies and AI agents need data from web pages. Hand-written scrapers break when a site changes. Asking a language model to read every page works, but you pay for every page.

**Product.** A small program that reads pages it has never seen, improved every round by open competition. It runs in milliseconds on an ordinary computer. Models on other subnets fill gaps and check answers, so they are only paid for the hard cells.

**Why Bittensor.** Extraction quality is cheap to verify and has no ceiling in sight: many people can attack it in different ways, and the best result can be picked automatically. That is what a subnet is for.

**Customers.** First, developers who maintain scrapers for product and price data. Next, teams building AI agents that need page data at volume.

**Reaching them.** The free app and the open-source extractor are the entry point. Developers search for exactly this problem, so working code and public round results are the marketing.

**Revenue.** Pay per page through the API, priced below model-based extraction. Paid private rounds, where a customer supplies labelled pages from the sites they care about.

**Beyond emissions.** API revenue buys back the subnet's token. Private rounds pay miners directly.

**Status.** Registered on Bittensor testnet as NetUID 800.

**Roadmap.** Testnet rounds with outside miners; more page types (jobs, events, recipes); pages that need JavaScript; a hand-labelled test set for sites without JSON-LD; mainnet.

## Three-minute demo

1. Home page: scroll to the swapped page. We changed the price, and the extractor followed the page.
2. Connect a wallet and sign. The dashboard opens.
3. Extract: paste two links. A table appears. Open the receipt and show the block number.
4. Leaderboard: fifteen attacks, none paid.
5. Miner: edit the code in the browser and grade it live.
6. Terminal: `python -m quarry new demo`, then run it.
