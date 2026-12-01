"""Krillion: name the rarest right answer. Answer lists, matching, prompts, and rarity scoring."""
import json
import os
import re
import threading
import unicodedata

ROOT = os.path.dirname(os.path.abspath(__file__))
STATS_PATH = ""  # set by server.py
LOCK = threading.Lock()
_stats = None
METRES_PER_POINT = 15  # 7 perfect answers ≈ the Mariana Trench


def key(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"^(the|a|an)\s+", "", s.strip())
    return re.sub(r"[^a-z0-9]", "", s)


def singulars(k):
    out = {k}
    if k.endswith("ies") and len(k) > 4:
        out.add(k[:-3] + "y")
    if k.endswith("es") and len(k) > 3:
        out.add(k[:-2])
    if k.endswith("s") and len(k) > 2:
        out.add(k[:-1])
    return out


def index(answers):
    """answers: list of 'Canonical|alias|alias' strings, most familiar first -> {key: position}."""
    idx = {}
    for pos, entry in enumerate(answers):
        for alias in entry.split("|"):
            for k in singulars(key(alias)):
                idx.setdefault(k, pos)
    return idx


def match(answers, guess):
    idx = index(answers)
    for k in singulars(key(guess)):
        if k in idx:
            return idx[k]
    return None


def name(entry):
    return entry.split("|")[0]


def load_bank():
    with open(os.path.join(ROOT, "krillion_bank.json"), encoding="utf-8") as f:
        return json.load(f)


def build_prompts(bank):
    """Every prompt the bank can make: 'Name a fruit', 'Name a fruit starting with P', ..."""
    out = []
    for lst in bank.values():
        words, label = lst["words"], lst["label"]
        if len(words) >= 12:
            out.append({"prompt": f"Name {label}", "answers": words})
        groups = {}
        for w in words:
            k = key(name(w))
            if k:
                groups.setdefault(k[0], []).append(w)
        for letter, ws in sorted(groups.items()):
            if len(ws) >= 6 and letter.isalpha():
                out.append({"prompt": f"Name {label} starting with {letter.upper()}", "answers": ws})
        ends, lengths = {}, {}
        for w in words:
            k = key(name(w))
            if k and " " not in name(w):
                ends.setdefault(k[-1], []).append(w)
                lengths.setdefault(len(k), []).append(w)
        for letter, ws in sorted(ends.items()):
            if len(ws) >= 6 and letter.isalpha():
                out.append({"prompt": f"Name {label} ending in {letter.upper()}", "answers": ws})
        for n, ws in sorted(lengths.items()):
            if len(ws) >= 6:
                out.append({"prompt": f"Name {label} with exactly {n} letters", "answers": ws})
        multi = [w for w in words if " " in name(w)]
        if len(multi) >= 8:
            out.append({"prompt": f"Name {label} with more than one word in its name", "answers": multi})
    return out


def base_points(pos, total):
    return round(10 + 90 * pos / max(1, total - 1))


# ---------- daily stats (how often each answer was given, for live rarity) ----------
def _db():
    global _stats
    if _stats is None:
        try:
            with open(STATS_PATH, encoding="utf-8") as f:
                _stats = json.load(f)
        except (FileNotFoundError, ValueError):
            _stats = {}
    return _stats


def _save():
    tmp = STATS_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(_stats, f, separators=(",", ":"))
    os.replace(tmp, STATS_PATH)


def answer(date, i, prompt, guess, cid):
    """Score one answer to today's prompt i and record it. Returns what the player sees afterwards."""
    answers = prompt["answers"]
    pos = match(answers, guess) if str(guess or "").strip() else None
    with LOCK:
        db = _db()
        for d in [d for d in db if d < date and len(db) > 14]:  # keep about two weeks of stats
            db.pop(d)
        s = db.setdefault(date, {}).setdefault(str(i), {"n": 0, "c": {}, "ids": []})
        players, count = s["n"], s["c"].get(str(pos), 0) if pos is not None else 0
        if pos is None:
            pts = 0
        else:
            rarity = pos / max(1, len(answers) - 1)
            if players >= 5:  # enough players: blend in how often people actually say it
                rarity = 0.4 * rarity + 0.6 * (1 - count / players)
            pts = round(10 + 90 * rarity)
        cid = str(cid or "")[:40]
        if cid and cid not in s["ids"]:  # count each player once per prompt
            s["n"] += 1
            if pos is not None:
                s["c"][str(pos)] = s["c"].get(str(pos), 0) + 1
            if len(s["ids"]) < 20000:
                s["ids"].append(cid)
            _save()
        n = max(1, s["n"])
        if s["n"] >= 5:
            top = sorted(s["c"].items(), key=lambda kv: -kv[1])[:3]
            popular = [{"answer": name(answers[int(p)]), "pct": round(100 * c / n)} for p, c in top]
        else:
            popular = [{"answer": name(a), "pct": None} for a in answers[:3]]
        said = {int(p) for p in s["c"]}
    rare = [name(a) for j, a in reversed(list(enumerate(answers))) if j not in said and j != pos][:3]
    return {"valid": pos is not None, "answer": name(answers[pos]) if pos is not None else None, "points": pts,
            "popular": popular, "rare": rare, "total": len(answers)}
