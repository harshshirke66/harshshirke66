"""Draws the GitHub activity dashboard from public GitHub data. Usage: activity.py OUTPUT.svg"""
import datetime as dt
import json
import os
import pathlib
import re
import sys
import urllib.request

USER = "harshshirke66"
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
PANEL, LINE = "#0f1524", "#23395d"


def get(url, api=False):
    headers = {"User-Agent": "profile-activity"}
    if api:
        headers["Accept"] = "application/vnd.github+json"
        if os.environ.get("GITHUB_TOKEN"):
            headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        return r.read().decode()


def contributions(year):
    html = get(f"https://github.com/users/{USER}/contributions?from={year}-01-01&to={year}-12-31")
    ids = {i: d for d, i in re.findall(r'data-date="([\d-]+)"[^>]*?id="([^"]+)"', html)}
    days = {}
    for i, text in re.findall(r'<tool-tip[^>]*?for="([^"]+)"[^>]*>([^<]*)</tool-tip>', html):
        if i in ids:
            n = re.match(r"\s*([\d,]+) contribution", text)
            days[dt.date.fromisoformat(ids[i])] = int(n.group(1).replace(",", "")) if n else 0
    # Fail loudly if GitHub changes its markup, so a blank dashboard is never published.
    if len(days) < 300:
        raise SystemExit(f"could not read contributions for {year}")
    return days


def streaks(days, today):
    longest = run = 0
    for d in sorted(days):
        if d > today:
            break
        run = run + 1 if days[d] else 0
        longest = max(longest, run)
    # A day that is still in progress does not break the current streak.
    d = today if days.get(today) else today - dt.timedelta(1)
    current = 0
    while days.get(d):
        current += 1
        d -= dt.timedelta(1)
    return current, longest


def main(out):
    today = dt.datetime.now(dt.timezone.utc).date()
    profile = json.loads(get(f"https://api.github.com/users/{USER}", api=True))
    days = {}
    for year in range(int(profile["created_at"][:4]), today.year + 1):
        days.update(contributions(year))
    year_ago = today - dt.timedelta(364)

    def commits(extra=""):
        url = f"https://api.github.com/search/commits?q=author:{USER}{extra}&per_page=1"
        return json.loads(get(url, api=True))["total_count"]

    total = sum(n for d, n in days.items() if d <= today)
    recent = {d: n for d, n in days.items() if year_ago <= d <= today}
    current, longest = streaks(days, today)
    best_day = max(recent, key=recent.get)
    tiles = [
        ("TOTAL CONTRIBUTIONS", f"{total:,}", f"since {profile['created_at'][:4]}", "#22d3ee"),
        ("LAST 12 MONTHS", f"{sum(recent.values()):,}", f"{sum(1 for n in recent.values() if n)} active days", "#a78bfa"),
        ("PUBLIC COMMITS", f"{commits():,}", f"{commits(f'+author-date:>={year_ago}'):,} in the last 12 months", "#34d399"),
        ("CURRENT STREAK", f"{current}", f"days  ·  longest {longest}", "#fb923c"),
    ]
    body = ""
    for i, (label, value, note, color) in enumerate(tiles):
        body += (f'<g transform="translate({i * 304},0)"><g class="up" style="animation-delay:{i * .12}s">'
                 f'<rect x="1" y="1" width="286" height="178" rx="20" fill="{PANEL}" stroke="{color}" stroke-opacity=".5" stroke-width="1.5"/>'
                 f'<rect x="28" y="1" width="60" height="5" rx="2" fill="{color}"/>'
                 f'<text x="28" y="44" font-size="15" font-weight="700" letter-spacing="2" fill="#94a3b8">{label}</text>'
                 f'<text x="28" y="118" font-size="62" font-weight="800" fill="{color}">{value}</text>'
                 f'<text x="28" y="154" font-size="18" fill="#cbd5e1">{note}</text></g></g>')

    def panel(y, h, title, right):
        return (f'<rect x="1" y="{y}" width="1198" height="{h}" rx="20" fill="{PANEL}" stroke="{LINE}" stroke-width="1.5"/>'
                f'<text x="32" y="{y + 40}" font-size="22" font-weight="800" fill="#f8fafc">{title}</text>'
                f'<text x="1168" y="{y + 40}" text-anchor="end" font-size="17" fill="#94a3b8">{right}</text>')

    # Calendar: one column per week, Sunday at the top.
    start = year_ago - dt.timedelta((year_ago.weekday() + 1) % 7)
    peak = max(recent.values()) or 1
    shades = ["#1b2338", "#155e75", "#0891b2", "#22d3ee", "#a5f3fc"]
    body += panel(200, 236, "Contribution calendar",
                  f"Busiest day: {recent[best_day]} on {best_day.day} {best_day:%b %Y}")
    month, last_x = None, -100
    d = start
    while d <= today:
        week, dow = divmod((d - start).days, 7)
        x = 36 + week * 21.3
        if d.month != month and dow == 0:
            month = d.month
            if x - last_x > 50 and x < 1140:
                body += f'<text x="{x:.1f}" y="274" font-size="14" fill="#94a3b8">{d:%b}</text>'
                last_x = x
        if d >= year_ago:
            n = recent.get(d, 0)
            # Square root keeps quiet days visible next to very busy ones.
            level = 0 if not n else min(4, 1 + int((n / peak) ** .5 * 4))
            body += f'<rect x="{x:.1f}" y="{284 + dow * 20}" width="17" height="16" rx="4" fill="{shades[level]}"/>'
        d += dt.timedelta(1)

    months = []
    for back in range(11, -1, -1):
        y, m = divmod(today.year * 12 + today.month - 1 - back, 12)
        months.append((dt.date(y, m + 1, 1), sum(n for k, n in days.items() if (k.year, k.month) == (y, m + 1) and k <= today)))
    top = max(n for _, n in months) or 1
    body += panel(456, 290, "Monthly contributions", "Last 12 months")
    for i, (m, n) in enumerate(months):
        x, h = 56 + i * 94, max(4, round(160 * n / top))
        body += (f'<rect class="bar" style="animation-delay:{i * .06}s" x="{x}" y="{696 - h}" width="56" height="{h}" rx="8" fill="url(#bar)"/>'
                 f'<text x="{x + 28}" y="{686 - h}" text-anchor="middle" font-size="17" font-weight="700" fill="#f8fafc">{n}</text>'
                 f'<text x="{x + 28}" y="724" text-anchor="middle" font-size="15" fill="#94a3b8">{m:%b %y}</text>')

    label = "GitHub activity: " + "; ".join(f"{t[0].lower()} {t[1]}" for t in tiles)
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(out).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="748" viewBox="0 0 1200 748" role="img" aria-label="{label}">\n'
        f"<style>text{{font-family:{SANS}}}"
        "@keyframes up{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}.up{animation:up .8s ease-out both}"
        "@keyframes grow{from{transform:scaleY(0)}}.bar{transform-box:fill-box;transform-origin:bottom;animation:grow .9s ease-out both}"
        "@media (prefers-reduced-motion:reduce){*{animation:none!important}}</style>\n"
        '<defs><linearGradient id="bar" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#22d3ee"/><stop offset="1" stop-color="#7c3aed"/></linearGradient></defs>\n'
        f"{body}\n</svg>\n",
        encoding="utf-8",
    )
    print(label, f"| busiest {best_day} {recent[best_day]} | months {[n for _, n in months]}")


if __name__ == "__main__":
    main(sys.argv[1])
