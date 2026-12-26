import tempfile
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mm_manager.database import Database, DatabaseError


class DatabaseTests(unittest.TestCase):
    def test_sqlite_table_round_trip_and_upsert(self):
        with tempfile.TemporaryDirectory() as directory:
            url = f"sqlite:///{Path(directory) / 'manager.db'}"
            with Database(url) as database:
                database.save_table(0x1D, 1_700_000_000, b"first")
                database.save_table(0x1D, 1_700_000_000, b"updated")
                self.assertEqual(database.load_table(0x1D, 1_700_000_000), b"updated")

    def test_terminal_type_lookup_uses_repository_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            url = f"sqlite:///{Path(directory) / 'manager.db'}"
            with Database(url) as database:
                self.assertEqual(database.terminal_type("NKA1X01"), 51)

    def test_terminal_type_description_is_not_truncated(self):
        with tempfile.TemporaryDirectory() as directory:
            url = f"sqlite:///{Path(directory) / 'manager.db'}"
            with Database(url) as database:
                cursor = database._execute(
                    "SELECT DESCRIPTION FROM TERMTYP WHERE CONTROL_ROM_EDITION=?",
                    ("06CDB03",),
                )
                self.assertEqual(
                    cursor.fetchone()[0],
                    "MTR 1.7 English/Spanish Desktop Mag/Chip ver. 3",
                )
                cursor.close()

    def test_rejects_unsupported_database_url(self):
        with self.assertRaises(DatabaseError):
            Database("postgresql://localhost/db")


if __name__ == "__main__":
    unittest.main()
