"""SocialOrbit - simple, light social media manager for one PC.

Works like a browser: the user logs into his social accounts inside
the app's Chromium window. A worker acts like a person - slow typing,
one account at a time - to post, collect notifications and reply.
No APIs, no developer accounts, no passwords stored anywhere.

Run:  python app.py
Build: build.bat  (on Windows, makes dist\\SocialOrbit.exe)
"""

import argparse
import os
import sys
import threading
import webbrowser

from orbit.db import DB
from orbit.server import Dashboard
from orbit.worker import Worker


def data_dir():
    """Where the database, media and browser profile live."""
    if os.name == "nt":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        return os.path.join(base, "SocialOrbit")
    return os.path.join(os.path.expanduser("~"), ".socialorbit")


def main():
    parser = argparse.ArgumentParser(description="SocialOrbit")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--data-dir", default=None)
    parser.add_argument("--no-browser", action="store_true",
                        help="do not open the dashboard in a browser")
    args = parser.parse_args()

    folder = args.data_dir or data_dir()
    os.makedirs(folder, exist_ok=True)

    db = DB(os.path.join(folder, "socialorbit.db"))
    db.reset_stuck_posts()
    db.log("SocialOrbit started")
    worker = Worker(db, folder)
    worker.start()

    print("SocialOrbit - data folder: %s" % folder)
    print("Open the dashboard at http://127.0.0.1:%d" % args.port)
    print("Press Ctrl+C to stop. Keep the PC on - sleep mode stops it.")

    dashboard = Dashboard(db, worker, folder, port=args.port)
    # Start the server first, then open the browser - the old order
    # opened the browser before the server was listening, so the
    # first load could fail with "connection refused".
    server_thread = threading.Thread(
        target=dashboard.serve_forever, daemon=True, name="socialorbit-server"
    )
    server_thread.start()
    try:
        server_thread.join(timeout=2.0)
        if not server_thread.is_alive():
            print("Could not start the dashboard server.")
            print("Is port %d already in use by another program?" % args.port)
            worker.stop()
            return 1
        if not args.no_browser:
            webbrowser.open("http://127.0.0.1:%d" % args.port)
        # Join in short steps: a plain join() with no timeout cannot
        # be interrupted by Ctrl+C (the process would die on SIGINT
        # instead of shutting down cleanly).
        while server_thread.is_alive():
            server_thread.join(timeout=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        worker.stop()
        print("\nSocialOrbit stopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
