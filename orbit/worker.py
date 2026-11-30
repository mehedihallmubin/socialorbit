"""Background worker for SocialOrbit.

One thread owns the browser and does every job in order:
- queued posts, one account at a time
- notification collection for enabled accounts
- single jobs from the dashboard (open account, collect now, reply)

Nothing here runs in parallel. That is deliberate: blasting many
accounts at once is what gets accounts flagged.
"""

import queue
import threading
import time

from .browser import OrbitBrowser

COLLECT_EVERY_SECONDS = 30 * 60  # collect notifications every 30 minutes

# Scheduling is "Coming soon" - the code is here and the database is
# ready, but nothing scheduled is picked up while this is False.
# When Sir turns scheduling on, set this to True. Scheduled files
# will live in Google Drive and the agent will fetch them from there.
SCHEDULING_ENABLED = False


class Worker(threading.Thread):
    def __init__(self, db, data_dir, executable_path=None):
        super().__init__(daemon=True, name="socialorbit-worker")
        self.db = db
        self.data_dir = data_dir
        self.executable_path = executable_path
        self.jobs = queue.Queue()
        self.browser = OrbitBrowser(data_dir, executable_path=executable_path)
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
            try:
                self._post_queued()
            except Exception as exc:  # noqa: BLE001 - worker must not die
                self.db.log("Post run error: %s" % exc)
            try:
                self._post_scheduled()
            except Exception as exc:  # noqa: BLE001 - worker must not die
                self.db.log("Scheduled run error: %s" % exc)
            try:
                self._collect_if_due()
            except Exception as exc:  # noqa: BLE001 - worker must not die
                self.db.log("Collect run error: %s" % exc)

    # -- jobs ----------------------------------------------------------
    def _handle_job(self, job):
        kind = job.get("type")
        if kind == "open":
            account = self.db.get_account(job["account_id"])
            if account:
                url = self.browser.open_account(account)
                self.db.log("Opened %s (%s)" % (account["name"], url))
        elif kind == "collect":
            self._collect_all()
        elif kind == "reply":
            note = None
            notes = self.db.list_notifications(limit=200)
            for row in notes:
                if row["id"] == job["notification_id"]:
                    note = row
                    break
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

    # -- scheduled posts ("Coming soon") -------------------------------
    def _post_scheduled(self):
        """Pick up scheduled posts whose time has come. Inactive while
        SCHEDULING_ENABLED is False - no scheduled post is ever sent."""
        if not SCHEDULING_ENABLED:
            return
        for post in self.db.due_posts():
            if self._stop.is_set():
                return
            self._send_post(post)

    # -- sending one post ----------------------------------------------
    def _send_post(self, post):
        self.db.set_post_status(post["id"], "posting")
        posted_any = False
        last_error = ""
        for account_id in post["account_ids"]:
            account = self.db.get_account(account_id)
            if not account or not account["enabled"]:
                continue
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
            time.sleep(20)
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
        for account in self.db.list_accounts():
            if self._stop.is_set():
                return
            if not account["enabled"]:
                continue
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
            time.sleep(10)
