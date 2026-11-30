"""Per-site hints for the big social sites.

SocialOrbit does NOT use any API. It opens the real site in a real
browser and acts like a person. Sites change their pages often, so
these hints are best-effort starting points, not guarantees. Every
site also falls back to the generic selectors when its own hints
do not match - that is how the 26 personal accounts stay working
without 26 hand-written scripts.

Only edit this file if a site's layout changes and the generic
approach stops finding its composer or notifications.
"""

SITES = [
    {
        "key": "facebook.com",
        "name": "Facebook",
        "home": "https://www.facebook.com",
        "notifications": "https://www.facebook.com/notifications",
        "composer": [
            "div[aria-label=\"What's on your mind?\"]",
            "div[contenteditable=\"true\"]",
        ],
        "post_button": ["Post"],
    },
    {
        "key": "instagram.com",
        "name": "Instagram",
        "home": "https://www.instagram.com",
        "notifications": "https://www.instagram.com/notifications",
        "composer": [
            "div[aria-label=\"Create new post\"]",
            "textarea",
        ],
        "post_button": ["Share", "Post"],
    },
    {
        "key": "youtube.com",
        "name": "YouTube",
        "home": "https://www.youtube.com",
        "notifications": "https://www.youtube.com/notifications",
        "composer": ["textarea"],
        "post_button": ["Post"],
    },
    {
        "key": "tiktok.com",
        "name": "TikTok",
        "home": "https://www.tiktok.com",
        "notifications": "https://www.tiktok.com/inbox",
        "composer": ["textarea", "div[contenteditable=\"true\"]"],
        "post_button": ["Post"],
    },
    {
        "key": "x.com",
        "name": "X",
        "home": "https://x.com",
        "notifications": "https://x.com/notifications",
        "composer": [
            "div[aria-label=\"Post text\"]",
            "div[contenteditable=\"true\"]",
        ],
        "post_button": ["Post"],
    },
    {
        "key": "twitter.com",
        "name": "X",
        "home": "https://x.com",
        "notifications": "https://x.com/notifications",
        "composer": [
            "div[aria-label=\"Post text\"]",
            "div[contenteditable=\"true\"]",
        ],
        "post_button": ["Post"],
    },
    {
        "key": "linkedin.com",
        "name": "LinkedIn",
        "home": "https://www.linkedin.com",
        "notifications": "https://www.linkedin.com/notifications",
        "composer": ["div[contenteditable=\"true\"]", "textarea"],
        "post_button": ["Post"],
    },
]

# Generic fallbacks used for every other site.
GENERIC_COMPOSER = [
    "div[contenteditable=\"true\"]",
    "textarea",
    "input[type=\"text\"]",
]

GENERIC_POST_BUTTON = ["Post", "Share", "Publish", "Send", "Tweet"]

# Selectors used to collect notification/comment text from a page.
NOTIFICATION_SELECTORS = [
    "[role=\"article\"]",
    "[role=\"listitem\"]",
    "article",
    "li",
]


def match_site(url):
    """Return the site config for a URL, or None for a generic site."""
    lowered = (url or "").lower()
    for site in SITES:
        if site["key"] in lowered:
            return site
    return None


def notifications_url(account_url):
    site = match_site(account_url)
    if site:
        return site["notifications"]
    return account_url
