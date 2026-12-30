"""Draws the 7DS*: Gluttony live banner. Needs TORN_KEY (a PUBLIC access key) in the environment.
   python banner.py          fetch live data and write site/banner.png
   python banner.py --demo   draw made-up data, no key needed"""
import json, os, sys, urllib.request
from datetime import date, datetime, timezone
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

FACTION_ID = 8315
HERE = Path(__file__).resolve().parent
W = 750
GOLD, CREAM, MUTED, RED = "#f0c15a", "#f7ead2", "#c2a58f", "#a3201d"

def fetch():
    key = os.environ.get("TORN_KEY", "").strip()
    if not key:
        sys.exit("TORN_KEY is missing. Add it as a repository secret (see README).")
    req = urllib.request.Request(
        f"https://api.torn.com/v2/faction/{FACTION_ID}?selections=basic,members",
        headers={"Authorization": f"ApiKey {key}", "User-Agent": "gluttony-banner"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "error" in data:
        sys.exit(f"Torn API error: {data['error']}")
    return data

def demo():
    m = [{"last_action": {"status": s}} for s in ["Online"] * 14 + ["Idle"] * 9 + ["Offline"] * 60]
    return {"basic": {"name": "7DS*: Gluttony", "respect": 1234567, "members": 83, "capacity": 100,
                      "best_chain": 2500, "rank": {"name": "Gold", "division": 2}}, "members": m}

def read_comp():
    """comp.txt lines: title / end / 1 / 2 / 3. Lines starting with # are ignored."""
    out, path = {}, HERE / "comp.txt"
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if ":" in line and not line.lstrip().startswith("#"):
                k, v = line.split(":", 1)
                if v.strip():
                    out[k.strip().lower()] = v.strip()
    return out

def font(size, weight=700):
    f = ImageFont.truetype(str(HERE / "Cinzel.ttf"), size)
    f.set_variation_by_axes([weight])
    return f

def fit(d, text, size, width, weight=700):
    while size > 9 and d.textlength(text, font=font(size, weight)) > width:
        size -= 1
    return font(size, weight)

def draw(data, comp, now):
    b, members = data["basic"], data["members"]
    status = [m["last_action"]["status"] for m in members]
    online, idle = status.count("Online"), status.count("Idle")
    has_comp = bool(comp.get("title"))
    H = 268 if has_comp else 176
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=(int(58 - 38 * t), int(12 - 4 * t), int(14 - 4 * t)))
    d.rectangle([3, 3, W - 4, H - 4], outline=RED, width=2)
    d.rectangle([8, 8, W - 9, H - 9], outline="#6b4a1e")

    d.text((W / 2, 40), b["name"], font=fit(d, b["name"], 38, W - 60, 900), fill=GOLD, anchor="mm")

    rank = b.get("rank") or {}
    div = {1: " I", 2: " II", 3: " III"}.get(rank.get("division"), "")
    stats = [("Respect", f"{b['respect']:,}"), ("Rank", f"{rank.get('name', 'Unranked')}{div}"),
             ("Members", f"{b['members']}/{b['capacity']}"), ("Active", str(online + idle)),
             ("Best chain", f"{b['best_chain']:,}")]
    col = (W - 40) / len(stats)
    for i, (label, value) in enumerate(stats):
        x = 20 + col * (i + .5)
        if i:
            d.line([(20 + col * i, 78), (20 + col * i, 134)], fill="#6b4a1e")
        d.text((x, 94), value, font=fit(d, value, 25, col - 14), fill=CREAM, anchor="mm")
        d.text((x, 124), label, font=font(14, 600), fill=MUTED, anchor="mm")

    if has_comp:
        d.rectangle([20, 146, W - 21, 236], fill="#2a0b0c", outline=RED)
        head = comp["title"]
        if comp.get("end"):
            left = (date.fromisoformat(comp["end"]) - now.date()).days
            head += ": " + ("finished" if left < 0 else "final day" if left == 0 else
                            f"{left} day{'s' if left != 1 else ''} left")
        d.text((W / 2, 168), head, font=fit(d, head, 20, W - 70), fill=GOLD, anchor="mm")
        places = [(n, comp[k]) for n, k in (("1st", "1"), ("2nd", "2"), ("3rd", "3")) if comp.get(k)]
        cw = (W - 50) / max(1, len(places))
        for i, (n, who) in enumerate(places):
            x = 25 + cw * (i + .5)
            d.text((x, 195), n, font=font(13, 600), fill=MUTED, anchor="mm")
            d.text((x, 217), who, font=fit(d, who, 18, cw - 16), fill=CREAM, anchor="mm")

    d.text((W / 2, H - 22), f"Updated {now:%d %b %H:%M} TCT", font=font(12, 600), fill=MUTED, anchor="mm")
    return img

if __name__ == "__main__":
    is_demo = "--demo" in sys.argv
    image = draw(demo() if is_demo else fetch(), read_comp(), datetime.now(timezone.utc))
    out = HERE / "site"
    out.mkdir(exist_ok=True)
    image.save(out / "banner.png", optimize=True)
    print("Wrote site/banner.png", image.size)
