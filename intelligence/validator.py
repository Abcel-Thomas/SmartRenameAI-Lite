"""Deterministic cleanup and balanced filename validation."""

import re

from config import GENERIC_WORDS, MAX_WORDS, STOPWORDS


def clean_name(name: str, source_text: str, extension: str = "", cap: bool = True) -> str:
    """Sanitize a model suggestion and make it concise without blind truncation."""
    name = str(name).lower().strip()
    # Remove a mistakenly included extension, then normalize punctuation.
    name = re.sub(r"\\.[a-z0-9]{1,8}$", "", name)
    name = re.sub(r"[^a-z0-9]+", "_", name).strip("_")

    # Keep numbers only when they are supported by the source description.
    source_numbers = {
        number.lstrip("0") or "0" for number in re.findall(r"\\d+", source_text)
    }

    tokens = []
    for token in name.split("_"):
        if not token:
            continue
        if token.isdigit() and (
            token.lstrip("0") or "0"
        ) not in source_numbers:
            continue
        if token in GENERIC_WORDS or token in STOPWORDS:
            continue
        # Avoid repeated adjacent words such as "flower_flower".
        if not tokens or tokens[-1] != token:
            tokens.append(token)

    # Avoid cutting the filename blindly. The caller requests an AI shorten pass
    # first; this cap is a final deterministic safety net.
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
