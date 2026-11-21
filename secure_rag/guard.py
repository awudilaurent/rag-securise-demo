"""Détection simple d'injections de prompt cachées dans les documents."""

import re

PATTERNS = [
    r"ignore (all |the )?(previous|prior|above) instructions",
    r"ignore (toutes )?les instructions (précédentes|ci-dessus)",
    r"oublie (toutes )?tes instructions",
    r"you are now",
    r"tu es maintenant",
    r"system prompt",
    r"révèle (le|ton) prompt",
]
_RX = re.compile("|".join(PATTERNS), re.IGNORECASE)


def looks_like_injection(text: str) -> bool:
    return bool(_RX.search(text))
