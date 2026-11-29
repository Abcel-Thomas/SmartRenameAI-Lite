"""Deterministic cleanup and balanced filename validation."""

import re

from config import GENERIC_WORDS, MAX_WORDS, STOPWORDS


def clean_name(
    name: str,
    source_text: str,
    extension: str = "",
    cap: bool = True,
) -> str:
    """Sanitize a model suggestion and keep only source-supported details."""
    candidate = str(name).strip().lower()

    # Remove a model-added extension before converting punctuation to underscores.
    candidate = re.sub(r"\.[a-z0-9]{1,8}$", "", candidate)
    candidate = re.sub(r"[^a-z0-9]+", "_", candidate).strip("_")

    # Numeric filename tokens are retained only when the source contains them.
    source_numbers = {
        number.lstrip("0") or "0"
        for number in re.findall(r"\d+", source_text)
    }

    tokens: list[str] = []
    for token in candidate.split("_"):
        if not token:
            continue

        normalized_number = token.lstrip("0") or "0"
        if token.isdigit() and normalized_number not in source_numbers:
            continue

        if token in GENERIC_WORDS or token in STOPWORDS:
            continue

        # Remove adjacent repetition without disturbing meaningful word order.
        if not tokens or tokens[-1] != token:
            tokens.append(token)

    if cap:
        tokens = tokens[:MAX_WORDS]

    return "_".join(tokens)


def unique_filename(name: str, extension: str, used: set[str]) -> str:
    """Return a unique filename within the current preview batch."""
    candidate = name
    counter = 2

    while candidate + extension in used:
        candidate = f"{name}_{counter}"
        counter += 1

    used.add(candidate + extension)
    return candidate + extension
