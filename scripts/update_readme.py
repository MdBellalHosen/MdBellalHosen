"""Keeps the project table and the logo rows in README.md in step with the public repositories.

Usage: GITHUB_TOKEN=... python scripts/update_readme.py <login>
       python scripts/update_readme.py --data saved.json
Only the parts between the <!-- auto:... --> marks change. Everything else in README.md is yours to edit.

A new public repository joins the table once it has a description. Give a repository the topic "hide" to leave it out.
"""
import datetime as dt
import json
import pathlib
import re
import sys
from html import escape
from urllib.parse import quote

from build_activity import HIDE, NAMES, ask, title

HERE = pathlib.Path(__file__).parent
README = HERE.parent / "README.md"
FEATURED = {"BusKothay", "MoneRakho", "prime-gallery-erp", "exclusive-solutions-erp", "German-A1", "Ai-Agent"}  # these have picture cards
PRACTICE = {"Cyber-Arena-Game", "Watch", "QuantumPuzzle"}  # first exercises: on the route map, not in the table
WORDS = {  # my own wording; any other repository uses its GitHub description
    "Allen_Ai": "Voice control for an Android phone, in Flutter, Kotlin and FastAPI",
    "moodcam": "Reads facial expressions in the browser, and the video never leaves your device",
    "pawverse": "Pet care and marketplace platform, a course project at East West University",
    "Attendance_System": "Attendance for admins, teachers and students, with QR codes",
    "To-Do-List": "Tasks with priorities and due dates, in a single HTML file",
    "Attendance_Sheet": "Monthly attendance tracker with CSV export",
    "Portfolio": "My portfolio and resume, with a 3D opening scene",
}
LOGO = {"TypeScript": "ts", "JavaScript": "js", "HTML": "html", "CSS": "css", "Python": "py", "PHP": "php", "Dart": "dart", "Kotlin": "kotlin",
        "Java": "java", "Go": "go", "Rust": "rust", "C": "c", "C++": "cpp", "C#": "cs", "Ruby": "ruby", "Swift": "swift", "Vue": "vue",
        "Svelte": "svelte", "Astro": "astro", "SCSS": "sass", "Shell": "bash", "PowerShell": "powershell"}
LOGOS = {"pawverse": "php", "Allen_Ai": "flutter", "Portfolio": "threejs"}
MANIFESTS = ("package.json", "requirements.txt", "requirements-dev.txt", "pyproject.toml", "pubspec.yaml", "composer.json")
QUERY = """query($login:String!){user(login:$login){login repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){
  nodes{name description homepageUrl createdAt isArchived primaryLanguage{name} languages(first:20){nodes{name}}
    repositoryTopics(first:20){nodes{topic{name}}}
    object(expression:"HEAD:"){... on Tree{entries{name object{... on Tree{entries{name}}}}}}}}}}"""


def files(repo):
    """Paths in the top folder and one folder down."""
    out = []
    for e in ((repo.get("object") or {}).get("entries") or []):
        out.append(e["name"])
        out += [f'{e["name"]}/{s["name"]}' for s in ((e.get("object") or {}).get("entries") or [])]
    return out


def fetch(login):
    user = ask(QUERY, login=login)
    wanted = [(i, p) for i, r in enumerate(user["repositories"]["nodes"]) for p in files(r) if p.split("/")[-1] in MANIFESTS][:80]
    if wanted:
        parts = [f'm{n}:repository(name:{json.dumps(user["repositories"]["nodes"][i]["name"])})'
                 f'{{object(expression:{json.dumps("HEAD:" + p)}){{... on Blob{{text}}}}}}' for n, (i, p) in enumerate(wanted)]
        found = ask("query($login:String!){user(login:$login){" + " ".join(parts) + "}}", login=login)
        for n, (i, p) in enumerate(wanted):
            text = ((found.get(f"m{n}") or {}).get("object") or {}).get("text")
            user["repositories"]["nodes"][i].setdefault("manifests", {})[p] = text or ""
    return user


def packages(path, text):
    """Package names listed in a manifest."""
    name = path.split("/")[-1]
    if name in ("package.json", "composer.json"):
        try:
            d = json.loads(text)
        except ValueError:
            return set()
        return {k for part in ("dependencies", "devDependencies", "require", "require-dev") for k in (d.get(part) or {})}
    if name == "pubspec.yaml":
        return set(re.findall(r"(?m)^  ([a-z0-9_]+):", text))
    if name == "pyproject.toml":
        return set(re.findall(r'"([A-Za-z0-9_.-]+)\s*(?:\[[^\]]*\])?\s*[<>=~!]', text))
    return set(re.findall(r"(?m)^([A-Za-z0-9_.-]+)", text))


def evidence(user):
    """Everything the public repositories use, as lang:, topic:, dep: and file: words."""
    seen = set()
    for r in user["repositories"]["nodes"]:
        if hidden(user, r):
            continue
        seen |= {"lang:" + n["name"].lower() for n in r["languages"]["nodes"]}
        seen |= {"topic:" + n["topic"]["name"].lower() for n in r["repositoryTopics"]["nodes"]}
        seen |= {"file:" + p.split("/")[-1].lower() for p in files(r)}
        for path, text in r.get("manifests", {}).items():
            seen |= {"dep:" + d.lower() for d in packages(path, text)}
    return seen


def hidden(user, repo):
    return repo["name"] == user["login"] or repo["name"] in HIDE or "hide" in {n["topic"]["name"] for n in repo["repositoryTopics"]["nodes"]}


def tiles(names, codes, line):
    base = f"https://skillicons.dev/icons?i={'%2C'.join(codes)}&theme="  # GitHub cuts a srcset address at a plain comma
    return (f'<p align="center"><picture><source media="(max-width: 640px) and (prefers-color-scheme: dark)" srcset="{base}dark&perline=6">'
            f'<source media="(max-width: 640px)" srcset="{base}light&perline=6"><source media="(prefers-color-scheme: dark)" srcset="{base}dark&perline={line}">'
            f'<img src="{base}light&perline={line}" alt="{escape(", ".join(names))}"></picture></p>')


def badge(tool):
    logo, colour = tool["badge"]
    words = quote(tool["name"].replace("-", "--").replace("_", "__").replace(" ", "_"), safe="")
    mark = f"&logo={logo}&logoColor={colour}" if logo else ""
    return f'<img src="https://img.shields.io/badge/{words}-242938?style=for-the-badge{mark}" height="28" alt="{escape(tool["name"])}">'


def logos(tools, seen):
    """One block per group: a row of logo tiles, then a row of labelled badges."""
    out = {}
    for t in tools:
        if t.get("always") or seen & {w.lower() for w in t.get("find", [])}:
            out.setdefault(t["group"], []).append(t)
    blocks = {}
    for group, items in out.items():
        first, second = [t for t in items if "tile" in t], [t for t in items if "badge" in t]
        rows = [tiles([t["name"] for t in first], [t["tile"] for t in first], 10)] if first else []
        if second:
            rows.append('<p align="center">' + "\n".join(badge(t) for t in second) + "</p>")
        blocks[group] = "\n".join(rows)
    return blocks


def table(user, today):
    """Every public project that has no picture card, newest first."""
    rows = []
    for r in sorted(user["repositories"]["nodes"], key=lambda r: r["createdAt"], reverse=True):
        text = WORDS.get(r["name"]) or (r["description"] or "").strip()
        if hidden(user, r) or r["name"] in FEATURED | PRACTICE or r["isArchived"] or not text:
            continue
        logo = LOGOS.get(r["name"]) or LOGO.get((r["primaryLanguage"] or {}).get("name"), "github")
        new = " 🆕" if (today - dt.date.fromisoformat(r["createdAt"][:10])).days <= 30 else ""
        home = (r["homepageUrl"] or "").strip()
        live = f' <a href="{escape(home)}">Open it</a>' if re.match(r"https?://[^\s\"<>]+$", home) else ""
        base = f"https://skillicons.dev/icons?i={logo}&theme="
        rows.append(f'  <tr>\n    <td width="62"><picture><source media="(prefers-color-scheme: dark)" srcset="{base}dark"><img src="{base}light" width="36" alt="{logo}"></picture></td>\n'
                    f'    <td><a href="https://github.com/{user["login"]}/{r["name"]}"><b>{escape(title(r["name"]))}</b></a>{new}</td>\n'
                    f'    <td>{escape(text.rstrip("."), quote=False)}.{live}</td>\n  </tr>')
    return "<table>\n" + "\n".join(rows) + "\n</table>"


def put(readme, name, body):
    start, end = f"<!-- auto:{name} -->", f"<!-- /auto:{name} -->"
    if readme.count(start) != 1 or readme.count(end) != 1:
        print(f"README.md has no {start} part, so it was left out")
        return readme
    head, rest = readme.split(start)
    return f"{head}{start}\n{body}\n{end}{rest.split(end)[1]}"


if __name__ == "__main__":
    user = json.loads(pathlib.Path(sys.argv[2]).read_text()) if sys.argv[1] == "--data" else fetch(sys.argv[1])
    text = README.read_text(encoding="utf-8")
    tools = json.loads((HERE / "tools.json").read_text(encoding="utf-8"))["tools"]
    for group, body in logos(tools, evidence(user)).items():
        text = put(text, "logos-" + group, body)
    text = put(text, "projects", table(user, dt.datetime.now(dt.timezone.utc).date()))
    README.write_text(text, encoding="utf-8")
