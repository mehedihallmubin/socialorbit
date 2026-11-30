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
    if not args.no_browser:
        webbrowser.open("http://127.0.0.1:%d" % args.port)

    dashboard = Dashboard(db, worker, folder, port=args.port)
    try:
        dashboard.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        worker.stop()
        print("\nSocialOrbit stopped.")
        return 0


if __name__ == "__main__":
    sys.exit(main())
