#!/usr/bin/env python3
"""Offline checks for the Leftover Oracle. No network, no connector needed.
Run: python3 test_offline.py"""
import os
import sys
import tempfile
from pathlib import Path

# Run the app from a temp dir so the real memory.json is untouched.
tmp = Path(tempfile.mkdtemp())
os.chdir(tmp)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import app  # noqa: E402

# Point the app's memory + recipe files at the temp dir (app.BASE is the
# folder app.py lives in, not the cwd, so this override is what isolates tests).
app.MEMORY_FILE = tmp / "memory.json"
app.RECIPES_DIR = tmp / "recipes"
app.RECIPES_DIR.mkdir(exist_ok=True)

# 1. Fallback recipe works with no Ollama configured.
dish, recipe = app.make_recipe("turkey, mashed potatoes, cranberry sauce")
assert "turkey" in recipe.lower(), recipe
assert "DISH NAME" in recipe and "STEPS" in recipe, recipe
print("1. fallback recipe OK:", dish)

# 2. Hated dishes are remembered locally.
app.remember_feedback(dish, liked=False)
mem = app.load_memory()
assert dish in mem["hated"], mem
print("2. hated-memory OK:", mem["hated"])

# 3. Recipe card was saved.
cards = list((tmp / "recipes").glob("*.md"))
assert cards, "no recipe card saved"
assert "turkey" in cards[0].read_text().lower()
print("3. recipe card OK:", cards[0].name)

# 4. Ollama is off in this test (no gateway), so no network was attempted.
assert app.OLLAMA_URL == "", app.OLLAMA_URL
print("4. offline (no Ollama gateway) OK")

# 5. A hated dish must NEVER come back for the same leftovers.
dish2, recipe2 = app.make_recipe("turkey, mashed potatoes, cranberry sauce")
assert dish2 != dish, (dish, dish2)
assert dish2 not in app.load_memory()["hated"], dish2
print("5. hated dish never repeats OK:", dish, "->", dish2)

# 6. Interactive background is in the page.
assert "floatUp" in app.PAGE and "burst" in app.PAGE and "mousemove" in app.PAGE, "interactive background missing"
print("6. interactive background OK")

# 7. Tagline has no em dash and the Tip line is gone completely.
assert "—" not in app.PAGE, "em dash still in page"
assert "Tip: move your mouse" not in app.PAGE, "Tip line still in page"
assert "food floats" not in app.PAGE, "food floats hint still in page"
assert "He'll invent a recipe and argue with you about it." in app.PAGE, "tagline missing"
print("7. tagline dash + Tip line removed OK")

# 8. Template answers vary: same leftovers must produce different
# step-4s and different warnings across calls (no more identical steps).
step4s, warnings = set(), set()
for _ in range(40):
    r = app.fallback_recipe("crab")
    lines = r.splitlines()
    step4s.add(next(l for l in lines if l.startswith("4. ")))
    warnings.add(next(l for l in lines if l.startswith("UNCLE'S WARNING:")))
assert len(step4s) >= 3, step4s
assert len(warnings) >= 3, warnings
print("8. template variety OK:", len(step4s), "different step 4s,", len(warnings), "different warnings")
# 9. v6: hating a pie bans ALL pies, and the same format never repeats twice in a row.
app.remember_feedback("Second-Day Pizza Pie", liked=False)
for _ in range(20):
    r = app.fallback_recipe("turkey, mashed potatoes")
    assert "Pie" not in r.splitlines()[0], r
print("9a. hated pie bans all pies OK")
d1, _ = app.make_recipe("pizza, cheese")
d2, _ = app.make_recipe("pizza, cheese")
def _fmt(d):
    for t in ("Hash", "Toastie", "Melt", "Pie", "Skillet"):
        if t in d:
            return t
    return d
assert _fmt(d1) != _fmt(d2), (d1, d2)
print("9b. second cook is a different format OK:", d1, "->", d2)
# 10. v7: OpenRouter is :free only, and with no gateway ask_llm returns None.
assert all(m.endswith(":free") or m == "openrouter/free" for m in app.OPENROUTER_MODELS), app.OPENROUTER_MODELS
assert app.OPENROUTER_URL == "" and app.OLLAMA_URL == ""
assert app.ask_llm("turkey", []) is None
print("10. openrouter :free only + offline ask_llm OK:", app.OPENROUTER_MODELS)
# 11. v8: a :free model returning content: null must not crash — ask_gateway returns None.
import io as _io
class _Resp:
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def read(self): return b'{"choices": [{"message": {"content": null, "reasoning_content": ""}}]}'
_orig = app.urllib.request.urlopen
app.urllib.request.urlopen = lambda *a, **k: _Resp()
try:
    assert app.ask_gateway("https://example.invalid", "openrouter/free", "potato", [], "openrouter") is None
finally:
    app.urllib.request.urlopen = _orig
print("11. null-content LLM reply handled OK (no crash, falls back)")
print("ALL OFFLINE CHECKS PASSED")
