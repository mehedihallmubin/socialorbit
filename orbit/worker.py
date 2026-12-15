"""Background worker for SocialOrbit.

One thread owns the browser and does every job in order:
- queued posts, one account at a time
- notification collection for enabled accounts
- single jobs from the dashboard (open account, collect now, reply)

Nothing here runs in parallel. That is deliberate: blasting many
accounts at once is what gets accounts flagged.
"""

import queue
from datetime import datetime
import threading
import time

from . import autopilot

COLLECT_EVERY_SECONDS = 30 * 60  # collect notifications every 30 minutes

# v2: scheduling runs through the content pipeline (idea -> draft ->
# QC -> scheduled -> posted). Safety gate: nothing scheduled is sent
# unless the user switched autopilot ON in the dashboard
# (settings.autopilot_enabled, default OFF). With it OFF the pipeline
# is draft/QC only - a human still presses Post now.


class Worker(threading.Thread):
    def __init__(self, db, data_dir, executable_path=None):
        super().__init__(daemon=True, name="socialorbit-worker")
        self.db = db
        self.data_dir = data_dir
        self.executable_path = executable_path
        self.jobs = queue.Queue()
        # Imported here so the dashboard/autopilot logic still runs
        # (and tests pass) on a machine without Playwright installed.
        # Without it, browser jobs fail cleanly and are logged.
        try:
            from .browser import OrbitBrowser
            self.browser = OrbitBrowser(
                data_dir, executable_path=executable_path)
        except Exception as exc:  # noqa: BLE001
            self.browser = None
            db.log("Browser unavailable (install Playwright): %s" % exc)
        self._stop = threading.Event()
        self._last_collect = 0.0

    def enqueue(self, job):
        """job is a dict: {"type": "open"|"collect"|"reply", ...}."""
        self.jobs.put(job)

    def stop(self):
        self._stop.set()
        try:
            self.browser.stop()
        except Exception:
            pass

    # -- main loop -----------------------------------------------------
    def run(self):
        while not self._stop.is_set():
            try:
                job = self.jobs.get(timeout=10)
                self._handle_job(job)
            except queue.Empty:
                pass
            except Exception as exc:  # noqa: BLE001 - worker must not die
                self.db.log("Worker error: %s" % exc)
            self._safe(self._autopilot_tick, "Autopilot run")
            self._safe(self._post_queued, "Post run")
            self._safe(self._post_scheduled, "Scheduled run")
            self._safe(self._collect_if_due, "Collect run")

    def _safe(self, fn, label):
        """Run one step; log the error instead of killing the worker."""
        try:
            fn()
        except Exception as exc:  # noqa: BLE001 - worker must not die
            self.db.log("%s error: %s" % (label, exc))

    def _pause(self, seconds):
        """Sleep in 1-second steps so a stop request is noticed
        quickly instead of sleeping through the whole pause."""
        for _ in range(int(seconds)):
            if self._stop.is_set():
                return False
            time.sleep(1)
        return not self._stop.is_set()

    # -- jobs ----------------------------------------------------------
    def _handle_job(self, job):
        if self.browser is None:
            self.db.log("Job skipped: browser unavailable")
            return
        kind = job.get("type")
        if kind == "open":
            account = self.db.get_account(job["account_id"])
            if account:
                url = self.browser.open_account(account)
                self.db.log("Opened %s (%s)" % (account["name"], url))
        elif kind == "collect":
            self._collect_all()
        elif kind == "reply":
            note = self.db.get_notification(job["notification_id"])
            if not note:
                return
            account = self.db.get_account(note["account_id"])
            if not account:
                return
            ok, error = self.browser.reply(account, note["url"], job["text"])
            if ok:
                self.db.mark_notification_seen(note["id"])
                self.db.log("Replied on %s" % account["name"])
            else:
                self.db.log("Reply failed on %s: %s" % (account["name"], error))

    # -- queued posts --------------------------------------------------
    def _post_queued(self):
        for post in self.db.queued_posts():
            if self._stop.is_set():
                return
            self._send_post(post)

    # -- scheduled posts (v2 pipeline) ---------------------------------
    def _post_scheduled(self):
        """Legacy scheduled posts: only when autopilot is ON."""
        if not self.db.autopilot_enabled():
            return
        for post in self.db.due_posts():
            if self._stop.is_set():
                return
            self._send_post(post)

    def _autopilot_tick(self):
        """Hand due, QC-passed pipeline items to the normal post queue.

        Gates, all must pass: autopilot toggle ON, stage scheduled,
        time due, QC passed (or explicit human override), inside the
        Brain posting window, pacing gap + daily cap per account.
        Blocked items stay scheduled; the reason is logged once per tick.
        """
        if not self.db.autopilot_enabled():
            return
        settings = self.db.get_settings()
        for item in self.db.due_content_items():
            if self._stop.is_set():
                return
            if not item["qc_passed"] and not item["qc_override"]:
                self.db.log(
                    "Autopilot held item #%d: QC not passed" % item["id"])
                continue
            targets = [self.db.get_account(a) for a in item["account_ids"]]
            targets = [a for a in targets if a and a["enabled"]]
            if not targets:
                self.db.log(
                    "Autopilot held item #%d: no enabled account"
                    % item["id"])
                continue
            blocked = None
            for account in targets:
                brain = autopilot.merged_brain(
                    self.db.get_brain(None),
                    self.db.get_brain(account["id"]))
                windows = autopilot.parse_windows(brain.get("windows", ""))
                if not autopilot.in_window(windows, datetime.now()):
                    blocked = "outside posting window for %s" % account["name"]
                    break
                last, today = self.db.account_post_stats(account["id"])
                reason = autopilot.pacing_block_reason(last, today, settings)
                if reason:
                    blocked = "%s: %s" % (account["name"], reason)
                    break
            if blocked:
                self.db.log(
                    "Autopilot held item #%d: %s" % (item["id"], blocked))
                continue
            post_id = self.db.add_post(
                item["text"], item["media_path"],
                [a["id"] for a in targets])
            self.db.update_content_item(
                item["id"], stage="posted", post_id=post_id)
            self.db.log(
                "Autopilot queued item #%d as post #%d (%d account(s))"
                % (item["id"], post_id, len(targets)))

    # -- sending one post ----------------------------------------------
    def _send_post(self, post):
        if self.browser is None:
            self.db.set_post_status(
                post["id"], "failed", "browser unavailable")
            return
        self.db.set_post_status(post["id"], "posting")
        posted_any = False
        last_error = ""
        targets = []
        for account_id in post["account_ids"]:
            account = self.db.get_account(account_id)
            if account and account["enabled"]:
                targets.append(account)
        for index, account in enumerate(targets):
            if self._stop.is_set():
                break
            ok, error = self.browser.post(
                account, post["text"], post["media_path"]
            )
            if ok:
                posted_any = True
                self.db.log(
                    "Posted to %s (post #%d)" % (account["name"], post["id"])
                )
            else:
                last_error = error
                self.db.log(
                    "Post failed on %s: %s" % (account["name"], error)
                )
            # Pause between accounts - never post to two at once.
            # No pause after the last one: the post is done.
            if index < len(targets) - 1:
                self._pause(20)
        if posted_any:
            self.db.set_post_status(post["id"], "posted")
        else:
            self.db.set_post_status(
                post["id"], "failed", last_error or "no account posted"
            )

    # -- notification collection ---------------------------------------
    def _collect_if_due(self):
        now = time.time()
        if now - self._last_collect >= COLLECT_EVERY_SECONDS:
            self._last_collect = now
            self._collect_all()

    def _collect_all(self):
        if self.browser is None:
            return
        targets = [
            a for a in self.db.list_accounts() if a["enabled"]
        ]
        for index, account in enumerate(targets):
            if self._stop.is_set():
                return
            try:
                items = self.browser.collect_notifications(account)
                for item in items:
                    self.db.add_notification(
                        account["id"], "notification", item["text"], item["url"]
                    )
                self.db.log(
                    "Collected %d items from %s" % (len(items), account["name"])
                )
            except Exception as exc:  # noqa: BLE001 - one bad account
                self.db.log(
                    "Collect failed on %s: %s" % (account["name"], exc)
                )
            # Pause between accounts. No pause after the last one.
            if index < len(targets) - 1:
                self._pause(10)
