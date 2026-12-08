"""Build assets/activity.svg from the GitHub GraphQL API.

Left: one square per day, colored by the language of the repository I committed to most.
Right: a 24 hour wheel of when I commit (Europe/Berlin).
Top: commits, current streak, longest streak.

Run locally:  GH_TOKEN=$(gh auth token) python scripts/update_activity.py
In CI the workflow in .github/workflows/activity.yml runs it every night.

Limits (shortcuts): a commit counts for its repository's primary language, not for the files it
touched; only the default branch is read. Upgrade to per-file languages if that is not enough.
"""
import collections
import datetime as dt
import json
import math
import os
import sys
import urllib.request

try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo("Europe/Berlin")
except Exception:  # tzdata missing: fall back to UTC+1
    TZ = dt.timezone(dt.timedelta(hours=1))

LOGIN = os.environ.get("PROFILE_LOGIN", "Krinxy")
TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
OUT = os.path.join(os.path.dirname(__file__), "..", "assets", "activity.svg")

PANEL, LINE, TEXT, MUTED, CLAY, EMPTY = "#2B2A28", "#3F3D3A", "#FAF9F5", "#B0AEA5", "#D97757", "#34322f"
LANG_COLORS = {
    "Python": "#4B8BBE", "Rust": "#DEA584", "TypeScript": "#3178C6", "JavaScript": "#F1E05A",
    "C#": "#3FA33F", "C": "#A8B9CC", "C++": "#F34B7D", "HTML": "#E34C26", "CSS": "#8A6BC0",
    "TeX": "#5E8F2E", "Shell": "#89E051", "Jupyter Notebook": "#DA5B0B", "Go": "#00ADD8",
}
SERIF = "Georgia, 'Times New Roman', serif"
SANS = "'Segoe UI', system-ui, -apple-system, Arial, sans-serif"


def gql(query, variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {TOKEN}", "User-Agent": "profile-activity"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    if "errors" in data:
        sys.exit(f"GraphQL error: {data['errors']}")
    return data["data"]


def repos_and_user():
    q = """query($login:String!){user(login:$login){id repositories(first:100,ownerAffiliations:OWNER,isFork:false){
      nodes{name primaryLanguage{name}}}}}"""
    u = gql(q, {"login": LOGIN})["user"]
    return u["id"], u["repositories"]["nodes"]


def commit_times(uid, repo, since):
    q = """query($o:String!,$n:String!,$since:GitTimestamp!,$uid:ID!,$after:String){repository(owner:$o,name:$n){
      defaultBranchRef{target{... on Commit{history(first:100,since:$since,author:{id:$uid},after:$after){
      nodes{committedDate} pageInfo{hasNextPage endCursor}}}}}}}"""
    after, out = None, []
    while True:
        r = gql(q, {"o": LOGIN, "n": repo, "since": since, "uid": uid, "after": after})["repository"]
        ref = r and r["defaultBranchRef"]
        if not ref:
            return out
        h = ref["target"]["history"]
        out += [n["committedDate"] for n in h["nodes"]]
        if not h["pageInfo"]["hasNextPage"]:
            return out
        after = h["pageInfo"]["endCursor"]


def streaks():
    q = """query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{
      weeks{contributionDays{date contributionCount}}}}}}"""
    weeks = gql(q, {"login": LOGIN})["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    best = run = 0
    for d in days:
        run = run + 1 if d["contributionCount"] else 0
        best = max(best, run)
    cur = 0
    for d in reversed(days):
        if d["contributionCount"]:
            cur += 1
        elif d is not days[-1]:  # today may still be empty
            break
    return cur, best


def collect():
    today = dt.date.today()
    start = today - dt.timedelta(days=364)
    start -= dt.timedelta(days=(start.weekday() + 1) % 7)  # back to Sunday
    since = dt.datetime.combine(start, dt.time()).isoformat() + "Z"
    uid, repos = repos_and_user()
    per_day = collections.defaultdict(collections.Counter)
    hours = collections.Counter()
    for r in repos:
        lang = (r["primaryLanguage"] or {}).get("name", "Other")
        for ts in commit_times(uid, r["name"], since):
            local = dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(TZ)
            per_day[local.date().isoformat()][lang] += 1
            hours[local.hour] += 1
    return start, today, per_day, hours, streaks()


def render(start, today, per_day, hours, streak):
    cur, best = streak
    weeks = ((today - start).days // 7) + 1
    cell, gap = 10.5, 2.4
    pitch = cell + gap
    x0, y0 = 30, 122
    total = sum(sum(c.values()) for c in per_day.values())
    by_lang = collections.Counter()
    for c in per_day.values():
        by_lang.update(c)
    busiest = max(per_day.items(), key=lambda kv: sum(kv[1].values()), default=(None, collections.Counter()))
    width, height = 900, 312
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" '
         f'aria-label="{total} commits on {len(per_day)} days in the last year, colored by language, with a 24 hour commit wheel">',
         f'<rect x="0.5" y="0.5" width="{width-1}" height="{height-1}" rx="8" fill="{PANEL}" stroke="{LINE}"/>',
         f'<text x="30" y="60" font-family="{SERIF}" font-size="42" font-weight="700" fill="{TEXT}">{total}</text>',
         f'<text x="{30+len(str(total))*25+14}" y="58" font-family="{SANS}" font-size="14" fill="{MUTED}">commits on {len(per_day)} days in the last year</text>',
         f'<text x="30" y="84" font-family="{SANS}" font-size="12" fill="{MUTED}">One square per day, colored by the language of the repository I committed to most.</text>',
         f'<text x="590" y="58" font-family="{SERIF}" font-size="30" font-weight="700" fill="{CLAY}">{cur}</text><text x="590" y="76" font-family="{SANS}" font-size="12" fill="{MUTED}">day streak</text>',
         f'<text x="690" y="58" font-family="{SERIF}" font-size="30" font-weight="700" fill="{CLAY}">{best}</text><text x="690" y="76" font-family="{SANS}" font-size="12" fill="{MUTED}">longest streak</text>']
    for w in range(weeks):
        for d in range(7):
            day = start + dt.timedelta(days=w * 7 + d)
            if day > today:
                continue
            c = per_day.get(day.isoformat())
            if c:
                lang = c.most_common(1)[0][0]
                tot = sum(c.values())
                op = 0.45 if tot == 1 else 0.65 if tot <= 3 else 0.85 if tot <= 6 else 1.0
                s.append(f'<rect x="{x0+w*pitch:.1f}" y="{y0+d*pitch:.1f}" width="{cell}" height="{cell}" rx="2.2" '
                         f'fill="{LANG_COLORS.get(lang, "#8a867d")}" fill-opacity="{op}"><title>{day}: {tot} commits, mostly {lang}</title></rect>')
            else:
                s.append(f'<rect x="{x0+w*pitch:.1f}" y="{y0+d*pitch:.1f}" width="{cell}" height="{cell}" rx="2.2" fill="{EMPTY}"/>')
    last = None
    for w in range(weeks):
        m = (start + dt.timedelta(days=w * 7)).month
        if m != last:
            s.append(f'<text x="{x0+w*pitch:.1f}" y="{y0-8}" font-family="{SANS}" font-size="10" fill="{MUTED}">'
                     f'{"Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()[m-1]}</text>')
            last = m
    lx = 30
    for lang, n in by_lang.most_common(6):
        col = LANG_COLORS.get(lang, "#8a867d")
        s.append(f'<circle cx="{lx+5}" cy="246" r="4.5" fill="{col}"/><text x="{lx+15}" y="250" font-family="{SANS}" font-size="12" fill="{TEXT}">'
                 f'{lang} <tspan fill="{MUTED}">{n}</tspan></text>')
        lx += 36 + len(lang) * 7 + len(str(n)) * 7
    if busiest[0]:
        s.append(f'<text x="30" y="282" font-family="{SANS}" font-size="12" fill="{MUTED}">Busiest day: {busiest[0]}, '
                 f'{sum(busiest[1].values())} commits, mostly {busiest[1].most_common(1)[0][0]}.</text>')
    # 24 hour wheel, vertically centered on the heatmap
    cx, cy, r0, rmax = 808, y0 + 3.5 * pitch + 2, 28, 66
    peak = max(hours.values(), default=1)
    s.append(f'<circle cx="{cx}" cy="{cy}" r="{r0}" fill="none" stroke="{LINE}"/><circle cx="{cx}" cy="{cy}" r="{(r0+rmax)/2:.0f}" fill="none" stroke="{LINE}" stroke-dasharray="2 4"/><circle cx="{cx}" cy="{cy}" r="{rmax}" fill="none" stroke="{LINE}"/>')
    for h in range(24):
        n = hours.get(h, 0)
        a0, a1 = math.radians(h * 15 - 90 + 1), math.radians(h * 15 - 90 + 14)
        rr = r0 + (rmax - r0) * (n / peak if peak else 0)
        if n:
            s.append(f'<path d="M{cx+r0*math.cos(a0):.1f} {cy+r0*math.sin(a0):.1f} L{cx+rr*math.cos(a0):.1f} {cy+rr*math.sin(a0):.1f} '
                     f'A{rr:.1f} {rr:.1f} 0 0 1 {cx+rr*math.cos(a1):.1f} {cy+rr*math.sin(a1):.1f} L{cx+r0*math.cos(a1):.1f} {cy+r0*math.sin(a1):.1f} '
                     f'A{r0} {r0} 0 0 0 {cx+r0*math.cos(a0):.1f} {cy+r0*math.sin(a0):.1f} Z" fill="{CLAY}" fill-opacity="{0.35+0.65*n/peak:.2f}"><title>{h:02d}:00, {n} commits</title></path>')
    for h in (0, 6, 12, 18):
        a = math.radians(h * 15 - 90)
        s.append(f'<text x="{cx+(rmax+13)*math.cos(a):.1f}" y="{cy+(rmax+13)*math.sin(a)+3.5:.1f}" text-anchor="middle" font-family="{SANS}" font-size="10" fill="{MUTED}">{h:02d}</text>')
    if hours:
        ph = max(hours, key=hours.get)
        s.append(f'<text x="{cx}" y="{cy-3}" text-anchor="middle" font-family="{SANS}" font-size="9" fill="{MUTED}">peak</text>'
                 f'<text x="{cx}" y="{cy+13}" text-anchor="middle" font-family="{SERIF}" font-size="15" font-weight="700" fill="{TEXT}">{ph:02d}:00</text>')
    s.append(f'<text x="{cx}" y="{cy+rmax+34}" text-anchor="middle" font-family="{SANS}" font-size="11" fill="{MUTED}">commits by hour (Europe/Berlin)</text>')
    s.append(f'<text x="{width-30}" y="300" text-anchor="end" font-family="{SANS}" font-size="10" fill="{MUTED}">updated {today.isoformat()}</text>')
    s.append("</svg>")
    return "\n".join(s)


if __name__ == "__main__":
    if not TOKEN:
        sys.exit("Set GH_TOKEN (or GITHUB_TOKEN).")
    start, today, per_day, hours, streak = collect()
    svg = render(start, today, per_day, hours, streak)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf8") as f:
        f.write(svg)
    print(f"wrote {os.path.abspath(OUT)}: {sum(sum(c.values()) for c in per_day.values())} commits on {len(per_day)} days, streaks {streak}")
