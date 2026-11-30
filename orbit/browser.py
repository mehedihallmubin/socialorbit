"""Browser automation for SocialOrbit.

One persistent Chromium profile lives on the user's PC. He logs in
once inside that browser and the session stays saved there - the app
never sees or stores any password.

Rules followed here:
- One account at a time, never in parallel.
- Small random pauses between every action.
- If a step fails, stop that job and log the error. Never retry
  blindly - a retry loop is exactly what gets accounts flagged.
"""

import os

from playwright.sync_api import sync_playwright

from . import human
from .sites import (
    GENERIC_COMPOSER,
    GENERIC_POST_BUTTON,
    NOTIFICATION_SELECTORS,
    match_site,
    notifications_url,
)


class OrbitBrowser:
    def __init__(self, data_dir, headless=False, executable_path=None):
        self.profile_dir = os.path.join(data_dir, "profile")
        self.headless = headless
        self.executable_path = executable_path
        self._playwright = None
        self._context = None
        self._page = None

    # -- lifecycle -----------------------------------------------------
    def start(self):
        if self._context is not None:
            return
        self._playwright = sync_playwright().start()
        kwargs = {
            "headless": self.headless,
            "viewport": {"width": 1280, "height": 800},
            "locale": "en-US",
        }
        if self.executable_path:
            kwargs["executable_path"] = self.executable_path
        self._context = self._playwright.chromium.launch_persistent_context(
            self.profile_dir, **kwargs
        )
        self._page = self._context.pages[0] if self._context.pages else \
            self._context.new_page()

    def stop(self):
        try:
            if self._context is not None:
                self._context.close()
        finally:
            self._context = None
            self._page = None
            if self._playwright is not None:
                self._playwright.stop()
                self._playwright = None

    @property
    def page(self):
        if self._page is None:
            self.start()
        return self._page

    # -- account actions ----------------------------------------------
    def open_account(self, account):
        """Open an account's site so the user can log in or look around."""
        self.start()
        self.page.goto(account["url"], wait_until="domcontentloaded")
        human.pause(1.5, 3.0)
        return self.page.url

    def collect_notifications(self, account):
        """Best-effort: open the notifications page and read visible items.

        Returns a list of {"text": ..., "url": ...}. Social sites change
        layouts often, so this reads whatever list-like items are visible
        rather than depending on one fragile selector.
        """
        try:
            self.start()
            page = self.page
            page.goto(notifications_url(account["url"]),
                      wait_until="domcontentloaded")
            human.pause(3.0, 5.0)
            items = page.evaluate(
                """(selectors) => {
                    const found = [];
                    const seen = new Set();
                    for (const sel of selectors) {
                        for (const el of document.querySelectorAll(sel)) {
                            const text = (el.innerText || '').trim();
                            if (text.length < 8 || text.length > 500) continue;
                            if (seen.has(text)) continue;
                            seen.add(text);
                            const link = el.querySelector('a');
                            found.push({text, url: link ? link.href : ''});
                            if (found.length >= 20) return found;
                        }
                    }
                    return found;
                }""",
                NOTIFICATION_SELECTORS,
            )
            return items or []
        except Exception:
            return []

    def post(self, account, text, media_path=None):
        """Post text (and optionally one media file) to one account.

        Returns (ok, error_message). Best-effort: finds a composer box,
        types slowly, attaches the file if a file input exists, then
        clicks the Post/Share button.
        """
        try:
            self.start()
            page = self.page
            site = match_site(account["url"])
            composer_selectors = (site["composer"] if site else []) + GENERIC_COMPOSER
            post_labels = (site["post_button"] if site else []) + GENERIC_POST_BUTTON
            page.goto(account["url"], wait_until="domcontentloaded")
            human.pause(2.0, 4.0)
            found = human.wait_for_any(page, composer_selectors, timeout=20000)
            if not found:
                return False, "composer box not found on this site"
            human.type_like_human(page, found, text)
            if media_path and os.path.exists(media_path):
                inputs = page.query_selector_all('input[type="file"]')
                if inputs:
                    inputs[0].set_input_files(media_path)
                    human.pause(2.0, 4.0)
            clicked = False
            for label in post_labels:
                try:
                    button = page.get_by_role("button", name=label, exact=False).first
                    if button.is_visible():
                        human.click_like_human(page, button)
                        clicked = True
                        break
                except Exception:
                    continue
            if not clicked:
                return False, "post button not found after typing"
            human.pause(2.0, 4.0)
            return True, ""
        except Exception as exc:  # noqa: BLE001 - report the real error
            return False, str(exc)

    def reply(self, account, notification_url, text):
        """Open a notification link and reply in its comment box."""
        try:
            self.start()
            page = self.page
            target = notification_url or account["url"]
            page.goto(target, wait_until="domcontentloaded")
            human.pause(2.0, 4.0)
            # Prefer a real reply/comment box over a top-level composer.
            found = human.wait_for_any(
                page,
                [
                    "textarea[placeholder*=\"Reply\" i]",
                    "textarea[placeholder*=\"comment\" i]",
                    "div[aria-label*=\"Reply\" i]",
                    "div[aria-label*=\"comment\" i]",
                    "div[contenteditable=\"true\"]",
                    "textarea",
                ],
                timeout=20000,
            )
            if not found:
                return False, "reply box not found on this page"
            human.type_like_human(page, found, text)
            try:
                page.keyboard.press("Enter")
            except Exception:
                pass
            human.pause(1.5, 3.0)
            return True, ""
        except Exception as exc:  # noqa: BLE001 - report the real error
            return False, str(exc)
