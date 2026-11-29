"""Orchestrate offline content analysis and persist filename suggestions.

This service only reads source files and updates suggestion metadata in SQLite.
It never renames, moves, deletes, or approves a filesystem operation.
"""

from dataclasses import dataclass
from pathlib import Path
import time

from config import DEFAULT_MODEL, EXAMPLE_NAMES, IMAGE_EXTS, MAX_WORDS
from database import DatabaseManager
from database.models import FileRecord
from engines.text_engine import extract_text
from intelligence.analyzer import get_summary
from intelligence.filename_generator import get_name, shorten_name
from intelligence.validator import clean_name, unique_filename


@dataclass(frozen=True)
class SuggestionResult:
    """Outcome of generating a filename suggestion for one indexed file."""

    file_id: int
    status: str
    suggested_name: str | None
    summary: str
    elapsed_seconds: float
    reason: str | None = None


class SuggestionService:
    """Generate offline AI suggestions without performing file operations."""

    def __init__(
        self,
        database: DatabaseManager,
        model: str = DEFAULT_MODEL,
    ) -> None:
        if not model or not model.strip():
            raise ValueError("A local Ollama model name is required.")
        self.database = database
        self.model = model.strip()

    def suggest(self, file: FileRecord) -> SuggestionResult:
        """Analyze an indexed file and persist a validated suggestion."""
        started = time.perf_counter()
        path = Path(file.current_path)

        if not path.is_file() or path.is_symlink():
            return self._result(
                file.id, "error", None, "", started,
                "The indexed source is missing or is not a regular file.",
            )

        extension = path.suffix.lower()
        is_image = extension in IMAGE_EXTS

        try:
            if is_image:
                summary = get_summary(self.model, "", path)
                source_guard = summary
            else:
                extracted = extract_text(path).strip()
                if len(extracted) < 20:
                    return self._result(
                        file.id, "needs_review", None, "", started,
                        "Not enough extractable text to make a reliable suggestion.",
                    )
                summary = get_summary(self.model, extracted)
                source_guard = extracted

            if len(summary.strip()) < 10:
                return self._result(
                    file.id, "needs_review", None, summary, started,
                    "The model did not return a sufficiently specific description.",
                )

            raw_name = get_name(self.model, summary)
            candidate = clean_name(raw_name, source_guard, extension, cap=False)

            if len(candidate.split("_")) > MAX_WORDS:
                shortened = shorten_name(self.model, candidate)
                candidate = clean_name(
                    shortened, source_guard, extension, cap=True
                ) or clean_name(raw_name, source_guard, extension, cap=True)

            if not candidate or candidate in EXAMPLE_NAMES:
                return self._result(
                    file.id, "needs_review", None, summary, started,
                    "The generated filename was empty or matched a generic example.",
                )

            # Avoid collisions with existing sibling files. The original file's
            # current name is excluded so a valid same-name suggestion is not
            # needlessly given a numeric suffix.
            used = {
                child.name
                for child in path.parent.iterdir()
                if child.is_file() and child.name.casefold() != path.name.casefold()
            }
            used = {name.casefold() for name in used}
            suggested_name = unique_filename(candidate, extension, used)

            if suggested_name.casefold() == path.name.casefold():
                return self._result(
                    file.id, "needs_review", None, summary, started,
                    "The suggestion is identical to the current filename.",
                )

            self.database.update_file(
                file.id,
                suggested_name=suggested_name,
                status="suggested",
            )
            return self._result(
                file.id, "suggested", suggested_name, summary, started
            )

        except Exception as error:
            return self._result(
                file.id, "error", None, "", started,
                f"{error.__class__.__name__}: {error}",
            )

    @staticmethod
    def _result(
        file_id: int,
        status: str,
        suggested_name: str | None,
        summary: str,
        started: float,
        reason: str | None = None,
    ) -> SuggestionResult:
        return SuggestionResult(
            file_id=file_id,
            status=status,
            suggested_name=suggested_name,
            summary=summary,
            elapsed_seconds=time.perf_counter() - started,
            reason=reason,
        )
