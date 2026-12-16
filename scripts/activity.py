"""Redraws assets/activity.svg: a red heatmap of the last 20 weeks of public commits.

Runs daily from .github/workflows/activity.yml. Uses only the Python standard library.
"""
import collections
import datetime as dt
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from xml.sax.saxutils import escape

USER = os.environ.get("PROFILE_USER", "shahfaisalpersonalacc-spec")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = sys.argv[1] if len(sys.argv) > 1 else "assets/activity.svg"
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
WEEKS = 20


def search(q, page):
    url = "https://api.github.com/search/commits?" + urllib.parse.urlencode(
        {"q": q, "per_page": 100, "page": page})
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-activity"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    for attempt in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (403, 429) and attempt < 4:
                time.sleep(20)
                continue
            raise


def month_ranges(start, end):
    d = start.replace(day=1)
    while d <= end:
        nxt = (d.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
        yield max(d, start), min(nxt - dt.timedelta(days=1), end)
        d = nxt


today = dt.datetime.now(IST).date()
end = today
start = end - dt.timedelta(days=(end.weekday() + 1) % 7 + 7 * (WEEKS - 1))

counts = collections.Counter()
for a, b in month_ranges(start - dt.timedelta(days=1), end + dt.timedelta(days=1)):
    page = 1
    while page <= 10:
        data = search(f"author:{USER} author-date:{a.isoformat()}..{b.isoformat()}", page)
        items = data.get("items", [])
        for it in items:
            when = dt.datetime.fromisoformat(it["commit"]["author"]["date"].replace("Z", "+00:00"))
            counts[when.astimezone(IST).date()] += 1
        if len(items) < 100:
            break
        page += 1
        time.sleep(2.5)
    time.sleep(2.5)

in_range = {d: c for d, c in counts.items() if start <= d <= end}
total = sum(in_range.values())
active = sum(1 for c in in_range.values() if c > 0)
best_day, best = max(in_range.items(), key=lambda x: x[1]) if in_range else (today, 0)

SHADES = ["#1a0606", "#4a0a0a", "#8f1414", "#d11f1f", "#ff3b3b"]


def level(c):
    return 0 if c == 0 else 1 if c <= 3 else 2 if c <= 9 else 3 if c <= 19 else 4


FONT = "'JetBrains Mono','Fira Code',Consolas,'Liberation Mono','DejaVu Sans Mono',monospace"
W, H = 900, 320
cell, gap = 24, 5
gx, gy = 70, 78
parts = [f'<rect width="{W}" height="{H}" rx="10" fill="#0a0a0a"/>',
         '<rect x="30" y="23" width="10" height="10" fill="#ff2d2d"/>',
         '<text x="48" y="33" fill="#f1f1f1" font-size="15" font-weight="700">activity</text>',
         '<text x="140" y="33" fill="#9a9a9a" font-size="12">git log --since="20 weeks" | heatmap</text>']
for i, lab in enumerate(["Sun", "", "Tue", "", "Thu", "", "Sat"]):
    if lab:
        parts.append(f'<text x="{gx-12}" y="{gy + i*(cell+gap) + 16}" fill="#6a6a6a" font-size="10" text-anchor="end">{lab}</text>')
d, col, last_month = start, 0, None
while d <= end:
    row = (d.weekday() + 1) % 7
    if row == 0 and d != start:
        col += 1
    if d.month != last_month and row <= 1:
        parts.append(f'<text x="{gx + col*(cell+gap)}" y="{gy-10}" fill="#9a9a9a" font-size="10">{d.strftime("%b")}</text>')
        last_month = d.month
    c = in_range.get(d, 0)
    lv = level(c)
    x, y = gx + col * (cell + gap), gy + row * (cell + gap)
    cls = ' class="lit"' if lv else ""
    parts.append(f'<rect{cls} style="animation-delay:{(col*7+row)*0.012:.2f}s" x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" fill="{SHADES[lv]}"><title>{d.isoformat()}: {c} commits</title></rect>')
    d += dt.timedelta(days=1)

sx = gx + (col + 1) * (cell + gap) + 40
stats = [(f"{total:,}", "commits"), (str(active), "active days"), (str(best), f"best day ({best_day.strftime('%b %d')})")]
for i, (num, lab) in enumerate(stats):
    y = gy + 30 + i * 62
    parts.append(f'<text x="{sx}" y="{y}" fill="#ff2d2d" font-size="26" font-weight="700">{num}</text>'
                 f'<text x="{sx}" y="{y+18}" fill="#9a9a9a" font-size="11">{escape(lab)}</text>')
ly = gy + 7 * (cell + gap) + 18
parts.append(f'<text x="{gx}" y="{ly}" fill="#6a6a6a" font-size="10">less</text>')
for i, s in enumerate(SHADES):
    parts.append(f'<rect x="{gx+34+i*16}" y="{ly-10}" width="12" height="12" rx="2" fill="{s}"/>')
parts.append(f'<text x="{gx+34+5*16+6}" y="{ly}" fill="#6a6a6a" font-size="10">more</text>')
parts.append(f'<text x="{W-30}" y="{ly}" fill="#4a4a4a" font-size="10" text-anchor="end">public repos · updated {today.strftime("%b %d, %Y")}</text>')

css = (f"text{{font-family:{FONT};}}.lit{{animation:on .5s ease-out both}}"
       "@keyframes on{from{opacity:.15}to{opacity:1}}")
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
       f'<style>{css}</style>' + "".join(parts) + "</svg>")
os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
open(OUT, "w").write(svg)
print(f"{total} commits, {active} active days, best {best_day} ({best}), window {start}..{end}")
