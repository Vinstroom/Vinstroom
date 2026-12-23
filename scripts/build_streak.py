#!/usr/bin/env python3
"""Render the streak panel from the same calendar the 3D chart uses."""
import json
import math
import os
import sys
import urllib.request
from datetime import date

from theme import COBALT, CYAN, ELECTRIC, INK, LIME, SILVER, STEEL, star, svg

LEVEL_COLORS = {"FIRST_QUARTILE": COBALT, "SECOND_QUARTILE": ELECTRIC, "THIRD_QUARTILE": CYAN, "FOURTH_QUARTILE": LIME}

QUERY = """query($login: String!) { user(login: $login) { contributionsCollection { contributionCalendar {
  totalContributions weeks { contributionDays { date contributionCount contributionLevel } } } } } }"""


def calendar(login, token):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        cal = json.loads(response.read())["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    days = [d for week in cal["weeks"] for d in week["contributionDays"]]
    return cal["totalContributions"], days


def streaks(days):
    """Current streak (today may still be empty without breaking it) and the longest run."""
    runs, start = [], None
    for i, day in enumerate(days):
        if day["contributionCount"] > 0:
            start = i if start is None else start
        elif start is not None:
            runs.append((start, i - 1))
            start = None
    if start is not None:
        runs.append((start, len(days) - 1))
    last = len(days) - 1
    current = None
    if runs and runs[-1][1] >= last - (1 if days[last]["contributionCount"] == 0 else 0):
        current = runs[-1]
    longest = max(runs, key=lambda r: (r[1] - r[0], r[1]), default=None)
    return current, longest


def short(iso):
    return date.fromisoformat(iso).strftime("%b %d").replace(" 0", " ")


def stat(x, label, value, unit, sub, colour):
    return (f'<text class="m" font-weight="700" x="{x}" y="58" font-size="20" fill="{colour}">{label}</text>'
            f'<text x="{x}" y="138"><tspan class="d" font-size="62" fill="#fff">{value}</tspan>'
            f'<tspan class="m" font-size="22" fill="{SILVER}" dx="14">{unit}</tspan></text>'
            f'<text class="m" x="{x}" y="180" font-size="20" fill="{SILVER}">{sub}</text>')


def render(total, days):
    W, H = 1280, 440
    current, longest = streaks(days)
    cur_len = current[1] - current[0] + 1 if current else 0
    cur_sub = f"since {short(days[current[0]]['date'])}" if current else "starts with the next commit"
    long_len = longest[1] - longest[0] + 1 if longest else 0
    long_sub = f"{short(days[longest[0]]['date'])} → {short(days[longest[1]]['date'])}" if longest else "-"
    unit = lambda n: "day" if n == 1 else "days"

    recent = days[-30:]
    peak = max((d["contributionCount"] for d in recent), default=0) or 1
    week = sum(d["contributionCount"] for d in days[-7:])
    left, right, base, top = 40, W - 40, 388, 268
    slot = (right - left) / len(recent)
    bars = ""
    for i, day in enumerate(recent):
        count = day["contributionCount"]
        h = max(8, (base - top) * math.sqrt(count / peak)) if count else 3
        colour = LEVEL_COLORS.get(day["contributionLevel"], "#33333f")
        bars += (f'<rect class="b" style="animation-delay:{i * 0.03:.2f}s" x="{left + i * slot + 3:.1f}" y="{base - h:.1f}" '
                 f'width="{slot - 6:.1f}" height="{h:.1f}" fill="{colour}"><title>{day["date"]}: {count}</title></rect>')

    body = (f'<rect width="{W}" height="{H}" fill="{INK}"/>'
            f'<path d="M426 0V214M852 0V214M0 214H{W}" stroke="{ELECTRIC}" stroke-width="2"/>'
            + stat(40, "CONTRIBUTIONS", f"{total:,}", "", "in the last year", CYAN)
            + stat(466, "CURRENT STREAK", cur_len, unit(cur_len), cur_sub, LIME)
            + stat(892, "LONGEST STREAK", long_len, unit(long_len), long_sub, CYAN)
            + f'<text class="m" x="{left}" y="250" font-size="20" fill="{SILVER}">Last 30 days: {week} this week, peak {peak} in a day</text>'
            + bars + star(794, 52, 30, 0.4, LIME)
            + f'<g class="m" font-size="18" fill="{STEEL}"><text x="{left}" y="418">{short(recent[0]["date"])}</text>'
              f'<text x="{right}" y="418" text-anchor="end">today</text></g>'
              f'<rect x="1.5" y="1.5" width="{W - 3}" height="{H - 3}" fill="none" stroke="{ELECTRIC}" stroke-width="3"/>')
    css = ("@keyframes grow{from{transform:scaleY(0)}}"
           ".b{transform-box:fill-box;transform-origin:bottom;animation:grow .5s steps(6) both}")
    label = f"{total:,} contributions in the last year. Current streak {cur_len}, longest {long_len}."
    return svg(W, H, label, body, css)


def main():
    total, days = calendar(os.environ.get("USERNAME", "Vinstroom"), os.environ["GITHUB_TOKEN"])
    with open(sys.argv[1], "w", encoding="utf-8") as fh:
        fh.write(render(total, days))


if __name__ == "__main__":
    main()
