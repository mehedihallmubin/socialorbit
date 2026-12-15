# Security Policy

SocialOrbit runs locally on your own PC and works inside your
logged-in social media sessions. There is no SocialOrbit server,
no cloud account, and no telemetry. That design keeps your data
with you - and makes your PC and data folder the things to
protect.

## Safety essentials

- **Local only.** The dashboard binds to `127.0.0.1:8765`. Never
  port-forward it, expose it through a tunnel or public proxy, or
  rebind it to `0.0.0.0`. Anyone who can reach the dashboard can
  post as you. Keep your firewall on; SocialOrbit needs no
  inbound rules.
- **No secrets in code or repo.** SocialOrbit stores no passwords
  and no API keys. Never add passwords, tokens or keys to the
  code, the Brain, posts, issues or commits. If a secret is ever
  committed, treat it as leaked: rotate it immediately, then
  clean the history.
- **Sessions stay private.** Logins live in the Chromium profile
  in the data folder (`%APPDATA%\SocialOrbit` on Windows).
  Anyone with that folder can act as you. Never share, commit or
  upload it; `.gitignore` excludes profiles, sessions and
  databases.
- **Official downloads only.** Get SocialOrbit only from
  https://github.com/mehedihallmubin/socialorbit and prefer
  building from source (`build.bat`). Verify downloads against
  the repository; modified copies from elsewhere could steal
  your sessions.
- **Stay updated.** Keep Python, Playwright and Chromium current
  (`pip install -U playwright`, then
  `python -m playwright install chromium`).
- **Account safety.** Use strong unique passwords and two-factor
  authentication on every connected account. Autopilot is OFF by
  default and paces posts slowly with daily caps - keep it that
  way. Automated posting can conflict with platform terms; you
  are responsible for your accounts and for respecting each
  site's rules. SocialOrbit does not bypass CAPTCHAs or identity
  checks.
- **Backups.** Back up the data folder to a private, preferably
  encrypted location, and protect the backup like the original.

## If an account is compromised

1. Stop SocialOrbit; disconnect the PC if something is posting
   without you.
2. From a clean device, change the password and revoke active
   sessions on the platform.
3. Enable or reset two-factor authentication.
4. Delete the Chromium profile in the data folder; log in fresh
   only after the password change.
5. Review the dashboard Activity log.

## Reporting a vulnerability

Please do not open a public issue with exploit details.

- Preferred: GitHub private vulnerability reporting on this
  repository (Security tab -> "Report a vulnerability"), if
  enabled.
- Otherwise, contact the maintainer privately through GitHub
  before disclosing publicly, with steps to reproduce and the
  impact you observed.

Please allow reasonable time for a fix before public disclosure.
Reports about the local-only design (for example, ways the
dashboard could be reached from the network) are especially
welcome.
