"""Generate a minimal stats card (dist/stats.svg) from the GitHub GraphQL API.

Runs inside GitHub Actions with GITHUB_TOKEN. No external services.
"""
import json
import os
import sys
import urllib.request
from html import escape

USER = os.environ.get("GH_USER") or sys.argv[1]
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = os.environ.get("OUT", "dist/stats.svg")

QUERY = """
query($login:String!){
  user(login:$login){
    contributionsCollection{
      totalCommitContributions
      totalPullRequestContributions
      contributionCalendar{ totalContributions }
    }
    repositories(ownerAffiliations:OWNER, isFork:false, first:100, privacy:PUBLIC){
      totalCount
      nodes{
        stargazerCount
        languages(first:10, orderBy:{field:SIZE, direction:DESC}){
          edges{ size node{ name color } }
        }
      }
    }
  }
}"""


def fetch():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(data["errors"])
    return data["data"]["user"]


def build(u):
    cc = u["contributionsCollection"]
    repos = u["repositories"]
    stars = sum(n["stargazerCount"] for n in repos["nodes"])
    langs = {}
    for n in repos["nodes"]:
        for e in n["languages"]["edges"]:
            name = e["node"]["name"]
            if name in ("Jupyter Notebook",):
                continue
            c = langs.setdefault(name, [0, e["node"]["color"] or "#8b949e"])
            c[0] += e["size"]
    top = sorted(langs.items(), key=lambda kv: -kv[1][0])[:5]
    total = sum(v[0] for _, v in top) or 1

    metrics = [
        ("contributions / yr", cc["contributionCalendar"]["totalContributions"]),
        ("commits / yr", cc["totalCommitContributions"]),
        ("pull requests / yr", cc["totalPullRequestContributions"]),
        ("public repos", repos["totalCount"]),
        ("stars earned", stars),
    ]

    W, H = 820, 190
    p = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        "font-family=\"'JetBrains Mono','Fira Code',Consolas,monospace\">",
        "<style>.k{fill:#8b949e;font-size:13px}.v{fill:#e6edf3;font-size:15px;font-weight:600}"
        ".h{fill:#3fb950;font-size:13px}.f{opacity:0;animation:in .5s ease forwards}"
        "@keyframes in{to{opacity:1}}"
        "@keyframes grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}"
        ".bar{transform-origin:left;animation:grow 1s ease forwards}</style>",
        f'<rect x="1" y="1" width="{W-2}" height="{H-2}" rx="12" fill="#0d1117" stroke="#30363d"/>',
        '<text x="28" y="34" class="h">$ git stats --summary</text>',
        '<text x="440" y="34" class="h">$ git langs --top</text>',
    ]
    # metrics (left column)
    for i, (k, v) in enumerate(metrics):
        y = 66 + i * 24
        p.append(
            f'<g class="f" style="animation-delay:{0.15*i:.2f}s">'
            f'<text x="28" y="{y}" class="k">{escape(k)}</text>'
            f'<text x="380" y="{y}" class="v" text-anchor="end">{v:,}</text></g>'
        )
    # language bar + legend (right column)
    bx, bw, by = 440, 352, 54
    p.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="8" rx="4" fill="#21262d"/>')
    p.append(f'<g class="bar"><clipPath id="r"><rect x="{bx}" y="{by}" width="{bw}" height="8" rx="4"/></clipPath><g clip-path="url(#r)">')
    x = bx
    for name, (size, color) in top:
        w = bw * size / total
        p.append(f'<rect x="{x:.1f}" y="{by}" width="{w+0.5:.1f}" height="8" fill="{color}"/>')
        x += w
    p.append("</g></g>")
    for i, (name, (size, color)) in enumerate(top):
        y = 92 + i * 20
        p.append(
            f'<g class="f" style="animation-delay:{0.4+0.12*i:.2f}s">'
            f'<circle cx="{bx+5}" cy="{y-4}" r="5" fill="{color}"/>'
            f'<text x="{bx+18}" y="{y}" class="k">{escape(name)}</text>'
            f'<text x="{bx+bw}" y="{y}" class="v" font-size="13" text-anchor="end">{100*size/total:.1f}%</text></g>'
        )
    p.append("</svg>")
    return "\n".join(p)


if __name__ == "__main__":
    data = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else fetch()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "w").write(build(data))
    print("wrote", OUT)
