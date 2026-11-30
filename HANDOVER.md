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
- **Total code:** ~1,350 lines (Python + dashboard JS/CSS/HTML).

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
