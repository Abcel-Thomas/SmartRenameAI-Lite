"""Tests for the offline AI suggestion orchestration service."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from database import DatabaseManager
from intelligence.suggestion_service import SuggestionService


class SuggestionServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.db = DatabaseManager(self.root / "state" / "test.db")
        self.source = self.root / "lecture.txt"
        self.source.write_text(
            "Binary search tree lecture notes covering insertion and deletion.",
            encoding="utf-8",
        )
        self.file_id = self.db.add_file(
            original_name=self.source.name,
            original_path=str(self.source),
            current_path=str(self.source),
            size_bytes=self.source.stat().st_size,
        )
        self.record = self.db.get_file(self.file_id)
        self.service = SuggestionService(self.db, model="qwen2.5vl:3b")

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    @patch("intelligence.suggestion_service.get_name", return_value="binary_search_tree_notes")
    @patch("intelligence.suggestion_service.get_summary", return_value="Lecture notes about binary search trees.")
    @patch("intelligence.suggestion_service.extract_text", return_value="Binary search tree lecture notes covering insertion and deletion.")
    def test_persists_validated_suggestion_without_touching_source(
        self, _extract, _summary, _name
    ) -> None:
        result = self.service.suggest(self.record)

        self.assertEqual(result.status, "suggested")
        self.assertEqual(result.suggested_name, "binary_search_tree_notes.txt")
        self.assertTrue(self.source.exists())
        updated = self.db.get_file(self.file_id)
        self.assertEqual(updated.suggested_name, result.suggested_name)
        self.assertEqual(updated.status, "suggested")
        self.assertEqual(self.db.list_operations(), [])

    @patch("intelligence.suggestion_service.extract_text", return_value="too short")
    def test_insufficient_content_requires_review(self, _extract) -> None:
        result = self.service.suggest(self.record)

        self.assertEqual(result.status, "needs_review")
        self.assertIsNone(result.suggested_name)
        self.assertEqual(self.db.get_file(self.file_id).status, "scanned")

    @patch("intelligence.suggestion_service.get_name", return_value="")
    @patch("intelligence.suggestion_service.get_summary", return_value="A detailed description of this lecture document.")
    @patch("intelligence.suggestion_service.extract_text", return_value="Binary search tree lecture notes covering insertion and deletion.")
    def test_empty_model_filename_requires_review(
        self, _extract, _summary, _name
    ) -> None:
        result = self.service.suggest(self.record)

        self.assertEqual(result.status, "needs_review")
        self.assertIsNone(self.db.get_file(self.file_id).suggested_name)

    @patch("intelligence.suggestion_service.get_name", return_value="binary_search_tree_notes")
    @patch("intelligence.suggestion_service.get_summary", return_value="Lecture notes about binary search trees.")
    @patch("intelligence.suggestion_service.extract_text", return_value="Binary search tree lecture notes covering insertion and deletion.")
    def test_existing_destination_gets_unique_suffix(
        self, _extract, _summary, _name
    ) -> None:
        (self.root / "binary_search_tree_notes.txt").write_text("occupied", encoding="utf-8")

        result = self.service.suggest(self.record)

        self.assertEqual(result.suggested_name, "binary_search_tree_notes_2.txt")
        self.assertEqual(
            (self.root / "binary_search_tree_notes.txt").read_text(encoding="utf-8"),
            "occupied",
        )

    def test_missing_source_returns_error_without_database_mutation(self) -> None:
        self.source.unlink()

        result = self.service.suggest(self.record)

        self.assertEqual(result.status, "error")
        self.assertEqual(self.db.get_file(self.file_id).status, "scanned")
        self.assertEqual(self.db.list_operations(), [])


if __name__ == "__main__":
    unittest.main()
