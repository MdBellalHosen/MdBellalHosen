"""Draws the activity pictures on the profile from GitHub's own numbers.

Usage: GITHUB_TOKEN=... python scripts/build_activity.py <login> <output folder>
       python scripts/build_activity.py --data saved.json <output folder>
Needs only the Python standard library. Lettering: Anek Latin (SIL OFL 1.1), stored as outlines in glyphs.json.
"""
import datetime as dt
import json
import os
import pathlib
import sys
import urllib.request

HERE = pathlib.Path(__file__).parent
GLYPHS = json.loads((HERE / "glyphs.json").read_text(encoding="utf-8"))
THEMES = {
    "light": dict(ink="#0b1b33", mute="#59687f", blue="#0a5cff", line="#d1d9e0", glass="#ffffff", bus="#d92d20",
                  cells=["#e8edf4", "#b5d0ff", "#6da3ff", "#1f6dff", "#0a3fb0"]),
    "dark": dict(ink="#e9eff8", mute="#8b9ab0", blue="#3d9bff", line="#3d444d", glass="#0d1117", bus="#ff6a5c",
                 cells=["#1c2533", "#143d70", "#1c62b8", "#3d9bff", "#a9d5ff"]),
}
LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
QUERY = """query($login:String!){user(login:$login){
  contributionsCollection{totalCommitContributions totalPullRequestContributions
    contributionCalendar{totalContributions weeks{contributionDays{date weekday contributionCount contributionLevel}}}}
  repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){totalCount
    nodes{name languages(first:20,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}}}"""


def fetch(login):
    body = json.dumps({"query": QUERY, "variables": {"login": login}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", body, {
        "Authorization": "bearer " + os.environ["GITHUB_TOKEN"], "User-Agent": "profile-activity"})
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.load(r)
    if out.get("errors") or not out["data"]["user"]:
        sys.exit(f"GitHub returned an error: {out.get('errors')}")
    return out["data"]["user"]


def text(s, x, y, size, fill, style="r", anchor="start"):
    g, k = GLYPHS[style], size / 1000
    width = sum(g[c][0] for c in s) * k
    x -= {"start": 0, "middle": width / 2, "end": width}[anchor]
    parts, at = [], 0
    for c in s:
        if g[c][1]:
            parts.append(f'<path transform="translate({at})" d="{g[c][1]}"/>')
        at += g[c][0]
    return f'<g fill="{fill}" transform="translate({x:.1f} {y:.1f}) scale({k:g})">{"".join(parts)}</g>'


def svg(w, h, label, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
            f'aria-label="{label}">{body}</svg>\n')


def card(w, h, t, title):
    return (f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="6" fill="none" stroke="{t["line"]}"/>'
            + text(title, 24, 42, 21, t["ink"], "b"))


def stats(user, t):
    c = user["contributionsCollection"]
    rows = [("Contributions, last 12 months", c["contributionCalendar"]["totalContributions"]),
            ("Commits", c["totalCommitContributions"]),
            ("Pull requests", c["totalPullRequestContributions"]),
            ("Public repositories", user["repositories"]["totalCount"])]
    out = card(420, 200, t, "GitHub activity")
    for i, (name, n) in enumerate(rows):
        y = 82 + i * 31
        out += text(name, 24, y, 18, t["mute"]) + text(f"{n:,}", 396, y, 21, t["ink"], "b", "end")
    return svg(420, 200, "GitHub activity: " + ", ".join(f"{a} {b}" for a, b in rows), out)


def languages(user, t):
    size, colour = {}, {}
    for repo in user["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            n = e["node"]["name"]
            size[n] = size.get(n, 0) + e["size"]
            colour[n] = e["node"]["color"] or "#8b9ab0"
    total = sum(size.values()) or 1
    top = sorted(size, key=size.get, reverse=True)[:6]
    out, x, w = card(420, 200, t, "Languages in my public repositories"), 24.0, 372
    shown = sum(size[n] for n in top)
    for n in top:
        part = size[n] / shown * w
        out += f'<rect x="{x:.1f}" y="62" width="{max(part - 2, 1):.1f}" height="12" fill="{colour[n]}"/>'
        x += part
    for i, n in enumerate(top):
        cx, y = 24 + (i % 2) * 196, 108 + (i // 2) * 31
        out += (f'<circle cx="{cx + 6}" cy="{y - 6}" r="6" fill="{colour[n]}"/>' + text(n, cx + 20, y, 18, t["ink"])
                + text(f"{size[n] / total:.0%}", cx + 176, y, 18, t["mute"], "r", "end"))
    return svg(420, 200, "Languages: " + ", ".join(f"{n} {size[n] / total:.0%}" for n in top), out)


def bus_map(user, t):
    """A year of contributions as a street grid. A bus calls at every active day, in date order."""
    cal = user["contributionsCollection"]["contributionCalendar"]
    p, x0, y0, s = 16, 12, 62, 12
    days = [(w, d["weekday"], d) for w, week in enumerate(cal["weeks"]) for d in week["contributionDays"]]
    cols = len(cal["weeks"])
    width = x0 * 2 + cols * p - 4
    at = lambda c, r: (x0 + c * p + s / 2, y0 + r * p + s / 2)
    stops = [(c, r) for c, r, d in days if d["contributionCount"]]
    out = text(f'{cal["totalContributions"]:,} contributions in the last year', x0, 24, 19, t["ink"], "b")
    out += text("The bus stops at every day I contributed", width - x0, 24, 16, t["mute"], "r", "end")
    seen = None
    for c, week in enumerate(cal["weeks"]):
        day = dt.date.fromisoformat(week["contributionDays"][0]["date"])
        if day.month != seen and day.day <= 7 and c < cols - 1:
            out += text(f"{day:%b}", x0 + c * p, 52, 14, t["mute"])
        seen = day.month
    # Drive along the row, then up or down the column, from one active day to the next.
    grid = [(-2, stops[0][1] if stops else 3)]
    for c, r in stops + [(cols + 1, stops[-1][1] if stops else 3)]:
        a, b = grid[-1]
        grid += [(i, b) for i in range(a + (1 if c > a else -1), c + (1 if c > a else -1), 1 if c > a else -1)] if c != a else []
        grid += [(c, j) for j in range(b + (1 if r > b else -1), r + (1 if r > b else -1), 1 if r > b else -1)] if r != b else []
    first = {}
    for i, q in enumerate(grid):
        first.setdefault(q, i)
    drive = 90.0  # percent of the loop spent driving; the rest refills the map
    seconds = round(max(len(grid) / 9, 12) / drive * 100, 1)
    css, cells = [], []
    for c, r, d in days:
        x, y = x0 + c * p, y0 + r * p
        level = LEVELS[d["contributionLevel"]]
        cls = ""
        if d["contributionCount"]:
            k = first[(c, r)] / (len(grid) - 1) * drive
            css.append(f'@keyframes d{c}-{r}{{0%,{k:.2f}%{{fill:{t["cells"][level]}}}{k + .4:.2f}%,95%{{fill:{t["cells"][0]}}}}}')
            cls = f' style="animation-name:d{c}-{r}" class="d"'
        cells.append(f'<rect x="{x}" y="{y}" width="{s}" height="{s}" rx="2.5" fill="{t["cells"][level]}"{cls}/>')
    path = "M" + "L".join("%g %g" % at(*q) for i, q in enumerate(grid)
                           if i in (0, len(grid) - 1) or (grid[i - 1][0] - q[0], grid[i - 1][1] - q[1]) != (q[0] - grid[i + 1][0], q[1] - grid[i + 1][1]))
    vehicle = (f'<g class="bus"><rect x="-14" y="-7.5" width="28" height="15" rx="4" fill="{t["bus"]}" stroke="{t["glass"]}" stroke-width="2"/>'
               f'<rect x="7" y="-4.5" width="3.5" height="9" rx="1" fill="{t["glass"]}"/>'
               f'<path d="M-9-4.2H3M-9 4.2H3" stroke="{t["glass"]}" stroke-width="1.8" stroke-dasharray="3 1.6"/></g>')
    style = (f'<style>.d{{animation:{seconds}s linear infinite}}.bus{{display:none}}'
             f'@supports (offset-path:path("M0 0L1 1")){{.bus{{display:inline;offset-path:path("{path}");animation:go {seconds}s linear infinite}}}}'
             f'@keyframes go{{0%{{offset-distance:0%}}{drive:g}%,100%{{offset-distance:100%}}}}{"".join(css)}'
             f'@media (prefers-reduced-motion:reduce){{.d{{animation:none}}.bus{{animation:none;offset-distance:50%}}}}</style>')
    return svg(width, y0 + 7 * p + 6, f'{cal["totalContributions"]} contributions in the last year, with a bus calling at each active day',
               style + out + "".join(cells) + vehicle)


if __name__ == "__main__":
    if sys.argv[1] == "--data":
        user = json.loads(pathlib.Path(sys.argv[2]).read_text())
    else:
        user = fetch(sys.argv[1])
    folder = pathlib.Path(sys.argv[-1])
    folder.mkdir(parents=True, exist_ok=True)
    for name, theme in THEMES.items():
        for kind, draw in (("stats", stats), ("languages", languages), ("bus", bus_map)):
            (folder / f"{kind}-{name}.svg").write_text(draw(user, theme), encoding="utf-8")
    print("Drew", ", ".join(sorted(f.name for f in folder.glob("*.svg"))))
