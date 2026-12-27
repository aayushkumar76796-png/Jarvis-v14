"""📋 capabilities.md - the one file Jarvis reads to know everything he can do. Edit it when you add a feature; Jarvis learns it immediately."""
import os
import re

_HERE = os.path.dirname(os.path.abspath(__file__))
_cache = {"mtime": 0, "text": ""}


def load():
    p = os.path.join(_HERE, "capabilities.md")
    try:
        m = os.path.getmtime(p)
        if m != _cache["mtime"]:
            _cache.update(mtime=m, text=open(p, encoding="utf-8").read())
    except OSError:
        return "(capabilities.md is missing)"
    return _cache["text"]


def prompt_block(max_chars=3200):
    """Compact version for the system prompt: bullets only, no blank lines."""
    t = "\n".join(l for l in load().splitlines() if l.strip())
    return ("[WHAT YOU CAN DO - this is your complete ability list; use it when asked, and never claim abilities that are not here]\n" + t)[:max_chars]


def asks(text):
    return bool(re.match(r"(?i)\s*(?:please\s+|jarvis[,\s]+)*(?:"
                         r"(?:what|which)\s+(?:all\s+)?(?:can|do)\s+you\s+(?:do|have)|what\s+are\s+your\s+(?:features|abilities|capabilities|skills)|"
                         r"(?:list|show|tell\s+me)\s+(?:me\s+)?(?:all\s+)?(?:your\s+)?(?:features|abilities|capabilities)|help\s+me\s+with\s+jarvis|/(?:help|features|capabilities)\b)", text or ""))


def answer():
    return "Here is everything I can do, Sir:\n\n" + load().split("\n", 1)[-1]
