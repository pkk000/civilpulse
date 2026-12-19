import html
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from pathlib import Path

JOBS_FILE = Path("jobs.json")

FEEDS = [
    ("Latest Job", "https://www.freejobalert.com/feed/"),
]

# Whole-word regex prevents false matches like "project" matching "je"
KEYWORD_PATTERN = re.compile(
    r"\b(civil|engineer|engineering|je|ae|ssc|rrb|bhel|gate|mpesb|dsssb|nhai|pwd|cpwd|admit card|answer key|result)\b",
    re.IGNORECASE,
)

def classify(title: str, default_cat: str) -> str:
    t = title.lower()
    if "admit card" in t or "hall ticket" in t:
        return "Admit Card"
    if "answer key" in t:
        return "Answer Key"
    if "result" in t or "merit list" in t:
        return "Result"
    return default_cat

def fetch_feed(url: str, default_cat: str) -> list[dict]:
    items = []
    req = urllib.request.Request(url, headers={"User-Agent": "CivilPulseBot/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        root = ET.fromstring(resp.read())

    for item in root.findall(".//item"):
        raw_title = (item.findtext("title") or "").strip()
        title = html.unescape(re.sub(r"<[^>]+>", "", raw_title)).strip()
        link = (item.findtext("link") or "").strip()
        if not title or not link.startswith(("http://", "https://")):
            continue
        if not KEYWORD_PATTERN.search(title):
            continue
        items.append({
            "title": title,
            "organization": "Govt / PSU Notification",
            "category": classify(title, default_cat),
            "qualification": "See Official Notice",
            "last_date": "Check Link",
            "url": link,
        })
    return items

def main():
    existing = []
    if JOBS_FILE.exists():
        try:
            data = json.loads(JOBS_FILE.read_text(encoding="utf-8"))
            existing = data.get("jobs", []) if isinstance(data, dict) else data
        except (json.JSONDecodeError, OSError) as exc:
            print(f"Warning: could not parse existing {JOBS_FILE}: {exc}")

    fetched = []
    for default_cat, url in FEEDS:
        try:
            fetched.extend(fetch_feed(url, default_cat))
        except Exception as exc:
            print(f"Skipping {url}: {exc}")

    seen = set()
    merged = []
    for job in fetched + existing:
        url = job.get("url")
        if url and url not in seen:
            seen.add(url)
            merged.append(job)

    merged = merged[:50]

    # Skip rewriting if nothing changed so GitHub Actions doesn't make empty commits
    if JOBS_FILE.exists() and merged == existing:
        print("No new jobs found; jobs.json unchanged.")
        return

    ist = timezone(timedelta(hours=5, minutes=30))
    output = {
        "last_updated": datetime.now(ist).strftime("%Y-%m-%d %H:%M IST"),
        "jobs": merged,
    }
    JOBS_FILE.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Saved {len(output['jobs'])} notifications to {JOBS_FILE}")

if __name__ == "__main__":
    main()
