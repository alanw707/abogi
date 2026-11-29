#!/usr/bin/env bash
# Run Abogi on Discord (answers the owner's direct messages only). Run in WSL.
export PATH="/usr/bin:$HOME/.local/bin:$PATH"
# One copy only: stop a bot left running by an earlier launcher, or both would answer.
pkill -f '[a]bogi\.channels\.discord' && sleep 2
cd "$(dirname "$0")/.." && exec uv run --extra discord --env-file .env python -m abogi.channels.discord
