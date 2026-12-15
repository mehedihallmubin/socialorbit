# SocialOrbit

A simple, light Windows program to manage your own social media
accounts. It works like a browser: you log into your accounts once
inside the app, and a helper works there slowly, like a person -
posting, collecting notifications and comments, and replying.

**No APIs. No developer accounts. No passwords stored.** Logins live
only in the Chromium profile on your own PC.

**Version 2 adds an autopilot layer** (research topics, a rules
"Brain", a content pipeline with a QC gate, scheduling queue and
analytics) - but it is **OFF by default**. Nothing posts by itself
until you switch Autopilot ON in the dashboard, and even then only
QC-passed items, slowly, inside your posting windows.

## What it does

- **Accounts** - add any social site (name + address). Open it, log in
  once, the login stays saved. Turn accounts on or off.
- **Post** - write text, attach one photo or video, pick accounts,
  post now. Posts go out one account at a time, slowly - never all
  at once.
- **Brain** - your rules in one place: niche, hook formats, banned
  words/topics, posting windows. Global rules plus per-account rules.
  Mirrored to `brain.md` in the data folder.
- **Research** - a topic queue. Add topics by hand, or add RSS/Atom
  feeds you follow and fetch candidates. Topics are scored by
  recency and fit with your Brain; banned topics score zero.
- **Content pipeline** - idea, draft, QC, scheduled, posted. The
  manager QC check runs your Brain rules and blocks scheduling when
  it fails, unless you explicitly override (overrides are logged).
- **Scheduling queue** - QC-passed items wait for their time, then
  post one account at a time with a pacing gap and a daily cap.
  Only while Autopilot is ON.
- **Analytics** - log real view/like/comment counts by hand or CSV
  import. Seven-day summary and best posting block are calculated
  from your logged numbers only - nothing is estimated or invented.
- **Notifications & comments** - all enabled accounts are visited and
  new notifications/comments are collected into one feed.
- **Reply** - reply to a comment from the feed.
- **Activity log** - everything the program did, with time.

## Install - tomorrow morning, step by step

Takes about 10-15 minutes the first time (Chromium download).

1. **Install Python 3.11 or newer**
   - Download from https://www.python.org/downloads/
   - During setup, tick **"Add Python to PATH"**. This is the one
     step people forget - without it nothing below works.
   - Check it worked: open Command Prompt and type `python --version`.
     It must print a version like `Python 3.12.x`.

2. **Get the SocialOrbit folder on the PC**
   - Copy the whole `socialorbit` folder to the PC (USB, Drive, or
     any way you like). Put it somewhere simple, e.g. Desktop.

3. **Build the program (one time)**
   - Double-click **`build.bat`** inside the folder.
   - It installs the one needed library (Playwright), downloads
     Chromium, then builds `dist\SocialOrbit.exe`.
   - Keep the Command Prompt open until it says "Done".

4. **Start it**
   - Double-click **`dist\SocialOrbit.exe`**.
   - The dashboard opens in your browser at
     http://127.0.0.1:8765 (only on this PC, nobody else can see it).

5. **Add your accounts**
   - In the dashboard, add each site (name + address), click **Open**,
     and log in inside the browser window that appears.
   - Do this once per account. The logins stay saved on the PC.
   - The browser window stays open while SocialOrbit runs - that is
     normal. Do not close it, the helper works in it.

6. **Use it**
   - Write a post, pick accounts, post now.
   - Click **Collect now** to fetch notifications, or wait - it
     collects by itself every 30 minutes.
   - Reply to comments from the feed.

## Run it without building (optional)

If you prefer to run from source instead of the .exe:

```
pip install -r requirements.txt
python -m playwright install chromium
python app.py
```

## Things to know

- **Keep the PC on.** Screen off is fine, but sleep mode stops
  everything - posts will not go out while asleep.
- **One account at a time.** The helper posts slowly on purpose.
  Fast, parallel posting is what gets accounts flagged.
- **Sites change their pages.** Posting and collecting are
  best-effort: they look for the usual composer box and buttons.
  If a site changes its layout, that site may need a small fix in
  `orbit/sites.py`.
- **Your accounts are yours.** If a site shows a "confirm it is you"
  check or a CAPTCHA, do it yourself in the browser window - the
  helper cannot and will not bypass those.
- **Data location (Windows):** `%APPDATA%\SocialOrbit` - database,
  uploaded media, and the browser profile with your logins.

## Files

| File | What it is |
| --- | --- |
| `app.py` | Starts the program |
| `orbit/db.py` | Database (accounts, posts, notifications, log) |
| `orbit/browser.py` | Browser automation (Chromium, human-like actions) |
| `orbit/human.py` | Slow typing and random pauses |
| `orbit/sites.py` | Per-site hints (Facebook, Instagram, YouTube, TikTok, X, LinkedIn) + generic fallback |
| `orbit/worker.py` | Background worker - queue, autopilot scheduler, collector |
| `orbit/autopilot.py` | Brain rules, topic scoring, QC gate, pacing, analytics, RSS parsing |
| `tests/test_autopilot.py` | Tests (`python -m unittest discover tests`) |
| `orbit/server.py` | Local dashboard server (127.0.0.1 only) |
| `dashboard/` | Dashboard page (HTML/CSS/JS, no framework) |
| `requirements.txt` | One dependency: playwright |
| `build.bat` | Builds `dist\SocialOrbit.exe` on Windows |

## Open source

SocialOrbit is open source under the MIT License (see `LICENSE`).
Copyright (c) 2026 Al Mubin.

Contributing: issues and pull requests are welcome. Keep it light -
Python standard library plus Playwright only, no heavy frameworks,
no fake/demo data, and autopilot safety gates stay default-OFF.
Run the tests before sending a change:
`python -m unittest discover tests`.

Please never commit secrets, session files, databases or browser
profiles - `.gitignore` already covers them. Logins belong only in
the Chromium profile on your own PC.
