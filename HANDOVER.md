# SocialOrbit — Handover

Built 2026-12-01 (night) for Sir's order: a simple, LIGHT PC program
to manage his personal 26 social media accounts. No APIs, no developer
accounts, no GitHub repo, no passwords stored anywhere.

## Change 2026-12-01 - scheduling is now "Coming soon"

On Sir's latest order, scheduling is back as "Coming soon" (it was
removed entirely a few minutes earlier, then restored this way).
Version 1 is still post-now only, but the Schedule option is visible
in the dashboard - disabled, labelled "Coming soon". The scheduler
code is present in `orbit/worker.py` behind a
`SCHEDULING_ENABLED = False` flag, and `scheduled_at` is back in the
database (with a migration for databases made by the removal build),
so the schema is ready. The server refuses any scheduled post with
"scheduling is coming soon", and the worker never picks one up while
the flag is off. When scheduling is turned on later, the files for
scheduled posts will live in Google Drive and the agent will fetch
them from there.

## Change 2026-12-01 - scheduling removed (superseded)

On Sir's order ("Schedule er option bad"), post scheduling was
removed entirely. Version 1 is post-now only: the schedule time input
and the scheduled-posts list are gone from the dashboard, the worker
has no scheduler logic, and `scheduled_at` is gone from the database
and the API. Post-now, the notification collector, comment replies,
accounts, and the activity log are unchanged. Re-verified after the
removal: py_compile, node --check, dashboard + API round-trip
(create a post with no schedule field -> queued immediately).

**This removal was superseded minutes later by the "Coming soon"
change above - scheduling is restored, inactive, and visible.**

## What was built

- **Name:** SocialOrbit (checked: no well-known product uses the exact
  name "SocialOrbit". Several small tools use "Orbit" in the same space
  - Orbit Connect, Orbit Cue, Orbit360 - but none is "SocialOrbit".)
- **Stack:** Python 3.11+ + Playwright (Chromium, persistent profile)
  + SQLite (stdlib) + stdlib http.server dashboard. One dependency:
  `playwright`. No Flask, no Electron, no heavy framework.
- **Files:** `app.py`, `orbit/` (db, browser, human, sites, worker,
  server), `dashboard/` (index.html, style.css, app.js),
  `requirements.txt`, `build.bat`, `README.md`.
- **Total code:** ~1,450 lines (Python + dashboard JS/CSS/HTML).

## Optimization 2026-12-01 - code made cleaner and lighter

On Sir's order ("shob feature gulor code lekho, shob optimize koro"):
all features kept, no behaviour changed. What was tightened:
- `orbit/db.py` - one shared `_post()` row helper replaces four copies
  of the same dict + JSON parsing; `set_post_status` and
  `reset_stuck_posts` are one query each now (was two); removed the
  unused `get_post()`; added `get_notification()` so the worker finds
  a notification by id instead of scanning the whole list.
- `orbit/worker.py` - one `_safe()` helper replaces four copies of the
  same try/except in the main loop; reply jobs use `get_notification()`.
- `orbit/server.py` - one `_route()` helper replaces five copies of
  the same path check; removed the unused `CHUNK` constant; the status
  endpoint counts queued posts directly.
- `orbit/browser.py` - removed four redundant `start()` calls (the
  `page` property already starts the browser when needed).
- `orbit/human.py` - `click_like_human` normalizes a selector to a
  Locator first, so the hover/click code exists once, not twice.
- `orbit/sites.py` - X and twitter.com were the same entry twice; now
  twitter is copied from the X entry.
- `dashboard/app.js` - one `renderList()` helper replaces three copies
  of the same clear-and-fill list code; the five sections now load in
  parallel instead of one after another.
- `dashboard/style.css` - removed a duplicate disabled-button rule.
- `app.py` unchanged (it was already short and clean).
- Total code lines: 1,488 -> 1,448 (40 lines saved), same features,
  same one dependency (playwright). Re-verified after the cleanup:
  py_compile, node --check, dashboard + API round-trip, schedule
  still refused, worker fails cleanly with no display, crash recovery
  still works.

## What was tested (on this Linux machine, 2026-12-01)

| Test | Result |
| --- | --- |
| `python -m py_compile` on all Python files | PASS |
| `node --check dashboard/app.js` | PASS |
| Dashboard server start + `GET /` / `/style.css` / `/app.js` | 200, title "SocialOrbit" renders |
| API: status, add/list accounts, create/list posts | PASS, real JSON round-trips |
| Worker picks up a queued post, fails cleanly when no display exists, logs the error, never crashes | PASS (failure was expected here - no X server on this machine) |
| Crash recovery: a post stuck in "posting" returns to "queued" on restart | PASS |
| Playwright smoke test vs a LOCAL test page (no internet): browser launch, open account, collect 3 notifications, post flow (type + click Post), reply flow | **4/4 PASS** |

Two real bugs were found and fixed during testing: the worker could
die on a browser-launch failure (now wrapped), and reply() typed into
the wrong box when a page had both a composer and a reply field (now
prefers the reply box).

## What was NOT tested - read this before install

- **Real logins on real social sites were NOT tested.** They cannot
  be tested from here - they need his PC and his accounts. The first
  login on each site happens on his PC tomorrow morning.
- **Posting and notification collection on real sites were NOT
  tested.** They are best-effort: the app looks for the usual
  composer box and Post button. Sites change layouts; if a site does
  not work, its hints in `orbit/sites.py` need a small fix.
- **The Windows .exe was NOT built.** A Windows .exe cannot be built
  from Linux. `build.bat` builds it on his PC - it was written
  carefully but has not been run on Windows yet.
- **PyInstaller packaging was NOT tested end-to-end** for the same
  reason. If `build.bat` fails on his PC, the fallback is to run
  from source (`python app.py`) - that path was tested here.

## Honest limits (already told to Sir)

- 100-200 sub-agents at once on one PC will not run - RAM/CPU.
  This v1 runs ONE job at a time, slowly, on purpose.
- Sites can detect automation. Slow, human-like pace lowers the
  risk but does not remove it. If a site asks "confirm it is you",
  he must do it himself in the browser window.
- PC must stay on (screen off is fine). Sleep mode stops everything.
- 50-100 brands is a later version. V1 is built for his personal
  26 accounts.

## Morning install (summary - full steps in README.md)

1. Install Python 3.11+ from python.org, tick "Add Python to PATH".
2. Copy the `socialorbit` folder to the PC.
3. Double-click `build.bat`, wait for "Done".
4. Double-click `dist\SocialOrbit.exe`, dashboard opens.
5. Add accounts, click Open, log in once each.

## Final version 2026-12-01 (audit + user-friendly UI)

Sir's order: make everything user-friendly first (UI design onward),
then fix every bug and verify every function - no rewrite, same code.

### UI redesign (ui-ux-pro-max design system: Minimalism / Swiss Style)

- `dashboard/style.css` - full redesign, same plain CSS (no framework,
  light mode only, no dark mode yet). Design tokens as CSS variables:
  blue primary #2563EB, danger #DC2626, ink #0F172A, muted #475569.
  Sticky header with the status as a pill, 16px base / 1.5 line-height,
  cards 12px radius with consistent 20px padding, 44px minimum touch
  targets, full-width main buttons on phones, account rows stack on
  phones, visible focus rings, `prefers-reduced-motion` respected.
- `dashboard/app.js` - text only, behaviour unchanged: empty states
  now guide the user ("No accounts yet. Add a site above, then click
  Open and log in once."), status line says what to do next when there
  are no accounts yet, empty lists render as a styled dashed box.
  No demo/fake data anywhere - empty states are honest.
- `dashboard/index.html` - NOT touched (live typing in progress).
  The redesign works through style.css + app.js only. Tailwind was
  not added: it needs an index.html edit (CDN link / classes).

### Bugs found and fixed in this audit

1. `orbit/server.py` `_save_upload` - uploaded files were corrupted:
   the trailing multipart boundary (`\r\n--marker--\r\n`) was never
   stripped, so those bytes were saved into every uploaded file.
   Fixed by cutting at the last boundary marker. Verified: uploaded
   file bytes are now byte-identical to the original.
2. `orbit/server.py` `_save_upload` - a second upload with the same
   filename overwrote the first post's media. Fixed with a
   millisecond timestamp prefix on saved files.
3. `orbit/server.py` `_read_json` - malformed JSON crashed the request
   (connection dropped, no answer). Now returns a clean 400.
4. `orbit/server.py` `/api/posts` - bad `account_ids` (not a list, or
   non-number entries) and whitespace-only text crashed the request.
   Now validated, clean 400.
5. `orbit/server.py` `_send_file` - a missing dashboard file crashed
   the request. Now returns 404 JSON.
6. `orbit/db.py` `add_notification` - the 24h dedup window compared
   local-time `created_at` against UTC `datetime('now')`, so in Dhaka
   it was really 30 hours. Now uses localtime.
7. `orbit/human.py` `wait_for_any` - an empty selector list would
   divide by zero. Now returns None.
8. `app.py` - the browser opened before the server was listening, so
   the first load could fail with "connection refused". The server now
   starts in a thread first; a busy port exits 1 with a clear message.
   Two shutdown bugs found while fixing this: the first 2-second
   liveness join was outside the KeyboardInterrupt handler (Ctrl+C in
   the first 2 seconds killed the app with a traceback), and a
   `return 0` in the `finally` block overrode the busy-port `return 1`.
   Both fixed; Ctrl+C now exits 0 with "SocialOrbit stopped.".
9. `orbit/worker.py` - a 20s (posts) / 10s (collect) pause ran after
   the LAST account too, and sleeps ignored stop requests. Pauses now
   run only between accounts and check stop every second.
10. `dashboard/app.js` `refreshAll` - one failing section rejected the
    whole refresh (unhandled promise rejection). Now caught.

### Final verification (this Linux machine, 2026-12-01)

45 checks, **45 passed, 0 failed** (test script kept in /tmp, not in
the app): py_compile all Python files, node --check app.js, dashboard
serves 200, all API round-trips (status, accounts add/list/toggle/
delete, post create/list, upload exact bytes + same-name collision,
schedule refused 400, bad input 400s, unknown route 404, notifications
list/seen/reply, collect, activity), multi-account post end to end
against a LOCAL test site (post reached account A then B in order,
31.6s apart, disabled account got nothing, status "posted"), failing
post on a composer-less page fails cleanly, collect stored 3 items per
enabled account, dedup works, reply reached the right account, open
logged, crash recovery resets a stuck post to queued, Playwright
smoke 4/4 + reply flow, app.py start/stop/busy-port.

### Still NOT tested - read this before install

- **Real logins, posting and collection on real social sites were NOT
  tested.** They cannot be tested from here - they need his PC and his
  accounts. The flows were verified end to end against a local test
  site only; real sites may need small hint fixes in `orbit/sites.py`.
- **The Windows .exe was NOT built.** It cannot be built from Linux.
  `build.bat` builds it on his PC - written carefully, not yet run.
- **PyInstaller packaging was NOT tested end-to-end** for the same
  reason. Fallback: run from source (`python app.py`).

## v2 autopilot layer - 2026-12-15 (Sir's order, Katran-inspired)

Sir ordered SocialOrbit first ("SocialOrbit-ta sobar age koro"),
inspired by the Katran autopilot reel, then: make it open source /
live ("Etake tumi open source koro, live koro"). GitHub public step
is handled by the parent agent - this build did NOT push.

### What was added (v1 untouched and working)

- `orbit/autopilot.py` (new, pure logic): Brain merge + markdown
  render, posting-window parsing, topic scoring (recency + Brain
  fit, banned = 0), manager QC checklist, pacing rules, analytics
  summary (7-day, best 3-hour posting block from real rows only),
  RSS/Atom parsing + fetch of user-configured feeds only.
- `orbit/db.py`: new tables `settings`, `brain`, `feeds`, `topics`,
  `content_items`, `analytics`. Existing v1 tables unchanged;
  old databases migrate by CREATE TABLE IF NOT EXISTS.
- Pipeline: idea -> draft -> QC -> scheduled -> posted. Scheduling
  re-runs QC fresh and blocks on failure (400 + checks) unless the
  user explicitly overrides; overrides are flagged + logged.
  Editing draft text invalidates an old QC pass. Direct scheduled
  posts via /api/posts stay refused (QC bypass).
- Worker `_autopilot_tick`: hands due QC-passed items to the normal
  post queue only when `autopilot_enabled` is ON (default OFF),
  inside Brain windows, respecting min gap (default 180 min) and
  daily cap (default 3/account). Blocked items stay scheduled with
  the reason in the activity log.
- Dashboard: Autopilot toggle + pacing, Brain editor (global +
  per-account), Research (manual topics + feeds), Content pipeline
  with QC results, Scheduling queue, Analytics (manual + CSV).
  English UI, inline SVG icons, no emoji, honest empty states.
- Brain mirrored to `brain.md` in the data folder on every save.
- Worker no longer dies without Playwright: browser jobs fail
  cleanly and are logged; dashboard/autopilot logic still runs.

### Safety

Autopilot default OFF = draft/QC only. No contacting anyone. No
fake numbers: analytics/scores come from real logged/configured
data only. Feed fetch is a plain GET of URLs the user configured;
no ToS-violating scraping built in.

### Verification (2026-12-15, this Linux machine)

- `python -m unittest discover tests` - **11 tests, all pass**
  (windows, scoring, QC pass/fail, pacing, analytics empty + best
  block, RSS parse, settings default OFF, Brain merge, topic
  dedupe, pipeline due/queue, full API gate incl. override +
  analytics + toggle, worker gate OFF never queues / ON queues).
- Headless start: `python app.py --no-browser` serves dashboard,
  `/api/status` shows `"autopilot": false`, settings defaults sane.
- `node --check dashboard/app.js` pass; py_compile all files pass.

### Open-source prep

- Secret scan of the whole folder: **clean**. Only matches were the
  words "password(s) stored" in docs and "Design tokens" in
  HANDOVER. No API keys, tokens, personal emails/phones, .env,
  session files or databases in the tree.
- `LICENSE` added: MIT, copyright Al Mubin.
- `.gitignore` added: secrets, .env, keys, databases, browser
  profile/sessions, media, brain.md, caches, build output.
- README polished: v2 features, install/run, honest limits,
  contributing note.

### Still needs his PC / accounts

- Real logins, real posting/collection on real sites (unchanged
  from v1 - best-effort selectors in `orbit/sites.py`).
- Windows .exe build via `build.bat` on IONE (cannot build here).
- He fills the Brain, adds feeds/topics, logs real analytics, and
  decides when to switch Autopilot ON.
- PC must stay on (screen off fine, sleep stops everything).
  Automation detection risk is lowered by slow pacing, not removed.
