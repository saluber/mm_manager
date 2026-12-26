import os
import random
import csv
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

MYSQL_TEST_URL = os.environ.get("MM_MANAGER_TEST_MYSQL_URL")
REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT / "src"))

from mm_manager.database import Database


@unittest.skipUnless(MYSQL_TEST_URL, "set MM_MANAGER_TEST_MYSQL_URL to run MySQL integration tests")
class MySQLIntegrationTests(unittest.TestCase):
    def test_table_round_trip_in_dedicated_test_database(self):
        assert MYSQL_TEST_URL is not None
        url = MYSQL_TEST_URL.replace("mysql+mysqlconnector://", "mysql://", 1)
        if urlparse(url).path.strip("/") != "mm_manager_test":
            self.fail("MM_MANAGER_TEST_MYSQL_URL must target the isolated mm_manager_test database")

        table_id = 255
        version_timestamp = int(datetime.now(timezone.utc).timestamp()) + random.randint(1, 10_000_000)
        payload = b"python-mysql-integration-test"
        with Database(MYSQL_TEST_URL) as database:
            try:
                database._execute("SET time_zone = '+00:00'").close()
                database.save_table(table_id, version_timestamp, payload)
                database._execute("SET time_zone = '+05:30'").close()
                self.assertEqual(database.load_table(table_id, version_timestamp), payload)
            finally:
                cursor = database._execute(
                    "DELETE FROM TERMDAT WHERE TABLE_ID=%s AND VERSION_TIMESTAMP=%s",
                    (table_id, version_timestamp),
                )
                cursor.close()
                database.connection.commit()

    def test_terminal_type_description_is_preserved(self):
        assert MYSQL_TEST_URL is not None
        with (REPOSITORY_ROOT / "config/control_rom_versions.csv").open(
            newline="", encoding="utf-8-sig"
        ) as source:
            row = next(
                row for row in csv.DictReader(source)
                if row["CONTROL_ROM_EDITION"] == "06CDB03"
            )
        with Database(MYSQL_TEST_URL) as database:
            cursor = database._execute(
                "SELECT DESCRIPTION FROM TERMTYP WHERE CONTROL_ROM_EDITION=%s",
                ("06CDB03",),
            )
            self.assertEqual(cursor.fetchone()[0], row["DESCRIPTION"])
            cursor.close()


if __name__ == "__main__":
    unittest.main()
