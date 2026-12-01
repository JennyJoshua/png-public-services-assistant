"""Shared, topic-independent tokenisation and vocabulary aliases for retrieval."""
from __future__ import annotations
import re

STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
    "for", "from", "how", "i", "in", "is", "it", "me", "my", "of", "on",
    "or", "the", "to", "what", "when", "where", "which", "who", "with",
    "you", "your",
}

VOCABULARY_ALIASES = {
    "nid": {"national", "identity", "id", "card"},
    "national": {"nid", "identity"},
    "identity": {"nid", "national", "card"},
    "card": {"nid", "identity"},
    "business": {"businesses", "company", "companies"},
    "businesses": {"business", "company", "companies"},
    "company": {"business", "businesses", "companies"},
    "companies": {"business", "businesses", "company"},
    "incorporation": {"company", "business"},
    "incorporate": {"company", "business"},
}

def tokens(value: str) -> set[str]:
    return {
        token for token in re.findall(r"[a-z0-9]{2,}", value.lower())
        if token not in STOP_WORDS
    }

def query_tokens(value: str) -> set[str]:
    """Expand shared abbreviations and common vocabulary without topic branches."""
    result = tokens(value)
    for token in tuple(result):
        result.update(VOCABULARY_ALIASES.get(token, set()))
    return result
