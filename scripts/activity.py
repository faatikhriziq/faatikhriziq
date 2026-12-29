"""Render the public contribution calendar, using only Python's standard library."""
import json
import os
from datetime import date, datetime, timezone
from urllib.request import Request, urlopen


def calendar(start, end):
    query = """
      query ($user: String!, $start: DateTime!, $end: DateTime!) {
        user(login: $user) {
          contributionsCollection(from: $start, to: $end) {
            contributionCalendar { weeks { contributionDays { date contributionCount } } }
          }
        }
      }"""
    variables = dict(user=os.environ["GITHUB_REPOSITORY_OWNER"],
                     start=start.isoformat() + "T00:00:00Z",
                     end=end.strftime("%Y-%m-%dT%H:%M:%SZ"))
    request = Request("https://api.github.com/graphql",
                      data=json.dumps(dict(query=query, variables=variables)).encode(),
                      headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"],
                               "Content-Type": "application/json", "User-Agent": "profile-activity"})
    with urlopen(request, timeout=30) as response:
        body = json.load(response)
    if body.get("errors"):
        raise RuntimeError(body["errors"])
    weeks = body["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return {date.fromisoformat(day["date"]): day["contributionCount"]
            for week in weeks for day in week["contributionDays"]}


def totals(days, end):
    first = date(end.year - (end.month != 12), end.month % 12 + 1, 1)
    values = {d: n for d, n in days.items() if first <= d <= end}
    if len(values) != (end - first).days + 1:
        raise ValueError("Incomplete contribution calendar")
    months = {}
    for d in sorted(values):
        key = d.strftime("%Y-%m")
        months[key] = months.get(key, 0) + values[d]
    return months, sum(n > 0 for n in values.values())


def render(months, active, end):
    counts = list(months.values())
    peak = max(counts)
    labels = [datetime.strptime(m, "%Y-%m").strftime("%b") for m in months]
    start = datetime.strptime(next(iter(months)), "%Y-%m")
    period = f"{start:%d %b %Y} – {end:%d %b %Y}".upper()
    svg = ['''<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="346" viewBox="0 0 1000 346" role="img" aria-labelledby="title desc">
    <defs>
      <linearGradient id="bg" x2="1" y2=".35"><stop stop-color="#101b2d"/><stop offset="1" stop-color="#101320"/></linearGradient>
      <linearGradient id="bars" x2="0" y2="1"><stop stop-color="#9cafff"/><stop offset="1" stop-color="#6477d0"/></linearGradient>
      <linearGradient id="best" x2="0" y2="1"><stop stop-color="#74f5ce"/><stop offset="1" stop-color="#22ad9b"/></linearGradient>
    </defs>
    <rect width="1000" height="346" rx="19" fill="url(#bg)"/>
    <g font-family="-apple-system, BlinkMacSystemFont, Segoe UI, Arial, sans-serif" fill="#f0f4ff">
    <path d="M34 40h8l5-11 7 21 5-10h9" stroke="#74f5ce" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
    <text x="82" y="47" font-size="22" font-weight="600">GitHub activity</text>''']
    svg.append(f'<title>GitHub activity, {period}</title><desc>{sum(counts)} contributions on {active} days. '
               + ", ".join(f"{k}: {v}" for k,v in months.items()) + '.</desc>')
    svg.append(f'<text x="962" y="46" text-anchor="end" font-size="16" letter-spacing="1.6" fill="#b3bfd8">{period}</text>')
    svg.append('<path stroke="#303b50" d="M36 68H964 M306 91V315"/>')
    for i, (label, value) in enumerate([("Contributions", f"{sum(counts):,}"), ("Active days", active),
                                         ("Peak month", labels[counts.index(peak)] if peak else "—")]):
        y = 128 + 76*i
        color = "#74f5ce" if i == 2 else "#f0f4ff"
        svg.append(f'<text x="38" y="{y}" font-size="42" font-weight="700" fill="{color}">{value}</text>')
        svg.append(f'<text x="40" y="{y+24}" font-size="19" fill="#b3bfd8">{label}</text>')
    for y in [129, 202, 275]:
        svg.append(f'<path stroke="#303b50" d="M337 {y}H964"/>')
    for i, (label, value) in enumerate(zip(labels, counts)):
        x = 359 + 53*i
        height = round(151*value/max(1, peak))
        top = 275 - height
        best = value == peak and peak > 0
        fill, ink = ("best", "#74f5ce") if best else ("bars", "#d4dcf8")
        svg.append(f'<rect x="{x-16}" y="{top}" width="32" height="{height}" rx="5" fill="url(#{fill})"/>')
        svg.append(f'<text text-anchor="middle" x="{x}" y="{top-11}" font-size="18" font-weight="600" fill="{ink}">{value}</text>')
        svg.append(f'<text text-anchor="middle" x="{x}" y="307" font-size="17" fill="#b3bfd8">{label}</text>')
    return "\n".join(svg + ["</g></svg>\n"])


if __name__ == "__main__":
    now = datetime.now(timezone.utc)
    start = date(now.year - (now.month != 12), now.month % 12 + 1, 1)
    months, active = totals(calendar(start, now), now.date())
    print(render(months, active, now.date()), end="")
