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
BG, PANEL, STEEL = "#0b090a", "#151112", "#6f6769"
WHITE, GREY, RED, CRIMSON = "#f4f0f0", "#a59c9e", "#e0262f", "#5a0c14"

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
    """comp.txt lines: title / end / asof / 1 / 2 / 3. Lines starting with # are ignored."""
    out, path = {}, HERE / "comp.txt"
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if ":" in line and not line.lstrip().startswith("#"):
                k, v = line.split(":", 1)
                if v.strip():
                    out[k.strip().lower()] = v.strip()
    return out

def font(size, display=False):
    return ImageFont.truetype(str(HERE / ("NewRocker.ttf" if display else "BarlowCondensed.ttf")), size)

def fit(d, text, size, width, display=False):
    while size > 9 and d.textlength(text, font=font(size, display)) > width:
        size -= 1
    return font(size, display)

def chamfer(x0, y0, x1, y1, c):
    """Rectangle with cut corners, like the frames in the faction artwork."""
    return [(x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c),
            (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c)]

def fade(img, box, left, right):
    """Horizontal colour fade."""
    x0, y0, x1, y1 = box
    mask = Image.linear_gradient("L").rotate(90).resize((x1 - x0, y1 - y0))
    img.paste(Image.composite(Image.new("RGB", mask.size, right), Image.new("RGB", mask.size, left), mask), (x0, y0))

def draw(data, comp, now):
    b, members = data["basic"], data["members"]
    status = [m["last_action"]["status"] for m in members]
    active = status.count("Online") + status.count("Idle")
    places = [(n, comp[n]) for n in "123" if comp.get(n)]
    has_comp = bool(comp.get("title"))
    head = Image.open(HERE / "header.jpg").convert("RGB")
    top = head.height
    H = top + 114 + (50 + 46 * len(places) if has_comp else 0) + 16
    img = Image.new("RGB", (W, H), BG)
    img.paste(head, (0, 0))
    d = ImageDraw.Draw(img)
    d.line([(0, top), (W, top)], fill=CRIMSON, width=2)

    rank = b.get("rank") or {}
    div = {1: " I", 2: " II", 3: " III"}.get(rank.get("division"), "")
    stats = [("Respect", f"{b['respect']:,}"), ("Rank", f"{rank.get('name', 'Unranked')}{div}"),
             ("Members", f"{b['members']}/{b['capacity']}"), ("Active now", str(active)),
             ("Best chain", f"{b['best_chain']:,}")]
    gap, left = 8, 16
    cw = (W - 2 * left - gap * (len(stats) - 1)) / len(stats)
    y = top + 14
    for i, (label, value) in enumerate(stats):
        x = left + i * (cw + gap)
        d.polygon(chamfer(x, y, x + cw, y + 70, 9), fill=PANEL, outline=STEEL)
        d.line([(x + 12, y + 69), (x + cw - 12, y + 69)], fill=RED, width=2)
        d.text((x + cw / 2, y + 27), value, font=fit(d, value, 32, cw - 16), fill=WHITE, anchor="mm")
        d.text((x + cw / 2, y + 54), label, font=font(17), fill=GREY, anchor="mm")
    y += 84

    if has_comp:
        note = ""
        if comp.get("end"):
            days = (date.fromisoformat(comp["end"]) - now.date()).days
            note = "Finished" if days < 0 else "Final day" if days == 0 else f"{days} day{'s' if days != 1 else ''} left"
        d.line([(left, y), (W - left, y)], fill=CRIMSON)
        nw = d.textlength(note, font=font(24))
        tf = fit(d, comp["title"], 30, W - 2 * left - nw - 30, True)
        d.text((left + 7, y + 26), comp["title"], font=tf, fill=RED, anchor="lm")
        d.text((left + 5, y + 24), comp["title"], font=tf, fill=WHITE, anchor="lm")
        d.text((W - left - 5, y + 25), note, font=font(24), fill=RED, anchor="rm")
        y += 48
        for n, entry in places:
            name, _, score = entry.rpartition(" ")
            if not name or not any(c.isdigit() for c in score):
                name, score = entry, ""
            fade(img, (left, y, W - left, y + 42), CRIMSON, PANEL)
            d.text((left + 26, y + 20), n, font=font(30, True), fill=RED, anchor="mm")
            sw = d.textlength(score, font=font(30))
            d.text((left + 58, y + 20), name, font=fit(d, name, 28, W - 2 * left - sw - 90), fill=WHITE, anchor="lm")
            d.text((W - left - 12, y + 20), score, font=font(30), fill=WHITE, anchor="rm")
            y += 46

    foot = f"Stats updated {now.day} {now:%b, %H:%M} Torn time"
    if has_comp and comp.get("asof"):
        foot += f"   |   Standings as of {comp['asof']}"
    d.text((W / 2, H - 20), foot, font=font(16), fill=GREY, anchor="mm")

    # Cut the outer corners and add the steel frame
    mask = Image.new("L", (W, H), 0)
    edge = chamfer(0, 0, W - 1, H - 1, 16)
    ImageDraw.Draw(mask).polygon(edge, fill=255)
    d.line(edge + edge[:2], fill=STEEL, width=3)
    img.putalpha(mask)
    return img

if __name__ == "__main__":
    is_demo = "--demo" in sys.argv
    image = draw(demo() if is_demo else fetch(), read_comp(), datetime.now(timezone.utc))
    out = HERE / "site"
    out.mkdir(exist_ok=True)
    image.save(out / "banner.png", optimize=True)
    print("Wrote site/banner.png", image.size)
