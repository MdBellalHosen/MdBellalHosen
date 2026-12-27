"""Draws the activity pictures on the profile from GitHub's own numbers.

Usage: GITHUB_TOKEN=... python scripts/build_activity.py <login> <output folder>
       python scripts/build_activity.py --data saved.json <output folder>
Needs only the Python standard library. Lettering: Anek Latin (SIL OFL 1.1), stored as outlines in glyphs.json.
"""
import datetime as dt
import json
import math
import os
import pathlib
import sys
import urllib.request

HERE = pathlib.Path(__file__).parent
GLYPHS = json.loads((HERE / "glyphs.json").read_text(encoding="utf-8"))
THEMES = {
    "light": dict(ink="#0b1b33", mute="#59687f", blue="#0a5cff", line="#d1d9e0", grid="#e6eaf0", glass="#ffffff", other="#a3aebd",
                  series=["#0a5cff", "#f47230", "#00b894", "#f2a600", "#ee7fac"], bus="#d92d20",
                  cells=["#e8edf4", "#b5d0ff", "#6da3ff", "#1f6dff", "#0a3fb0"]),
    "dark": dict(ink="#e9eff8", mute="#8b9ab0", blue="#3d9bff", line="#3d444d", grid="#262d38", glass="#0d1117", other="#5d6b80",
                 series=["#3d9bff", "#e76624", "#00a888", "#d28e05", "#e24d8b"], bus="#ff6a5c",
                 cells=["#1c2533", "#143d70", "#1c62b8", "#3d9bff", "#a9d5ff"]),
}
# A language keeps its colour when the ranking changes. The five colours and their order are checked for colour blindness.
SLOTS = {"TypeScript": 0, "HTML": 1, "PHP": 2, "Python": 3, "JavaScript": 4}
STILL = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
QUERY = """query($login:String!){user(login:$login){login
  contributionsCollection{totalCommitContributions totalPullRequestContributions
    commitContributionsByRepository(maxRepositories:100){repository{name owner{login}} contributions{totalCount}}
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


def halo(t, s, x, y, size, *rest):
    """Text with a rim in the page colour, so a grid line behind it does not cut through."""
    body = text(s, x, y, size, *rest)
    return f'<g stroke="{t["glass"]}" stroke-width="{6000 / size:.0f}" stroke-linejoin="round">{body}</g>{body}'


def svg(w, h, label, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
            f'aria-label="{label}">{body}</svg>\n')


def card(w, h, t, title, size=20):
    return (f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="6" fill="none" stroke="{t["line"]}"/>'
            + text(title, 24, 40, size, t["ink"], "b"))


def calendar(user):
    return user["contributionsCollection"]["contributionCalendar"]


def numbers(user, t, small=False):
    """Four headline figures: one row on a computer, two by two on a phone."""
    c = user["contributionsCollection"]
    tiles = [("Contributions", calendar(user)["totalContributions"]), ("Commits", c["totalCommitContributions"]),
             ("Pull requests", c["totalPullRequestContributions"]), ("Public repositories", user["repositories"]["totalCount"])]
    per = 2 if small else 4
    w, h = (420, 196) if small else (860, 104)
    cw, rows = w / per, 4 // per
    ch = h / rows
    out = f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="6" fill="none" stroke="{t["line"]}"/>'
    for i, (name, n) in enumerate(tiles):
        x, y = (i % per) * cw, (i // per) * ch
        out += text(name, x + 24, y + 36, 16, t["mute"]) + text(f"{n:,}", x + 24, y + 78, 38, t["ink"], "b")
        if i % per:
            out += f'<path d="M{x:g} {y + 20:g}V{y + ch - 20:g}" stroke="{t["line"]}"/>'
    if small:
        out += f'<path d="M24 {ch:g}H{w - 24}" stroke="{t["line"]}"/>'
    return svg(w, h, "Last 12 months: " + ", ".join(f"{a} {b}" for a, b in tiles), out)


def growth(user, t, small=False):
    """Line chart: contributions adding up, day by day, over 12 months."""
    days = [d for w in calendar(user)["weeks"] for d in w["contributionDays"]]
    total, run = 0, []
    for d in days:
        total += d["contributionCount"]
        run.append(total)
    w, h = (420, 300) if small else (860, 320)
    left, right, top, foot = 58, w - 30, 76, h - 44
    step = next(k * 10 ** e for e in range(9) for k in (1, 2, 5) if max(total, 1) / (k * 10 ** e) <= 5)
    high = step * math.ceil(max(total * 1.04, 1) / step)
    px = lambda i: left + (right - left) * i / (len(days) - 1)
    py = lambda v: foot - (foot - top) * v / high
    out = card(w, h, t, "My contributions, adding up over 12 months" if not small else "Contributions, adding up")
    for v in range(0, high + 1, step):
        out += (f'<path d="M{left} {py(v):.1f}H{right}" stroke="{t["line"] if v == 0 else t["grid"]}"/>'
                + text(f"{v:,}", left - 12, py(v) + 5, 15, t["mute"], "r", "end"))
    marks = [i for i, d in enumerate(days) if d["date"].endswith("-01") and 0.02 < i / len(days) < 0.97]
    for i in marks[::2] if small else marks:
        out += text(f'{dt.date.fromisoformat(days[i]["date"]):%b}', px(i), foot + 24, 15, t["mute"], "r", "middle")
    pts = [(0, run[0])] + [(i, v) for i, v in enumerate(run) if i and (v != run[i - 1] or (i + 1 < len(run) and run[i + 1] != v))]
    pts += [(len(run) - 1, run[-1])]
    line = "M" + "L".join(f"{px(i):.1f} {py(v):.1f}" for i, v in pts)
    out += (f'<path class="wash" d="{line}V{foot}H{left}Z" fill="{t["blue"]}" opacity=".12"/>'
            f'<path class="draw" pathLength="1" d="{line}" fill="none" stroke="{t["blue"]}" stroke-width="2.5" '
            'stroke-linejoin="round" stroke-linecap="round"/>')
    best = max(range(len(days)), key=lambda i: days[i]["contributionCount"])
    day = dt.date.fromisoformat(days[best]["date"])
    ring = f'stroke="{t["glass"]}" stroke-width="2"'
    if days[best]["contributionCount"] and best < len(days) - 1:
        out += f'<circle cx="{px(best):.1f}" cy="{py(run[best]):.1f}" r="5" fill="{t["blue"]}" {ring}/>'
        if px(best) - left > 250:
            out += halo(t, f"Busiest day, {day.day} {day:%b}: {days[best]['contributionCount']}", px(best) - 14, py(run[best]) + 5, 16, t["ink"], "r", "end")
    out += (f'<circle cx="{px(len(days) - 1):.1f}" cy="{py(total):.1f}" r="5.5" fill="{t["blue"]}" {ring}/>'
            + halo(t, f"{total:,}", px(len(days) - 1) - 14, py(total) + 4, 24, t["ink"], "b", "end"))
    css = ("<style>.draw{animation:draw 1.8s ease-out backwards}.wash{animation:wash 1.8s ease-in backwards}"
           "@keyframes draw{from{stroke-dasharray:1 1;stroke-dashoffset:1}to{stroke-dasharray:1 1;stroke-dashoffset:0}}"
           "@keyframes wash{from{opacity:0}}" + STILL + "</style>")
    return svg(w, h, f"Line chart: contributions rose from 0 to {total} over 12 months. The busiest day was {day.day} {day:%B} "
                     f"with {days[best]['contributionCount']}", css + out)


def languages(user, t):
    """Pie chart: how the code in the public repositories splits by language."""
    size = {}
    for repo in user["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            size[e["node"]["name"]] = size.get(e["node"]["name"], 0) + e["size"]
    total = sum(size.values()) or 1
    top = sorted(size, key=size.get, reverse=True)[:5]
    free = [i for i in range(5) if i not in [SLOTS.get(n) for n in top]]
    parts = [(n, size[n], t["series"][SLOTS[n] if n in SLOTS else free.pop(0)]) for n in top]
    if total - sum(size[n] for n in top) > 0:
        parts.append(("Other", total - sum(size[n] for n in top), t["other"]))
    w, h, cx, cy, r = 424, 300, 122, 172, 96
    out, turn = "", 0.0
    spot = lambda f: (cx + r * math.sin(2 * math.pi * f), cy - r * math.cos(2 * math.pi * f))
    for n, v, colour in parts:
        end = turn + v / total
        (ax, ay), (bx, by) = spot(turn), spot(min(end, turn + .99999))
        out += (f'<path d="M{cx} {cy}L{ax:.2f} {ay:.2f}A{r} {r} 0 {int(end - turn > .5)} 1 {bx:.2f} {by:.2f}Z" fill="{colour}" '
                f'stroke="{t["glass"]}" stroke-width="2" stroke-linejoin="round"/>')
        turn = end
    out = (f'<defs><mask id="m" maskUnits="userSpaceOnUse" x="0" y="0" width="{w}" height="{h}"><circle class="turn" cx="{cx}" cy="{cy}" r="{r / 2 + 2}" '
           f'fill="none" stroke="#fff" stroke-width="{r + 4}" pathLength="1" transform="rotate(-90 {cx} {cy})"/></mask></defs><g mask="url(#m)">{out}</g>')
    y0 = cy - (len(parts) - 1) * 15 + 6
    for i, (n, v, colour) in enumerate(parts):
        y = y0 + i * 30
        out += (f'<circle cx="252" cy="{y - 5.5}" r="6" fill="{colour}"/>' + text(n, 268, y, 17, t["ink"])
                + text(f"{v / total:.0%}", w - 24, y, 17, t["mute"], "r", "end"))
    css = ("<style>.turn{animation:turn 1.4s ease-out backwards}@keyframes turn{from{stroke-dasharray:1 1;stroke-dashoffset:1}"
           "to{stroke-dasharray:1 1;stroke-dashoffset:0}}" + STILL + "</style>")
    return svg(w, h, "Pie chart of languages in my public repositories: " + ", ".join(f"{n} {v / total:.0%}" for n, v, _ in parts),
               css + card(w, h, t, "Languages in my code") + out)


def projects(user, t):
    """Bar chart: commits in each of the user's own repositories, last 12 months."""
    rows = [(r["repository"]["name"], r["contributions"]["totalCount"])
            for r in user["contributionsCollection"]["commitContributionsByRepository"]
            if r["repository"]["owner"]["login"] == user["login"] != r["repository"]["name"]]
    rows = sorted(rows, key=lambda r: -r[1])[:6]
    w, h, x0 = 424, 300, 194
    most = max([n for _, n in rows] or [1])
    out = card(w, h, t, "Commits by project")
    for i, (name, n) in enumerate(rows):
        y, long = 72 + i * 35, max((w - 24 - 40 - x0) * n / most, 5)
        label = name if len(name) <= 24 else name[:23] + "."
        out += (text(label, x0 - 12, y + 14, 15, t["ink"], "r", "end")
                + f'<path class="bar" style="animation-delay:{i * .08:.2f}s" d="M{x0} {y}h{long - 4:.1f}q4 0 4 4v10q0 4-4 4h-{long - 4:.1f}z" fill="{t["blue"]}"/>'
                + text(f"{n:,}", x0 + long + 8, y + 14.5, 16, t["ink"], "b"))
    out += f'<path d="M{x0} 64V{72 + len(rows) * 35 - 9}" stroke="{t["line"]}"/>'
    css = ("<style>.bar{transform-box:fill-box;transform-origin:left;animation:bar 1s ease-out backwards}"
           "@keyframes bar{from{transform:scaleX(0)}}" + STILL + "</style>")
    return svg(w, h, "Bar chart of commits by project, last 12 months: " + ", ".join(f"{a} {b}" for a, b in rows), css + out)


def split(user, t, small=False):
    """The pie and the bars in one picture: side by side, or one above the other on a phone."""
    pie, bars = languages(user, t), projects(user, t)
    w, h, x, y = (424, 610, 0, 310) if small else (860, 300, 436, 0)
    return svg(w, h, "A pie chart of languages and a bar chart of commits by project",
               pie + bars.replace("<svg ", f'<svg x="{x}" y="{y}" ', 1))


def bus_map(user, t, small=False):
    """A year of contributions as a street grid. A bus calls at every active day, in date order."""
    weeks = calendar(user)["weeks"][-26:] if small else calendar(user)["weeks"]
    total = sum(d["contributionCount"] for w in weeks for d in w["contributionDays"])
    p, x0, y0, s = 16, 12, 62, 12
    days = [(w, d["weekday"], d) for w, week in enumerate(weeks) for d in week["contributionDays"]]
    cols = len(weeks)
    width = x0 * 2 + cols * p - 4
    at = lambda c, r: (x0 + c * p + s / 2, y0 + r * p + s / 2)
    stops = [(c, r) for c, r, d in days if d["contributionCount"]]
    out = text(f"{total:,} contributions, {'last 6 months' if small else 'day by day'}", x0, 24, 20, t["ink"], "b")
    if not small:
        out += text("The bus stops at every day I contributed", width - x0, 24, 16, t["mute"], "r", "end")
    seen = None
    for c, week in enumerate(weeks):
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
    return svg(width, y0 + 7 * p + 6, f'{total} contributions day by day, with a bus calling at each active day',
               style + out + "".join(cells) + vehicle)


if __name__ == "__main__":
    if sys.argv[1] == "--data":
        user = json.loads(pathlib.Path(sys.argv[2]).read_text())
    else:
        user = fetch(sys.argv[1])
    folder = pathlib.Path(sys.argv[-1])
    folder.mkdir(parents=True, exist_ok=True)
    charts = {"numbers": numbers, "growth": growth, "split": split, "bus": bus_map}
    for name, theme in THEMES.items():
        for kind, draw in charts.items():
            (folder / f"{kind}-{name}.svg").write_text(draw(user, theme), encoding="utf-8")
            (folder / f"{kind}-phone-{name}.svg").write_text(draw(user, theme, True), encoding="utf-8")
    print("Drew", ", ".join(sorted(f.name for f in folder.glob("*.svg"))))
