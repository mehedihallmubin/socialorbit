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

The dashboard is one compact page that fills your screen: a live
stats strip (accounts, autopilot, queue, schedule, unseen) over a
grid of option cards. Each card shows a summary and what it does,
and its edit form opens only when you click **Open/Edit**. Pick a
premium theme in the header: Dark,
Light, Midnight Gold, Royal Purple or Emerald Noir (remembered
on your PC).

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

## Safety & Security Guide

SocialOrbit runs on your own PC and holds your logged-in sessions,
so treat the PC and the data folder like your passwords.

**Keep it local**
- The dashboard binds to `127.0.0.1` only (http://127.0.0.1:8765).
  It is meant for this PC alone - never port-forward it, never put
  it behind a tunnel or public reverse proxy, and never change the
  bind address to `0.0.0.0`. Anyone who can reach the dashboard
  can post as you.
- Keep your firewall on. SocialOrbit needs no inbound rules; if
  Windows asks to allow it through the firewall for public networks,
  say no.

**Protect your logins**
- SocialOrbit stores no passwords and no API keys. Logins live in
  the Chromium profile inside the data folder
  (`%APPDATA%\SocialOrbit` on Windows). Anyone who copies that
  folder can act as you on those sites - never share it, never
  commit it, never upload it anywhere. `.gitignore` already
  excludes profiles, sessions and databases from the repo.
- Never put passwords, tokens or API keys into the code, the
  Brain, posts, or this repository. If a secret ever lands in a
  commit, treat it as leaked: change it immediately, then clean
  the history.
- Use strong, unique passwords and two-factor authentication on
  every account you connect.

**Install safely**
- Only download SocialOrbit from the official repository:
  https://github.com/mehedihallmubin/socialorbit
- Verify what you downloaded: compare the files with the repo,
  and be suspicious of "prebuilt" copies from other sites, chats
  or file-sharing links - a modified copy could steal your
  sessions. Building from source with `build.bat` is the safest
  route.
- Keep Python, Playwright and Chromium updated
  (`pip install -U playwright`, then
  `python -m playwright install chromium`) so browser security
  fixes reach you.

**Autopilot and platform rules**
- Autopilot is OFF by default and posts slowly, one account at a
  time, with pacing gaps and daily caps. Keep it that way: fast,
  parallel or round-the-clock posting is what gets accounts
  flagged or banned.
- Automated posting can conflict with a platform's terms of
  service. You are responsible for your accounts: use your own
  accounts only, post your own content, respect each site's
  rules, and accept that a platform may limit or ban an account
  that behaves like a bot. SocialOrbit will not bypass CAPTCHAs
  or identity checks - do those yourself.

**Backups**
- Back up the data folder (`%APPDATA%\SocialOrbit`) somewhere
  private (encrypted drive or folder). It holds your database,
  Brain rules and logins. Keep the backup as private as the
  original.

**If an account is compromised**
1. Stop SocialOrbit and disconnect the PC from the internet if
   something is actively posting without you.
2. From a clean device, change the account password and revoke
   active sessions on that platform.
3. Turn on / reset two-factor authentication.
4. Delete the Chromium profile in the data folder and log in
   fresh only after the password change.
5. Check the Activity log in the dashboard to see what was done.

**Reporting security issues**
- Do not open a public issue with exploit details. Use GitHub's
  private vulnerability reporting on the repository (Security tab
  -> "Report a vulnerability") if available, or contact the
  maintainer privately first. See `SECURITY.md`.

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
## Dashboard pages

Sidebar navigation: Home, Dashboard, Social Accounts, Content, Analytics,
Automation, Settings, Help. Home shows the welcome banner, live stat cards,
the option-card grid, a Quick Setup guide, recent activity and a queue
preview. Social Accounts has platform connect buttons and an accounts table
(status, category, on/off, posts sent — followers are not collected, shown
as —). Content adds an editor toolbar, Brain hashtag/hook suggestions,
drag-and-drop media, instant preview and character/hook meters. Automation
has the autopilot switch, queue timeline, rule summary and AI Brain persona
sliders (creativity/formality/tone, saved in settings). Five premium themes:
Dark, Light, Midnight Gold, Royal Purple, Emerald Noir.
