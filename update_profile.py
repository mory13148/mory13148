#!/usr/bin/env python3
"""Fill the projects table in README.md from the pinned repositories of PROFILE_USER.
Text only, standard library only. Forks are skipped. If nothing is pinned, the most
recently pushed repositories are used instead."""
import json, os, re, sys, datetime as dt, urllib.request

USER = os.environ.get("PROFILE_USER", "mory13148")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

QUERY = """
query($login:String!){ user(login:$login){
  pinnedItems(first:6, types:REPOSITORY){ nodes{ ... on Repository{ ...R } } }
  recent: repositories(first:8, privacy:PUBLIC, ownerAffiliations:OWNER, isFork:false,
                       orderBy:{field:PUSHED_AT, direction:DESC}){ nodes{ ...R } }
}}
fragment R on Repository{ name description isFork url homepageUrl pushedAt primaryLanguage{ name } }
"""

def fetch():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": "bearer " + os.environ["GITHUB_TOKEN"],
                 "Content-Type": "application/json", "User-Agent": "profile-readme"})
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.load(r)
    if out.get("errors"):
        print("GraphQL warnings:", json.dumps(out["errors"])[:500], file=sys.stderr)
    if not out.get("data") or not out["data"].get("user"):
        raise SystemExit("No user data returned")
    return out["data"]["user"]

def ago(iso):
    t = dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    d = (dt.datetime.now(dt.timezone.utc) - t).days
    if d < 1: return "today"
    if d < 30: return f"{d}d ago"
    if d < 365: return f"{d // 30}mo ago"
    return f"{d // 365}y ago"

def pick(u):
    pinned = [n for n in u["pinnedItems"]["nodes"] if n and n.get("name") and not n["isFork"]]
    recent = [n for n in u["recent"]["nodes"] if n and not n["isFork"]]
    return (pinned or recent)[:6]

def table(repos):
    rows = ["| Project | What it is | Language | Updated |", "|---|---|---|---|"]
    for r in repos:
        name = f"[**{r['name']}**]({r['url']})"
        if r.get("homepageUrl"):
            name += f" · [demo]({r['homepageUrl']})"
        desc = (r.get("description") or "—").replace("|", "\\|").replace("\n", " ")
        lang = (r.get("primaryLanguage") or {}).get("name", "—")
        rows.append(f"| {name} | {desc} | {lang} | {ago(r['pushedAt'])} |")
    return "\n".join(rows)

def main():
    u = json.load(open(sys.argv[sys.argv.index("--mock") + 1])) if "--mock" in sys.argv else fetch()
    repos = pick(u)
    path = os.path.join(ROOT, "README.md")
    src = open(path, encoding="utf-8").read()
    new = re.sub(r"(<!--PROJECTS:START-->)(.*?)(<!--PROJECTS:END-->)",
                 lambda m: f"{m.group(1)}\n{table(repos)}\n{m.group(3)}", src, flags=re.S)
    if new == src and "<!--PROJECTS:START-->" not in src:
        print("Markers not found in README.md", file=sys.stderr)
    elif new != src:
        open(path, "w", encoding="utf-8").write(new)
    print("Projects:", ", ".join(r["name"] for r in repos))

if __name__ == "__main__":
    main()
