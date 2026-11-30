"""SQLite storage for SocialOrbit. Standard library only, no ORM."""

import json
import sqlite3
import time


def _now():
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())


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
            """
        )
        self.conn.commit()
        # Migration: databases made by the build that removed
        # scheduling have no scheduled_at column. Add it back so the
        # schema is ready for when scheduling turns on.
        cols = [r[1] for r in self.conn.execute("PRAGMA table_info(posts)")]
        if "scheduled_at" not in cols:
            self.conn.execute("ALTER TABLE posts ADD COLUMN scheduled_at TEXT")
            self.conn.commit()

    # -- accounts ------------------------------------------------------
    def add_account(self, name, url):
        cur = self.conn.execute(
            "INSERT INTO accounts (name, url, created_at) VALUES (?, ?, ?)",
            (name.strip(), url.strip(), _now()),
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
        out = []
        for r in rows:
            d = dict(r)
            d["account_ids"] = json.loads(d["account_ids"] or "[]")
            out.append(d)
        return out

    def get_post(self, post_id):
        row = self.conn.execute(
            "SELECT * FROM posts WHERE id = ?", (post_id,)
        ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["account_ids"] = json.loads(d["account_ids"] or "[]")
        return d

    def queued_posts(self):
        """Posts waiting to go out now, oldest first."""
        rows = self.conn.execute(
            "SELECT * FROM posts WHERE status = 'queued' ORDER BY id"
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["account_ids"] = json.loads(d["account_ids"] or "[]")
            out.append(d)
        return out

    def due_posts(self):
        """Scheduled posts whose time has come, earliest first.
        Only used when scheduling is turned on."""
        rows = self.conn.execute(
            "SELECT * FROM posts WHERE status = 'scheduled'"
            " AND scheduled_at IS NOT NULL AND scheduled_at <= ?"
            " ORDER BY scheduled_at",
            (_now(),),
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["account_ids"] = json.loads(d["account_ids"] or "[]")
            out.append(d)
        return out

    def set_post_status(self, post_id, status, error=None):
        if status == "posted":
            self.conn.execute(
                "UPDATE posts SET status = ?, posted_at = ?, error = ?"
                " WHERE id = ?",
                (status, _now(), error, post_id),
            )
        else:
            self.conn.execute(
                "UPDATE posts SET status = ?, error = ? WHERE id = ?",
                (status, error, post_id),
            )
        self.conn.commit()

    def reset_stuck_posts(self):
        """Posts left as 'posting' by a crash go back to the queue.
        A scheduled post goes back to 'scheduled', never to 'queued'."""
        self.conn.execute(
            "UPDATE posts SET status = 'queued' WHERE status = 'posting'"
            " AND scheduled_at IS NULL"
        )
        self.conn.execute(
            "UPDATE posts SET status = 'scheduled' WHERE status = 'posting'"
            " AND scheduled_at IS NOT NULL"
        )
        self.conn.commit()

    # -- notifications -------------------------------------------------
    def add_notification(self, account_id, kind, text, url):
        text = (text or "").strip()
        if not text:
            return None
        # Skip exact duplicates from the last day for this account.
        dup = self.conn.execute(
            "SELECT id FROM notifications WHERE account_id = ? AND text = ?"
            " AND created_at >= datetime('now', '-1 day')",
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
