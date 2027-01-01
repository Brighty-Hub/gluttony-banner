"""Opens Gluttony-Respect-Leaderboard.html in Chrome, presses Generate and saves the result as an image.
Scoring and design all live in that page, so to change either, replace the page in the repo.

Needs TORN_FACTION_KEY in the environment. Writes to boards/:
  leaderboard.jpg            this month, replaced on every run
  leaderboard-YYYY-MM.jpg    each finished month, made once and kept
  comp.txt                   top three for the main faction banner"""
import os, sys, time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from playwright.sync_api import sync_playwright

TOP = "20"            # 10, 20 or 0 for everyone
WINNER_DAYS = 2       # days into a new month that the main banner keeps showing last month's winners
HERE = Path(__file__).resolve().parent
OUT = HERE / "boards"
PAGE = (HERE / "Gluttony-Respect-Leaderboard.html").as_uri()

READY = """() => { try { return !busy && (current !== null || document.querySelector('#status .bad') !== null) } catch { return false } }"""
PICS = """() => {
  const known = JSON.parse(localStorage.getItem('gluttony:pics') || '{}');
  return [...document.querySelectorAll('#board .pic')].every(b => b.querySelector('img') || known[b.dataset.pid]);
}"""

def generate(page, key, month, arrows_from):
    """Returns (number of players, banner text). Leaves the finished card on the page."""
    page.goto(PAGE)
    page.evaluate("""([top, since]) => {
      localStorage.removeItem('gluttony:last');
      localStorage.setItem('gluttony:view', JSON.stringify(top));
      localStorage.setItem('gluttony:layout', JSON.stringify('phone'));
      localStorage.setItem('gluttony:posted', JSON.stringify(since));
    }""", [TOP, arrows_from])
    page.reload()
    page.fill("#month", month)
    page.fill("#key", key)
    page.click("#go")
    page.wait_for_function(READY, timeout=40 * 60 * 1000)
    if page.evaluate("current === null || current.problems.length > 0"):
        raise RuntimeError(page.inner_text("#status"))
    try:
        page.wait_for_function(PICS, timeout=120_000)
    except Exception:
        print("Some profile pictures didn't arrive, so those players show an initial.")
    page.wait_for_timeout(4000)      # let the last pictures and fonts settle
    print(f"{month}: {page.evaluate('current.rows.length')} players,",
          f"{page.locator('#board .pic img').count()} of {page.locator('#board .pic').count()} pictures loaded")
    return page.evaluate("current.rows.length"), page.input_value("#bannertext")

def save(page, name):
    page.locator("#card").screenshot(path=str(OUT / name), type="jpeg", quality=88)
    print("Saved", name)

def main():
    key = os.environ.get("TORN_FACTION_KEY", "").strip()
    if not key:
        sys.exit("TORN_FACTION_KEY is missing. Add it as a repository secret.")
    OUT.mkdir(exist_ok=True)
    now = datetime.now(timezone.utc)
    month = f"{now:%Y-%m}"
    last = f"{now.replace(day=1) - timedelta(days=1):%Y-%m}"
    day_ago = int(time.time()) - 86400
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page = browser.new_context(viewport={"width": 1000, "height": 1400}, device_scale_factor=2,
                                   user_agent="gluttony-leaderboard", locale="en-GB").new_page()
        final = OUT / f"leaderboard-{last}.jpg"
        winners = OUT / f"winners-{last}.txt"
        if not final.exists():
            try:
                # Arrows on a final table show the last day's movement
                month_end = int(now.replace(day=1, hour=0, minute=0, second=0, microsecond=0).timestamp())
                _, text = generate(page, key, last, month_end - 86400)
                if page.evaluate("current.final"):
                    save(page, final.name)
                    winners.write_text(text + "\n", encoding="utf-8")
            except Exception as e:
                print(f"Couldn't make {last}, will try again next run: {e}")
        players, text = generate(page, key, month, day_ago)
        save(page, "leaderboard.jpg")
        browser.close()
    if winners.exists() and (now.day <= WINNER_DAYS or not players):
        text = winners.read_text(encoding="utf-8")
    if text.strip():
        (OUT / "comp.txt").write_text(text.strip() + "\n", encoding="utf-8")
        print("Top three sent to the main banner")
    for old in OUT.glob("winners-*.txt"):
        if old != winners:
            old.unlink()

if __name__ == "__main__":
    main()
