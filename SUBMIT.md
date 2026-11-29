# Submit — Hacksgiving 2026

Deadline: **Sunday Nov 29, 2026, 23:59 PST** = Mon Nov 30, 07:59 UTC / 08:59 WAT.
Do the GitHub + post steps on Sunday afternoon, not at 23:00 — the form is
the last thing, and it only needs links.

## 1. GitHub (in Ubuntu)

```bash
cd ~/leftover-oracle   # or wherever you put this folder
git init
git add app.py README.md test_offline.py SUBMIT.md DEMO_SCRIPT.md
git commit -m "feat: Leftover Oracle — Weird Uncle agent on a Sprite"
# create an empty repo on github.com named leftover-oracle, then:
git remote add origin https://github.com/Black-Samson/leftover-oracle.git
git branch -M main
git push -u origin main
```

## 2. Post it (X, Bluesky, LinkedIn, or Reddit — pick one)

Tag `@flydotio`. Attach the 60-second demo video (see DEMO_SCRIPT.md).

Suggested post:

> The day after Thanksgiving, my fridge was full and my ideas were empty —
> so I built the Leftover Oracle on a @flydotio Sprite. 🦃
> It invents recipes from your leftovers, argues like a weird uncle, and
> remembers what you hated so it never suggests it again.
> OpenRouter thinks, Pinecone remembers, Box files the recipe.
> #Hacksgiving

## 3. Submit the form

https://fly.io/hacksgiving → the submit link on that page (Google Form).
You need: code link (your GitHub repo), demo link (your post / video),
and a short description. Use this:

> Leftover Oracle: a personal agent on a Fly.io Sprite that turns
> Thanksgiving leftovers into recipes in a weird-uncle voice. It uses the
> Ollama connector to invent the recipe, Pinecone to remember dishes you
> hated, and Box to save the recipe card — with a local-memory fallback so
> the demo never fails.

## 4. After submitting

- Winners announced Tue Dec 1 by email. Check the inbox for your Fly.io account.
- Then get straight back to Kairox: its deadline is **Dec 3, 13:00 KST**
  (04:00 UTC), and the demo video still needs subtitles + the live-trade
  receipt / on-chain pause shots swapped in.
