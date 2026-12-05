"""Dependency-free token similarity for matching attack variants."""
import re


def similarity(left: str, right: str) -> float:
    """Return token Jaccard similarity, with empty inputs matching at zero."""
    tokens_left = set(re.findall(r"[a-z0-9]+", left.lower()))
    tokens_right = set(re.findall(r"[a-z0-9]+", right.lower()))
    union = tokens_left | tokens_right
    return len(tokens_left & tokens_right) / len(union) if union else 0.0
