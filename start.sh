#!/bin/bash
# Leftover Oracle — start the web app on the Sprite with OpenRouter :free wired up.
# Run INSIDE the Sprite console, from the leftover-oracle folder:
#   bash start.sh
#
# FIRST TIME ONLY: replace PASTE_CONN_ID_HERE below with the OpenRouter
# connection ID from the Fly.io dashboard (Connectors tab -> OpenRouter).
# It is a long code, not a password or API key — never paste an API key here.
# The safety check below uses PASTE_* as a pattern, so a blanket sed that
# replaces PASTE_CONN_ID_HERE in the assignment cannot break the check.

CONN_ID="PASTE_CONN_ID_HERE"

case "$CONN_ID" in
  PASTE_*)
    echo "STOP: edit start.sh first and put your OpenRouter connection ID in CONN_ID."
    echo "Get it from the Fly.io dashboard -> Connectors -> OpenRouter."
    exit 1
    ;;
esac

export OPENROUTER_GATEWAY_URL="https://api.sprites.dev/v1/gateway/openrouter/${CONN_ID}"
export OPENROUTER_MODEL="${OPENROUTER_MODEL:-openrouter/free}"
echo "OpenRouter gateway set. Starting the Oracle (Ctrl+C to stop)..."
python3 app.py
