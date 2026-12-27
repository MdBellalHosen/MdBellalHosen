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
import re
import sys
import urllib.request
from html import escape

HERE = pathlib.Path(__file__).parent
GLYPHS = json.loads((HERE / "glyphs.json").read_text(encoding="utf-8"))
THEMES = {
    "light": dict(ink="#0b1b33", mute="#59687f", blue="#0a5cff", line="#d1d9e0", grid="#e6eaf0", glass="#ffffff", other="#a3aebd",
                  series=["#0a5cff", "#f47230", "#00b894", "#f2a600", "#ee7fac"], bus="#d92d20",
                  cells=["#e8edf4", "#b5d0ff", "#6da3ff", "#1f6dff", "#0a3fb0"],
                  board=("#0b1b33", "#eef3fb", "#9fb0c8", "#ffc447", "#24395c")),
    "dark": dict(ink="#e9eff8", mute="#8b9ab0", blue="#3d9bff", line="#3d444d", grid="#262d38", glass="#0d1117", other="#5d6b80",
                 series=["#3d9bff", "#e76624", "#00a888", "#d28e05", "#e24d8b"], bus="#ff6a5c",
                 cells=["#1c2533", "#143d70", "#1c62b8", "#3d9bff", "#a9d5ff"],
                 board=("#161f2e", "#eef3fb", "#9fb0c8", "#ffc447", "#2c3a50")),
}
# A language keeps its colour when the ranking changes. The five colours and their order are checked for colour blindness.
SLOTS = {"TypeScript": 0, "HTML": 1, "PHP": 2, "Python": 3, "JavaScript": 4}
STILL = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
QUERY = """query($login:String!,$id:ID!){user(login:$login){login name createdAt
  contributionsCollection{totalCommitContributions totalPullRequestContributions
    commitContributionsByRepository(maxRepositories:100){repository{name owner{login}} contributions{totalCount}}
    contributionCalendar{totalContributions weeks{contributionDays{date weekday contributionCount contributionLevel}}}}
  repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){totalCount
    nodes{name createdAt repositoryTopics(first:20){nodes{topic{name}}} languages(first:20,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}
      defaultBranchRef{target{... on Commit{history(first:100,author:{id:$id}){nodes{message authoredDate}}}}}}}}}"""
EMAIL = "bellalm546@gmail.com"
DHAKA = dt.timezone(dt.timedelta(hours=6))
NAMES = {"prime-gallery-erp": "Prime Gallery", "exclusive-solutions-erp": "Exclusive Solutions", "German-A1": "Deutsch A1", "Ai-Agent": "Mira",
         "Allen_Ai": "ALLEN AI", "moodcam": "MoodCam", "pawverse": "PawVerse", "Attendance_System": "Attendify", "To-Do-List": "To-Do List",
         "Attendance_Sheet": "MatchPulse", "PlanBoard-Calendar-Project": "PlanBoard", "QuantumPuzzle": "Quantum Puzzle"}
HIDE = {"Pet-Management"}  # an early upload of PawVerse


def title(repo):
    """A repository's name as people read it: my own spelling, or the name with spaces."""
    words = NAMES.get(repo) or " ".join(repo.replace("-", " ").replace("_", " ").split())
    return words[:1].upper() + words[1:]


def ask(query, **variables):
    body = json.dumps({"query": query, "variables": variables}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", body, {
        "Authorization": "bearer " + os.environ["GITHUB_TOKEN"], "User-Agent": "profile-activity"})
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.load(r)
    if out.get("errors") or not out["data"]["user"]:
        sys.exit(f"GitHub returned an error: {out.get('errors')}")
    return out["data"]["user"]


def fetch(login):
    me = ask("query($login:String!){user(login:$login){id}}", login=login)
    return ask(QUERY, login=login, id=me["id"])


def history(user):
    """(repository, commit message, time in Dhaka) for my commits, newest first. This profile's own repository is left out."""
    rows = []
    for repo in user["repositories"]["nodes"]:
        branch = repo.get("defaultBranchRef")
        if branch and repo["name"] != user["login"]:
            rows += [(repo["name"], c["message"], dt.datetime.fromisoformat(c["authoredDate"].replace("Z", "+00:00")).astimezone(DHAKA))
                     for c in branch["target"]["history"]["nodes"]]
    return sorted(rows, key=lambda r: r[2], reverse=True)


def headline(message):
    """The first line of a commit message as a plain sentence, or None when it says too little to show."""
    s = message.split("\n")[0].strip()
    if re.match(r"(docs|test|chore|ci|style|build)(\([^)]*\))?!?:", s):
        return None
    s = re.sub(r"^[a-z]+(\([^)]*\))?!?:\s*", "", s)
    s = re.sub(r"\s*\((#\d+|[A-Z]+-\d+[^)]*)\)$", "", s)
    s = " ".join("".join(c for c in s if c in GLYPHS["r"]).split())
    if len(s.split()) < 3 or re.match(r"(?i)(merge|revert|initial commit|add files via upload|(update|create|delete) \S+\.\w+$|.*\breadme\b)", s):
        return None
    return s[0].upper() + s[1:]


def wide(s, size, style="r"):
    return sum(GLYPHS[style][c][0] for c in s) * size / 1000


def fit(s, size, room, style="r"):
    """Cuts at a word when the line is longer than the room."""
    s = "".join(c for c in s if c in GLYPHS[style])
    if wide(s, size, style) <= room:
        return s
    while " " in s and wide(s + "…", size, style) > room:
        s = s.rpartition(" ")[0]
    while s and wide(s + "…", size, style) > room:
        s = s[:-1]
    return s.rstrip(" ,.:;") + "…"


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


def all_days(user):
    """The last 12 months, one entry a day, oldest first."""
    return [d for w in calendar(user)["weeks"] for d in w["contributionDays"]]


def nice(day, year=False):
    day = dt.date.fromisoformat(day[:10]) if isinstance(day, str) else day
    return f"{day.day} {day:%b}" + (f" {day.year}" if year else "")


def numbers(user, t, small=False):
    """Four headline figures: one row on a computer, two by two on a phone."""
    c = user["contributionsCollection"]
    tiles = [("Commits", c["totalCommitContributions"]), ("Pull requests", c["totalPullRequestContributions"]),
             ("Public repositories", user["repositories"]["totalCount"]), ("Active days", sum(d["contributionCount"] > 0 for d in all_days(user)))]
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


def runs(days):
    """Every streak as (first index, last index)."""
    out, start = [], None
    for i, d in enumerate(days + [{"contributionCount": 0}]):
        if d["contributionCount"] and start is None:
            start = i
        if not d["contributionCount"] and start is not None:
            out.append((start, i - 1))
            start = None
    return out


def streak(user, t, small=False):
    """Total, current streak in a ring, longest streak. A day still in progress does not end the current streak."""
    days = all_days(user)
    found = runs(days)
    now = found[-1] if found and found[-1][1] >= len(days) - 2 else None
    best = max(found, key=lambda r: (r[1] - r[0], r[0])) if found else None
    size = lambda r: r[1] - r[0] + 1 if r else 0
    span = lambda r: "Starts with the next one" if not r else nice(days[r[0]]["date"]) + ("" if r[0] == r[1] else f" to {nice(days[r[1]]['date'])}")
    count = lambda n: f"{n:,} day" + ("" if n == 1 else "s")
    w, h = (420, 186) if small else (860, 204)
    col, big, mid, low = (140, 30, 14, 12.5) if small else (w / 3, 40, 18, 15)
    y = 82 if small else 88
    since = max(user["createdAt"][:10], days[0]["date"])
    out = f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="6" fill="none" stroke="{t["line"]}"/>'
    for x in (col, 2 * col):
        out += f'<path d="M{x:g} 28V{h - 28}" stroke="{t["line"]}"/>'
    for i, (value, name, note) in enumerate(((f"{calendar(user)['totalContributions']:,}", "Contributions", f"Since {nice(since, True)}"),
                                             (f"{size(now)}", "Current streak", span(now)), (f"{size(best)}", "Longest streak", span(best)))):
        x = col * (i + .5)
        out += (text(value, x, y + big * .3, big, t["ink"], "b", "middle") + text(name, x, y + (54 if small else 62), mid, t["blue"] if i == 1 else t["ink"], "b", "middle")
                + text(note, x, y + (76 if small else 88), low, t["mute"], "r", "middle"))
    x, r = col * 1.5, 34 if small else 42
    out += (f'<circle class="ring" cx="{x:g}" cy="{y}" r="{r}" pathLength="1" fill="none" stroke="{t["blue"]}" stroke-width="5" transform="rotate(-90 {x:g} {y})"/>'
            f'<circle cx="{x:g}" cy="{y - r}" r="14" fill="{t["glass"]}"/>'
            f'<path class="fire" transform="translate({x:g} {y - r + 1})" d="M0-15c1 5 8 8 8 16a8 8 0 0 1-16 0c0-3 1.500-5 3-7 .5 2 1.500 3 2.500 3C-3-7-1-11 0-15z" fill="{t["series"][1]}"/>')
    css = ("<style>.ring{animation:ring 1.6s ease-out backwards}@keyframes ring{from{stroke-dasharray:1 1;stroke-dashoffset:1}to{stroke-dasharray:1 1;stroke-dashoffset:0}}"
           ".fire{transform-box:fill-box;animation:fire 1.8s ease-in-out infinite alternate}@keyframes fire{from{opacity:.75}to{opacity:1}}" + STILL + "</style>")
    return svg(w, h, f"{calendar(user)['totalContributions']} contributions since {nice(since, True)}. Current streak {count(size(now))}. Longest streak {count(size(best))}", css + out)


def scale(most):
    """A round step and top for an axis of about five lines."""
    step = next(k * 10 ** e for e in range(9) for k in (1, 2, 5) if max(most, 1) / (k * 10 ** e) <= 5)
    return step, step * math.ceil(max(most, 1) / step)


def month(user, t, small=False):
    """Line graph: contributions on each of the last 31 days."""
    days = all_days(user)[-31:]
    counts = [d["contributionCount"] for d in days]
    w, h = (420, 300) if small else (860, 300)
    left, right, top, foot = 54, w - 28, 84, h - 46
    step, high = scale(max(counts) * 1.05)
    px = lambda i: left + (right - left) * i / (len(days) - 1)
    py = lambda v: foot - (foot - top) * v / high
    out = card(w, h, t, "My contributions, last 31 days")
    for v in range(0, high + 1, step):
        out += (f'<path d="M{left} {py(v):.1f}H{right}" stroke="{t["line"] if v == 0 else t["grid"]}"/>'
                + text(f"{v:,}", left - 12, py(v) + 5, 15, t["mute"], "r", "end"))
    for i in range(len(days) - 1, -1, -6 if small else -3):
        out += text(nice(days[i]["date"]), px(i), foot + 25, 14, t["mute"], "r", "end" if i == len(days) - 1 else "middle")
    line = "M" + "L".join(f"{px(i):.1f} {py(v):.1f}" for i, v in enumerate(counts))
    out += (f'<path class="wash" d="{line}V{foot}H{left}Z" fill="{t["blue"]}" opacity=".12"/>'
            f'<path class="draw" pathLength="1" d="{line}" fill="none" stroke="{t["blue"]}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>')
    out += "".join(f'<circle cx="{px(i):.1f}" cy="{py(v):.1f}" r="{3.5 if small else 4.5}" fill="{t["blue"]}" stroke="{t["glass"]}" stroke-width="1.5"/>' for i, v in enumerate(counts))
    peak = max(range(len(days)), key=lambda i: counts[i])
    if counts[peak]:
        out += halo(t, f"{counts[peak]} on {nice(days[peak]['date'])}", min(max(px(peak), left + 60), right - 60), py(counts[peak]) - 13, 16, t["ink"], "b", "middle")
    css = ("<style>.draw{animation:draw 1.8s ease-out backwards}.wash{animation:wash 1.8s ease-in backwards}"
           "@keyframes draw{from{stroke-dasharray:1 1;stroke-dashoffset:1}to{stroke-dasharray:1 1;stroke-dashoffset:0}}@keyframes wash{from{opacity:0}}" + STILL + "</style>")
    return svg(w, h, f"Line graph: {sum(counts)} contributions in the last 31 days, the most on {nice(days[peak]['date'])} with {counts[peak]}", css + out)


def profile(user, t, small=False):
    """Who I am on GitHub in four lines, beside my contributions month by month."""
    months = {}
    for d in all_days(user):
        months[d["date"][:7]] = months.get(d["date"][:7], 0) + d["contributionCount"]
    keys = sorted(months)[-12:]
    values = [months[k] for k in keys]
    w, h = (420, 440) if small else (860, 270)
    joined = dt.date.fromisoformat(user["createdAt"][:10])
    rows = [("M5 3v18l7-5 7 5V3z", f"{calendar(user)['totalContributions']:,} contributions in the last year"),
            ("M4 5h6l2 2h8v12H4z", f"{user['repositories']['totalCount']} public repositories"),
            ("M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 7v5l3 3", f"Joined GitHub in {joined:%B} {joined.year}"),
            ("M3 6h18v12H3zM3 6l9 7 9-7", EMAIL)]
    out = card(w, h, t, user["name"] or user["login"])
    for i, (icon, line) in enumerate(rows):
        y = 66 + i * 34
        out += (f'<path transform="translate(24 {y}) scale(.85)" d="{icon}" fill="none" stroke="{t["blue"]}" stroke-width="2.200" stroke-linejoin="round" stroke-linecap="round"/>'
                + text(line, 56, y + 15.5, 17, t["ink"]))
    left, right, top, foot = (64, w - 30, 250, h - 46) if small else (440, w - 30, 70, h - 46)
    step, high = scale(max(values) * 1.02)
    px = lambda i: left + (right - left) * i / max(len(values) - 1, 1)
    py = lambda v: foot - (foot - top) * v / high
    out += text("Contributions by month", left - (40 if small else 36), top - (18 if small else 30), 16, t["mute"])
    for v in range(0, high + 1, step):
        out += (f'<path d="M{left} {py(v):.1f}H{right}" stroke="{t["line"] if v == 0 else t["grid"]}"/>'
                + text(f"{v:,}", left - 10, py(v) + 5, 14, t["mute"], "r", "end"))
    for i in range(len(keys) - 1, -1, -2):
        out += text(f"{dt.date.fromisoformat(keys[i] + '-01'):%b}", px(i), foot + 24, 14, t["mute"], "r", "middle")
    line = "M" + "L".join(f"{px(i):.1f} {py(v):.1f}" for i, v in enumerate(values))
    out += (f'<path class="rise" d="{line}V{foot}H{left}Z" fill="{t["blue"]}" opacity=".22"/>'
            f'<path class="rise" d="{line}" fill="none" stroke="{t["blue"]}" stroke-width="2.5" stroke-linejoin="round"/>')
    best = values.index(max(values))
    out += (f'<circle cx="{px(best):.1f}" cy="{py(values[best]):.1f}" r="5" fill="{t["blue"]}" stroke="{t["glass"]}" stroke-width="2"/>'
            + halo(t, f"{values[best]:,}", px(best) - 12, py(values[best]) + 5, 18, t["ink"], "b", "end"))
    css = ("<style>.rise{transform-box:fill-box;transform-origin:bottom;animation:rise 1.2s ease-out backwards}@keyframes rise{from{transform:scaleY(0)}}" + STILL + "</style>")
    return svg(w, h, escape(f"{user['name']}: " + ", ".join(r[1] for r in rows) + ". Contributions by month: "
                            + ", ".join(f"{dt.date.fromisoformat(k + '-01'):%B} {v}" for k, v in zip(keys, values))), css + out)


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
        out += (text(fit(name, 15, x0 - 28), x0 - 12, y + 14, 15, t["ink"], "r", "end")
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


def board(user, t, small=False):
    """A departure board: the latest change in each of my projects, newest first."""
    latest = {}
    for repo, message, when in history(user):
        line = headline(message)
        if line and repo not in latest:
            latest[repo] = (line, when)
    rows = list(latest.items())[:6]
    w, step, top = (420, 74, 70) if small else (860, 46, 74)
    h = top + len(rows) * step + (6 if small else 12)
    panel, ink, mute, sign, rule = t["board"]
    out = f'<rect width="{w}" height="{h}" rx="6" fill="{panel}"/>' + text("Latest departures", 24, 42, 22, ink, "b")
    if not small:
        out += text("The last change in each project", w - 24, 42, 16, mute, "r", "end")
    for i, (repo, (line, when)) in enumerate(rows):
        y, name, day = top + i * step, title(repo), f"{when.day} {when:%b}"
        out += f'<path d="M24 {y - 6}H{w - 24}" stroke="{rule}"/><g class="row" style="animation-delay:{i * .12:.2f}s">'
        if small:
            out += (text(fit(name, 18, 280, "b"), 24, y + 22, 18, sign, "b") + text(day, w - 24, y + 22, 16, mute, "r", "end")
                    + text(fit(line, 16, w - 48), 24, y + 48, 16, ink))
        else:
            out += (text(day, 24, y + 23, 17, mute) + text(fit(name, 18, 190, "b"), 100, y + 23, 18, sign, "b")
                    + text(fit(line, 17, w - 24 - 306), 306, y + 23, 17, ink))
        out += "</g>"
    css = ("<style>.row{transform-box:fill-box;transform-origin:top;animation:flip .5s ease-out backwards}"
           "@keyframes flip{from{transform:scaleY(0)}}" + STILL + "</style>")
    return svg(w, h, escape("The last change in each project: " + ". ".join(
        f"{title(repo)}, {when.day} {when:%B}: {line}" for repo, (line, when) in rows)), css + out)


def route(user, t, small=False):
    """My projects as stops on one bus route, in the order I started them. A new repository adds a stop."""
    repos = [r for r in user["repositories"]["nodes"] if r["name"] != user["login"] and r["name"] not in HIDE
             and "hide" not in {n["topic"]["name"] for n in r["repositoryTopics"]["nodes"]}]
    repos = sorted(repos, key=lambda r: r["createdAt"])
    stops = [(title(r["name"]), dt.datetime.fromisoformat(r["createdAt"].replace("Z", "+00:00")).astimezone(DHAKA)) for r in repos]
    per, w, step, size, note, edge = (3, 420, 92, 12.5, 12, 18) if small else (5, 860, 104, 16, 14, 32)
    side = (w - 2 * edge) / per  # the line turns round in the strip at each edge
    rows = math.ceil((len(stops) + 1) / per)
    top = 96 if small else 100
    h = top + (rows - 1) * step + 70
    spot = lambda i: (edge + side * ((i % per if (i // per) % 2 == 0 else per - 1 - i % per) + .5), top + (i // per) * step)
    out = card(w, h, t, "Project route")
    if not small:
        out += text("Every new project adds a stop", w - 24, 40, 16, t["mute"], "r", "end")

    def path(a, b):
        d = "M%g %g" % spot(a)
        for i in range(a + 1, b + 1):
            (x0, y0), (x, y) = spot(i - 1), spot(i)
            if y == y0:
                d += f"L{x:g} {y:g}"
            else:  # turn round at the end of the row
                out_x = w - edge / 2 if x0 > w / 2 else edge / 2
                bend = 14 if out_x > x0 else -14
                d += (f"L{out_x - bend:g} {y0:g}Q{out_x:g} {y0:g} {out_x:g} {y0 + 14:g}V{y - 14:g}Q{out_x:g} {y:g} {out_x - bend:g} {y:g}L{x:g} {y:g}")
        return d

    last = len(stops) - 1
    if last < 0:
        return svg(w, h, "Project route", out)
    out += (f'<path d="{path(last, last + 1)}" fill="none" stroke="{t["other"]}" stroke-width="5" stroke-dasharray="1 11" stroke-linecap="round"/>'
            f'<path d="{path(0, last)}" fill="none" stroke="{t["blue"]}" stroke-width="5" stroke-linejoin="round" stroke-linecap="round"/>')
    for i, (name, when) in enumerate(stops):
        x, y = spot(i)
        out += (f'<circle cx="{x:g}" cy="{y:g}" r="8" fill="{t["blue"] if i == last else t["glass"]}" stroke="{t["blue"]}" stroke-width="4"/>'
                + halo(t, fit(name, size, side - 3, "b"), x, y + 29, size, t["ink"], "b", "middle")
                + halo(t, f"{when:%b} {when.year}", x, y + 47, note, t["mute"], "r", "middle"))
    x, y = spot(last + 1)
    out += (f'<circle cx="{x:g}" cy="{y:g}" r="8" fill="{t["glass"]}" stroke="{t["other"]}" stroke-width="3" stroke-dasharray="4 3"/>'
            + halo(t, "Next project", x, y + 29, size, t["mute"], "r", "middle"))
    seconds = max(len(stops) * 1.4, 10)
    out += (f'<g class="bus"><rect x="-15" y="-8" width="30" height="16" rx="4" fill="{t["bus"]}" stroke="{t["glass"]}" stroke-width="2"/>'
            f'<rect x="8" y="-5" width="3.5" height="10" rx="1" fill="{t["glass"]}"/><path d="M-10-4.5H4M-10 4.5H4" stroke="{t["glass"]}" stroke-width="1.8" stroke-dasharray="3 1.6"/></g>')
    css = (f'<style>.bus{{display:none}}@supports (offset-path:path("M0 0L1 1")){{.bus{{display:inline;offset-path:path("{path(0, last)}");'
           f'animation:go {seconds:g}s ease-in-out infinite alternate}}}}@keyframes go{{0%,4%{{offset-distance:0%}}94%,100%{{offset-distance:100%}}}}'
           '@media (prefers-reduced-motion:reduce){.bus{animation:none;offset-distance:100%}}</style>')
    return svg(w, h, escape("My projects in the order I started them: " + ", ".join(f"{n} ({d:%b} {d.year})" for n, d in stops)), css + out)


def clock(user, t, small=False):
    """A 24-hour dial and the days of the week: when my commits are made, in Dhaka time."""
    times = [when for _, _, when in history(user)]
    hours, days = [0] * 24, [0] * 7
    for when in times:
        hours[when.hour] += 1
        days[(when.weekday() + 1) % 7] += 1
    w, h, cx, cy = (424, 548, 212, 176) if small else (860, 300, 180, 172)
    r0, r1 = 30, 88
    say = lambda k: f"{k % 12 or 12} {'AM' if k < 12 else 'PM'}"
    names = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
    top = hours.index(max(hours))
    out = card(w, h, t, "When I code, in Dhaka time")
    spot = lambda r, a: (cx + r * math.sin(math.radians(a)), cy - r * math.cos(math.radians(a)))
    for k, n in enumerate(hours):
        a0, a1 = k * 15 + 1.6, k * 15 + 13.4
        for r, fill, cls in ((r1, t["grid"], ""), (r0 + (r1 - r0) * n / max(max(hours), 1), t["blue"], ' class="hour"')):
            if r > r0 + .5:
                (ax, ay), (bx, by), (ex, ey), (fx, fy) = spot(r0, a0), spot(r, a0), spot(r, a1), spot(r0, a1)
                out += (f'<path{cls} d="M{ax:.1f} {ay:.1f}L{bx:.1f} {by:.1f}A{r:.1f} {r:.1f} 0 0 1 {ex:.1f} {ey:.1f}'
                        f'L{fx:.1f} {fy:.1f}A{r0} {r0} 0 0 0 {ax:.1f} {ay:.1f}Z" fill="{fill}"/>')
    out += (text("Midnight", cx, cy - r1 - 10, 15, t["mute"], "r", "middle") + text("Noon", cx, cy + r1 + 21, 15, t["mute"], "r", "middle")
            + text("6 AM", cx + r1 + 10, cy + 5, 15, t["mute"]) + text("6 PM", cx - r1 - 10, cy + 5, 15, t["mute"], "r", "end"))
    x0, base, tall, gap = (28, 500, 110, 55) if small else (396, 232, 96, 62)
    out += (text(f"Busiest hour: {say(top)} to {say((top + 1) % 24)}", x0, base - tall - (68 if small else 62), 18, t["ink"], "b")
            + text(f"From {len(times):,} commits in my public projects", x0, base - tall - (44 if small else 38), 16, t["mute"]))
    for i, n in enumerate(days):
        x, high = x0 + i * gap, max(tall * n / max(max(days), 1), 3)
        out += (f'<path class="day" d="M{x} {base}v-{high - 4 if high > 4 else 0:.1f}q0-4 4-4h{gap - 26}q4 0 4 4v{high - 4 if high > 4 else 0:.1f}z" fill="{t["blue"]}"/>'
                + text(f"{n}", x + (gap - 18) / 2, base - high - 8, 15, t["ink"], "b", "middle")
                + text(names[i], x + (gap - 18) / 2, base + 22, 15, t["mute"], "r", "middle"))
    out += f'<path d="M{x0} {base}H{x0 + 6 * gap + gap - 18}" stroke="{t["line"]}"/>'
    css = (f"<style>.hour{{transform-origin:{cx}px {cy}px;animation:open 1.2s ease-out backwards}}@keyframes open{{from{{transform:scale(.3)}}}}"
           ".day{transform-box:fill-box;transform-origin:bottom;animation:up 1s ease-out backwards}@keyframes up{from{transform:scaleY(0)}}" + STILL + "</style>")
    return svg(w, h, f"When I code, in Dhaka time. The busiest hour is {say(top)} to {say((top + 1) % 24)}. Commits by day: "
                     + ", ".join(f"{a} {b}" for a, b in zip(names, days)), css + out)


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
    charts = {"numbers": numbers, "growth": growth, "split": split, "bus": bus_map, "clock": clock, "board": board,
              "streak": streak, "month": month, "profile": profile, "route": route}
    for name, theme in THEMES.items():
        for kind, draw in charts.items():
            (folder / f"{kind}-{name}.svg").write_text(draw(user, theme), encoding="utf-8")
            (folder / f"{kind}-phone-{name}.svg").write_text(draw(user, theme, True), encoding="utf-8")
    print("Drew", ", ".join(sorted(f.name for f in folder.glob("*.svg"))))
