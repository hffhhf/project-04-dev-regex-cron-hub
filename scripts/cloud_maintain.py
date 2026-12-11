#!/usr/bin/env python3
"""Cloud automated maintenance script for GitHub Pages static micro-sites."""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO_FULL = os.environ.get("GITHUB_REPOSITORY", f"hffhhf/{ROOT.name}")
OWNER, REPO_NAME = REPO_FULL.split("/", 1) if "/" in REPO_FULL else ("hffhhf", ROOT.name)
SITE_URL = f"https://{OWNER}.github.io/{REPO_NAME}/"

REQUIRED_MARKERS = [
    ("Aliyun referral (5iuouy4w)", "5iuouy4w"),
    ("Tencent CPS key (eeb151ea7798c3db31bbceec86cdeec9)", "eeb151ea7798c3db31bbceec86cdeec9"),
    ("Tencent CPS #1 (redirect=2446)", "redirect=2446"),
    ("Tencent CPS #2 (redirect=5333)", "redirect=5333"),
]


def ensure_seo_files(today: str, force_refresh: bool) -> list[str]:
    changed: list[str] = []
    robots_path = ROOT / "robots.txt"
    robots_content = f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}sitemap.xml\n"
    if not robots_path.exists() or robots_path.read_text(encoding="utf-8") != robots_content:
        robots_path.write_text(robots_content, encoding="utf-8")
        changed.append("robots.txt")

    sitemap_path = ROOT / "sitemap.xml"
    is_monday = dt.datetime.now(dt.timezone.utc).weekday() == 0
    if not sitemap_path.exists() or is_monday or force_refresh:
        sitemap_content = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            "  <url>\n"
            f"    <loc>{SITE_URL}</loc>\n"
            f"    <lastmod>{today}</lastmod>\n"
            "    <changefreq>weekly</changefreq>\n"
            "    <priority>1.0</priority>\n"
            "  </url>\n"
            "</urlset>\n"
        )
        if not sitemap_path.exists() or sitemap_path.read_text(encoding="utf-8") != sitemap_content:
            sitemap_path.write_text(sitemap_content, encoding="utf-8")
            changed.append("sitemap.xml")
    return changed


def audit_local_files() -> list[str]:
    issues: list[str] = []
    for rel in ("index.html", "config/monetization.json"):
        path = ROOT / rel
        if not path.exists():
            issues.append(f"Missing required file: {rel}")
            continue
        text = path.read_text(encoding="utf-8")
        for label, marker in REQUIRED_MARKERS:
            if marker not in text:
                issues.append(f"{rel} missing {label}")
    cfg_path = ROOT / "config" / "monetization.json"
    if cfg_path.exists():
        try:
            json.loads(cfg_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            issues.append(f"Invalid JSON in config/monetization.json: {exc}")
    return issues


def check_live_site() -> tuple[list[str], dict[str, str]]:
    issues: list[str] = []
    meta = {"url": SITE_URL, "status": "unknown", "latency_ms": "-"}
    req = urllib.request.Request(
        SITE_URL,
        headers={"User-Agent": "CloudMaintainBot/1.0 (+https://github.com/hffhhf)"},
    )
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            elapsed = int((time.monotonic() - t0) * 1000)
            meta["status"] = str(resp.status)
            meta["latency_ms"] = f"{elapsed}ms"
            if resp.status != 200:
                issues.append(f"Live site returned HTTP {resp.status}")
            for label, marker in REQUIRED_MARKERS:
                if marker not in body:
                    issues.append(f"Live HTML missing {label}")
    except urllib.error.URLError as exc:
        issues.append(f"Live site unreachable: {exc}")
    return issues, meta


def write_summary(lines: list[str]) -> None:
    text = "\n".join(lines) + "\n"
    print(text)
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as fh:
            fh.write(text)


def main() -> int:
    today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    force_refresh = os.environ.get("FORCE_SITEMAP_REFRESH", "") == "1"
    changed = ensure_seo_files(today, force_refresh)
    local_issues = audit_local_files()
    live_issues, meta = check_live_site()
    all_issues = local_issues + live_issues

    lines = [
        f"## Cloud Maintenance Report: `{REPO_NAME}` ({today} UTC)",
        f"- **Live URL**: {meta['url']}",
        f"- **HTTP Status**: `{meta['status']}` (`{meta['latency_ms']}`)",
        f"- **SEO Files Updated**: {', '.join(changed) if changed else 'None (up-to-date)'}",
        f"- **Health**: {'PASS' if not all_issues else 'FAIL'}",
    ]
    if all_issues:
        lines.append("### Issues Found")
        lines.extend(f"- {item}" for item in all_issues)

    write_summary(lines)
    return 1 if all_issues else 0


if __name__ == "__main__":
    sys.exit(main())
