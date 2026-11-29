# 🦃 The Leftover Oracle

Leftover Oracle is a personal cooking agent that runs on a Fly.io Sprite. Tell it what's left in the fridge and it writes a recipe in the voice of a stubborn Thanksgiving uncle and remembers the dishes you hated, so it never serves them again.

## What it does

1. You type what's in the fridge: e.g `turkey, mashed potatoes, cranberry sauce`
2. It invents a recipe in that voice, with a dish name, a verdict, steps, and a warning.
3. It **remembers what you hated** — in `memory.json` locally, and in Pinecone if that connector is added — and never suggests it again.
4. It saves every recipe as a card in `recipes/`, and uploads it to Box if that connector is added.
5. If no AI connector is ready yet, it falls back to a built-in recipe template, so the page still works.

## Try it

Live at https://blacksamson-b64eg.sprites.app

Type in something like `stuffing, gravy, green beans`, hit "Ask the Oracle", then click "Hated it — never again" and ask for the same leftovers again. You should get a different dish the second time.

## Requirements

This project is built around a Sprite — it is not optional.

| Requirement | Why |
|---|---|
| **A Fly.io Sprite** | Required. The agent lives here. The Sprite serves the web page, runs `app.py` as a service, and is what the public URL points to. |
| **An OpenRouter connector on that Sprite** | Required for real AI recipes. The connector holds the API key behind the Sprites gateway, so no key lives on the Sprite itself. Only `:free` models are used. |
| **Python 3** | The app is standard library only, no pip install needed. |
| **Pinecone connector** | Optional. Long-term memory of loved and hated dishes. Without it, `memory.json` still works. |
| **Box connector** | Optional. Saves recipe cards to Box. Without it, cards are still saved in `recipes/`. |
| **Ollama connector** | Fallback only. Ollama Cloud needs paid credits and will not work on a free account. |

## Run it on your own Sprite

```bash
# 1. Install the Sprite CLI (if curl is missing first run:
#    sudo apt update && sudo apt install -y curl)
curl https://sprites.dev/install.sh | bash

# 2. If it says "command not found", close your terminal completely,
#    reopen it, then:
sprite login
#    -> approves in your normal browser. Pick your organization.

# 3. Create a Sprite (about a minute)
sprite create leftover-oracle

# 4. Prove it's alive
sprite exec -s leftover-oracle -- ls -la

# 5. Copy this project onto the Sprite
#    (from the folder containing app.py, on your terminal)
sprite file push -s leftover-oracle app.py leftover-oracle/app.py
sprite file push -s leftover-oracle start.sh leftover-oracle/start.sh

# 6. Add an OpenRouter connector in the Fly.io dashboard
#    (Sprites -> Connectors -> OpenRouter, bring a free key from
#    openrouter.ai), copy its connection ID, then inside the Sprite:
cd ~/leftover-oracle
#    put the connection ID in start.sh, then:
bash start.sh
#    -> open the Sprite's URL in your browser, type leftovers, get a recipe.
```

To run it as a service that restarts on its own, instead of `bash start.sh`:

```bash
sprite-env services create oracle --cmd python3 --args app.py \
  --dir /home/sprite/leftover-oracle --http-port 8000 \
  --env "PORT=8000,OPENROUTER_GATEWAY_URL=https://api.sprites.dev/v1/gateway/openrouter/<CONN_ID>,OPENROUTER_MODEL=openrouter/free"
```

**Never paste an API key into the Sprite.** Connectors hold the credentials behind the gateway — that is the whole point.

## Try it on your laptop first (2 minutes, no Sprite needed)

```bash
python3 app.py --cli
# What's in the fridge? turkey, mashed potatoes, cranberry sauce
# -> The Great Turkey Rescue Hash (template mode, no connector yet)

python3 test_offline.py   # checks recipe + hated-memory, no network
```

## Files

- `app.py` — the whole agent: web page + CLI + OpenRouter :free + memory + Box. Stdlib only, no pip install.
- `start.sh` — starts the app on a Sprite with the OpenRouter gateway wired up.
- `test_offline.py` — offline checks, no network, no connector.
- `SUBMIT.md` — submission checklist.
- `DEMO_SCRIPT.md` — shot-by-shot script for recording a demo, if you make one.
