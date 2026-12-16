"""Autopilot layer for SocialOrbit v2 (Katran-inspired, safety-first).

Pure logic only: Brain rules, topic scoring, manager QC, posting
windows / pacing, analytics summary and RSS/Atom parsing. No network
posting happens here, and nothing in this module can publish: the
worker only hands a QC-passed, due item to the normal post queue
when the user has switched autopilot ON (default OFF).
"""

import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta

STAGES = ("idea", "draft", "qc", "scheduled", "posted", "rejected")
TOPIC_STATES = ("candidate", "selected", "rejected")

DEFAULT_SETTINGS = {
    "autopilot_enabled": "0",       # safety: OFF until the user turns it on
    "min_gap_minutes": "180",       # min gap between posts to one account
    "max_per_day_per_account": "3",  # daily cap per account
    # AI Brain persona tuning (0-100), saved from Automation page
    "persona_creativity": "50",
    "persona_formality": "50",
    "persona_tone": "50",
}

BRAIN_FIELDS = ("niche", "hooks", "banned", "windows", "notes")


def _parse_time(text):
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%dT%H:%M"):
        try:
            return datetime.strptime((text or "").strip(), fmt)
        except ValueError:
            continue
    return None


def _words(text):
    return set(re.findall(r"[a-z0-9]+", (text or "").lower()))


def split_lines(text):
    return [line.strip() for line in (text or "").splitlines() if line.strip()]


# -- Brain -------------------------------------------------------------

def brain_markdown(global_brain, account_brains, account_names):
    """Render the Brain as readable markdown (mirror of the DB rows)."""
    out = ["# SocialOrbit Brain", "",
           "Rules the autopilot reads before every run. Edit in the",
           "dashboard; this file is regenerated on every save.", ""]

    def section(title, brain):
        out.append("## " + title)
        for field in BRAIN_FIELDS:
            value = (brain or {}).get(field, "").strip()
            out.append("")
            out.append("### " + field.capitalize())
            out.append(value if value else "(not set)")
        out.append("")

    section("Global rules (all accounts)", global_brain)
    for account_id, brain in sorted(account_brains.items()):
        section("Account: %s" % account_names.get(account_id, account_id), brain)
    return "\n".join(out)


def merged_brain(global_brain, account_brain):
    """Account rules extend global rules; banned lists are unioned."""
    merged = {}
    for field in BRAIN_FIELDS:
        g = (global_brain or {}).get(field, "").strip()
        a = (account_brain or {}).get(field, "").strip()
        merged[field] = (g + "\n" + a).strip() if g and a else (a or g)
    return merged


def parse_windows(text):
    """'18:00-21:00' lines -> [(start_min, end_min), ...]. Bad lines skipped."""
    windows = []
    for line in split_lines(text):
        match = re.match(r"(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})", line)
        if not match:
            continue
        h1, m1, h2, m2 = (int(x) for x in match.groups())
        if h1 > 23 or h2 > 23 or m1 > 59 or m2 > 59:
            continue
        windows.append((h1 * 60 + m1, h2 * 60 + m2))
    return windows


def in_window(windows, when):
    """True if `when` (datetime) is inside any window. No windows = always."""
    if not windows:
        return True
    minute = when.hour * 60 + when.minute
    for start, end in windows:
        if start <= end:
            if start <= minute <= end:
                return True
        elif minute >= start or minute <= end:  # window crosses midnight
            return True
    return False


# -- Topic scoring -----------------------------------------------------

def score_topic(title, summary, published_at, brain, now=None):
    """0-100 score: recency (max 50) + fit with Brain niche/hooks (max 50).

    Honest scoring from real inputs only - no invented popularity data.
    """
    now = now or datetime.now()
    published = _parse_time(published_at)
    if published is None:
        recency = 10.0  # unknown age: low, not zero
    else:
        age_hours = max(0.0, (now - published).total_seconds() / 3600.0)
        recency = 50.0 * (0.5 ** (age_hours / 48.0))  # halves every 2 days
    brain_words = _words((brain or {}).get("niche", "")) | _words(
        (brain or {}).get("hooks", ""))
    topic_words = _words(title) | _words(summary)
    if brain_words and topic_words:
        overlap = len(brain_words & topic_words)
        fit = 50.0 * min(1.0, overlap / 5.0)
    else:
        fit = 0.0
    banned = [b.lower() for b in split_lines((brain or {}).get("banned", ""))]
    haystack = (title + " " + (summary or "")).lower()
    if any(b and b in haystack for b in banned):
        return 0.0
    return round(recency + fit, 1)


# -- Manager QC --------------------------------------------------------

def run_qc(text, media_path, brain, scheduled_at=None):
    """Manager QC checklist. Returns (passed, [{check, ok, detail}, ...]).

    Every rule comes from the Brain. A failed check blocks scheduling
    unless the user explicitly overrides (logged).
    """
    text = (text or "").strip()
    checks = []

    def add(check, ok, detail):
        checks.append({"check": check, "ok": bool(ok), "detail": detail})

    add("Text is not empty", bool(text), "%d characters" % len(text))
    add("Text length is sane (max 2200)", len(text) <= 2200,
        "%d / 2200" % len(text))
    banned = split_lines((brain or {}).get("banned", ""))
    hits = [b for b in banned if b.lower() in text.lower()]
    add("No banned words/topics from Brain", not hits,
        ("found: " + ", ".join(hits)) if hits else "clean")
    hooks = split_lines((brain or {}).get("hooks", ""))
    first_line = text.splitlines()[0] if text else ""
    if hooks:
        hook_words = set()
        for hook in hooks:
            hook_words |= _words(hook)
        add("Opening line uses a Brain hook style",
            bool(_words(first_line) & hook_words) or len(first_line) >= 20,
            "first line: %s" % first_line[:60])
    else:
        add("Opening line present", bool(first_line), first_line[:60])
    niche_words = _words((brain or {}).get("niche", ""))
    if niche_words:
        add("Mentions the account niche",
            bool(_words(text) & niche_words),
            "niche keywords: %s" % ", ".join(sorted(niche_words)[:6]))
    windows = parse_windows((brain or {}).get("windows", ""))
    if scheduled_at:
        when = _parse_time(scheduled_at)
        add("Scheduled inside a Brain posting window",
            when is not None and in_window(windows, when),
            scheduled_at if windows else "no windows set - any time allowed")
    add("No placeholder / demo text",
        not re.search(r"\b(lorem ipsum|todo|placeholder|demo text)\b",
                      text, re.IGNORECASE),
        "checked")
    return all(c["ok"] for c in checks), checks


# -- Pacing ------------------------------------------------------------

def pacing_block_reason(last_posted_at, posts_today, settings, now=None):
    """None if posting to this account is allowed now, else the reason."""
    now = now or datetime.now()
    try:
        max_per_day = int(settings.get("max_per_day_per_account", 3))
    except (TypeError, ValueError):
        max_per_day = 3
    try:
        min_gap = int(settings.get("min_gap_minutes", 180))
    except (TypeError, ValueError):
        min_gap = 180
    if posts_today >= max_per_day:
        return "daily cap reached (%d/%d)" % (posts_today, max_per_day)
    last = _parse_time(last_posted_at)
    if last and now - last < timedelta(minutes=min_gap):
        wait = min_gap - int((now - last).total_seconds() // 60)
        return "pacing gap: wait about %d more minutes" % max(wait, 1)
    return None


# -- Analytics ---------------------------------------------------------

def analytics_summary(rows, now=None):
    """7-day summary from real logged rows only.

    rows: dicts with views, likes, comments, recorded_at, posted_hour.
    Empty input returns an honest empty summary (zeros + no best block).
    """
    now = now or datetime.now()
    cutoff = now - timedelta(days=7)
    recent = []
    for row in rows:
        when = _parse_time(row.get("recorded_at"))
        if when and when >= cutoff:
            recent.append(row)
    summary = {
        "entries": len(recent),
        "views_7d": sum(int(r.get("views") or 0) for r in recent),
        "likes_7d": sum(int(r.get("likes") or 0) for r in recent),
        "comments_7d": sum(int(r.get("comments") or 0) for r in recent),
        "best_block": None,
        "by_day": {},
    }
    for row in recent:
        day = (row.get("recorded_at") or "")[:10]
        summary["by_day"][day] = summary["by_day"].get(day, 0) + int(
            row.get("views") or 0)
    # Best posting block: 3-hour bucket with the highest average views,
    # only from rows that know the hour the post went out.
    buckets = {}
    for row in recent:
        hour = row.get("posted_hour")
        if hour is None:
            continue
        bucket = (int(hour) // 3) * 3
        buckets.setdefault(bucket, []).append(int(row.get("views") or 0))
    if buckets:
        best = max(buckets, key=lambda b: sum(buckets[b]) / len(buckets[b]))
        summary["best_block"] = {
            "start_hour": best,
            "end_hour": best + 3,
            "avg_views": round(sum(buckets[best]) / len(buckets[best]), 1),
            "samples": len(buckets[best]),
        }
    return summary


# -- RSS / Atom ingestion (user-configured feeds only) -----------------

def parse_feed(xml_text):
    """Parse RSS 2.0 or Atom into [{title, url, summary, published_at}]."""
    root = ET.fromstring(xml_text)
    items = []

    def text_of(elem, names):
        for child in elem:
            tag = child.tag.rsplit("}", 1)[-1]
            if tag in names and child.text:
                return child.text.strip()
        return ""

    for elem in root.iter():
        tag = elem.tag.rsplit("}", 1)[-1]
        if tag not in ("item", "entry"):
            continue
        title = text_of(elem, ("title",))
        summary = text_of(elem, ("description", "summary", "content"))
        published = text_of(elem, ("pubDate", "published", "updated"))
        url = text_of(elem, ("link",))
        if not url:  # Atom link is an attribute
            for child in elem:
                if child.tag.rsplit("}", 1)[-1] == "link" and child.get("href"):
                    url = child.get("href")
                    break
        if title:
            items.append({
                "title": title,
                "url": url,
                "summary": re.sub(r"<[^>]+>", " ", summary)[:500].strip(),
                "published_at": _feed_date(published),
            })
    return items


def _feed_date(text):
    for fmt in ("%a, %d %b %Y %H:%M:%S %z", "%a, %d %b %Y %H:%M:%S %Z",
                "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            return datetime.strptime(text.strip(), fmt).strftime(
                "%Y-%m-%d %H:%M:%S")
        except (ValueError, AttributeError):
            continue
    return None


def fetch_feed(url, timeout=15):
    """Fetch one user-configured feed URL. Plain GET, honest user-agent."""
    request = urllib.request.Request(
        url, headers={"User-Agent": "SocialOrbit/2.0 (personal dashboard)"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(2_000_000).decode("utf-8", "ignore")


def now_text():
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
