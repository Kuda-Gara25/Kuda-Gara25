#!/usr/bin/env python3
"""Zero-dependency Python 3.12+ GitHub GraphQL -> SVG profile telemetry generator.

Generates 6 transparent, Dark/Light-adaptive SVG cards directly inside assets/stats/:
  - overview-dark.svg / overview-light.svg
  - top-langs-dark.svg / top-langs-light.svg
  - streak-dark.svg / streak-light.svg

Uses only Python standard library modules so GitHub Actions executes in <3s with
zero third-party server rate limits or supply-chain risk.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import math
import os
import pathlib
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
STATS_DIR = ROOT / "assets" / "stats"
GRAPHQL_URL = "https://api.github.com/graphql"

THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "mode": "dark",
        "accent": "#1793D1",
        "text": "#8b949e",
        "value": "#c9d1d9",
        "divider": "#30363d",
        "track": "#21262d",
    },
    "light": {
        "mode": "light",
        "accent": "#1793D1",
        "text": "#57606a",
        "value": "#24292f",
        "divider": "#d0d7de",
        "track": "#eaeef2",
    },
}

DARK_LANG_COLOR_OVERRIDES: dict[str, str] = {
    "PowerShell": "#3b82f6",
    "C": "#8b949e",
}

USER_CORE_QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt
    pullRequests {
      totalCount
    }
    issues {
      totalCount
    }
    repositoriesContributedTo(
      first: 1
      contributionTypes: [COMMIT, ISSUE, PULL_REQUEST, REPOSITORY]
    ) {
      totalCount
    }
    repositories(
      first: 100
      ownerAffiliations: OWNER
      isFork: false
      orderBy: { field: UPDATED_AT, direction: DESC }
    ) {
      nodes {
        name
        stargazerCount
        languages(first: 10, orderBy: { field: SIZE, direction: DESC }) {
          edges {
            size
            node {
              name
              color
            }
          }
        }
      }
    }
  }
}
"""

YEAR_CONTRIB_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      restrictedContributionsCount
      totalPullRequestReviewContributions
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""


def graphql_request(token: str, query: str, variables: dict[str, Any]) -> dict[str, Any]:
    payload = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = urllib.request.Request(
        GRAPHQL_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "Kuda-Gara25-Profile-Stats/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_text = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub GraphQL HTTP {exc.code}: {err_text[:400]}") from exc
    if "errors" in body:
        raise RuntimeError(f"GitHub GraphQL errors: {body['errors']}")
    return body["data"]


def fmt_int(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 10_000:
        return f"{n / 1_000:.1f}k"
    return f"{n:,}"


def fmt_date(iso_date: str) -> str:
    d = dt.date.fromisoformat(iso_date)
    return d.strftime("%b %d, %Y").replace(" 0", " ")


def fmt_range(start_iso: str | None, end_iso: str | None, today_iso: str) -> str:
    if not start_iso or not end_iso:
        return "—"
    if start_iso == end_iso:
        return fmt_date(start_iso)
    s_year = start_iso[:4]
    e_year = end_iso[:4]
    if end_iso == today_iso:
        return f"{fmt_date(start_iso)} - Present"
    if s_year == e_year:
        s_str = dt.date.fromisoformat(start_iso).strftime("%b %d").replace(" 0", " ")
        return f"{s_str} - {fmt_date(end_iso)}"
    return f"{fmt_date(start_iso)} - {fmt_date(end_iso)}"


def compute_streaks(day_counts: dict[str, int], today_iso: str) -> dict[str, Any]:
    """Compute total contributions, current streak, and longest streak accurately."""
    if not day_counts:
        return {
            "total": 0,
            "first_active": None,
            "current": 0,
            "current_start": None,
            "current_end": None,
            "longest": 0,
            "longest_start": None,
            "longest_end": None,
        }

    sorted_dates = sorted(d for d in day_counts.keys() if d <= today_iso)
    total = sum(day_counts[d] for d in sorted_dates)
    active_dates = [d for d in sorted_dates if day_counts[d] > 0]
    first_active = active_dates[0] if active_dates else (sorted_dates[0] if sorted_dates else None)

    longest = 0
    longest_start: str | None = None
    longest_end: str | None = None

    run_len = 0
    run_start: str | None = None
    prev_date: dt.date | None = None

    for d_str in sorted_dates:
        c = day_counts[d_str]
        d_obj = dt.date.fromisoformat(d_str)
        if c > 0:
            if prev_date is not None and (d_obj - prev_date).days == 1 and run_len > 0:
                run_len += 1
            else:
                run_len = 1
                run_start = d_str
            if run_len >= longest:
                longest = run_len
                longest_start = run_start
                longest_end = d_str
        else:
            run_len = 0
            run_start = None
        prev_date = d_obj

    # Current streak: anchor on today if active, otherwise yesterday (standard GitHub streak rule)
    today_obj = dt.date.fromisoformat(today_iso)
    yesterday_iso = (today_obj - dt.timedelta(days=1)).isoformat()

    anchor_iso: str | None = None
    if day_counts.get(today_iso, 0) > 0:
        anchor_iso = today_iso
    elif day_counts.get(yesterday_iso, 0) > 0:
        anchor_iso = yesterday_iso

    current = 0
    current_start: str | None = None
    current_end: str | None = anchor_iso
    if anchor_iso:
        cursor = dt.date.fromisoformat(anchor_iso)
        while day_counts.get(cursor.isoformat(), 0) > 0:
            current += 1
            current_start = cursor.isoformat()
            cursor -= dt.timedelta(days=1)

    return {
        "total": total,
        "first_active": first_active,
        "current": current,
        "current_start": current_start,
        "current_end": current_end,
        "longest": longest,
        "longest_start": longest_start,
        "longest_end": longest_end,
    }


def fetch_profile_metrics(username: str, token: str) -> dict[str, Any]:
    core = graphql_request(token, USER_CORE_QUERY, {"login": username})["user"]
    if not core:
        raise RuntimeError(f"GitHub user '{username}' not found")

    created_iso = core["createdAt"][:10]
    created_year = int(created_iso[:4])
    today_utc = dt.datetime.now(dt.timezone.utc).date()
    today_iso = today_utc.isoformat()

    total_stars = 0
    lang_bytes: dict[str, int] = {}
    lang_colors: dict[str, str] = {}

    for repo in core["repositories"]["nodes"]:
        total_stars += int(repo.get("stargazerCount", 0))
        for edge in repo.get("languages", {}).get("edges", []):
            size = int(edge.get("size", 0))
            node = edge.get("node", {})
            lname = node.get("name")
            if not lname or size <= 0:
                continue
            lang_bytes[lname] = lang_bytes.get(lname, 0) + size
            if node.get("color"):
                lang_colors[lname] = node["color"]

    total_commits = 0
    total_reviews = 0
    day_counts: dict[str, int] = {}

    for year in range(created_year, today_utc.year + 1):
        start_dt = f"{year}-01-01T00:00:00Z"
        end_dt = (
            f"{today_iso}T23:59:59Z"
            if year == today_utc.year
            else f"{year}-12-31T23:59:59Z"
        )
        ydata = graphql_request(
            token,
            YEAR_CONTRIB_QUERY,
            {"login": username, "from": start_dt, "to": end_dt},
        )["user"]["contributionsCollection"]

        total_commits += int(ydata.get("totalCommitContributions", 0)) + int(
            ydata.get("restrictedContributionsCount", 0)
        )
        total_reviews += int(ydata.get("totalPullRequestReviewContributions", 0))

        for week in ydata["contributionCalendar"]["weeks"]:
            for day in week["contributionDays"]:
                d_iso = day["date"]
                cnt = int(day["contributionCount"])
                # Preserve max in case of boundary overlap
                if d_iso not in day_counts or cnt > day_counts[d_iso]:
                    day_counts[d_iso] = cnt

    streaks = compute_streaks(day_counts, today_iso)

    sorted_langs = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)[:6]
    total_lang_bytes = sum(b for _, b in sorted_langs) or 1
    top_langs = [
        {
            "name": name,
            "bytes": b,
            "pct": (b / total_lang_bytes) * 100.0,
            "color": lang_colors.get(name, "#1793D1"),
        }
        for name, b in sorted_langs
    ]

    return {
        "username": username,
        "created_iso": created_iso,
        "today_iso": today_iso,
        "stars": total_stars,
        "commits": total_commits,
        "prs": int(core["pullRequests"]["totalCount"]),
        "issues": int(core["issues"]["totalCount"]),
        "reviews": total_reviews,
        "contributed_to": int(core["repositoriesContributedTo"]["totalCount"]),
        "top_langs": top_langs,
        "streaks": streaks,
    }


def render_overview_svg(metrics: dict[str, Any], palette: dict[str, str]) -> str:
    """Render 450x165 borderless transparent Overview Stats card (MarcZX10 parity)."""
    accent = palette["accent"]
    text = palette["text"]
    value = palette["value"]
    track = palette["track"]

    # Smooth progress ratio (0.35 .. 0.94) for the right-hand GitHub badge ring
    score = (
        metrics["commits"] * 1.0
        + metrics["stars"] * 12.0
        + metrics["prs"] * 8.0
        + metrics["issues"] * 4.0
        + metrics["contributed_to"] * 6.0
    )
    progress = min(0.94, max(0.38, 1.0 - math.exp(-max(score, 1.0) / 260.0)))
    radius = 40.0
    circumference = 2.0 * math.pi * radius
    dash_offset = circumference * (1.0 - progress)

    rows = [
        (
            "Total Stars Earned:",
            fmt_int(metrics["stars"]),
            "M8 .25a.75.75 0 01.673.418l1.882 3.815 4.21.612a.75.75 0 01.416 1.279l-3.046 2.97.719 4.192a.75.75 0 01-1.088.791L8 12.347l-3.766 1.98a.75.75 0 01-1.088-.79l.72-4.194L.818 6.374a.75.75 0 01.416-1.28l4.21-.611L7.327.668A.75.75 0 018 .25z",
        ),
        (
            "Total Commits:",
            fmt_int(metrics["commits"]),
            "M10.5 7.75a2.5 2.5 0 11-5 0 2.5 2.5 0 015 0zm1.43.75a4.002 4.002 0 01-7.86 0H.75a.75.75 0 110-1.5h3.32a4.001 4.001 0 017.86 0h3.32a.75.75 0 110 1.5h-3.32z",
        ),
        (
            "Total PRs:",
            fmt_int(metrics["prs"]),
            "M7.177 3.073L9.573.677A.25.25 0 0110 .854v4.792a.25.25 0 01-.427.177L7.177 3.427a.25.25 0 010-.354zM3.75 2.5a.75.75 0 100 1.5.75.75 0 000-1.5zm-2.25.75a2.25 2.25 0 113 2.122v5.256a2.251 2.251 0 11-1.5 0V5.372A2.25 2.25 0 011.5 3.25zM11 2.5h-1V4h1a1 1 0 011 1v5.628a2.251 2.251 0 101.5 0V5A2.5 2.5 0 0011 2.5zm1 10.25a.75.75 0 111.5 0 .75.75 0 01-1.5 0zM3.75 12a.75.75 0 100 1.5.75.75 0 000-1.5z",
        ),
        (
            "Total Issues:",
            fmt_int(metrics["issues"]),
            "M8 9.5a1.5 1.5 0 100-3 1.5 1.5 0 000 3z M8 0a8 8 0 100 16A8 8 0 008 0zM1.5 8a6.5 6.5 0 1113 0 6.5 6.5 0 01-13 0z",
        ),
        (
            "Contributed to:",
            fmt_int(metrics["contributed_to"]),
            "M2 2.5A2.5 2.5 0 014.5 0h8.75a.75.75 0 01.75.75v12.5a.75.75 0 01-.75.75h-2.5a.75.75 0 110-1.5h1.75v-2h-8a1 1 0 00-.714 1.7.75.75 0 01-1.072 1.05A2.495 2.495 0 012 11.5v-9zm10.5-1V9h-8c-.356 0-.694.074-1 .208V2.5a1 1 0 011-1h8z",
        ),
    ]

    row_elems = []
    for idx, (label, val, icon_d) in enumerate(rows):
        y = 28 + idx * 27
        row_elems.append(
            f'  <g transform="translate(22, {y - 12})">'
            f'<svg width="16" height="16" viewBox="0 0 16 16" fill="{accent}"><path fill-rule="evenodd" d="{icon_d}"/></svg>'
            f'<text x="26" y="13" class="label">{html.escape(label)}</text>'
            f'<text x="274" y="13" text-anchor="end" class="val">{html.escape(val)}</text>'
            f"</g>"
        )

    rows_svg = "\n".join(row_elems)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="450" height="165" viewBox="0 0 450 165" fill="none" role="img" aria-label="GitHub Overview Stats for {html.escape(metrics['username'])}">
  <style>
    .label {{ font: 600 13.5px 'Segoe UI', Ubuntu, Sans-Serif; fill: {text}; }}
    .val {{ font: 700 14px 'Segoe UI', Ubuntu, Sans-Serif; fill: {value}; }}
  </style>
{rows_svg}
  <g transform="translate(372, 82)">
    <circle cx="0" cy="0" r="{radius:.0f}" stroke="{track}" stroke-width="6" fill="none"/>
    <circle cx="0" cy="0" r="{radius:.0f}" stroke="{accent}" stroke-width="6" stroke-linecap="round"
            fill="none" stroke-dasharray="{circumference:.2f}" stroke-dashoffset="{dash_offset:.2f}"
            transform="rotate(-90)"/>
    <svg x="-17" y="-17" width="34" height="34" viewBox="0 0 16 16" fill="{accent}">
      <path fill-rule="evenodd" d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z"/>
    </svg>
  </g>
</svg>
"""


def compute_normalized_bar_widths(langs: list[dict[str, Any]], total_width: float, min_px: float = 8.0) -> list[float]:
    """Ensure every displayed language gets >= min_px visual width while summing to total_width."""
    if not langs:
        return []
    raw = [(lang["pct"] / 100.0) * total_width for lang in langs]
    widths = list(raw)
    effective_min = min(min_px, total_width / len(langs))

    # Iteratively floor small segments and take deficit proportionally from segments > effective_min
    for _ in range(10):
        deficit = 0.0
        for i, w in enumerate(widths):
            if w < effective_min:
                deficit += effective_min - w
                widths[i] = effective_min
        if deficit <= 1e-6:
            break
        surplus_indices = [i for i, w in enumerate(widths) if w > effective_min + 1e-6]
        total_surplus = sum(widths[i] - effective_min for i in surplus_indices)
        if total_surplus <= 1e-6:
            break
        for i in surplus_indices:
            share = (widths[i] - effective_min) / total_surplus
            widths[i] -= deficit * share

    # Exact pixel sum normalization on largest segment
    diff = total_width - sum(widths)
    max_idx = max(range(len(widths)), key=lambda i: widths[i])
    widths[max_idx] += diff
    return widths


def render_top_langs_svg(metrics: dict[str, Any], palette: dict[str, str]) -> str:
    """Render 320x165 compact 6-language card with Anti-Sliver Normalization."""
    text = palette["text"]
    value = palette["value"]
    track = palette["track"]
    langs = metrics["top_langs"]

    bar_x, bar_y, bar_w, bar_h = 20.0, 24.0, 280.0, 10.0
    seg_widths = compute_normalized_bar_widths(langs, bar_w, min_px=8.0)

    is_dark = palette.get("mode") == "dark"

    def lang_color(lang: dict[str, Any]) -> str:
        if is_dark and lang["name"] in DARK_LANG_COLOR_OVERRIDES:
            return DARK_LANG_COLOR_OVERRIDES[lang["name"]]
        return lang["color"]

    bar_rects = []
    cursor_x = bar_x
    for lang, seg_w in zip(langs, seg_widths):
        bar_rects.append(
            f'    <rect x="{cursor_x:.2f}" y="{bar_y:.0f}" width="{seg_w:.2f}" height="{bar_h:.0f}" fill="{html.escape(lang_color(lang))}"/>'
        )
        cursor_x += seg_w

    legend_items = []
    for idx, lang in enumerate(langs):
        col = idx % 2
        row = idx // 2
        gx = 22 + col * 145
        gy = 64 + row * 34
        pct_str = "<0.1%" if lang["pct"] < 0.05 else f"{lang['pct']:.1f}%"
        legend_items.append(
            f'  <g transform="translate({gx}, {gy})">'
            f'<circle cx="5" cy="0" r="5" fill="{html.escape(lang_color(lang))}"/>'
            f'<text x="16" y="4" class="lang-name">{html.escape(lang["name"])}</text>'
            f'<text x="16" y="19" class="lang-pct">{html.escape(pct_str)}</text>'
            f"</g>"
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="320" height="165" viewBox="0 0 320 165" fill="none" role="img" aria-label="Top Languages for {html.escape(metrics['username'])}">
  <defs>
    <clipPath id="lang-bar-clip">
      <rect x="{bar_x:.0f}" y="{bar_y:.0f}" width="{bar_w:.0f}" height="{bar_h:.0f}" rx="5" ry="5"/>
    </clipPath>
  </defs>
  <style>
    .lang-name {{ font: 600 12.5px 'Segoe UI', Ubuntu, Sans-Serif; fill: {value}; }}
    .lang-pct {{ font: 500 11.5px 'Segoe UI', Ubuntu, Sans-Serif; fill: {text}; }}
  </style>
  <rect x="{bar_x:.0f}" y="{bar_y:.0f}" width="{bar_w:.0f}" height="{bar_h:.0f}" rx="5" ry="5" fill="{track}"/>
  <g clip-path="url(#lang-bar-clip)">
{chr(10).join(bar_rects)}
  </g>
{chr(10).join(legend_items)}
</svg>
"""


def render_streak_svg(metrics: dict[str, Any], palette: dict[str, str]) -> str:
    """Render 495x165 borderless 3-column Contribution Streak card (MarcZX10 parity)."""
    accent = palette["accent"]
    text = palette["text"]
    value = palette["value"]
    divider = palette["divider"]

    s = metrics["streaks"]
    today_iso = metrics["today_iso"]

    total_range = fmt_range(s["first_active"] or metrics["created_iso"], today_iso, today_iso)
    current_range = fmt_range(s["current_start"], s["current_end"], today_iso) if s["current"] > 0 else "No active streak"
    longest_range = fmt_range(s["longest_start"], s["longest_end"], today_iso) if s["longest"] > 0 else "—"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="495" height="165" viewBox="0 0 495 165" fill="none" role="img" aria-label="Contribution Streak for {html.escape(metrics['username'])}">
  <defs>
    <mask id="streak-ring-gap">
      <rect x="0" y="0" width="495" height="165" fill="white"/>
      <ellipse cx="247.5" cy="24" rx="14" ry="15" fill="black"/>
    </mask>
  </defs>
  <style>
    .big-num {{ font: 700 28px 'Segoe UI', Ubuntu, Sans-Serif; fill: {value}; }}
    .curr-num {{ font: 700 28px 'Segoe UI', Ubuntu, Sans-Serif; fill: {value}; }}
    .side-label {{ font: 600 13.5px 'Segoe UI', Ubuntu, Sans-Serif; fill: {text}; }}
    .curr-label {{ font: 700 13.5px 'Segoe UI', Ubuntu, Sans-Serif; fill: {accent}; }}
    .date-sub {{ font: 400 11.5px 'Segoe UI', Ubuntu, Sans-Serif; fill: {text}; }}
  </style>

  <!-- Vertical dividers -->
  <line x1="165" y1="26" x2="165" y2="140" stroke="{divider}" stroke-width="1"/>
  <line x1="330" y1="26" x2="330" y2="140" stroke="{divider}" stroke-width="1"/>

  <!-- Left column: Total Contributions -->
  <text x="82.5" y="72" text-anchor="middle" class="big-num">{html.escape(fmt_int(s["total"]))}</text>
  <text x="82.5" y="102" text-anchor="middle" class="side-label">Total Contributions</text>
  <text x="82.5" y="124" text-anchor="middle" class="date-sub">{html.escape(total_range)}</text>

  <!-- Center column: Current Streak -->
  <circle cx="247.5" cy="64" r="38" stroke="{accent}" stroke-width="4.5" fill="none" mask="url(#streak-ring-gap)"/>
  <g transform="translate(237.5, 11)">
    <path d="M10 1C10 1 16.5 6.4 16.5 12.2C16.5 15.9 13.6 18.8 10 18.8C6.4 18.8 3.5 15.9 3.5 12.2C3.5 9.8 4.8 7.5 6.2 6.1C6.2 8.2 7.5 9.4 8.6 9.4C7.9 6.4 9.1 3.3 10 1Z" fill="{accent}"/>
  </g>
  <text x="247.5" y="74" text-anchor="middle" class="curr-num">{html.escape(fmt_int(s["current"]))}</text>
  <text x="247.5" y="122" text-anchor="middle" class="curr-label">Current Streak</text>
  <text x="247.5" y="142" text-anchor="middle" class="date-sub">{html.escape(current_range)}</text>

  <!-- Right column: Longest Streak -->
  <text x="412.5" y="72" text-anchor="middle" class="big-num">{html.escape(fmt_int(s["longest"]))}</text>
  <text x="412.5" y="102" text-anchor="middle" class="side-label">Longest Streak</text>
  <text x="412.5" y="124" text-anchor="middle" class="date-sub">{html.escape(longest_range)}</text>
</svg>
"""


def main() -> None:
    username = os.environ.get("USERNAME", "Kuda-Gara25").strip()
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not token:
        print("ERROR: GITHUB_TOKEN environment variable is required.", file=sys.stderr)
        sys.exit(1)

    metrics = fetch_profile_metrics(username, token)
    STATS_DIR.mkdir(parents=True, exist_ok=True)

    outputs = {
        "overview": render_overview_svg,
        "top-langs": render_top_langs_svg,
        "streak": render_streak_svg,
    }

    for card_name, renderer in outputs.items():
        for mode, palette in THEMES.items():
            svg_content = renderer(metrics, palette)
            # Strict XML validation before writing
            ET.fromstring(svg_content)
            out_path = STATS_DIR / f"{card_name}-{mode}.svg"
            out_path.write_text(svg_content, encoding="utf-8")
            print(f"[OK] generated {out_path.relative_to(ROOT)} ({len(svg_content)} bytes)")

    print(
        f"[SUMMARY] user={username} stars={metrics['stars']} commits={metrics['commits']} "
        f"prs={metrics['prs']} issues={metrics['issues']} contrib_total={metrics['streaks']['total']} "
        f"current_streak={metrics['streaks']['current']} longest_streak={metrics['streaks']['longest']}"
    )


if __name__ == "__main__":
    main()
