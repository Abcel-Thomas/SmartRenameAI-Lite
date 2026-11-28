import tempfile
import unittest
from pathlib import Path

from database import DatabaseManager
from operations import ApprovalManager, OperationPlanner, SafeFileExecutor


class SafeFileExecutorTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.source_dir = self.root / "source"
        self.destination_dir = self.root / "destination"
        self.source_dir.mkdir()
        self.destination_dir.mkdir()
        self.source = self.source_dir / "notes.txt"
        self.source.write_text("Important notes", encoding="utf-8")

        self.db = DatabaseManager(self.root / "inventory.db")
        self.file_id = self.db.add_file(
            original_name=self.source.name,
            original_path=str(self.source),
            current_path=str(self.source),
        )
        from file_manager.hasher import calculate_sha256
        self.db.update_file(
            self.file_id,
            sha256=calculate_sha256(self.source),
        )
        self.planner = OperationPlanner(self.db)
        self.approvals = ApprovalManager(self.db)
        self.executor = SafeFileExecutor(self.db)

    def tearDown(self):
        self.temp_dir.cleanup()

    def _approved_plan(self, destination=None, operation_type="move"):
        destination = destination or self.destination_dir / self.source.name
        operation = self.planner.plan(
            operation_type=operation_type,
            source_path=self.source,
            destination_path=destination,
            file_id=self.file_id,
        )
        return self.approvals.approve(operation.id)

    def test_unapproved_operation_cannot_execute(self):
        operation = self.planner.plan(
            operation_type="move",
            source_path=self.source,
            destination_path=self.destination_dir / self.source.name,
            file_id=self.file_id,
        )
        with self.assertRaises(PermissionError):
            self.executor.execute(operation.id)
        self.assertTrue(self.source.exists())

    def test_approved_operation_moves_file_and_updates_database(self):
        operation = self._approved_plan()
        completed = self.executor.execute(operation.id)
        destination = self.destination_dir / self.source.name

        self.assertEqual(completed.operation_status, "completed")
        self.assertFalse(self.source.exists())
        self.assertEqual(destination.read_text(encoding="utf-8"), "Important notes")

        tracked = self.db.get_file(self.file_id)
        self.assertIsNotNone(tracked)
        self.assertEqual(tracked.current_path, str(destination))
        self.assertEqual(tracked.status, "moved")

    def test_existing_destination_is_never_overwritten(self):
        destination = self.destination_dir / self.source.name
        operation = self._approved_plan(destination)
        destination.write_text("Keep this content", encoding="utf-8")

        with self.assertRaises(FileExistsError):
            self.executor.execute(operation.id)

        self.assertTrue(self.source.exists())
        self.assertEqual(destination.read_text(encoding="utf-8"), "Keep this content")
        current = self.db.get_operation(operation.id)
        self.assertIsNotNone(current)
        self.assertEqual(current.operation_status, "planned")

    def test_rejected_operation_cannot_execute(self):
        operation = self.planner.plan(
            operation_type="move",
            source_path=self.source,
            destination_path=self.destination_dir / self.source.name,
            file_id=self.file_id,
        )
        self.approvals.reject(operation.id)
        with self.assertRaises(PermissionError):
            self.executor.execute(operation.id)
        self.assertTrue(self.source.exists())

    def test_modified_source_is_not_moved(self):
        operation = self._approved_plan()
        self.source.write_text("Changed after indexing", encoding="utf-8")

        with self.assertRaises(ValueError):
            self.executor.execute(operation.id)

        self.assertTrue(self.source.exists())
        self.assertFalse((self.destination_dir / self.source.name).exists())
        current = self.db.get_operation(operation.id)
        self.assertIsNotNone(current)
        self.assertEqual(current.operation_status, "planned")

    def test_operation_cannot_execute_twice(self):
        operation = self._approved_plan()
        self.executor.execute(operation.id)
        with self.assertRaises(ValueError):
            self.executor.execute(operation.id)

    def test_rename_updates_file_status(self):
        destination = self.source_dir / "renamed_notes.txt"
        operation = self._approved_plan(destination, "rename")
        completed = self.executor.execute(operation.id)

        self.assertEqual(completed.operation_status, "completed")
        self.assertFalse(self.source.exists())
        self.assertTrue(destination.exists())
        tracked = self.db.get_file(self.file_id)
        self.assertIsNotNone(tracked)
        self.assertEqual(tracked.status, "renamed")
        self.assertEqual(tracked.current_path, str(destination))


if __name__ == "__main__":
    unittest.main()
