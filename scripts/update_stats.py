"""Redraw the intro and contributions images from live GitHub data. Needs GITHUB_TOKEN."""
import datetime
import json
import os
import urllib.request
from html import escape
from pathlib import Path

USER = "nguyen-duong-tien-phat"
ASSETS = Path(__file__).resolve().parent.parent / "assets"
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
THEMES = {
    "dark": {"fg": "#e6edf3", "muted": "#9198a1", "accent": "#4493f8"},
    "light": {"fg": "#1f2328", "muted": "#59636e", "accent": "#0969da"},
}
OTHER_COLOR = "#8b949e"
# shortcut: reads the first 100 repos, add paging past that
QUERY = """query($user: String!) { user(login: $user) {
  publicRepos: repositories(ownerAffiliations: OWNER, privacy: PUBLIC) { totalCount }
  repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false) {
    nodes { languages(first: 100) { edges { size node { name color } } } } }
  contributionsCollection { contributionCalendar {
    totalContributions weeks { contributionDays { date contributionCount } } } }
} }"""


def fetch():
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"user": USER}}).encode(),
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)
    if result.get("errors"):
        raise SystemExit(f"GitHub API error: {result['errors']}")
    return result["data"]["user"]


def top_languages(repos, limit=5):
    """Return [(name, color, share)], largest first, with the rest summed as Other."""
    sizes, colors = {}, {}
    for repo in repos:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            sizes[name] = sizes.get(name, 0) + edge["size"]
            colors[name] = edge["node"]["color"] or OTHER_COLOR
    total = sum(sizes.values())
    if not total:
        raise SystemExit("GitHub returned no language data, keeping the current images")
    ranked = sorted(sizes, key=sizes.get, reverse=True)
    rows = [(name, colors[name], sizes[name] / total) for name in ranked[:limit]]
    rest = sum(sizes[name] for name in ranked[limit:])
    return rows + ([("Other", OTHER_COLOR, rest / total)] if rest else [])


def text(x, y, content, color, size=14, weight=400):
    return f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}">{escape(content)}</text>'


def svg(width, height, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}"><g font-family="{FONT}">{body}</g></svg>\n')


def intro(theme, languages):
    fg, muted = theme["fg"], theme["muted"]
    body = text(0, 28, "Finn", fg, 26, 700)
    body += text(0, 66, "Trying to keep up with how AI is reshaping", fg)
    body += text(0, 86, "software. Or I'll just go sell coffee.", fg)
    body += text(0, 132, "Most used languages", fg, 14, 600)
    body += '<clipPath id="bar"><rect y="146" width="350" height="8" rx="4"/></clipPath><g clip-path="url(#bar)">'
    x = 0
    for _, color, share in languages:
        body += f'<rect x="{x:.1f}" y="146" width="{350 * share + 0.5:.1f}" height="8" fill="{color}"/>'
        x += 350 * share
    body += "</g>"
    for i, (name, color, share) in enumerate(languages):
        x, y = i % 3 * 122, 182 + i // 3 * 24
        body += (f'<circle cx="{x + 4}" cy="{y - 4}" r="4" fill="{color}"/>'
                 f'<text x="{x + 14}" y="{y}" font-size="13" fill="{fg}">{escape(name)}'
                 f'<tspan dx="5" fill="{muted}">{share:.0%}</tspan></text>')
    return svg(398, 212, body)


def contributions(theme, weeks, stats):
    fg, muted = theme["fg"], theme["muted"]
    body = text(0, 18, "Contributions by week", fg, 14, 600)
    peak = max(count for _, count in weeks) or 1
    month = None
    for i, (start, count) in enumerate(weeks):
        x, height = i * 13.5, max(3, 98 * count / peak)
        body += (f'<rect x="{x}" y="{136 - height:.1f}" width="10.5" height="{height:.1f}" rx="2.5" '
                 f'fill="{theme["accent"]}" opacity="{0.35 + 0.65 * count / peak:.2f}"/>')
        # skip a label that would run into the next month or past the edge
        room = i < len(weeks) - 1 and (i > 0 or weeks[2][0].month == start.month)
        if start.month != month and room:
            body += text(x, 154, f"{start:%b}", muted, 11)
        month = start.month
    for x, (value, label) in zip((0, 128), stats):
        body += text(x, 190, value, fg, 20, 700) + text(x, 208, label, muted, 12)
    return svg(350, 212, body)


def main():
    user = fetch()
    calendar = user["contributionsCollection"]["contributionCalendar"]
    weeks = [(datetime.date.fromisoformat(week["contributionDays"][0]["date"]),
              sum(day["contributionCount"] for day in week["contributionDays"]))
             for week in calendar["weeks"][-26:]]
    languages = top_languages(user["repositories"]["nodes"])
    stats = [(f"{calendar['totalContributions']:,}", "in the last year"),
             (str(user["publicRepos"]["totalCount"]), "public repos")]
    for name, theme in THEMES.items():
        (ASSETS / f"intro-{name}.svg").write_text(intro(theme, languages), encoding="utf-8")
        (ASSETS / f"contributions-{name}.svg").write_text(contributions(theme, weeks, stats), encoding="utf-8")


def self_check():
    repos = [{"languages": {"edges": [{"size": 10 - i, "node": {"name": n, "color": None}}]}} for i, n in enumerate("abcdefg")]
    rows = top_languages(repos)
    assert [r[0] for r in rows] == ["a", "b", "c", "d", "e", "Other"]
    assert abs(sum(r[2] for r in rows) - 1) < 1e-9


if __name__ == "__main__":
    self_check()
    main()
