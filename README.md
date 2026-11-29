# 🦃 The Leftover Oracle — Fly.io Hacksgiving 2026

A personal agent that lives on a Sprite, argues like a weird uncle, and turns
Thanksgiving leftovers into a recipe. Built for the **$1,000 Weird Uncle Award**
(and it runs on a Sprite + at least one Sprites connector, so it qualifies for
the $2,500 grand prize too).

**Submit by: Sunday Nov 29, 2026, 23:59 PST** (Mon 07:59 UTC / 08:59 WAT).
Winners announced Tue Dec 1 by email. One entry per person.

## What it does

1. You type what's in the fridge: `turkey, mashed potatoes, cranberry sauce`
2. OpenRouter :free (via a Sprites connector — no API key lives on the box) invents a
   recipe in Weird Uncle voice, with a dish name, verdict, steps, and a warning.
   Ollama Cloud is NOT used: it has no free credit left and returns 402.
3. It **remembers what you hated** — in `memory.json` locally, and in Pinecone
   if that connector is added — and never suggests it again.
4. It saves every recipe as a card in `recipes/`, and uploads it to Box if
   that connector is added.
5. If no connector is ready yet, it falls back to a built-in recipe template,
   so the demo **never dies in front of a judge**.

## Live status (verified Nov 29, 2026)

OpenRouter :free is live on the Sprite at https://blacksamson-b64eg.sprites.app — `stuffing, gravy, green beans` returned a genuinely new dish, "The Green Bean Gets a Promotion Skillet", not a template. v8 also handles a :free model returning `content: null` without crashing (it tries the next model instead).

## Where you are (Sat Nov 28, morning)

You already have: Fly.io account, org `samson-odefunso`, $1 starter credit,
no card needed. Next: install the CLI in **Ubuntu** (not PowerShell), log in,
create the Sprite.

## Step-by-step (Ubuntu app on Windows)

```bash
# 1. Install the Sprite CLI (if curl is missing first run:
#    sudo apt update && sudo apt install -y curl)
curl https://sprites.dev/install.sh | bash

# 2. If it says "command not found", close Ubuntu completely, reopen it, then:
sprite login
#    -> approves in your normal Windows browser. Pick org samson-odefunso.

# 3. Create the Sprite (about a minute)
sprite create leftover-oracle

# 4. Prove it's alive
sprite exec -s leftover-oracle -- ls -la

# 5. Copy this project onto the Sprite
#    (from the folder containing app.py, on your Ubuntu terminal)
sprite file push -s leftover-oracle app.py app.py
sprite file push -s leftover-oracle README.md README.md

# 6. Go inside it and run it
sprite console -s leftover-oracle
python3 app.py
#    -> open the Sprite's URL in your browser, type leftovers, get a recipe.
#    Type exit to come back out.
```

> If `sprite file push` complains about a folder, push the single files as
> above — that is the form other Hacksgiving builders found reliable.

## Connectors (dashboard → Connectors tab, then rescan)

Do **OpenRouter first** — that alone satisfies the "at least one connector" rule. It is free (:free models only).

| Connector | What it adds | How to wire it |
|---|---|---|
| **OpenRouter** (required, free) | Real AI recipes instead of the template | Add it in the dashboard (bring your own free key from openrouter.ai, no card), copy its connection ID, then on the Sprite: `export OPENROUTER_GATEWAY_URL=https://api.sprites.dev/v1/gateway/openrouter/<CONN_ID>` and `OPENROUTER_MODEL=openrouter/free`. Restart `python3 app.py`. |
| **Ollama** (fallback only) | Same, if you ever buy credits | Ollama Cloud returns 402 Payment Required with $0 credits (free plan ended Nov 9, 2026). Do not rely on it. |
| **Pinecone** (optional) | Long-term memory of hated/loved dishes | Create an index named `leftover-memory` in the Pinecone console first (384-dim, cosine), add the connector, set `PINECONE_GATEWAY_URL=…/pinecone/<CONN_ID>` and `PINECONE_INDEX=leftover-memory`. Local `memory.json` still works if this fails. |
| **Box** (optional) | Recipe cards saved to Box | Add the connector, set `BOX_GATEWAY_URL=…/box/<CONN_ID>`. Uploads go to `upload/files/content` through the gateway. |

**Never paste an API key into the Sprite.** Connectors hold the credentials
behind the gateway — that is the whole point, and judges notice it.

## Try it on your laptop first (2 minutes, no Sprite needed)

```bash
python3 app.py --cli
# What's in the fridge? turkey, mashed potatoes, cranberry sauce
# -> The Great Turkey Rescue Hash (template mode, no OpenRouter yet)

python3 test_offline.py   # checks recipe + hated-memory, no network
```

## 60-second demo script (record this, like the Kairox video)

1. (0:00) "It's the day after Thanksgiving. Fridge full, ideas empty."
2. (0:10) Type `turkey, mashed potatoes, cranberry sauce, stuffing` → show the recipe.
3. (0:30) Click "Hated it — never again".
4. (0:40) Type the same leftovers → show it does NOT repeat the hated dish.
5. (0:50) "Runs on a Fly.io Sprite. OpenRouter thinks, Pinecone remembers, Box files it. The AI can cook. It can't waste your food."

## Submit (Sun Nov 29, before 23:59 PST)

1. Push this folder to GitHub (see `SUBMIT.md`).
2. Post the demo on X / Bluesky / LinkedIn / Reddit, tagging `@flydotio`.
3. Submit the code link + demo link + 2 sentences at https://fly.io/hacksgiving
   (the form link on that page).

## Files

- `app.py` — the whole agent: web page + CLI + OpenRouter :free + memory + Box. Stdlib only, no pip install.
- `test_offline.py` — offline checks, no network, no connector.
- `SUBMIT.md` — GitHub + post + form checklist, with the exact wording to use.
- `DEMO_SCRIPT.md` — the 60-second demo, shot by shot.
