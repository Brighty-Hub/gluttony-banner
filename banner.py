"""Draws the 7DS*: Gluttony live banner. Needs TORN_KEY (a PUBLIC access key) in the environment.
   python banner.py          fetch live data and write site/banner.png
   python banner.py --demo   draw made-up data, no key needed"""
import html, json, os, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

FACTION_ID = 8315
MIN_AVG_HITS = 16      # "more than 15 hits" to qualify for best average
MIN_CHAIN = 100        # ignore smaller chains in the last-five list
WEEKS = 10
HERE = Path(__file__).resolve().parent
W, LEFT = 750, 16
BG, PANEL, STEEL = "#0b090a", "#151112", "#6f6769"
WHITE, GREY, RED, CRIMSON = "#f4f0f0", "#a59c9e", "#e0262f", "#5a0c14"
UTC = timezone.utc

# ---------------------------------------------------------------- data

def api(path, **params):
    key = os.environ.get("TORN_KEY", "").strip()
    if not key:
        sys.exit("TORN_KEY is missing. Add it as a repository secret (see README).")
    url = f"https://api.torn.com/v2/{path}" + ("?" + urllib.parse.urlencode(params) if params else "")
    req = urllib.request.Request(url, headers={"Authorization": f"ApiKey {key}", "User-Agent": "gluttony-banner"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "error" in data:
        raise RuntimeError(f"Torn API error on {path}: {data['error']}")
    time.sleep(0.3)
    return data

def optional(label, fn, default):
    """One missing panel should not take the whole banner down."""
    try:
        return fn()
    except Exception as e:
        print(f"Skipped {label}: {type(e).__name__}: {e}")
        return default

def monday(ts):
    d = datetime.fromtimestamp(ts, UTC).date()
    return d - timedelta(days=d.weekday())

def midnight(d):
    return int(datetime(d.year, d.month, d.day, tzinfo=UTC).timestamp())

def get_chains(now_ts):
    start = midnight(monday(now_ts) - timedelta(weeks=WEEKS - 1))
    found, params = {}, {"limit": 100, "sort": "DESC", "from": start}
    for _ in range(10):
        page = api(f"faction/{FACTION_ID}/chains", **params)["chains"]
        new = [c for c in page if c["id"] not in found]
        found.update({c["id"]: c for c in new})
        if len(page) < 100 or not new:
            break
        params["to"] = min(c["start"] for c in page)
    return sorted((c for c in found.values() if c["end"] >= start), key=lambda c: -c["end"])

def sides(war):
    us = next(f for f in war["factions"] if f["id"] == FACTION_ID)
    them = next(f for f in war["factions"] if f["id"] != FACTION_ID)
    return us, them

def get_awards(war, chains):
    """Top performers from the war report, plus assists from the chains run during the war."""
    us, _ = sides(api(f"faction/{war['id']}/rankedwarreport")["rankedwarreport"])
    members = [m for m in us["members"] if m["attacks"] > 0]
    awards = []
    if members:
        m = max(members, key=lambda m: m["score"])
        awards.append(("Top scorer", m["name"], f"{m['score']:,.0f} score"))
        regular = [m for m in members if m["attacks"] >= MIN_AVG_HITS]
        if regular:
            m = max(regular, key=lambda m: m["score"] / m["attacks"])
            awards.append(("Best average", m["name"], f"{m['score'] / m['attacks']:.2f} per hit"))
        m = max(members, key=lambda m: m["attacks"])
        awards.append(("Most hits", m["name"], f"{m['attacks']:,} hits"))

    def assists():
        names, total = {m["id"]: m["name"] for m in us["members"]}, {}
        during = [c for c in chains if c["start"] < war["end"] and c["end"] > war["start"]]
        for c in during[:60]:
            for a in api(f"faction/{c['id']}/chainreport")["chainreport"]["attackers"]:
                total[a["id"]] = total.get(a["id"], 0) + a["attacks"]["assists"]
        total = {i: n for i, n in total.items() if n and i in names}
        if total:
            best = max(total, key=total.get)
            awards.append(("Most assists", names[best], f"{total[best]:,} assist{'s' if total[best] != 1 else ''}"))
    optional("assists", assists, None)
    return awards

def load_history():
    """Total respect at the start of each week, kept beside the published banner."""
    owner, _, repo = os.environ.get("GITHUB_REPOSITORY", "").partition("/")
    if not repo:
        return {}
    try:
        with urllib.request.urlopen(f"https://{owner.lower()}.github.io/{repo}/history.json", timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return {}
        raise   # stop here rather than overwrite good history

def weekly(chains, history, respect, now_ts):
    """Ten weeks, oldest first: (monday, respect, is_full_total)."""
    this = monday(now_ts)
    if now_ts - midnight(this) < 12 * 3600:
        history.setdefault(this.isoformat(), respect)
    oldest = (this - timedelta(weeks=WEEKS + 1)).isoformat()
    for k in [k for k in history if k < oldest]:
        del history[k]
    out = []
    for i in range(WEEKS - 1, -1, -1):
        wk = this - timedelta(weeks=i)
        a = history.get(wk.isoformat())
        z = respect if i == 0 else history.get((wk + timedelta(weeks=1)).isoformat())
        if a is not None and z is not None:
            out.append((wk, z - a, True))
        else:
            out.append((wk, sum(c["respect"] for c in chains if monday(c["end"]) == wk), False))
    return out

def fetch(now):
    ts = int(now.timestamp())
    core = api(f"faction/{FACTION_ID}", selections="basic,members")
    data = {"basic": core["basic"], "members": core["members"]}
    data["hof"] = optional("Hall of Fame", lambda: api(f"faction/{FACTION_ID}/hof")["hof"]["respect"]["rank"], None)
    current = optional("current war", lambda: api(f"faction/{FACTION_ID}/wars")["wars"]["ranked"], None)
    data["war"] = current if current and not current.get("end") else None
    wars = optional("past wars", lambda: api(f"faction/{FACTION_ID}/rankedwars")["rankedwars"], [])
    data["past"] = sorted((w for w in wars if w.get("end") and w["end"] <= ts), key=lambda w: -w["end"])[:5]
    chains = optional("chains", lambda: get_chains(ts), None)
    data["chains"] = chains or []
    data["awards"] = optional("war awards", lambda: get_awards(data["past"][0], data["chains"]), []) if data["past"] else []
    data["history"] = load_history()
    weeks = weekly(data["chains"], data["history"], core["basic"]["respect"], ts)
    data["weeks"] = weeks if chains is not None else []
    return data

def demo(now):
    ts = int(now.timestamp())
    foe = lambda n, s: {"id": 1, "name": n, "score": s, "chain": 41}
    us = lambda s: {"id": FACTION_ID, "name": "7DS*: Gluttony", "score": s, "chain": 187}
    past = [{"id": i, "start": ts - 86400 * (7 * i + 4), "end": ts - 86400 * (7 * i + 2), "target": 5000, "winner": w,
             "factions": [us(a), foe(n, b)]} for i, (w, a, n, b) in enumerate(
             [(FACTION_ID, 9214, "Sample Enemy", 4102), (FACTION_ID, 7120, "Two", 3000), (1, 4010, "Three", 8800),
              (FACTION_ID, 8123, "Four", 2400), (FACTION_ID, 6900, "Five", 1200)])]
    chains = [{"id": i, "chain": c, "respect": r, "start": ts - 86400 * d - 9000, "end": ts - 86400 * d}
              for i, (c, r, d) in enumerate([(1250, 5210.4, 2), (512, 1630.2, 3), (2500, 11893, 9), (347, 988, 11),
              (1004, 4100, 16), (1500, 6020, 24), (900, 3100, 31), (2100, 9000, 38), (700, 2200, 45), (1800, 7100, 53), (1100, 4300, 60)])]
    hist = {}
    this = monday(ts)
    if "--tracked" in sys.argv:
        hist = {(this - timedelta(weeks=k)).isoformat(): 1146677 - v for k, v in enumerate([3100, 12000, 23500, 39000])}
    live = {"start": ts + (90000 if "--matched" in sys.argv else -90000), "end": None, "target": 6000,
            "winner": None, "factions": [us(3214), foe("Another Enemy", 1980)]}
    return {"basic": {"respect": 1146677, "members": 69, "capacity": 100, "best_chain": 11928,
                      "rank": {"name": "Silver", "division": 3}}, "members": [], "hof": 1234,
            "war": live if {"--live", "--matched"} & set(sys.argv) else None, "past": past, "chains": chains,
            "awards": [("Top scorer", "SamplePlayer", "1,204 score"), ("Best average", "Another_Name", "9.87 per hit"),
                       ("Most hits", "SamplePlayer", "171 hits"), ("Most assists", "HelpfulPerson", "38 assists")],
            "history": hist, "weeks": weekly(chains, hist, 1146677, ts)}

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

# ------------------------------------------------------------- drawing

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
    x0, y0, x1, y1 = box
    mask = Image.linear_gradient("L").rotate(90).resize((x1 - x0, y1 - y0))
    img.paste(Image.composite(Image.new("RGB", mask.size, right), Image.new("RGB", mask.size, left), mask), (x0, y0))

def heading(d, y, title, note):
    d.line([(LEFT, y), (W - LEFT, y)], fill=CRIMSON)
    nf = fit(d, note, 22, 330)
    tf = fit(d, title, 30, W - 2 * LEFT - d.textlength(note, font=nf) - 30, True)
    d.text((LEFT + 7, y + 26), title, font=tf, fill=RED, anchor="lm")
    d.text((LEFT + 5, y + 24), title, font=tf, fill=WHITE, anchor="lm")
    d.text((W - LEFT - 5, y + 25), note, font=nf, fill=RED, anchor="rm")
    return y + 48

def cards(d, y, items, h=70, big=32):
    """A row of framed cards. Each item is (small text above or None, main text, small text below)."""
    gap = 8
    cw = (W - 2 * LEFT - gap * (len(items) - 1)) / len(items)
    for i, (over, main, under) in enumerate(items):
        x = LEFT + i * (cw + gap)
        mid = x + cw / 2
        d.polygon(chamfer(x, y, x + cw, y + h, 9), fill=PANEL, outline=STEEL)
        d.line([(x + 12, y + h - 1), (x + cw - 12, y + h - 1)], fill=RED, width=2)
        if over:
            d.text((mid, y + 17), over, font=font(17), fill=RED, anchor="mm")
        d.text((mid, y + (h / 2 if over else 27)), main, font=fit(d, main, big, cw - 16), fill=WHITE, anchor="mm")
        d.text((mid, y + h - 16), under, font=fit(d, under, 17, cw - 12), fill=GREY, anchor="mm")
    return y + h + 14

def when(ts, clock=True):
    t = datetime.fromtimestamp(ts, UTC)
    return f"{t.day} {t:%b, %H:%M}" if clock else f"{t.day} {t:%b}"

def short(n):
    a = abs(n)
    return f"{n / 1e6:.1f}m" if a >= 999500 else f"{n / 1e3:.0f}k" if a >= 99500 else f"{n / 1e3:.1f}k" if a >= 1000 else f"{n:.0f}"

def war_row(d, img, y, war, now_ts):
    us, them = sides(war)
    live, ahead = not war.get("end"), war["start"] > now_ts
    fade(img, (LEFT, y, W - LEFT, y + 62), CRIMSON, PANEL)
    if ahead:
        middle, lower = "VS", f"Starts {when(war['start'])} Torn time"
    elif live:
        middle = f"{us['score']:,} - {them['score']:,}"
        lower = f"Lead {abs(us['score'] - them['score']):,} of {war['target']:,}"
        if us.get("chain") or them.get("chain"):
            lower += f"   |   Chains {us.get('chain') or 0:,} - {them.get('chain') or 0:,}"
    else:
        middle = f"{us['score']:,} - {them['score']:,}"
        lower = f"{'Won' if war['winner'] == FACTION_ID else 'Lost'}, {when(war['end'], False)}"
    name = html.unescape(them["name"])
    d.text((LEFT + 14, y + 22), "Gluttony", font=font(26), fill=WHITE, anchor="lm")
    d.text((W - LEFT - 14, y + 22), name, font=fit(d, name, 26, 230), fill=WHITE, anchor="rm")
    d.text((W / 2, y + 22), middle, font=font(30), fill=WHITE, anchor="mm")
    d.text((W / 2, y + 48), lower, font=font(17), fill=GREY, anchor="mm")
    return y + 74

def draw(data, comp, now):
    b, now_ts = data["basic"], int(now.timestamp())
    head = Image.open(HERE / "header.jpg").convert("RGB")
    top = head.height
    img = Image.new("RGB", (W, 2000), BG)      # trimmed to fit at the end
    img.paste(head, (0, 0))
    d = ImageDraw.Draw(img)
    d.line([(0, top), (W, top)], fill=CRIMSON, width=2)

    rank = b.get("rank") or {}
    div = {1: " I", 2: " II", 3: " III"}.get(rank.get("division"), "")
    y = cards(d, top + 14, [
        (None, f"{b['respect']:,}", "Respect"),
        (None, f"#{data['hof']:,}" if data["hof"] else "-", "Hall of Fame"),
        (None, f"{rank.get('name', 'Unranked')}{div}", "Rank"),
        (None, f"{b['members']}/{b['capacity']}", "Members"),
        (None, f"{b['best_chain']:,}", "Best chain")])

    places = [(n, comp[n]) for n in "123" if comp.get(n)]
    if comp.get("title"):
        note = ""
        if comp.get("end"):
            days = (date.fromisoformat(comp["end"]) - now.date()).days
            note = "Finished" if days < 0 else "Final day" if days == 0 else f"{days} day{'s' if days != 1 else ''} left"
        y = heading(d, y, comp["title"], note)
        for n, entry in places:
            name, _, score = entry.rpartition(" ")
            if not name or not any(c.isdigit() for c in score):
                name, score = entry, ""
            fade(img, (LEFT, y, W - LEFT, y + 42), CRIMSON, PANEL)
            d.text((LEFT + 26, y + 20), n, font=font(30, True), fill=RED, anchor="mm")
            sw = d.textlength(score, font=font(30))
            d.text((LEFT + 58, y + 20), name, font=fit(d, name, 28, W - 2 * LEFT - sw - 90), fill=WHITE, anchor="lm")
            d.text((W - LEFT - 12, y + 20), score, font=font(30), fill=WHITE, anchor="rm")
            y += 46
        if comp.get("asof"):
            d.text((W / 2, y + 10), f"Standings as of {comp['asof']} Torn time", font=font(16), fill=GREY, anchor="mm")
            y += 20
        y += 8

    war, past = data["war"], data["past"]
    if war or past:
        form = "  ".join("W" if w["winner"] == FACTION_ID else "L" for w in reversed(past))
        title = ("Next war" if war["start"] > now_ts else "At war") if war else "Last war"
        y = heading(d, y, title, f"Recent form  {form}" if form else "")
        y = war_row(d, img, y, war or past[0], now_ts)
        if data["awards"]:
            if war:
                d.text((W / 2, y + 4), f"Last war's best, against {html.unescape(sides(past[0])[1]['name'])}",
                       font=font(18), fill=GREY, anchor="mm")
                y += 20
            y = cards(d, y, data["awards"], h=84, big=25)

    chains = [c for c in data["chains"] if c["chain"] >= MIN_CHAIN][:5]
    if chains:
        y = heading(d, y, "Latest chains", f"{MIN_CHAIN}+ hits, newest first")
        y = cards(d, y, [(when(c["end"], False), f"{c['chain']:,}", f"{c['respect']:,.0f} respect") for c in chains], h=84, big=30)

    weeks = data["weeks"]
    if weeks and any(v for _, v, _ in weeks):
        full = [t for _, _, t in weeks]
        note = "All sources" if all(full) else "Bright: all sources   Dark: chains only" if any(full) else "From chains"
        y = heading(d, y, "Weekly respect", note)
        h, base = 110, y + 134
        cw, peak = (W - 2 * LEFT) / len(weeks), max(max(v for _, v, _ in weeks), 1)
        for i, (wk, v, total) in enumerate(weeks):
            x = LEFT + i * cw
            tall = max(2, round(h * max(v, 0) / peak))
            d.rectangle([x + 9, base - tall, x + cw - 9, base], fill=RED if total else "#8a1a24")
            d.text((x + cw / 2, base - tall - 12), short(v), font=font(18), fill=WHITE, anchor="mm")
            label = "This week" if i == len(weeks) - 1 else f"{wk.day} {wk:%b}"
            d.text((x + cw / 2, base + 14), label, font=font(16), fill=GREY, anchor="mm")
        d.line([(LEFT, base), (W - LEFT, base)], fill=STEEL)
        y = base + 34

    d.text((W / 2, y + 6), f"Updated {when(now_ts)} Torn time", font=font(16), fill=GREY, anchor="mm")
    H = int(y + 28)
    img = img.crop((0, 0, W, H))

    # Cut the outer corners and add the steel frame
    mask = Image.new("L", (W, H), 0)
    edge = chamfer(0, 0, W - 1, H - 1, 16)
    ImageDraw.Draw(mask).polygon(edge, fill=255)
    ImageDraw.Draw(img).line(edge + edge[:2], fill=STEEL, width=3)
    img.putalpha(mask)
    return img

if __name__ == "__main__":
    now = datetime.now(UTC)
    data = demo(now) if "--demo" in sys.argv else fetch(now)
    out = HERE / "site"
    out.mkdir(exist_ok=True)
    draw(data, read_comp(), now).save(out / "banner.png", optimize=True)
    (out / "history.json").write_text(json.dumps(data["history"], indent=1))
    print("Wrote site/banner.png and site/history.json")
