"""Local dashboard server for SocialOrbit.

Python standard library only (http.server). Serves the dashboard
files and a small JSON API. Listens on 127.0.0.1 only - nothing here
is reachable from the internet.
"""

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

CHUNK = 65536


def project_root():
    """Folder holding the dashboard/ directory, frozen or from source."""
    if getattr(sys, "frozen", False):
        return sys._MEIPASS
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Dashboard:
    def __init__(self, db, worker, data_dir, port=8765):
        self.db = db
        self.worker = worker
        self.data_dir = data_dir
        self.port = port
        self.media_dir = os.path.join(data_dir, "media")
        os.makedirs(self.media_dir, exist_ok=True)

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
                return json.loads(self.rfile.read(length).decode("utf-8"))

            def _send_file(self, path, content_type):
                with open(path, "rb") as handle:
                    body = handle.read()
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
                            "queued_posts": len(
                                [
                                    p
                                    for p in dashboard.db.list_posts()
                                    if p["status"] == "queued"
                                ]
                            ),
                            "unseen": len(
                                dashboard.db.list_notifications(only_unseen=True)
                            ),
                        }
                    )
                else:
                    self._send_json({"error": "not found"}, status=404)

            def do_POST(self):
                parsed = urlparse(self.path)
                path = parsed.path
                parts = [p for p in path.split("/") if p]

                if path == "/api/accounts":
                    data = self._read_json()
                    if not data.get("name") or not data.get("url"):
                        self._send_json(
                            {"error": "name and url are required"}, status=400
                        )
                        return
                    account_id = dashboard.db.add_account(
                        data["name"], data["url"]
                    )
                    dashboard.db.log("Added account: %s" % data["name"])
                    self._send_json({"id": account_id})

                elif len(parts) == 4 and parts[:2] == ["api", "accounts"] \
                        and parts[3] == "toggle":
                    account = dashboard.db.get_account(int(parts[2]))
                    if not account:
                        self._send_json({"error": "not found"}, status=404)
                        return
                    dashboard.db.set_account_enabled(
                        account["id"], not account["enabled"]
                    )
                    self._send_json({"ok": True})

                elif len(parts) == 4 and parts[:2] == ["api", "accounts"] \
                        and parts[3] == "open":
                    dashboard.worker.enqueue(
                        {"type": "open", "account_id": int(parts[2])}
                    )
                    self._send_json({"ok": True})

                elif len(parts) == 4 and parts[:2] == ["api", "accounts"] \
                        and parts[3] == "delete":
                    dashboard.db.delete_account(int(parts[2]))
                    self._send_json({"ok": True})

                elif path == "/api/posts":
                    data = self._read_json()
                    if not data.get("text") or not data.get("account_ids"):
                        self._send_json(
                            {"error": "text and at least one account required"},
                            status=400,
                        )
                        return
                    if data.get("scheduled_at"):
                        # Scheduling is "Coming soon" - no scheduled
                        # post can be created while it is off.
                        self._send_json(
                            {"error": "scheduling is coming soon"},
                            status=400,
                        )
                        return
                    post_id = dashboard.db.add_post(
                        data["text"],
                        data.get("media_path") or None,
                        [int(a) for a in data["account_ids"]],
                    )
                    dashboard.db.log("Created post #%d" % post_id)
                    self._send_json({"id": post_id})

                elif path == "/api/collect":
                    dashboard.worker.enqueue({"type": "collect"})
                    self._send_json({"ok": True})

                elif len(parts) == 4 and parts[:2] == ["api", "notifications"] \
                        and parts[3] == "seen":
                    dashboard.db.mark_notification_seen(int(parts[2]))
                    self._send_json({"ok": True})

                elif len(parts) == 4 and parts[:2] == ["api", "notifications"] \
                        and parts[3] == "reply":
                    data = self._read_json()
                    if not data.get("text"):
                        self._send_json(
                            {"error": "reply text required"}, status=400
                        )
                        return
                    dashboard.worker.enqueue(
                        {
                            "type": "reply",
                            "notification_id": int(parts[2]),
                            "text": data["text"],
                        }
                    )
                    self._send_json({"ok": True})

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
                    # Strip the trailing boundary.
                    tail = b"\r\n--" + marker
                    if body.endswith(tail + b"--"):
                        body = body[: -len(tail) - 2]
                    elif body.endswith(tail):
                        body = body[: -len(tail)]
                    safe = "".join(
                        c for c in filename if c.isalnum() or c in "._-"
                    )
                    target = os.path.join(dashboard.media_dir, safe)
                    with open(target, "wb") as handle:
                        handle.write(body)
                    return target
                except Exception:
                    return None

        server = ThreadingHTTPServer(("127.0.0.1", self.port), Handler)
        print("SocialOrbit dashboard: http://127.0.0.1:%d" % self.port)
        server.serve_forever()
