#!/usr/bin/env python3
"""
Profile card generator.

Fetches real data from GitHub, LeetCode and Codeforces and writes two animated,
dark-theme SVG cards into ./assets. No third-party servers, no dependencies.

Usage:
    python scripts/generate_cards.py          # live data (used by the GitHub Action)
    python scripts/generate_cards.py --demo   # fake data, writes to ./preview (offline test)
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from html import escape
from pathlib import Path

GH_USER = os.getenv("GH_USER", "sudheerxdev")
LC_USER = os.getenv("LC_USER", "Sudheeryadav01")
CF_USER = os.getenv("CF_USER", "Sudheer_yadav01")

DEMO = "--demo" in sys.argv
OUT = Path("preview" if DEMO else "assets")

PALETTE = ["#00E5FF", "#7C4DFF", "#FF4DA6", "#B388FF", "#64FFDA", "#FF80AB"]
CYAN, VIOLET, PINK = "#00E5FF", "#7C4DFF", "#FF4DA6"


# ───────────────────────── data fetching ─────────────────────────
def http(url, data=None, headers=None, timeout=25):
    h = {"User-Agent": "profile-cards-generator"}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch_github(user):
    h = {"Accept": "application/vnd.github+json"}
    token = os.getenv("GITHUB_TOKEN")
    if token:
        h["Authorization"] = f"Bearer {token}"
    u = http(f"https://api.github.com/users/{user}", headers=h)
    repos, page = [], 1
    while True:
        batch = http(
            f"https://api.github.com/users/{user}/repos?per_page=100&page={page}&type=owner",
            headers=h,
        )
        repos += batch
        if len(batch) < 100:
            break
        page += 1
    own = [r for r in repos if not r.get("fork")]
    langs = {}
    for r in own:
        if r.get("language"):
            langs[r["language"]] = langs.get(r["language"], 0) + 1
    return {
        "repos": u["public_repos"],
        "followers": u["followers"],
        "stars": sum(r["stargazers_count"] for r in own),
        "forks": sum(r["forks_count"] for r in own),
        "since": u["created_at"][:4],
        "langs": langs,
    }


def fetch_leetcode(user):
    q = {
        "query": "query($u:String!){matchedUser(username:$u){submitStatsGlobal{acSubmissionNum{difficulty count}}}}",
        "variables": {"u": user},
    }
    d = http(
        "https://leetcode.com/graphql",
        data=json.dumps(q).encode(),
        headers={"Content-Type": "application/json", "Referer": "https://leetcode.com"},
    )
    arr = d["data"]["matchedUser"]["submitStatsGlobal"]["acSubmissionNum"]
    m = {x["difficulty"]: x["count"] for x in arr}
    return {
        "total": m.get("All", 0),
        "easy": m.get("Easy", 0),
        "medium": m.get("Medium", 0),
        "hard": m.get("Hard", 0),
    }


def fetch_codeforces(user):
    d = http(f"https://codeforces.com/api/user.info?handles={user}")
    r = d["result"][0]
    return {
        "rating": r.get("rating"),
        "max_rating": r.get("maxRating"),
        "rank": r.get("rank"),
        "max_rank": r.get("maxRank"),
    }


def safe(fn, *a):
    try:
        return fn(*a)
    except Exception as e:  # network / API failure: keep the old card
        print(f"[warn] {fn.__name__} failed: {e}", file=sys.stderr)
        return None


# ───────────────────────── svg helpers ─────────────────────────
def shell(w, h, title, body):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{escape(title)}">
<title>{escape(title)}</title>
<defs>
  <linearGradient id="g" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="{CYAN}"/><stop offset=".5" stop-color="{VIOLET}"/><stop offset="1" stop-color="{PINK}"/>
  </linearGradient>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#0D1117"/><stop offset="1" stop-color="#161B22"/>
  </linearGradient>
</defs>
<style>
  text {{ font-family: 'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif; fill: #C9D1D9; }}
  .mono {{ font-family: 'Fira Code', 'SFMono-Regular', Consolas, monospace; }}
  .title {{ font-size: 18px; font-weight: 700; fill: #FFFFFF; }}
  .muted {{ fill: #8B949E; font-size: 12px; }}
  .big {{ font-size: 36px; font-weight: 800; }}
  .label {{ fill: #8B949E; font-size: 13px; }}
  .fade {{ animation: fade .9s ease both; }}
  .d1 {{ animation-delay: .1s; }} .d2 {{ animation-delay: .25s; }}
  .d3 {{ animation-delay: .4s; }} .d4 {{ animation-delay: .55s; }}
  @keyframes fade {{ from {{ opacity: 0; transform: translateY(8px); }} to {{ opacity: 1; transform: none; }} }}
  .grow {{ transform-box: fill-box; transform-origin: left center; animation: grow 1.3s cubic-bezier(.2,.8,.2,1) both; }}
  @keyframes grow {{ from {{ transform: scaleX(0); }} to {{ transform: scaleX(1); }} }}
  .pulse {{ animation: pulse 3s ease-in-out infinite; }}
  @keyframes pulse {{ 0%,100% {{ opacity: .45; }} 50% {{ opacity: 1; }} }}
  @media (prefers-reduced-motion: reduce) {{ .fade,.grow,.pulse {{ animation: none; }} }}
</style>
<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="14" fill="url(#bg)" stroke="#30363D"/>
<rect x="16" y="0" width="{w - 32}" height="3" rx="1.5" fill="url(#g)" class="pulse"/>
{body}
</svg>
"""


def num(n):
    return "—" if n is None else f"{n:,}"


def stamp():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


# ───────────────────────── card 1: GitHub ─────────────────────────
def github_card(d):
    W, H = 840, 270
    d = d or {"repos": None, "followers": None, "stars": None, "forks": None, "since": "—", "langs": {}}
    parts = [
        f'<g class="fade"><text x="32" y="46" class="title">GitHub Overview</text>'
        f'<text x="32" y="66" class="muted mono">@{escape(GH_USER)} · coding since {escape(str(d["since"]))}</text></g>'
    ]
    stats = [("Repositories", d["repos"]), ("Stars earned", d["stars"]), ("Forks", d["forks"]), ("Followers", d["followers"])]
    for i, (label, val) in enumerate(stats):
        x = 32 + i * 200
        parts.append(
            f'<g class="fade d{i + 1}"><text x="{x}" y="125" class="big" fill="url(#g)" style="fill:url(#g)">{num(val)}</text>'
            f'<text x="{x}" y="148" class="label">{label}</text></g>'
        )

    langs = sorted(d["langs"].items(), key=lambda kv: -kv[1])[:6]
    total = sum(c for _, c in langs) or 1
    parts.append('<text x="32" y="184" class="muted mono">TOP LANGUAGES · by repository count</text>')
    parts.append('<clipPath id="lb"><rect x="32" y="194" width="776" height="10" rx="5"/></clipPath>')
    parts.append('<rect x="32" y="194" width="776" height="10" rx="5" fill="#21262D"/>')
    seg, cx = [], 32.0
    for i, (name, c) in enumerate(langs):
        w = 776 * c / total
        seg.append(
            f'<rect x="{cx:.1f}" y="194" width="{w:.1f}" height="10" fill="{PALETTE[i % len(PALETTE)]}" '
            f'class="grow" style="animation-delay:{0.15 * i + .3:.2f}s"/>'
        )
        cx += w
    parts.append('<g clip-path="url(#lb)">' + "".join(seg) + "</g>")
    for i, (name, c) in enumerate(langs):
        col, row = i % 3, i // 3
        x, y = 32 + col * 260, 232 + row * 22
        pct = 100 * c / total
        parts.append(
            f'<g class="fade d{min(i + 1, 4)}"><circle cx="{x + 5}" cy="{y - 4}" r="5" fill="{PALETTE[i % len(PALETTE)]}"/>'
            f'<text x="{x + 16}" y="{y}" class="label">{escape(name)} <tspan class="mono" style="fill:#C9D1D9">{pct:.1f}%</tspan></text></g>'
        )
    parts.append(f'<text x="{W - 32}" y="{H - 14}" text-anchor="end" class="muted mono" style="font-size:10px">updated {stamp()}</text>')
    return shell(W, H, f"GitHub overview for {GH_USER}", "\n".join(parts))


# ───────────────────────── card 2: LeetCode + Codeforces ─────────────────────────
def coding_card(lc, cf):
    W, H = 840, 270
    lc = lc or {"total": None, "easy": 0, "medium": 0, "hard": 0}
    cf = cf or {"rating": None, "max_rating": None, "rank": None, "max_rank": None}
    parts = [
        f'<g class="fade"><text x="32" y="46" class="title">LeetCode</text>'
        f'<text x="32" y="66" class="muted mono">@{escape(LC_USER)}</text></g>',
        f'<g class="fade d1"><text x="32" y="128" class="big" style="fill:url(#g);font-size:48px">{num(lc["total"])}</text>'
        f'<text x="32" y="150" class="label">problems solved</text></g>',
    ]
    mx = max(lc["easy"], lc["medium"], lc["hard"], 1)
    rows = [("Easy", lc["easy"], CYAN), ("Medium", lc["medium"], VIOLET), ("Hard", lc["hard"], PINK)]
    for i, (name, c, col) in enumerate(rows):
        y = 182 + i * 28
        bw = 250 * c / mx
        parts.append(
            f'<g class="fade d{i + 2}"><text x="32" y="{y + 9}" class="label">{name}</text>'
            f'<rect x="100" y="{y}" width="250" height="9" rx="4.5" fill="#21262D"/>'
            f'<rect x="100" y="{y}" width="{bw:.1f}" height="9" rx="4.5" fill="{col}" class="grow" style="animation-delay:{.4 + i * .2:.1f}s"/>'
            f'<text x="372" y="{y + 9}" class="mono" style="font-size:13px;fill:#C9D1D9">{c}</text></g>'
        )
    parts.append('<line x1="430" y1="30" x2="430" y2="235" stroke="#30363D"/>')

    rating, mrating = cf["rating"], cf["max_rating"]
    rank = (cf["rank"] or "unrated").title()
    mrank = (cf["max_rank"] or "—").title()
    parts += [
        f'<g class="fade"><text x="470" y="46" class="title">Codeforces</text>'
        f'<text x="470" y="66" class="muted mono">@{escape(CF_USER)}</text></g>',
        f'<g class="fade d1"><text x="470" y="128" class="big" style="fill:url(#g);font-size:48px">{rating if rating is not None else "Unrated"}</text>'
        f'<text x="470" y="150" class="label">current rating · {escape(rank)}</text></g>',
    ]
    frac = min((rating or 0) / 3000, 1)
    parts += [
        '<g class="fade d3">'
        '<rect x="470" y="182" width="338" height="9" rx="4.5" fill="#21262D"/>'
        f'<rect x="470" y="182" width="{338 * frac:.1f}" height="9" rx="4.5" fill="url(#g)" class="grow" style="animation-delay:.6s"/>'
        '<text x="470" y="212" class="muted mono" style="font-size:11px">0</text>'
        '<text x="808" y="212" text-anchor="end" class="muted mono" style="font-size:11px">3000</text></g>',
        f'<g class="fade d4"><text x="470" y="236" class="label">Peak <tspan class="mono" style="fill:#C9D1D9">{num(mrating)}</tspan> · {escape(mrank)}</text></g>',
        f'<text x="{W - 32}" y="{H - 14}" text-anchor="end" class="muted mono" style="font-size:10px">updated {stamp()}</text>',
    ]
    return shell(W, H, f"Competitive programming stats for {LC_USER}", "\n".join(parts))


# ───────────────────────── main ─────────────────────────
def write(name, svg, live_ok):
    path = OUT / name
    if not live_ok and path.exists():
        print(f"[skip] {name}: fetch failed, keeping previous version")
        return
    path.write_text(svg, encoding="utf-8")
    print(f"[ok] wrote {path}")


def main():
    OUT.mkdir(exist_ok=True)
    if DEMO:
        gh = {"repos": 14, "followers": 23, "stars": 31, "forks": 6, "since": "2023",
              "langs": {"C++": 6, "JavaScript": 5, "HTML": 3, "Python": 2, "TypeScript": 1, "CSS": 1}}
        lc = {"total": 187, "easy": 96, "medium": 79, "hard": 12}
        cf = {"rating": 1342, "max_rating": 1389, "rank": "pupil", "max_rank": "pupil"}
    else:
        gh, lc, cf = safe(fetch_github, GH_USER), safe(fetch_leetcode, LC_USER), safe(fetch_codeforces, CF_USER)
    write("github-card.svg", github_card(gh), gh is not None)
    # coding card: refresh if at least one source worked
    write("coding-card.svg", coding_card(lc, cf), lc is not None or cf is not None)


if __name__ == "__main__":
    main()
