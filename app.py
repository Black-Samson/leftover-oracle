#!/usr/bin/env python3
"""
Leftover Oracle — Fly.io Hacksgiving 2026
A personal agent that lives on a Sprite, argues like a weird uncle,
and turns Thanksgiving leftovers into a recipe.

How it works (newbie-friendly, no magic):
  1. You type what's in the fridge (e.g. "turkey, mashed potatoes, cranberry sauce").
  2. It asks OpenRouter :free (through a Sprites connector — no API key on the box)
     to invent a recipe in the Weird Uncle voice. Ollama is a fallback only:
     Ollama Cloud has no free credit left (402 Payment Required since Nov 9, 2026).
  3. It remembers what you hated, in a little local file (memory.json).
     If Pinecone is connected, it also saves that memory there.
  4. It saves the recipe as a card (recipes/<name>.md).
     If Box is connected, it also tries to upload the card to Box.
  5. It serves one tiny web page, so anyone can try it from the Sprite's URL.

If Ollama / Pinecone / Box are NOT connected yet, it still works:
it falls back to a built-in recipe template, so your demo never dies
in front of a judge. Connectors just make it smarter.

Run it:
  python3 app.py            # serves http://localhost:8000
  python3 app.py --cli      # type leftovers in the terminal instead

Env vars (all optional — set them on the Sprite, never paste keys here):
  OPENROUTER_GATEWAY_URL e.g. https://api.sprites.dev/v1/gateway/openrouter/<CONN_ID>
  OPENROUTER_MODEL       e.g. openrouter/free (default: openrouter/free, :free only)
  OLLAMA_GATEWAY_URL  e.g. https://api.sprites.dev/v1/gateway/ollama/<CONN_ID>
  OLLAMA_MODEL        e.g. gpt-oss:20b   (fallback only — Ollama Cloud is 402 with $0 credits)
  PINECONE_GATEWAY_URL e.g. https://api.sprites.dev/v1/gateway/pinecone/<CONN_ID>
  PINECONE_INDEX      e.g. leftover-memory (must already exist in Pinecone)
  BOX_GATEWAY_URL     e.g. https://api.sprites.dev/v1/gateway/box/<CONN_ID>
"""
import json
import os
import re
import sys
import urllib.request
import urllib.error
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BASE = Path(__file__).resolve().parent
MEMORY_FILE = BASE / "memory.json"
RECIPES_DIR = BASE / "recipes"
RECIPES_DIR.mkdir(exist_ok=True)

OPENROUTER_URL = os.environ.get("OPENROUTER_GATEWAY_URL", "").rstrip("/")
OPENROUTER_MODEL = os.environ.get("OPENROUTER_MODEL", "openrouter/free")
OPENROUTER_MODELS = [
    os.environ.get("OPENROUTER_MODEL", "openrouter/free"),
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "nvidia/nemotron-3.5-lightning:free",
    "liquid/lfm-3-1.7b:free",
    "baidu/ernie-5.5-flash-preview:free",
]
OLLAMA_URL = os.environ.get("OLLAMA_GATEWAY_URL", "").rstrip("/")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "gpt-oss:20b")
PINECONE_URL = os.environ.get("PINECONE_GATEWAY_URL", "").rstrip("/")
PINECONE_INDEX = os.environ.get("PINECONE_INDEX", "leftover-memory")
BOX_URL = os.environ.get("BOX_GATEWAY_URL", "").rstrip("/")

SYSTEM_PROMPT = (
    "You are the Leftover Oracle, a weird uncle at Thanksgiving. "
    "You invent a recipe from whatever leftovers the user lists. "
    "Be funny, a bit argumentative, and warm. Never suggest throwing food away. "
    "Vary the format every time, hash, toastie, melt, skillet, stir-fry. "
    "Do NOT turn it into a pie unless the leftovers already include pastry or pie filling. "
    "Reply in this exact shape:\n"
    "DISH NAME: <a funny name>\n"
    "VERDICT: <one sentence, uncle voice>\n"
    "YOU NEED: <list, using only the leftovers + salt, oil, butter, bread>\n"
    "STEPS: <4-6 short numbered steps>\n"
    "UNCLE'S WARNING: <one funny warning about what NOT to do>"
)


# ---------------------------------------------------------------- memory
def load_memory():
    if MEMORY_FILE.exists():
        try:
            return json.loads(MEMORY_FILE.read_text())
        except json.JSONDecodeError:
            return {"hated": [], "loved": [], "recipes": []}
    return {"hated": [], "loved": [], "recipes": []}


def save_memory(mem):
    MEMORY_FILE.write_text(json.dumps(mem, indent=2))


def remember_feedback(dish, liked):
    """Call after a recipe: liked=True/False. Stored locally, always."""
    mem = load_memory()
    key = "loved" if liked else "hated"
    if dish not in mem[key]:
        mem[key].append(dish)
    save_memory(mem)
    # Pinecone is a bonus, not a requirement — failure must never break the demo.
    if PINECONE_URL:
        try:
            pinecone_remember(dish, liked)
        except Exception as e:  # noqa: BLE001 - demo must survive connector hiccups
            print(f"[pinecone] skipped ({e})", flush=True)
    return mem


def pinecone_remember(dish, liked):
    """Upsert one tiny vector-free note. Pinecone connector needs an
    existing index; create it in the Pinecone console first (384-dim,
    cosine). If the connector blocks it, the local file above still works."""
    # NOTE: the Sprites Pinecone connector serves the index at
    # <gateway>/indexes/<index>/query and .../vectors/upsert in some
    # setups; the plain REST path below is the documented Pinecone
    # data-plane shape. If it 404s, check the connector page for the
    # exact path — local memory still covers the demo.
    payload = json.dumps({
        "vectors": [{
            "id": f"{'loved' if liked else 'hated'}-{abs(hash(dish)) % 10**8}",
            "values": [0.0] * 384,
            "metadata": {"dish": dish, "liked": liked},
        }],
        "namespace": "leftover-oracle",
    }).encode()
    req = urllib.request.Request(
        f"{PINECONE_URL}/indexes/{PINECONE_INDEX}/vectors/upsert",
        data=payload, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=10) as r:
        print("[pinecone] saved:", r.status, flush=True)


# ---------------------------------------------------------------- ollama
def ask_gateway(base_url, model, leftovers, hated, provider):
    """One OpenAI-compatible /v1/chat/completions call via a Sprites gateway.
    Returns recipe text, or None on any failure (caller falls back to template)."""
    hated_note = (f" NEVER suggest these dishes again, even if they fit perfectly: "
                  f"{', '.join(hated)}. If you suggest one of them, you have failed.") if hated else ""
    body = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Leftovers: {leftovers}.{hated_note}"},
        ],
        "temperature": 0.9,
        "max_tokens": 1000,
    }).encode()
    req = urllib.request.Request(
        f"{base_url}/v1/chat/completions",
        data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = json.loads(r.read())
        msg = data.get("choices", [{}])[0].get("message", {})
        content = msg.get("content")
        if not content:
            # Some :free reasoning models return content: null (reasoning only).
            # Treat that as a failed call and try the next model, never crash.
            content = msg.get("reasoning_content") or ""
        if not content or not isinstance(content, str):
            print(f"[{provider}] fell back ({model}: empty content)", flush=True)
            return None
        return content.strip()
    except (urllib.error.URLError, urllib.error.HTTPError, KeyError, IndexError, AttributeError, TypeError) as e:
        print(f"[{provider}] fell back ({model}: {e})", flush=True)
        return None


def ask_llm(leftovers, hated):
    """Try OpenRouter :free models first (no payment, proven by LeakWatch /
    Uncle Odds at Hacksgiving), then Ollama if it is configured.
    Returns recipe text, or None if every LLM route failed."""
    if OPENROUTER_URL:
        seen = []
        for m in OPENROUTER_MODELS:
            if m in seen:
                continue
            seen.append(m)
            recipe = ask_gateway(OPENROUTER_URL, m, leftovers, hated, "openrouter")
            if recipe:
                print(f"[openrouter] live with model {m}", flush=True)
                return recipe
    if OLLAMA_URL:
        return ask_gateway(OLLAMA_URL, OLLAMA_MODEL, leftovers, hated, "ollama")
    return None


def fallback_recipe(leftovers, hated=None):
    """Built-in recipe, so the demo works with zero connectors.
    v5 (2026-11-28): every variant now has its OWN full step list,
    its own warning and its own extras. Steps 1 and 4 and the warning
    used to be identical for every dish, which is why crab read like
    turkey even when the dish name changed."""
    import random
    hated = [h.lower() for h in (hated or [])]
    # Always respect the hated list saved in memory, even when the
    # caller didn't pass it in (direct fallback calls, tests, etc).
    hated = list(dict.fromkeys(hated + [h.lower() for h in load_memory().get("hated", [])]))
    items = [x.strip() for x in leftovers.split(",") if x.strip()] or ["leftovers"]
    main = items[0]
    # v6: hating a pie bans ALL pies, not just "Second-Day Pizza Pie".
    # If you hated a Pizza Pie, a Turkey Pie is still a pie.
    banned_types = set()
    for h in hated:
        for t in ("hash", "toastie", "melt", "pie", "skillet"):
            if t in h:
                banned_types.add(t)
    # v6: never serve the same format twice in a row for the same main.
    # The last dish cooked for this main is excluded, hated or not.
    last_dish = ""
    try:
        for r in reversed(load_memory().get("recipes", [])):
            if main.lower() in r.get("dish", "").lower():
                last_dish = r["dish"].lower()
                break
    except Exception:
        last_dish = ""
    def _type_of(name):
        n = name.lower()
        for t in ("hash", "toastie", "melt", "pie", "skillet"):
            if t in n:
                return t
        return 
    # (dish name, verdict, extras, [4 steps], warning)
    candidates = [
        (f"The Great {main.title()} Rescue Hash",
         "Listen, kid, in my day we didn't waste a single scrap, and neither will you.",
         "butter, salt, and bread if you've got it",
         ["Chop everything into bite-size pieces. Yes, everything. Trust your uncle.",
          f"Melt butter in a pan, fry the {main} until the edges go crispy.",
          "Fold in the rest, season it like you mean it, and press it flat.",
          "Flip it once, only once, and serve it hot on toast."],
         "Do NOT microwave this. The microwave is where good leftovers go to die."),
        (f"Uncle's Crispy {main.title()} Toastie",
         "Fine, you didn't like the hash. Toastie it is, crispy outside, soft inside, no arguments.",
         "bread, butter, and cheese if you've got it",
         [f"Butter two slices of bread, pile the {main} in the middle with the rest.",
          "Press the sandwich together so nothing falls out the sides.",
          "Grill it in the pan until both sides are golden and the cheese melts.",
          "Cut it diagonally and serve it while the cheese still stretches."],
         "Do NOT put it in the toaster. A toaster is not a grill, and your kitchen will smell like regret."),
        (f"The {main.title()} & Cranberry Melt",
         "A melt, not a hash. Totally different. Don't start.",
         "cranberry sauce, toast, and cheese if you've got it",
         [f"Warm the {main} gently in a pan so it doesn't dry out.",
          "Spoon cranberry sauce over the top, a little goes a long way.",
          "Pile it on toast, add a slice of cheese, and grill until bubbling.",
          "Serve it straight away, while the top is still bubbling."],
         "Do NOT skip the grill. A cold melt is just a sad sandwich wearing a fancy name."),
        (f"Second-Day {main.title()} Pie",
         "Pie fixes everything. Even a dish you hated. Especially that.",
         "bread or pastry, butter, and salt",
         [f"Line a dish with bread or pastry and brush it with butter.",
          f"Layer in the {main} and the rest, then season as you go.",
          "Bake at 180°C for 20 minutes, until the top is golden and the middle is hot.",
          "Rest it for 5 minutes before cutting, or it falls apart on the plate."],
         "Do NOT cut it straight out of the oven. Hot pie waits for no one, but it falls apart for everyone."),
        (f"The Midnight {main.title()} Skillet",
         "Last chance, kid. Skillet, midnight, no microwave. That's the deal.",
         "oil, salt, and an egg if you've got one",
         [f"Heat oil in a skillet until it shimmers.",
          f"Toss in the {main} and fry hard for 3 minutes.",
          "Crack an egg over it if you've got one, stir once, and season well.",
          "Eat it straight from the pan, standing up, like the uncle taught you."],
         "Do NOT wash the skillet with soap right after. Let it cool, wipe it, and thank it for its service."),
    ]
    available = [c for c in candidates
                 if c[0].lower() not in hated
                 and _type_of(c[0]) not in banned_types
                 and c[0].lower() != last_dish]
    if available:
        dish_name, verdict, needs, steps, warning = random.choice(available)
    else:
        dish_name = f"The Great {main.title()} Rescue Hash (Take Two)"
        verdict = "You hated them all, huh? Fine. Take two. Same fridge, new attitude."
        needs = "butter, salt, and a clean pan"
        steps = ["Chop the leftovers small and season them well.",
                 f"Toss the {main} in a hot pan with butter for 2 minutes.",
                 "Add the rest, stir it once, and let it catch a little colour.",
                 "Serve it in a bowl with bread on the side and no apologies."]
        warning = "Do NOT ask the Oracle for a third take. Two is the limit, kid."
    steps_text = "\n".join(f"{i + 1}. {s}" for i, s in enumerate(steps))
    return (
        f"DISH NAME: {dish_name}\n"
        f"VERDICT: {verdict}\n"
        f"YOU NEED: {leftovers}, plus {needs}.\n"
        "STEPS:\n"
        f"{steps_text}\n"
        f"UNCLE'S WARNING: {warning}"
    )


def make_recipe(leftovers):
    mem = load_memory()
    hated = mem.get("hated", [])
    hated_lower = [h.lower() for h in hated]
    # Try Ollama first. If it (or the fallback) returns a hated dish,
    # fall through to the fallback variants, which are guaranteed to
    # pick a name that is NOT hated. A hated dish must never come back.
    recipe = ask_llm(leftovers, hated)
    dish = "Untitled dish"
    if recipe:
        m = re.search(r"DISH NAME:\s*(.+)", recipe)
        if m:
            dish = m.group(1).strip()
    if not recipe or dish.lower() in hated_lower:
        recipe = fallback_recipe(leftovers, hated)
        m = re.search(r"DISH NAME:\s*(.+)", recipe)
        if m:
            dish = m.group(1).strip()
    mem["recipes"].append({"dish": dish, "leftovers": leftovers,
                           "at": datetime.now().isoformat(timespec="seconds")})
    save_memory(mem)
    save_recipe_card(dish, leftovers, recipe)
    return dish, recipe


def save_recipe_card(dish, leftovers, recipe):
    safe = re.sub(r"[^A-Za-z0-9_-]+", "-", dish).strip("-").lower() or "recipe"
    path = RECIPES_DIR / f"{safe}.md"
    path.write_text(f"# {dish}\n\nLeftovers: {leftovers}\n\n{recipe}\n")
    print(f"[saved] {path}", flush=True)
    if BOX_URL:
        try:
            upload_to_box(path)
        except Exception as e:  # noqa: BLE001
            print(f"[box] skipped ({e})", flush=True)
    return path


def upload_to_box(path):
    """Box via the Sprites gateway. Community note from Hacksgiving builders:
    Box uploads go to upload/files/content through the gateway, not
    2.0/files/content. Requires a Box connector with a folder id of 0 (root)."""
    import uuid
    boundary = uuid.uuid4().hex
    attrs = json.dumps({"name": path.name, "parent": {"id": "0"}})
    body = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"attributes\"\r\n\r\n"
        f"{attrs}\r\n--{boundary}\r\n"
        f"Content-Disposition: form-data; name=\"file\"; filename=\"{path.name}\"\r\n\r\n"
        f"{path.read_text()}\r\n--{boundary}--\r\n"
    ).encode()
    req = urllib.request.Request(
        f"{BOX_URL}/upload/files/content",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        print("[box] uploaded:", r.status, flush=True)


# ---------------------------------------------------------------- web UI
PAGE = """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>The Leftover Oracle 🦃</title>
<style>
*{box-sizing:border-box}
body{font-family:system-ui,sans-serif;margin:0;min-height:100vh;line-height:1.5;overflow-x:hidden;color:#241a2e;
background:linear-gradient(120deg,#7c3aed,#db2777,#f59e0b,#7c3aed);background-size:300% 300%;animation:bgshift 18s ease infinite}
@keyframes bgshift{0%{background-position:0% 50%}50%{background-position:100% 50%}100%{background-position:0% 50%}}
.floaters{position:fixed;inset:0;pointer-events:none;overflow:hidden;z-index:0}
.floaters span{position:absolute;font-size:34px;opacity:.55;animation:floatUp linear infinite}
@keyframes floatUp{from{transform:translateY(110vh) rotate(-12deg)}to{transform:translateY(-15vh) rotate(12deg)}}
.card{position:relative;z-index:1;max-width:640px;margin:40px auto;padding:24px;background:rgba(255,255,255,.92);border-radius:20px;box-shadow:0 20px 50px rgba(0,0,0,.25);backdrop-filter:blur(6px);transition:transform .2s ease}
.card:hover{transform:translateY(-2px)}
input,button{font-size:18px;padding:12px;border-radius:10px}input{width:100%;border:2px solid #ddd}
input:focus{outline:none;border-color:#7c3aed}
button{background:#7c3aed;color:#fff;border:0;cursor:pointer;transition:transform .15s ease,background .15s ease}
button:hover{background:#6d28d9;transform:scale(1.03)}
button:active{transform:scale(.97)}
pre{white-space:pre-wrap;background:#f3f0ff;padding:16px;border-radius:12px}
.burst{position:fixed;z-index:2;pointer-events:none;font-size:28px;animation:burstUp 1s ease-out forwards}
@keyframes burstUp{from{transform:translateY(0) scale(1);opacity:1}to{transform:translateY(-90px) scale(1.4) rotate(20deg);opacity:0}}
.hint{color:#6b5b7a;font-size:14px}
</style>
<div class="floaters" id="floaters">
<span style="left:6%;animation-duration:16s;animation-delay:-2s">🦃</span>
<span style="left:18%;animation-duration:22s;animation-delay:-8s">🥧</span>
<span style="left:32%;animation-duration:18s;animation-delay:-5s">🍗</span>
<span style="left:48%;animation-duration:24s;animation-delay:-12s">🍞</span>
<span style="left:62%;animation-duration:17s;animation-delay:-4s">🧀</span>
<span style="left:76%;animation-duration:21s;animation-delay:-10s">🦃</span>
<span style="left:88%;animation-duration:19s;animation-delay:-6s">🥧</span>
</div>
<div class="card">
<h1>🦃 The Leftover Oracle</h1>
<p>Tell your weird uncle what's left in the fridge. He'll invent a recipe and argue with you about it.</p>
<form method="post" action="/cook">
<input name="leftovers" placeholder="e.g. turkey, mashed potatoes, cranberry sauce" required>
<p><button>Ask the Oracle →</button></p></form>
{result}
<p><small>Memory: hated dishes are remembered and never suggested again. Served from a Fly.io Sprite.</small></p>
</div>
<script>
const foods=['🦃','🥧','🍗','🧀','🍞','🍕'];
document.addEventListener('mousemove',e=>{
  const x=(e.clientX/window.innerWidth-.5)*14, y=(e.clientY/window.innerHeight-.5)*14;
  document.getElementById('floaters').style.transform=`translate(${x}px,${y}px)`;
});
document.addEventListener('click',e=>{
  const b=document.createElement('span'); b.className='burst'; b.textContent=foods[Math.floor(Math.random()*foods.length)];
  b.style.left=(e.clientX-14)+'px'; b.style.top=(e.clientY-14)+'px';
  document.body.appendChild(b); setTimeout(()=>b.remove(),1000);
});
</script>
"""

class Handler(BaseHTTPRequestHandler):
    def _send(self, html):
        data = html.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._send(PAGE.replace("{result}", ""))

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        form = parse_qs(self.rfile.read(length).decode())
        if urlparse(self.path).path == "/feedback":
            import html as h
            dish = form.get("dish", [""])[0]
            liked = form.get("liked", [""])[0] == "1"
            if dish:
                remember_feedback(dish, liked)
            note = (f"<p>😋 Noted — <b>{h.escape(dish)}</b> loved. The Oracle remembers.</p>"
                    if liked else
                    f"<p>🤢 Noted — <b>{h.escape(dish)}</b> hated. It will never suggest it again.</p>")
            self._send(PAGE.replace("{result}", note + "<p>Try the same leftovers again — you'll get a different dish.</p>"))
            return
        leftovers = form.get("leftovers", [""])[0].strip()
        if not leftovers:
            self._send(PAGE.replace("{result}", "<p>Nothing in the fridge? Even the Oracle can't help with that.</p>"))
            return
        dish, recipe = make_recipe(leftovers)
        import html as h
        result = (f"<h2>{h.escape(dish)}</h2><pre>{h.escape(recipe)}</pre>"
                  f"<form method='post' action='/feedback'>"
                  f"<input type='hidden' name='dish' value='{h.escape(dish, quote=True)}'>"
                  f"<button name='liked' value='1'>😋 Loved it</button> "
                  f"<button name='liked' value='0'>🤢 Hated it — never again</button></form>")
        self._send(PAGE.replace("{result}", result))

    def log_message(self, *a):
        pass


def main():
    if "--cli" in sys.argv:
        print("🦃 Leftover Oracle (terminal mode). Type leftovers, or 'quit'.")
        while True:
            try:
                leftovers = input("\nWhat's in the fridge? ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if leftovers.lower() in ("quit", "exit", ""):
                break
            dish, recipe = make_recipe(leftovers)
            print(f"\n--- {dish} ---\n{recipe}")
            fb = input("\nLoved it? (y/n, Enter to skip) ").strip().lower()
            if fb in ("y", "n"):
                remember_feedback(dish, fb == "y")
                print("Noted. The Oracle remembers.")
        return
    port = int(os.environ.get("PORT", "8000"))
    llm = "openrouter=on" if OPENROUTER_URL else ("ollama=on" if OLLAMA_URL else "template fallback")
    print(f"🦃 Leftover Oracle on http://localhost:{port}  ({llm})", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
