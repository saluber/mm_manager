import os
import random
import unittest
from datetime import datetime, timezone
from urllib.parse import urlparse

from mm_manager.database import Database

MYSQL_TEST_URL = os.environ.get("MM_MANAGER_TEST_MYSQL_URL")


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
        db_timestamp = datetime.fromtimestamp(version_timestamp, timezone.utc).replace(tzinfo=None)

        with Database(MYSQL_TEST_URL) as database:
            try:
                database.save_table(table_id, version_timestamp, payload)
                self.assertEqual(database.load_table(table_id, version_timestamp), payload)
            finally:
                cursor = database._execute(
                    "DELETE FROM TERMDAT WHERE TABLE_ID=%s AND VERSION_TIMESTAMP=%s",
                    (table_id, db_timestamp),
                )
                cursor.close()
                database.connection.commit()


if __name__ == "__main__":
    unittest.main()
