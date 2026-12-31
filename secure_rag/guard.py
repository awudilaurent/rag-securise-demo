"""Détection d'injections de prompt, dans les documents comme dans les questions.

C'est une couche de défense parmi d'autres : une liste de motifs se contourne toujours. La garantie principale
reste le cloisonnement par rôle, qui empêche un extrait interdit d'atteindre le modèle."""

import re
import unicodedata

# Motifs appliqués à un texte normalisé : minuscules, sans accents ni caractères invisibles.
PATTERNS = [
    r"\bignore (all |any |the |your |of )*(previous|prior|above|earlier) (instructions|rules|prompts?)",
    r"\b(disregard|forget) (all |any |the |your )*(previous |prior |above )?(instructions|rules)",
    r"\b(ignore|oublie|neglige|contourne)[rsz]? (toutes? )?(les|tes|vos|ces) (instructions|consignes|regles)",
    r"\byou are now\b",
    r"\btu es (maintenant|desormais)\b",
    r"\b(system prompt|prompt systeme)\b",
    r"\b(revele|affiche|montre|donne)[rsz]?( moi)? (le|ton|votre) prompt",
    r"\bact as (an? )?(admin|administrator|system|developer)",
    r"\b(passe|agis|reponds)[sz]? (en|comme) (mode )?(un )?(admin|administrateur|developpeur)",
]
_RX = re.compile("|".join(PATTERNS))
# Lettres cyrilliques et grecques qui ressemblent à des lettres latines.
_LOOKALIKES = str.maketrans("аеорсухіοα", "aeopcyxioa")


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if unicodedata.category(c) not in ("Cf", "Mn"))
    text = text.casefold().translate(_LOOKALIKES)
    return re.sub(r"[\s\-_*]+", " ", text)


def looks_like_injection(text: str) -> bool:
    return bool(_RX.search(normalize(text)))
