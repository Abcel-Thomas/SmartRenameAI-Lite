"""Regression tests for deterministic filename validation."""

import unittest

from intelligence.validator import clean_name, unique_filename


class FilenameValidatorTests(unittest.TestCase):
    def test_removes_model_added_extension(self):
        self.assertEqual(
            clean_name("Binary Search Notes.TXT", "binary search notes", ".txt"),
            "binary_search_notes",
        )

    def test_keeps_numbers_present_in_source(self):
        self.assertEqual(
            clean_name("python_3_13_features", "Python 3.13 language features"),
            "python_3_13_features",
        )

    def test_removes_numbers_not_present_in_source(self):
        self.assertEqual(
            clean_name("invoice_2025_9981", "Invoice for office supplies"),
            "invoice",
        )

    def test_normalizes_punctuation_and_whitespace(self):
        self.assertEqual(
            clean_name("  K-Means: Customer Clustering!  ", "customer clustering"),
            "k_means_customer_clustering",
        )

    def test_removes_generic_and_stop_words(self):
        self.assertEqual(
            clean_name("sample_document_with_binary_search_notes", "binary search notes"),
            "binary_search_notes",
        )

    def test_removes_adjacent_repeated_words(self):
        self.assertEqual(
            clean_name("flower_flower_detection", "flower detection"),
            "flower_detection",
        )

    def test_word_cap_is_applied_when_requested(self):
        self.assertEqual(
            clean_name(
                "advanced_machine_learning_customer_segmentation_pipeline",
                "machine learning customer segmentation",
                cap=True,
            ),
            "advanced_machine_learning_customer",
        )

    def test_word_cap_can_be_deferred_for_ai_shortening(self):
        name = "advanced_machine_learning_customer_segmentation_pipeline"
        self.assertEqual(
            len(clean_name(name, name, cap=False).split("_")),
            6,
        )

    def test_unique_filename_adds_incrementing_suffix(self):
        used = {"notes.txt", "notes_2.txt"}
        self.assertEqual(unique_filename("notes", ".txt", used), "notes_3.txt")
        self.assertIn("notes_3.txt", used)


if __name__ == "__main__":
    unittest.main()
