#!/usr/bin/env bash
# Put Quarry on Bittensor testnet. Linux, macOS, or WSL.
#   scripts/testnet.sh wallets          create owner, validator and miner keys
#   scripts/testnet.sh create           register the subnet (spends about 1 test TAO)
#   scripts/testnet.sh join NETUID      register the validator and miners on it
# Every step that spends test TAO shows btcli's own confirmation first.
set -euo pipefail
export BT_NETWORK=test
N=(--network test)
case "${1:-}" in
  wallets)
    btcli wallet create -w quarry -H validator
    for m in scout assayer; do btcli wallet new-hotkey -w quarry -H "$m"; done
    echo "Now ask for test TAO in the Bittensor Discord (discord.gg/qasY3HA9F9), sent to the quarry coldkey above."
    ;;
  create)
    python -m quarry doctor --network test --wallet quarry/validator
    btcli tx register-subnet "${N[@]}" -w quarry -H validator
    echo "Note the netuid, wait for the activation delay, then: btcli tx start-call --netuid NETUID ${N[*]} -w quarry"
    ;;
  join)
    : "${2:?usage: scripts/testnet.sh join NETUID}"
    # The subnet owner's hotkey already holds a UID and a validator permit.
    for h in scout assayer; do btcli tx burned-register --netuid "$2" "${N[@]}" -w quarry -H "$h"; done
    echo "Run each in its own terminal:"
    echo "  python -m quarry miner miners/scout.js   --netuid $2 --wallet quarry/scout   --port 8091 --public-ip YOUR_IP"
    echo "  python -m quarry miner miners/assayer.js --netuid $2 --wallet quarry/assayer --port 8092 --public-ip YOUR_IP"
    echo "  python -m quarry validator               --netuid $2 --wallet quarry/validator"
    ;;
  *) sed -n '2,6p' "$0"; exit 1 ;;
esac
