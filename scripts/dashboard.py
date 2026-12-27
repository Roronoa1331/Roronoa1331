"""Refresh the profile with GitHub CLI. Requires gh authentication."""
import json
import subprocess
from urllib.request import urlopen
from datetime import date, timedelta
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOGIN = "Roronoa1331"
QUERY = """
query($login:String!, $cursor:String) {
  user(login:$login) {
    repositories(first:100, after:$cursor, privacy:PUBLIC, ownerAffiliations:[OWNER]) {
      totalCount
      nodes { id stargazerCount }
      pageInfo { hasNextPage endCursor }
    }
    contributionsCollection {
      contributionCalendar {
        weeks { contributionDays { date contributionCount contributionLevel } }
      }
    }
  }
}
"""
LEVELS = dict(zip(
    ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"],
    ["#14253e", "#114490", "#1265e3", "#249aff", "#69ddff"]
))


def snapshot():
    repos = {}
    cursor = None
    while True:
        args = ["gh", "api", "graphql", "-f", "query=" + QUERY, "-f", "login=" + LOGIN]
        if cursor:
            args.extend(["-f", "cursor=" + cursor])
        result = json.loads(subprocess.check_output(args))
        if result.get("errors"):
            raise ValueError(result["errors"])
        user = result["data"]["user"]
        page = user["repositories"]
        for node in page["nodes"]:
            repos[node["id"]] = node["stargazerCount"]
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]
    if len(repos) != page["totalCount"]:
        raise ValueError("Incomplete repository list")
    weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"]
    days = [(date.fromisoformat(d["date"]), d["contributionCount"], LEVELS[d["contributionLevel"]])
            for w in weeks for d in w["contributionDays"]][-365:]
    if len(days) != 365 or any(d != days[0][0] + timedelta(i) or n < 0
                               for i, (d, n, _) in enumerate(days)):
        raise ValueError("Incomplete GitHub contribution calendar")
    return len(repos), sum(repos.values()), days


def publications():
    # Only include curated DOIs with matching Crossref metadata.
    dois = {"10.1007/978-3-032-31404-8_5": "FPaCo:"}
    for doi, prefix in dois.items():
        with urlopen("https://api.crossref.org/works/" + doi, timeout=25) as response:
            work = json.load(response)["message"]
        if (work["DOI"].lower() != doi or not work["title"][0].startswith(prefix)
                or not any(a.get("family") == "Valiyev" and a.get("given") == "R."
                           for a in work["author"])):
            raise ValueError("Check Crossref metadata for " + doi)
    return len(dois)


def render(count, stars, days, papers):
    total = sum(n for _, n, _ in days)
    start, end = days[0][0], days[-1][0]
    svg = [f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 490" width="960" height="490" role="img" aria-labelledby="title desc">
<title id="title">Riad Valiyev · Personal Dashboard</title>
<desc id="desc">{count} public repositories, {stars} stars. {total} contributions from {start} to {end}. {papers} linked publication(s). Medical AI, anomaly detection and 3D vision.</desc>
<defs>
<linearGradient id="bg" x2="1" y2="0.6"><stop stop-color="#0a1c38"/><stop offset="1" stop-color="#040912"/></linearGradient>
<linearGradient id="wave"><stop stop-color="#136aff" stop-opacity="0"/><stop offset=".44" stop-color="#157fff"/><stop offset=".72" stop-color="#56d7ff"/><stop offset="1" stop-color="#005aff" stop-opacity=".1"/></linearGradient>
</defs>
<rect x="1" y="1" width="958" height="488" rx="20" fill="url(#bg)" stroke="#1c395e"/>
<path d="M32 115H928M32 221H928M32 399H928M323 136V200M621 136V200" stroke="#213653"/>
<g fill="none" stroke="url(#wave)" stroke-width="1.2">"""]
    for i in range(22):
        y = 64 + (i-11)*2
        svg.append(f'<path d="M460 {y} C590 {y+48} 596 {-55+i*7} 704 {58+i} S815 {-28+i*6} 948 {60-i}"/>')
    svg.append('</g><g font-family="Arial, sans-serif">')

    def label(x, y, value, size=16, color="#aec5e4", weight=400, extra=""):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" {extra}>{escape(str(value))}</text>')

    label(34, 40, "@Roronoa1331", 15, "#59beff", 700, 'letter-spacing="1"')
    label(32, 87, "Riad Valiyev", 36, "#f5f9ff", 700)
    for x, name, value, icon in [
        (34, "Public Repositories", count, "M2 5H9L12 8H22V20H2ZM2 11H22"),
        (354, "GitHub Stars", stars, "M12 2L15 9L23 10L17 15L19 22L12 18L5 22L7 15L1 10L9 9Z"),
        (652, "Annual Contributions", total, "M1 13H6L10 3L14 21L18 11H23")
    ]:
        svg.append(f'<path transform="translate({x} 133)" d="{icon}" fill="none" stroke="#349cff" stroke-linejoin="round" stroke-width="2"/>')
        label(x+34, 151, name, 18)
        label(x, 201, f"{value:,}", 40, "#f4f9ff", 700)
    label(34, 253, "Contribution Heatmap", 19, "#f4f9ff", 700)
    label(926, 253, f"{start:%d %b %Y}   –   {end:%d %b %Y}", 15, extra='text-anchor="end"')
    offset = (start.weekday()+1) % 7
    for row, name in [(1,"Mon"), (3,"Wed"), (5,"Fri")]:
        label(34, 284+row*16, name, 14)
    for i, (day, n, color) in enumerate(days):
        col, row = divmod(offset+i, 7)
        svg.append(f'<rect x="{81+16*col}" y="{272+16*row}" width="13" height="13" rx="3" fill="{color}"><title>{day} · {n}</title></rect>')
    label(34, 432, "Current Research Focus", 17, "#60bdff", 700)
    label(34, 464, "Medical AI   /   Anomaly detection   /   3D vision", 18, "#eff7ff")
    for x, name in [(522, "Research Publications"), (737, "Academic Achievements")]:
        label(x, 432, name, 15, "#c6d8ef", 700)
        if name == "Research Publications":
            label(x, 464, f"{papers} linked via DOI", 17, "#eff7ff")
        else:
            label(x, 464, "Springer LNCS co-author", 16, "#eff7ff")
    svg.append("</g></svg>")
    return "\n".join(svg) + "\n"


if __name__ == "__main__":
    (ROOT / "assets/personal-dashboard.svg").write_text(render(*snapshot(), publications()), encoding="utf-8", newline="\n")
