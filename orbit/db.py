"""SQLite storage for SocialOrbit. Standard library only, no ORM."""

import json
import sqlite3
import time


def _now():
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())


def _post(row):
    """One post row as a dict, with account_ids parsed to a list."""
    d = dict(row)
    d["account_ids"] = json.loads(d["account_ids"] or "[]")
    return d


class DB:
    """Tiny wrapper around one SQLite file."""

    def __init__(self, path):
        self.path = path
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init()

    def _init(self):
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                url TEXT NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                media_path TEXT,
                account_ids TEXT NOT NULL DEFAULT '[]',
                status TEXT NOT NULL DEFAULT 'queued',
                scheduled_at TEXT,
                created_at TEXT NOT NULL,
                posted_at TEXT,
                error TEXT
            );
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id INTEGER NOT NULL,
                kind TEXT NOT NULL DEFAULT 'notification',
                text TEXT NOT NULL,
                url TEXT,
                seen INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS activity (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            -- v2 autopilot layer -------------------------------------
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS brain (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id INTEGER,
                niche TEXT NOT NULL DEFAULT '',
                hooks TEXT NOT NULL DEFAULT '',
                banned TEXT NOT NULL DEFAULT '',
                windows TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS feeds (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                url TEXT NOT NULL,
                created_at TEXT NOT NULL,
                last_fetched_at TEXT
            );
            CREATE TABLE IF NOT EXISTS topics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                url TEXT,
                summary TEXT NOT NULL DEFAULT '',
                source TEXT NOT NULL DEFAULT 'manual',
                state TEXT NOT NULL DEFAULT 'candidate',
                score REAL NOT NULL DEFAULT 0,
                published_at TEXT,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS content_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic_id INTEGER,
                title TEXT NOT NULL DEFAULT '',
                text TEXT NOT NULL DEFAULT '',
                media_path TEXT,
                account_ids TEXT NOT NULL DEFAULT '[]',
                stage TEXT NOT NULL DEFAULT 'idea',
                scheduled_at TEXT,
                qc_json TEXT,
                qc_passed INTEGER,
                qc_override INTEGER NOT NULL DEFAULT 0,
                post_id INTEGER,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS analytics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                post_id INTEGER,
                account_id INTEGER,
                views INTEGER NOT NULL DEFAULT 0,
                likes INTEGER NOT NULL DEFAULT 0,
                comments INTEGER NOT NULL DEFAULT 0,
                recorded_at TEXT NOT NULL
            );
            """
        )
        self.conn.commit()
        # Migration: databases made by the build that removed
        # scheduling have no scheduled_at column. Add it back so the
        # schema is ready for when scheduling turns on.
        acols = [r[1] for r in self.conn.execute("PRAGMA table_info(accounts)")]
        if "category" not in acols:
            self.conn.execute(
                "ALTER TABLE accounts ADD COLUMN category TEXT NOT NULL DEFAULT ''")
            self.conn.commit()
        cols = [r[1] for r in self.conn.execute("PRAGMA table_info(posts)")]
        if "scheduled_at" not in cols:
            self.conn.execute("ALTER TABLE posts ADD COLUMN scheduled_at TEXT")
            self.conn.commit()

    # -- accounts ------------------------------------------------------
    def add_account(self, name, url, category=""):
        cur = self.conn.execute(
            "INSERT INTO accounts (name, url, category, created_at)"
            " VALUES (?, ?, ?, ?)",
            (name.strip(), url.strip(), (category or "").strip(), _now()),
        )
        self.conn.commit()
        return cur.lastrowid

    def list_accounts(self):
        rows = self.conn.execute(
            "SELECT * FROM accounts ORDER BY id"
        ).fetchall()
        return [dict(r) for r in rows]

    def get_account(self, account_id):
        row = self.conn.execute(
            "SELECT * FROM accounts WHERE id = ?", (account_id,)
        ).fetchone()
        return dict(row) if row else None

    def set_account_enabled(self, account_id, enabled):
        self.conn.execute(
            "UPDATE accounts SET enabled = ? WHERE id = ?",
            (1 if enabled else 0, account_id),
        )
        self.conn.commit()

    def set_account_category(self, account_id, category):
        self.conn.execute(
            "UPDATE accounts SET category = ? WHERE id = ?",
            ((category or "").strip(), account_id),
        )
        self.conn.commit()

    def delete_account(self, account_id):
        self.conn.execute("DELETE FROM accounts WHERE id = ?", (account_id,))
        self.conn.commit()

    # -- posts ---------------------------------------------------------
    def add_post(self, text, media_path, account_ids, scheduled_at=None):
        """A post with a scheduled_at time is stored as 'scheduled';
        otherwise it is queued to go out now. While scheduling is
        off (see worker.SCHEDULING_ENABLED), the server refuses
        scheduled posts, so nothing scheduled can be created."""
        status = "scheduled" if scheduled_at else "queued"
        cur = self.conn.execute(
            "INSERT INTO posts (text, media_path, account_ids, status,"
            " scheduled_at, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (
                text,
                media_path,
                json.dumps(account_ids),
                status,
                scheduled_at,
                _now(),
            ),
        )
        self.conn.commit()
        return cur.lastrowid

    def list_posts(self, limit=100):
        rows = self.conn.execute(
            "SELECT * FROM posts ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [_post(r) for r in rows]

    def queued_posts(self):
        """Posts waiting to go out now, oldest first."""
        rows = self.conn.execute(
            "SELECT * FROM posts WHERE status = 'queued' ORDER BY id"
        ).fetchall()
        return [_post(r) for r in rows]

    def due_posts(self):
        """Scheduled posts whose time has come, earliest first.
        Only used when scheduling is turned on."""
        rows = self.conn.execute(
            "SELECT * FROM posts WHERE status = 'scheduled'"
            " AND scheduled_at IS NOT NULL AND scheduled_at <= ?"
            " ORDER BY scheduled_at",
            (_now(),),
        ).fetchall()
        return [_post(r) for r in rows]

    def set_post_status(self, post_id, status, error=None):
        posted_at = _now() if status == "posted" else None
        self.conn.execute(
            "UPDATE posts SET status = ?, error = ?,"
            " posted_at = COALESCE(?, posted_at) WHERE id = ?",
            (status, error, posted_at, post_id),
        )
        self.conn.commit()

    def reset_stuck_posts(self):
        """Posts left as 'posting' by a crash go back to the queue.
        A scheduled post goes back to 'scheduled', never to 'queued'."""
        self.conn.execute(
            "UPDATE posts SET status = CASE WHEN scheduled_at IS NULL"
            " THEN 'queued' ELSE 'scheduled' END WHERE status = 'posting'"
        )
        self.conn.commit()

    # -- notifications -------------------------------------------------
    def add_notification(self, account_id, kind, text, url):
        text = (text or "").strip()
        if not text:
            return None
        # Skip exact duplicates from the last day for this account.
        # created_at is local time, so compare against local time too
        # (datetime('now') is UTC - without localtime the window was
        # 30 hours in Dhaka instead of 24).
        dup = self.conn.execute(
            "SELECT id FROM notifications WHERE account_id = ? AND text = ?"
            " AND created_at >= datetime('now', 'localtime', '-1 day')",
            (account_id, text),
        ).fetchone()
        if dup:
            return dup["id"]
        cur = self.conn.execute(
            "INSERT INTO notifications (account_id, kind, text, url, created_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (account_id, kind, text, url, _now()),
        )
        self.conn.commit()
        return cur.lastrowid

    def list_notifications(self, limit=100, only_unseen=False):
        query = "SELECT * FROM notifications"
        if only_unseen:
            query += " WHERE seen = 0"
        query += " ORDER BY id DESC LIMIT ?"
        rows = self.conn.execute(query, (limit,)).fetchall()
        return [dict(r) for r in rows]

    def get_notification(self, notification_id):
        row = self.conn.execute(
            "SELECT * FROM notifications WHERE id = ?", (notification_id,)
        ).fetchone()
        return dict(row) if row else None

    def mark_notification_seen(self, notification_id):
        self.conn.execute(
            "UPDATE notifications SET seen = 1 WHERE id = ?",
            (notification_id,),
        )
        self.conn.commit()

    # -- activity log --------------------------------------------------
    def log(self, message):
        self.conn.execute(
            "INSERT INTO activity (message, created_at) VALUES (?, ?)",
            (message, _now()),
        )
        self.conn.commit()

    def list_activity(self, limit=200):
        rows = self.conn.execute(
            "SELECT * FROM activity ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]

    # -- v2: settings --------------------------------------------------
    def get_settings(self):
        from .autopilot import DEFAULT_SETTINGS
        settings = dict(DEFAULT_SETTINGS)
        for row in self.conn.execute("SELECT key, value FROM settings"):
            settings[row["key"]] = row["value"]
        return settings

    def set_setting(self, key, value):
        self.conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?)"
            " ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, str(value)),
        )
        self.conn.commit()

    def autopilot_enabled(self):
        return self.get_settings().get("autopilot_enabled") == "1"

    # -- v2: brain -----------------------------------------------------
    def get_brain(self, account_id=None):
        if account_id is None:
            row = self.conn.execute(
                "SELECT * FROM brain WHERE account_id IS NULL").fetchone()
        else:
            row = self.conn.execute(
                "SELECT * FROM brain WHERE account_id = ?",
                (account_id,)).fetchone()
        if row:
            return dict(row)
        return {"account_id": account_id, "niche": "", "hooks": "",
                "banned": "", "windows": "", "notes": ""}

    def list_account_brains(self):
        rows = self.conn.execute(
            "SELECT * FROM brain WHERE account_id IS NOT NULL").fetchall()
        return {r["account_id"]: dict(r) for r in rows}

    def save_brain(self, account_id, fields):
        existing = self.conn.execute(
            "SELECT id FROM brain WHERE account_id IS ?" if account_id is None
            else "SELECT id FROM brain WHERE account_id = ?",
            (account_id,)).fetchone()
        values = [fields.get(f, "") for f in
                  ("niche", "hooks", "banned", "windows", "notes")]
        if existing:
            self.conn.execute(
                "UPDATE brain SET niche=?, hooks=?, banned=?, windows=?,"
                " notes=?, updated_at=? WHERE id=?",
                (*values, _now(), existing["id"]))
        else:
            self.conn.execute(
                "INSERT INTO brain (account_id, niche, hooks, banned,"
                " windows, notes, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (account_id, *values, _now()))
        self.conn.commit()

    # -- v2: feeds & topics --------------------------------------------
    def add_feed(self, name, url):
        cur = self.conn.execute(
            "INSERT INTO feeds (name, url, created_at) VALUES (?, ?, ?)",
            (name.strip(), url.strip(), _now()))
        self.conn.commit()
        return cur.lastrowid

    def list_feeds(self):
        return [dict(r) for r in
                self.conn.execute("SELECT * FROM feeds ORDER BY id")]

    def get_feed(self, feed_id):
        row = self.conn.execute(
            "SELECT * FROM feeds WHERE id = ?", (feed_id,)).fetchone()
        return dict(row) if row else None

    def delete_feed(self, feed_id):
        self.conn.execute("DELETE FROM feeds WHERE id = ?", (feed_id,))
        self.conn.commit()

    def mark_feed_fetched(self, feed_id):
        self.conn.execute(
            "UPDATE feeds SET last_fetched_at = ? WHERE id = ?",
            (_now(), feed_id))
        self.conn.commit()

    def add_topic(self, title, url, summary, source, score, published_at):
        """Insert a topic candidate; exact title+url duplicates skipped."""
        dup = self.conn.execute(
            "SELECT id FROM topics WHERE title = ? AND IFNULL(url,'') = ?",
            (title.strip(), (url or "").strip())).fetchone()
        if dup:
            return None
        cur = self.conn.execute(
            "INSERT INTO topics (title, url, summary, source, score,"
            " published_at, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (title.strip(), (url or "").strip() or None, summary or "",
             source, score, published_at, _now()))
        self.conn.commit()
        return cur.lastrowid

    def list_topics(self, limit=200):
        rows = self.conn.execute(
            "SELECT * FROM topics ORDER BY score DESC, id DESC LIMIT ?",
            (limit,)).fetchall()
        return [dict(r) for r in rows]

    def get_topic(self, topic_id):
        row = self.conn.execute(
            "SELECT * FROM topics WHERE id = ?", (topic_id,)).fetchone()
        return dict(row) if row else None

    def set_topic_state(self, topic_id, state):
        self.conn.execute(
            "UPDATE topics SET state = ? WHERE id = ?", (state, topic_id))
        self.conn.commit()

    # -- v2: content pipeline ------------------------------------------
    def add_content_item(self, title, text, account_ids, topic_id=None):
        cur = self.conn.execute(
            "INSERT INTO content_items (topic_id, title, text, account_ids,"
            " stage, created_at, updated_at) VALUES (?, ?, ?, ?, 'idea', ?, ?)",
            (topic_id, title or "", text or "",
             json.dumps(account_ids or []), _now(), _now()))
        self.conn.commit()
        return cur.lastrowid

    def _item(self, row):
        d = dict(row)
        d["account_ids"] = json.loads(d["account_ids"] or "[]")
        d["qc"] = json.loads(d["qc_json"]) if d["qc_json"] else None
        return d

    def list_content_items(self, limit=200):
        rows = self.conn.execute(
            "SELECT * FROM content_items ORDER BY id DESC LIMIT ?",
            (limit,)).fetchall()
        return [self._item(r) for r in rows]

    def get_content_item(self, item_id):
        row = self.conn.execute(
            "SELECT * FROM content_items WHERE id = ?",
            (item_id,)).fetchone()
        return self._item(row) if row else None

    def update_content_item(self, item_id, **fields):
        allowed = {"title", "text", "media_path", "stage", "scheduled_at",
                   "qc_json", "qc_passed", "qc_override", "post_id"}
        sets, values = [], []
        for key, value in fields.items():
            if key == "account_ids":
                sets.append("account_ids = ?")
                values.append(json.dumps(value or []))
            elif key in allowed:
                sets.append("%s = ?" % key)
                values.append(value)
        if not sets:
            return
        sets.append("updated_at = ?")
        values.extend([_now(), item_id])
        self.conn.execute(
            "UPDATE content_items SET %s WHERE id = ?" % ", ".join(sets),
            values)
        self.conn.commit()

    def due_content_items(self):
        rows = self.conn.execute(
            "SELECT * FROM content_items WHERE stage = 'scheduled'"
            " AND scheduled_at IS NOT NULL AND scheduled_at <= ?"
            " ORDER BY scheduled_at", (_now(),)).fetchall()
        return [self._item(r) for r in rows]

    def scheduled_queue(self):
        rows = self.conn.execute(
            "SELECT * FROM content_items WHERE stage = 'scheduled'"
            " ORDER BY scheduled_at").fetchall()
        return [self._item(r) for r in rows]

    # -- v2: pacing + analytics ----------------------------------------
    def account_post_stats(self, account_id):
        """(last posted_at, posts today) for one account, real data only."""
        last, today = None, 0
        day = time.strftime("%Y-%m-%d", time.localtime())
        for row in self.conn.execute(
                "SELECT account_ids, posted_at FROM posts"
                " WHERE status = 'posted' AND posted_at IS NOT NULL"):
            if account_id in json.loads(row["account_ids"] or "[]"):
                if last is None or row["posted_at"] > last:
                    last = row["posted_at"]
                if row["posted_at"].startswith(day):
                    today += 1
        return last, today

    def add_analytics(self, post_id, account_id, views, likes, comments,
                      recorded_at=None):
        cur = self.conn.execute(
            "INSERT INTO analytics (post_id, account_id, views, likes,"
            " comments, recorded_at) VALUES (?, ?, ?, ?, ?, ?)",
            (post_id, account_id, int(views or 0), int(likes or 0),
             int(comments or 0), recorded_at or _now()))
        self.conn.commit()
        return cur.lastrowid

    def list_analytics(self, limit=500):
        rows = self.conn.execute(
            "SELECT a.*, CAST(strftime('%H', p.posted_at) AS INTEGER)"
            " AS posted_hour FROM analytics a"
            " LEFT JOIN posts p ON p.id = a.post_id"
            " ORDER BY a.id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]
