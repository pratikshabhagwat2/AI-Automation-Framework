"""
data_factory.py — Dynamic test data generator using Faker.
Generates realistic, varied payloads for any field type.
No AI dependency — pure Faker + curated edge-case patterns.

Usage:
    factory = DataFactory()
    factory.email("valid")        → "jane.smith@example.org"
    factory.email("invalid")      → "notanemail"
    factory.email("xss")          → "<script>alert(1)</script>@x.com"
    factory.password("strong")    → "T3st!xZ9#vQ2"
    factory.variants("email")     → list of all email variants for a full sweep
"""

import random
import string
from faker import Faker

fake = Faker()

# ── Curated edge-case libraries ───────────────────────────────────────────────

_XSS_PAYLOADS = [
    "<script>alert(1)</script>",
    "<img src=x onerror=alert(1)>",
    "javascript:alert(1)",
    "<svg onload=alert(1)>",
    "';alert(1)//",
    "<iframe src='javascript:alert(1)'>",
]

_SQL_PAYLOADS = [
    "' OR 1=1 --",
    "\" OR \"1\"=\"1",
    "'; DROP TABLE users; --",
    "' UNION SELECT 1,2,3 --",
    "admin'--",
    "1; SELECT * FROM users",
]

_UNICODE_STRINGS = [
    "用户名",          # Chinese
    "مستخدم",         # Arabic (RTL)
    "Ñoño",           # Spanish with accents
    "Ψ αβγδ",         # Greek
    "𝕳𝖊𝖑𝖑𝖔",         # Mathematical bold
    "\u200b",         # Zero-width space
    "\u202e",         # Right-to-left override
    "🔥💯👋",          # Emoji
]

_BOUNDARY_EMAILS = [
    "a@b.co",                         # minimal valid
    "user+tag@example.com",           # plus-addressing
    "user.name+tag+sort@example.com", # complex local part
    "  user@example.com  ",           # leading/trailing whitespace
    "USER@EXAMPLE.COM",               # uppercase
    "user@subdomain.example.com",     # subdomain
]

_INVALID_EMAILS = [
    "notanemail",
    "@nodomain.com",
    "no@",
    "no@@double.com",
    "spaces in@email.com",
    "missing.dot@com",
    "",
    "a" * 255 + "@x.com",            # absurdly long local part
]


class DataFactory:
    """
    Generates test data variants for common field types.
    Each method accepts a 'variant' string and returns a single value.
    Use .variants(field_type) to get the full sweep list.
    """

    # ── Email ──────────────────────────────────────────────────────────────────

    def email(self, variant: str = "valid") -> str:
        variants = {
            "valid":      fake.email(),
            "valid_plus": f"user+{fake.word()}@{fake.domain_name()}",
            "uppercase":  fake.email().upper(),
            "whitespace": f"  {fake.email()}  ",
            "subdomain":  f"user@mail.{fake.domain_name()}",
            "minimal":    "a@b.co",
            "invalid":    random.choice(_INVALID_EMAILS),
            "no_at":      fake.word() + fake.domain_name(),
            "double_at":  "user@@example.com",
            "empty":      "",
            "null":       None,
            "xss":        f"{random.choice(_XSS_PAYLOADS)}@x.com",
            "sql":        random.choice(_SQL_PAYLOADS),
            "long":       "a" * 200 + "@example.com",
        }
        return variants.get(variant, fake.email())

    def email_variants(self) -> list[tuple[str, any]]:
        """Returns (label, value) tuples for all email variants."""
        return [(v, self.email(v)) for v in [
            "valid", "valid_plus", "uppercase", "whitespace",
            "invalid", "no_at", "double_at", "empty", "xss", "sql", "long"
        ]]

    # ── Password ───────────────────────────────────────────────────────────────

    def password(self, variant: str = "strong") -> str:
        def _strong() -> str:
            chars = string.ascii_letters + string.digits + "!@#$%^&*"
            return (
                random.choice(string.ascii_uppercase)
                + random.choice(string.ascii_lowercase)
                + random.choice(string.digits)
                + random.choice("!@#$%^&*")
                + "".join(random.choices(chars, k=8))
            )

        variants = {
            "strong":     _strong(),
            "weak_short": "abc",
            "weak_nonum": "OnlyLetters!",
            "weak_nospc": "NoSpecial123",
            "weak_noup":  "nouppercase1!",
            "boundary":   "A" * 8 + "1!",      # exactly at min length
            "long":       "A" * 500,
            "empty":      "",
            "null":       None,
            "spaces":     "pass word 1!",
            "xss":        random.choice(_XSS_PAYLOADS),
            "sql":        random.choice(_SQL_PAYLOADS),
            "unicode":    "Pässwörd1!",
        }
        return variants.get(variant, _strong())

    def password_variants(self) -> list[tuple[str, any]]:
        return [(v, self.password(v)) for v in [
            "strong", "weak_short", "weak_nonum", "weak_nospc",
            "empty", "long", "xss", "sql"
        ]]

    # ── Name ──────────────────────────────────────────────────────────────────

    def name(self, variant: str = "valid") -> str:
        variants = {
            "valid":     fake.name(),
            "first":     fake.first_name(),
            "short":     "Jo",
            "long":      "A" * 500,
            "unicode":   random.choice(_UNICODE_STRINGS),
            "emoji":     f"{fake.first_name()} 🔥",
            "xss":       random.choice(_XSS_PAYLOADS),
            "sql":       random.choice(_SQL_PAYLOADS),
            "empty":     "",
            "null":      None,
            "rtl":       "مستخدم اختبار",
            "newline":   "First\nLast",
            "tab":       "First\tLast",
        }
        return variants.get(variant, fake.name())

    def name_variants(self) -> list[tuple[str, any]]:
        return [(v, self.name(v)) for v in [
            "valid", "short", "long", "unicode", "emoji", "xss", "sql", "empty"
        ]]

    # ── Phone ──────────────────────────────────────────────────────────────────

    def phone(self, variant: str = "valid") -> str:
        variants = {
            "valid":     fake.phone_number(),
            "e164":      "+1" + "".join(str(random.randint(0, 9)) for _ in range(10)),
            "letters":   "not-a-phone",
            "short":     "123",
            "long":      "9" * 20,
            "empty":     "",
            "null":      None,
            "special":   "+1 (555) 123-4567",
        }
        return variants.get(variant, fake.phone_number())

    # ── Generic text ──────────────────────────────────────────────────────────

    def text(self, variant: str = "valid", length: int = 50) -> str:
        variants = {
            "valid":     fake.text(max_nb_chars=length),
            "long":      "A" * 500,
            "empty":     "",
            "null":      None,
            "xss":       random.choice(_XSS_PAYLOADS),
            "sql":       random.choice(_SQL_PAYLOADS),
            "unicode":   random.choice(_UNICODE_STRINGS),
            "whitespace": "   ",
            "newlines":  "line1\nline2\nline3",
        }
        return variants.get(variant, fake.text(max_nb_chars=length))

    # ── Numbers ───────────────────────────────────────────────────────────────

    def integer(self, variant: str = "valid") -> any:
        variants = {
            "valid":    random.randint(1, 1000),
            "zero":     0,
            "negative": -1,
            "max":      2**31 - 1,
            "overflow": 2**63,
            "float":    1.5,
            "string":   "not_a_number",
            "null":     None,
            "empty":    "",
        }
        return variants.get(variant, random.randint(1, 1000))

    # ── Dates ─────────────────────────────────────────────────────────────────

    def date_str(self, variant: str = "valid") -> str:
        import datetime
        today = datetime.date.today()
        variants = {
            "valid":      today.isoformat(),
            "past":       (today - datetime.timedelta(days=365)).isoformat(),
            "future":     (today + datetime.timedelta(days=1825)).isoformat(),  # 5yr
            "yesterday":  (today - datetime.timedelta(days=1)).isoformat(),
            "invalid":    "not-a-date",
            "format_us":  today.strftime("%m/%d/%Y"),
            "empty":      "",
            "null":       None,
        }
        return variants.get(variant, today.isoformat())

    # ── Sweep helper ──────────────────────────────────────────────────────────

    def security_sweep(self, field_value_placeholder: str = "{}") -> list[tuple[str, str]]:
        """
        Return XSS + SQL injection payloads for security testing any field.
        Returns list of (label, payload) tuples.
        """
        return (
            [(f"xss_{i}", p) for i, p in enumerate(_XSS_PAYLOADS)]
            + [(f"sql_{i}", p) for i, p in enumerate(_SQL_PAYLOADS)]
            + [(f"unicode_{i}", p) for i, p in enumerate(_UNICODE_STRINGS[:3])]
        )

    def full_sweep(self, field_type: str) -> list[tuple[str, any]]:
        """Return all variants for a given field type."""
        method = getattr(self, f"{field_type}_variants", None)
        if method:
            return method()
        raise ValueError(f"No variants defined for field type '{field_type}'. "
                         f"Available: email, password, name")
