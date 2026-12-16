"""Local dashboard server for SocialOrbit.

Python standard library only (http.server). Serves the dashboard
files and a small JSON API. Listens on 127.0.0.1 only - nothing here
is reachable from the internet.
"""

import csv
import io
import json
import os
import sys
import time

from . import autopilot
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse


def project_root():
    """Folder holding the dashboard/ directory, frozen or from source."""
    if getattr(sys, "frozen", False):
        return sys._MEIPASS
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _route(parts, resource):
    """Parse /api/<resource>/<id>/<action> -> (id, action) or (None, None)."""
    if len(parts) == 4 and parts[:2] == ["api", resource]:
        try:
            return int(parts[2]), parts[3]
        except ValueError:
            pass
    return None, None


class Dashboard:
    def __init__(self, db, worker, data_dir, port=8765):
        self.db = db
        self.worker = worker
        self.data_dir = data_dir
        self.port = port
        self.media_dir = os.path.join(data_dir, "media")
        os.makedirs(self.media_dir, exist_ok=True)


    def _run_item_qc(self, item, scheduled_at=None):
        """QC against the merged Brain of every target account.

        The strictest result wins: if any account's Brain fails the
        item, the item fails.
        """
        account_ids = item["account_ids"] or [None]
        all_checks, passed = [], True
        for account_id in account_ids:
            brain = autopilot.merged_brain(
                self.db.get_brain(None),
                self.db.get_brain(account_id) if account_id else None)
            ok, checks = autopilot.run_qc(
                item["text"], item["media_path"], brain, scheduled_at)
            passed = passed and ok
            if len(account_ids) > 1:
                account = self.db.get_account(account_id)
                name = account["name"] if account else str(account_id)
                checks = [dict(c, check="%s: %s" % (name, c["check"]))
                          for c in checks]
            all_checks.extend(checks)
        return passed, all_checks

    def _write_brain_file(self):
        """Mirror the Brain to brain.md in the data folder."""
        try:
            names = {a["id"]: a["name"] for a in self.db.list_accounts()}
            text = autopilot.brain_markdown(
                self.db.get_brain(None), self.db.list_account_brains(),
                names)
            with open(os.path.join(self.data_dir, "brain.md"), "w",
                      encoding="utf-8") as handle:
                handle.write(text)
        except OSError:
            pass  # the DB is the source of truth; the file is a mirror

    def serve_forever(self):
        dashboard = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):  # keep the console quiet
                pass

            # -- helpers ----------------------------------------------
            def _send_json(self, payload, status=200):
                body = json.dumps(payload).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _read_json(self):
                length = int(self.headers.get("Content-Length") or 0)
                if not length:
                    return {}
                try:
                    return json.loads(self.rfile.read(length).decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    # Bad JSON: treat as empty so the required-field
                    # checks below answer with a clean 400 instead of
                    # dropping the connection.
                    return {}

            def _send_file(self, path, content_type):
                try:
                    with open(path, "rb") as handle:
                        body = handle.read()
                except OSError:
                    self._send_json({"error": "not found"}, status=404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            # -- routes ------------------------------------------------
            def do_GET(self):
                parsed = urlparse(self.path)
                path = parsed.path
                root = project_root()
                if path in ("/", "/index.html"):
                    self._send_file(
                        os.path.join(root, "dashboard", "index.html"),
                        "text/html; charset=utf-8",
                    )
                elif path == "/style.css":
                    self._send_file(
                        os.path.join(root, "dashboard", "style.css"),
                        "text/css",
                    )
                elif path == "/app.js":
                    self._send_file(
                        os.path.join(root, "dashboard", "app.js"),
                        "text/javascript",
                    )
                elif path == "/api/accounts":
                    self._send_json(dashboard.db.list_accounts())
                elif path == "/api/posts":
                    self._send_json(dashboard.db.list_posts())
                elif path == "/api/notifications":
                    self._send_json(dashboard.db.list_notifications())
                elif path == "/api/activity":
                    self._send_json(dashboard.db.list_activity())
                elif path == "/api/status":
                    accounts = dashboard.db.list_accounts()
                    self._send_json(
                        {
                            "accounts": len(accounts),
                            "enabled": sum(
                                1 for a in accounts if a["enabled"]
                            ),
                            "queued_posts": len(dashboard.db.queued_posts()),
                            "unseen": len(
                                dashboard.db.list_notifications(only_unseen=True)
                            ),
                            "autopilot": dashboard.db.autopilot_enabled(),
                            "scheduled_items": len(
                                dashboard.db.scheduled_queue()
                            ),
                        }
                    )
                elif path == "/api/settings":
                    self._send_json(dashboard.db.get_settings())
                elif path == "/api/brain":
                    self._send_json({
                        "global": dashboard.db.get_brain(None),
                        "accounts": {
                            str(k): v for k, v in
                            dashboard.db.list_account_brains().items()
                        },
                    })
                elif path == "/api/feeds":
                    self._send_json(dashboard.db.list_feeds())
                elif path == "/api/topics":
                    self._send_json(dashboard.db.list_topics())
                elif path == "/api/content":
                    self._send_json(dashboard.db.list_content_items())
                elif path == "/api/queue":
                    self._send_json(dashboard.db.scheduled_queue())
                elif path == "/api/analytics":
                    rows = dashboard.db.list_analytics()
                    self._send_json({
                        "rows": rows,
                        "summary": autopilot.analytics_summary(rows),
                    })
                else:
                    self._send_json({"error": "not found"}, status=404)

            def do_POST(self):
                parsed = urlparse(self.path)
                path = parsed.path
                parts = [p for p in path.split("/") if p]
                account_id, account_action = _route(parts, "accounts")
                note_id, note_action = _route(parts, "notifications")

                if path == "/api/accounts":
                    data = self._read_json()
                    if not data.get("name") or not data.get("url"):
                        self._send_json(
                            {"error": "name and url are required"}, status=400
                        )
                        return
                    account_id = dashboard.db.add_account(
                        data["name"], data["url"], data.get("category") or ""
                    )
                    dashboard.db.log("Added account: %s" % data["name"])
                    self._send_json({"id": account_id})

                elif account_action == "toggle":
                    account = dashboard.db.get_account(account_id)
                    if not account:
                        self._send_json({"error": "not found"}, status=404)
                        return
                    dashboard.db.set_account_enabled(
                        account["id"], not account["enabled"]
                    )
                    self._send_json({"ok": True})

                elif account_action == "open":
                    dashboard.worker.enqueue(
                        {"type": "open", "account_id": account_id}
                    )
                    self._send_json({"ok": True})

                elif account_action == "category":
                    account = dashboard.db.get_account(account_id)
                    if not account:
                        self._send_json({"error": "not found"}, status=404)
                        return
                    data = self._read_json()
                    dashboard.db.set_account_category(
                        account_id, data.get("category") or "")
                    self._send_json({"ok": True})

                elif account_action == "delete":
                    dashboard.db.delete_account(account_id)
                    self._send_json({"ok": True})

                elif path == "/api/posts":
                    data = self._read_json()
                    text = (data.get("text") or "").strip()
                    ids = data.get("account_ids")
                    if not text or not isinstance(ids, list) or not ids:
                        self._send_json(
                            {"error": "text and at least one account required"},
                            status=400,
                        )
                        return
                    try:
                        ids = [int(a) for a in ids]
                    except (TypeError, ValueError):
                        self._send_json(
                            {"error": "account_ids must be a list of account ids"},
                            status=400,
                        )
                        return
                    if data.get("scheduled_at"):
                        # Direct scheduled posts bypass QC, so they are
                        # refused. Scheduling lives in the pipeline:
                        # idea -> draft -> QC -> scheduled -> posted.
                        self._send_json(
                            {"error": "use the content pipeline to schedule"
                                      " (QC gate required)"},
                            status=400,
                        )
                        return
                    post_id = dashboard.db.add_post(
                        text,
                        data.get("media_path") or None,
                        ids,
                    )
                    dashboard.db.log("Created post #%d" % post_id)
                    self._send_json({"id": post_id})

                elif path == "/api/collect":
                    dashboard.worker.enqueue({"type": "collect"})
                    self._send_json({"ok": True})

                elif note_action == "seen":
                    dashboard.db.mark_notification_seen(note_id)
                    self._send_json({"ok": True})

                elif note_action == "reply":
                    data = self._read_json()
                    if not data.get("text"):
                        self._send_json(
                            {"error": "reply text required"}, status=400
                        )
                        return
                    dashboard.worker.enqueue(
                        {
                            "type": "reply",
                            "notification_id": note_id,
                            "text": data["text"],
                        }
                    )
                    self._send_json({"ok": True})

                elif path == "/api/settings":
                    data = self._read_json()
                    for key in ("autopilot_enabled", "min_gap_minutes",
                                "max_per_day_per_account",
                                "persona_creativity", "persona_formality",
                                "persona_tone"):
                        if key in data:
                            value = data[key]
                            if key == "autopilot_enabled":
                                value = "1" if value in (1, "1", True) else "0"
                            else:
                                try:
                                    cap = 100 if key.startswith("persona_") else 100000
                                    value = str(min(cap, max(0, int(value))))
                                except (TypeError, ValueError):
                                    self._send_json(
                                        {"error": key + " must be a number"},
                                        status=400)
                                    return
                            dashboard.db.set_setting(key, value)
                    dashboard.db.log(
                        "Autopilot %s" % ("ON" if dashboard.db
                                           .autopilot_enabled() else "OFF"))
                    self._send_json(dashboard.db.get_settings())

                elif path == "/api/brain":
                    data = self._read_json()
                    account_id = data.get("account_id")
                    if account_id is not None:
                        try:
                            account_id = int(account_id)
                        except (TypeError, ValueError):
                            self._send_json({"error": "bad account_id"},
                                            status=400)
                            return
                    fields = {f: str(data.get(f) or "")
                              for f in autopilot.BRAIN_FIELDS}
                    dashboard.db.save_brain(account_id, fields)
                    dashboard._write_brain_file()
                    dashboard.db.log("Brain updated (%s)" % (
                        "global" if account_id is None
                        else "account %d" % account_id))
                    self._send_json({"ok": True})

                elif path == "/api/feeds":
                    data = self._read_json()
                    if not data.get("name") or not data.get("url"):
                        self._send_json(
                            {"error": "name and url are required"}, status=400)
                        return
                    feed_id = dashboard.db.add_feed(data["name"], data["url"])
                    self._send_json({"id": feed_id})

                elif _route(parts, "feeds")[1] == "delete":
                    dashboard.db.delete_feed(_route(parts, "feeds")[0])
                    self._send_json({"ok": True})

                elif _route(parts, "feeds")[1] == "fetch":
                    feed = dashboard.db.get_feed(_route(parts, "feeds")[0])
                    if not feed:
                        self._send_json({"error": "not found"}, status=404)
                        return
                    try:
                        xml_text = autopilot.fetch_feed(feed["url"])
                        found = autopilot.parse_feed(xml_text)
                    except Exception as exc:  # noqa: BLE001
                        self._send_json(
                            {"error": "feed fetch failed: %s" % exc},
                            status=400)
                        return
                    brain = dashboard.db.get_brain(None)
                    added = 0
                    for entry in found:
                        score = autopilot.score_topic(
                            entry["title"], entry["summary"],
                            entry["published_at"], brain)
                        if dashboard.db.add_topic(
                                entry["title"], entry["url"],
                                entry["summary"], feed["name"], score,
                                entry["published_at"]):
                            added += 1
                    dashboard.db.mark_feed_fetched(feed["id"])
                    dashboard.db.log(
                        "Feed %s: %d new topic(s)" % (feed["name"], added))
                    self._send_json({"found": len(found), "added": added})

                elif path == "/api/topics":
                    data = self._read_json()
                    title = (data.get("title") or "").strip()
                    if not title:
                        self._send_json({"error": "title required"},
                                        status=400)
                        return
                    brain = dashboard.db.get_brain(None)
                    score = autopilot.score_topic(
                        title, data.get("summary") or "",
                        autopilot.now_text(), brain)
                    topic_id = dashboard.db.add_topic(
                        title, data.get("url") or "",
                        data.get("summary") or "", "manual", score,
                        autopilot.now_text())
                    if topic_id is None:
                        self._send_json({"error": "duplicate topic"},
                                        status=400)
                        return
                    self._send_json({"id": topic_id, "score": score})

                elif _route(parts, "topics")[1] in ("select", "reject",
                                                    "candidate"):
                    topic_id, action = _route(parts, "topics")
                    state = {"select": "selected", "reject": "rejected",
                             "candidate": "candidate"}[action]
                    dashboard.db.set_topic_state(topic_id, state)
                    self._send_json({"ok": True})

                elif _route(parts, "topics")[1] == "to-content":
                    topic = dashboard.db.get_topic(_route(parts, "topics")[0])
                    if not topic:
                        self._send_json({"error": "not found"}, status=404)
                        return
                    item_id = dashboard.db.add_content_item(
                        topic["title"], "", [], topic_id=topic["id"])
                    dashboard.db.set_topic_state(topic["id"], "selected")
                    self._send_json({"id": item_id})

                elif path == "/api/content":
                    data = self._read_json()
                    title = (data.get("title") or "").strip()
                    text = (data.get("text") or "").strip()
                    if not title and not text:
                        self._send_json(
                            {"error": "title or text required"}, status=400)
                        return
                    ids = data.get("account_ids") or []
                    try:
                        ids = [int(a) for a in ids]
                    except (TypeError, ValueError):
                        self._send_json({"error": "bad account_ids"},
                                        status=400)
                        return
                    item_id = dashboard.db.add_content_item(
                        title, text, ids)
                    self._send_json({"id": item_id})

                elif _route(parts, "content")[1] == "update":
                    item_id = _route(parts, "content")[0]
                    if not dashboard.db.get_content_item(item_id):
                        self._send_json({"error": "not found"}, status=404)
                        return
                    data = self._read_json()
                    fields = {}
                    for key in ("title", "text", "media_path"):
                        if key in data:
                            fields[key] = data[key]
                    if "account_ids" in data:
                        try:
                            fields["account_ids"] = [
                                int(a) for a in data["account_ids"]]
                        except (TypeError, ValueError):
                            self._send_json({"error": "bad account_ids"},
                                            status=400)
                            return
                    # Editing text invalidates an old QC pass.
                    if "text" in fields:
                        fields.update(qc_passed=None, qc_json=None,
                                      qc_override=0)
                    dashboard.db.update_content_item(item_id, **fields)
                    self._send_json({"ok": True})

                elif _route(parts, "content")[1] == "stage":
                    item_id = _route(parts, "content")[0]
                    item = dashboard.db.get_content_item(item_id)
                    data = self._read_json()
                    stage = data.get("stage")
                    if not item or stage not in autopilot.STAGES:
                        self._send_json({"error": "bad item or stage"},
                                        status=400)
                        return
                    if stage in ("scheduled", "posted"):
                        self._send_json(
                            {"error": "use the schedule action (QC gate)"},
                            status=400)
                        return
                    dashboard.db.update_content_item(item_id, stage=stage)
                    self._send_json({"ok": True})

                elif _route(parts, "content")[1] == "qc":
                    item_id = _route(parts, "content")[0]
                    item = dashboard.db.get_content_item(item_id)
                    if not item:
                        self._send_json({"error": "not found"}, status=404)
                        return
                    data = self._read_json()
                    passed, checks = dashboard._run_item_qc(
                        item, data.get("scheduled_at"))
                    dashboard.db.update_content_item(
                        item_id, stage="qc",
                        qc_json=json.dumps(checks),
                        qc_passed=1 if passed else 0, qc_override=0)
                    dashboard.db.log(
                        "QC %s for item #%d"
                        % ("passed" if passed else "FAILED", item_id))
                    self._send_json({"passed": passed, "checks": checks})

                elif _route(parts, "content")[1] == "schedule":
                    item_id = _route(parts, "content")[0]
                    item = dashboard.db.get_content_item(item_id)
                    data = self._read_json()
                    when = (data.get("scheduled_at") or "").strip()
                    if not item or not when:
                        self._send_json(
                            {"error": "item and scheduled_at required"},
                            status=400)
                        return
                    if not item["account_ids"]:
                        self._send_json(
                            {"error": "pick at least one account first"},
                            status=400)
                        return
                    # Manager QC gate: re-run fresh, block on failure
                    # unless the human explicitly overrides (logged).
                    passed, checks = dashboard._run_item_qc(item, when)
                    override = bool(data.get("override"))
                    if not passed and not override:
                        dashboard.db.update_content_item(
                            item_id, stage="qc",
                            qc_json=json.dumps(checks), qc_passed=0)
                        self._send_json(
                            {"error": "QC failed - fix the checks or "
                                      "override explicitly",
                             "checks": checks}, status=400)
                        return
                    dashboard.db.update_content_item(
                        item_id, stage="scheduled", scheduled_at=when,
                        qc_json=json.dumps(checks),
                        qc_passed=1 if passed else 0,
                        qc_override=1 if (override and not passed) else 0)
                    if override and not passed:
                        dashboard.db.log(
                            "QC OVERRIDDEN by user for item #%d" % item_id)
                    dashboard.db.log(
                        "Scheduled item #%d for %s (autopilot %s)"
                        % (item_id, when,
                           "ON" if dashboard.db.autopilot_enabled()
                           else "OFF - will wait"))
                    self._send_json({"ok": True, "passed": passed,
                                     "checks": checks})

                elif _route(parts, "content")[1] == "delete":
                    item_id = _route(parts, "content")[0]
                    dashboard.db.update_content_item(item_id, stage="rejected")
                    self._send_json({"ok": True})

                elif path == "/api/analytics":
                    data = self._read_json()
                    try:
                        views = int(data.get("views") or 0)
                        likes = int(data.get("likes") or 0)
                        comments = int(data.get("comments") or 0)
                    except (TypeError, ValueError):
                        self._send_json({"error": "numbers required"},
                                        status=400)
                        return
                    row_id = dashboard.db.add_analytics(
                        data.get("post_id") or None,
                        data.get("account_id") or None,
                        views, likes, comments,
                        data.get("recorded_at") or None)
                    self._send_json({"id": row_id})

                elif path == "/api/analytics/import":
                    data = self._read_json()
                    text = data.get("csv") or ""
                    added, skipped = 0, 0
                    for row in csv.DictReader(io.StringIO(text)):
                        try:
                            dashboard.db.add_analytics(
                                int(row["post_id"]) if row.get("post_id")
                                else None,
                                int(row["account_id"])
                                if row.get("account_id") else None,
                                int(row.get("views") or 0),
                                int(row.get("likes") or 0),
                                int(row.get("comments") or 0),
                                (row.get("recorded_at") or "").strip()
                                or None)
                            added += 1
                        except (TypeError, ValueError, KeyError):
                            skipped += 1
                    dashboard.db.log(
                        "Analytics import: %d added, %d skipped"
                        % (added, skipped))
                    self._send_json({"added": added, "skipped": skipped})

                elif path == "/api/upload":
                    # Multipart file upload (media for a post).
                    length = int(self.headers.get("Content-Length") or 0)
                    raw = self.rfile.read(length)
                    content_type = self.headers.get("Content-Type", "")
                    if "boundary=" not in content_type:
                        self._send_json({"error": "bad upload"}, status=400)
                        return
                    marker = content_type.split("boundary=")[1].strip().encode()
                    saved = self._save_upload(raw, marker)
                    if not saved:
                        self._send_json({"error": "bad upload"}, status=400)
                        return
                    self._send_json({"path": saved})

                else:
                    self._send_json({"error": "not found"}, status=404)

            def _save_upload(self, raw, marker):
                # Very small multipart parser - one file field is enough.
                try:
                    head, _, body = raw.partition(b"\r\n\r\n")
                    if not head or not body:
                        return None
                    name_start = head.find(b'filename="')
                    if name_start < 0:
                        return None
                    name_start += len(b'filename="')
                    name_end = head.find(b'"', name_start)
                    filename = head[name_start:name_end].decode(
                        "utf-8", "ignore"
                    )
                    filename = os.path.basename(filename)
                    if not filename:
                        return None
                    # Strip the trailing boundary. The body ends with
                    # "\r\n--marker--\r\n", so cut at the last boundary
                    # marker instead of matching the exact ending.
                    # (The old endswith check never matched, so the
                    # boundary bytes were saved into the file.)
                    marker_start = body.rfind(b"\r\n--" + marker)
                    if marker_start >= 0:
                        body = body[:marker_start]
                    safe = "".join(
                        c for c in filename if c.isalnum() or c in "._-"
                    )
                    # Prefix with a timestamp so a second upload with
                    # the same name never overwrites an earlier post's
                    # media file.
                    safe = "%d_%s" % (int(time.time() * 1000), safe)
                    target = os.path.join(dashboard.media_dir, safe)
                    with open(target, "wb") as handle:
                        handle.write(body)
                    return target
                except Exception:
                    return None

        server = ThreadingHTTPServer(("127.0.0.1", self.port), Handler)
        print("SocialOrbit dashboard: http://127.0.0.1:%d" % self.port)
        server.serve_forever()
