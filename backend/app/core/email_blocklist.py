"""Email domains that can't be used to register: placeholder domains and disposable inboxes.

A short list of the best-known ones, not an exhaustive one. Subdomains are blocked too
(e.g. `abc.mailinator.com`).
"""

_PLACEHOLDER_DOMAINS = {
    # Reserved for documentation (RFC 2606) and other common fake addresses.
    "example.com",
    "example.org",
    "example.net",
    "test.com",
    "testing.com",
    "fake.com",
    "dummy.com",
    "email.test",
}

_DISPOSABLE_DOMAINS = {
    "10minutemail.com",
    "burnermail.io",
    "discard.email",
    "dispostable.com",
    "emailondeck.com",
    "fakeinbox.com",
    "getnada.com",
    "guerrillamail.com",
    "guerrillamail.net",
    "maildrop.cc",
    "mailinator.com",
    "mailnesia.com",
    "mintemail.com",
    "moakt.com",
    "mohmal.com",
    "sharklasers.com",
    "spamgourmet.com",
    "temp-mail.org",
    "tempail.com",
    "tempmail.com",
    "throwawaymail.com",
    "trashmail.com",
    "yopmail.com",
}

BLOCKED_EMAIL_DOMAINS = frozenset(_PLACEHOLDER_DOMAINS | _DISPOSABLE_DOMAINS)


def is_blocked_email(email: str) -> bool:
    domain = email.rsplit("@", 1)[-1].lower()
    parts = domain.split(".")
    # "a.b.mailinator.com" is checked as itself, "b.mailinator.com" and "mailinator.com".
    return any(".".join(parts[i:]) in BLOCKED_EMAIL_DOMAINS for i in range(len(parts) - 1))
