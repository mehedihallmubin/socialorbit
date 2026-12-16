"""SocialOrbit v2 tests - standard library unittest only.

Run from the socialorbit folder:  python -m unittest discover tests
No network, no browser, no real accounts.
"""

import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from orbit import autopilot
from orbit.db import DB
from orbit.server import Dashboard
from orbit.worker import Worker

BRAIN = {
    "niche": "winter hoodie fashion Bangladesh",
    "hooks": "Stop scrolling\nNobody tells you",
    "banned": "guaranteed income\ncrypto",
    "windows": "18:00-21:00",
    "notes": "",
}

RSS = """<?xml version="1.0"?>
<rss version="2.0"><channel><title>Test</title>
<item><title>Winter hoodie trends</title><link>https://example.com/1</link>
<description>hoodie fashion</description>
<pubDate>Mon, 15 Dec 2026 10:00:00 +0600</pubDate></item>
<item><title>Unrelated cooking</title><link>https://example.com/2</link>
<description>rice</description></item>
</channel></rss>"""


class LogicTest(unittest.TestCase):
    def test_windows(self):
        windows = autopilot.parse_windows("18:00-21:00\nbad line\n23:00-01:00")
        self.assertEqual(len(windows), 2)
        self.assertTrue(autopilot.in_window(windows, datetime(2026, 1, 1, 19, 0)))
        self.assertFalse(autopilot.in_window(windows, datetime(2026, 1, 1, 10, 0)))
        self.assertTrue(autopilot.in_window(windows, datetime(2026, 1, 1, 0, 30)))
        self.assertTrue(autopilot.in_window([], datetime(2026, 1, 1, 3, 0)))

    def test_score_fit_recency_banned(self):
        now = datetime(2026, 12, 15, 12, 0)
        fresh = autopilot.score_topic(
            "Winter hoodie fashion", "", "2026-12-15 11:00:00", BRAIN, now)
        old = autopilot.score_topic(
            "Winter hoodie fashion", "", "2026-11-01 11:00:00", BRAIN, now)
        banned = autopilot.score_topic(
            "Crypto guaranteed income", "", "2026-12-15 11:00:00", BRAIN, now)
        self.assertGreater(fresh, old)
        self.assertEqual(banned, 0.0)

    def test_qc_pass_and_fail(self):
        ok, _ = autopilot.run_qc(
            "Stop scrolling - winter hoodie fashion picks", None, BRAIN,
            "2026-12-16 19:00")
        self.assertTrue(ok)
        ok, checks = autopilot.run_qc(
            "Crypto guaranteed income scheme", None, BRAIN,
            "2026-12-16 10:00")
        self.assertFalse(ok)
        failed = [c["check"] for c in checks if not c["ok"]]
        self.assertTrue(any("banned" in f for f in failed))
        self.assertTrue(any("window" in f for f in failed))

    def test_pacing(self):
        settings = {"min_gap_minutes": "180", "max_per_day_per_account": "3"}
        now = datetime(2026, 12, 15, 20, 0)
        self.assertIsNone(autopilot.pacing_block_reason(None, 0, settings, now))
        self.assertIn("daily cap",
                      autopilot.pacing_block_reason(None, 3, settings, now))
        self.assertIn("pacing gap", autopilot.pacing_block_reason(
            "2026-12-15 19:00:00", 1, settings, now))

    def test_analytics_empty_and_best_block(self):
        empty = autopilot.analytics_summary([])
        self.assertEqual(empty["views_7d"], 0)
        self.assertIsNone(empty["best_block"])
        now = datetime(2026, 12, 15, 20, 0)
        rows = [
            {"views": 100, "likes": 5, "comments": 1,
             "recorded_at": "2026-12-15 10:00:00", "posted_hour": 19},
            {"views": 300, "likes": 9, "comments": 2,
             "recorded_at": "2026-12-14 10:00:00", "posted_hour": 20},
            {"views": 50, "likes": 1, "comments": 0,
             "recorded_at": "2026-12-14 10:00:00", "posted_hour": 9},
            {"views": 9999, "likes": 0, "comments": 0,
             "recorded_at": "2026-11-01 10:00:00", "posted_hour": 19},
        ]
        summary = autopilot.analytics_summary(rows, now)
        self.assertEqual(summary["views_7d"], 450)
        self.assertEqual(summary["best_block"]["start_hour"], 18)

    def test_parse_feed(self):
        items = autopilot.parse_feed(RSS)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["title"], "Winter hoodie trends")
        self.assertEqual(items[0]["published_at"], "2026-12-15 10:00:00")


class DBTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.db = DB(os.path.join(self.tmp, "test.db"))

    def test_settings_default_off(self):
        self.assertFalse(self.db.autopilot_enabled())
        self.db.set_setting("autopilot_enabled", "1")
        self.assertTrue(self.db.autopilot_enabled())

    def test_brain_roundtrip_and_merge(self):
        self.db.save_brain(None, BRAIN)
        account_id = self.db.add_account("Page", "https://example.com")
        self.db.save_brain(account_id, {"niche": "kids winter",
                                        "banned": "spam"})
        merged = autopilot.merged_brain(self.db.get_brain(None),
                                        self.db.get_brain(account_id))
        self.assertIn("crypto", merged["banned"])
        self.assertIn("spam", merged["banned"])
        self.assertIn("kids", merged["niche"])
        # saving again updates, not duplicates
        self.db.save_brain(None, BRAIN)
        self.assertEqual(len(self.db.list_account_brains()), 1)

    def test_topic_dedupe_and_pipeline(self):
        first = self.db.add_topic("Topic", "https://e.com/1", "", "manual",
                                  50, None)
        dupe = self.db.add_topic("Topic", "https://e.com/1", "", "manual",
                                 50, None)
        self.assertIsNotNone(first)
        self.assertIsNone(dupe)
        item_id = self.db.add_content_item("T", "text", [1], topic_id=first)
        item = self.db.get_content_item(item_id)
        self.assertEqual(item["stage"], "idea")
        past = (datetime.now() - timedelta(hours=1)).strftime(
            "%Y-%m-%d %H:%M:%S")
        self.db.update_content_item(item_id, stage="scheduled",
                                    scheduled_at=past, qc_passed=1)
        self.assertEqual(len(self.db.due_content_items()), 1)
        self.assertEqual(len(self.db.scheduled_queue()), 1)


class FakeWorker:
    def __init__(self):
        self.jobs = []

    def enqueue(self, job):
        self.jobs.append(job)


class APITest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.db = DB(os.path.join(self.tmp, "test.db"))
        self.dashboard = Dashboard(self.db, FakeWorker(), self.tmp, port=0)
        # Bind an ephemeral port by serving in a thread via the handler
        # factory: reuse serve_forever but capture the real port.
        from http.server import ThreadingHTTPServer
        self._orig = ThreadingHTTPServer
        holder = {}

        class Capture(ThreadingHTTPServer):
            def __init__(self, addr, handler):
                super().__init__(("127.0.0.1", 0), handler)
                holder["port"] = self.server_address[1]
                holder["server"] = self

        import orbit.server as server_mod
        self.server_mod = server_mod
        server_mod.ThreadingHTTPServer = Capture
        self.thread = threading.Thread(
            target=self.dashboard.serve_forever, daemon=True)
        self.thread.start()
        self.thread.join(timeout=2)
        self.base = "http://127.0.0.1:%d" % holder["port"]
        self.server = holder["server"]

    def tearDown(self):
        self.server.shutdown()
        self.server_mod.ThreadingHTTPServer = self._orig

    def call(self, path, body=None):
        req = urllib.request.Request(
            self.base + path,
            data=json.dumps(body).encode() if body is not None else None,
            headers={"Content-Type": "application/json"},
            method="POST" if body is not None else "GET")
        try:
            with urllib.request.urlopen(req, timeout=5) as res:
                return res.status, json.loads(res.read())
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read())

    def test_full_pipeline_gate(self):
        _, account = self.call("/api/accounts",
                               {"name": "Page", "url": "https://example.com"})
        account_id = account["id"]
        self.call("/api/brain", dict(BRAIN, account_id=None))
        # brain.md mirror written
        self.assertTrue(os.path.exists(os.path.join(self.tmp, "brain.md")))
        _, item = self.call("/api/content", {
            "title": "Hoodie", "account_ids": [account_id],
            "text": "Stop scrolling - winter hoodie fashion picks"})
        item_id = item["id"]
        # schedule inside window passes QC
        status, result = self.call(
            "/api/content/%d/schedule" % item_id,
            {"scheduled_at": "2026-12-16 19:00"})
        self.assertEqual(status, 200)
        self.assertTrue(result["passed"])
        _, queue = self.call("/api/queue")
        self.assertEqual(len(queue), 1)
        # banned text is blocked by the QC gate
        _, bad = self.call("/api/content", {
            "title": "Bad", "account_ids": [account_id],
            "text": "Crypto guaranteed income now"})
        status, result = self.call(
            "/api/content/%d/schedule" % bad["id"],
            {"scheduled_at": "2026-12-16 19:00"})
        self.assertEqual(status, 400)
        self.assertIn("checks", result)
        # explicit override works and is flagged
        status, _ = self.call(
            "/api/content/%d/schedule" % bad["id"],
            {"scheduled_at": "2026-12-16 19:00", "override": True})
        self.assertEqual(status, 200)
        self.assertEqual(
            self.db.get_content_item(bad["id"])["qc_override"], 1)
        # direct scheduled post still refused (QC bypass)
        status, _ = self.call("/api/posts", {
            "text": "x", "account_ids": [account_id],
            "scheduled_at": "2026-12-16 19:00"})
        self.assertEqual(status, 400)
        # analytics honest summary
        self.call("/api/analytics", {"views": 120, "likes": 3})
        _, analytics = self.call("/api/analytics")
        self.assertEqual(analytics["summary"]["views_7d"], 120)
        # settings toggle
        _, settings = self.call("/api/settings", {"autopilot_enabled": 1})
        self.assertEqual(settings["autopilot_enabled"], "1")


class WorkerGateTest(unittest.TestCase):
    def test_autopilot_off_never_queues(self):
        tmp = tempfile.mkdtemp()
        db = DB(os.path.join(tmp, "test.db"))
        account_id = db.add_account("Page", "https://example.com")
        item_id = db.add_content_item("T", "hello", [account_id])
        past = (datetime.now() - timedelta(hours=1)).strftime(
            "%Y-%m-%d %H:%M:%S")
        db.update_content_item(item_id, stage="scheduled",
                               scheduled_at=past, qc_passed=1)
        worker = Worker.__new__(Worker)  # no browser needed for the gate
        worker.db = db
        worker._stop = threading.Event()
        worker._autopilot_tick()  # OFF by default
        self.assertEqual(db.queued_posts(), [])
        self.assertEqual(db.get_content_item(item_id)["stage"], "scheduled")
        db.set_setting("autopilot_enabled", "1")
        worker._autopilot_tick()  # ON: handed to the normal queue
        self.assertEqual(len(db.queued_posts()), 1)
        self.assertEqual(db.get_content_item(item_id)["stage"], "posted")


class PersonaCategoryTest(unittest.TestCase):
    def test_persona_defaults_and_category(self):
        tmp = tempfile.mkdtemp()
        db = DB(os.path.join(tmp, "test.db"))
        settings = db.get_settings()
        self.assertEqual(settings["persona_creativity"], "50")
        db.set_setting("persona_tone", "80")
        self.assertEqual(db.get_settings()["persona_tone"], "80")
        aid = db.add_account("Page", "https://example.com", "Brand")
        self.assertEqual(db.get_account(aid)["category"], "Brand")
        db.set_account_category(aid, "Shop")
        self.assertEqual(db.get_account(aid)["category"], "Shop")


if __name__ == "__main__":
    unittest.main()
