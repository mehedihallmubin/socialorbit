"""Human-like timing helpers.

Social sites block bots that act instantly and in perfect patterns.
Everything here adds small random pauses and slow typing so the
automation behaves closer to a person. Nothing here tries to hide
that a browser is automated - it only slows the pace down.
"""

import random
import time


def pause(short=0.8, long=2.5):
    """Sleep a random time between short and long seconds."""
    time.sleep(random.uniform(short, long))


def type_like_human(page, selector, text):
    """Click a field, then type slowly, one character at a time."""
    page.click(selector, timeout=15000)
    pause(0.4, 1.0)
    page.keyboard.type(text, delay=random.randint(45, 120))
    pause(0.5, 1.2)


def click_like_human(page, target, timeout=15000):
    """Hover briefly, then click - like a person aiming first.

    target is a CSS selector string or a Playwright Locator.
    """
    if isinstance(target, str):
        page.hover(target, timeout=timeout)
        pause(0.3, 0.9)
        page.click(target, timeout=timeout)
    else:
        target.hover(timeout=timeout)
        pause(0.3, 0.9)
        target.click(timeout=timeout)
    pause(0.8, 2.0)


def wait_for_any(page, selectors, timeout=20000):
    """Return the first selector that appears, or None."""
    for selector in selectors:
        try:
            page.wait_for_selector(selector, timeout=timeout // len(selectors))
            return selector
        except Exception:
            continue
    return None
