"""SQLite and MySQL persistence used by the Python manager."""

from __future__ import annotations

import csv
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse


class DatabaseError(RuntimeError):
    """Raised for database connection or persistence failures."""


class Database:
    """Small DB-API adapter with equivalent SQLite and MySQL schemas."""

    def __init__(self, url: str = "sqlite:///mm_manager.db") -> None:
        self.url = url
        self.dialect, self.connection = self._connect(url)
        try:
            self._create_tables()
            self._load_terminal_types()
        except Exception:
            self.connection.close()
            raise

    @staticmethod
    def _connect(url: str) -> tuple[str, Any]:
        if url.startswith("sqlite:///"):
            filename = url[len("sqlite:///"):]
            if not filename:
                raise DatabaseError("SQLite database path cannot be empty")
            try:
                connection = sqlite3.connect(filename)
            except sqlite3.Error as exc:
                raise DatabaseError(f"Cannot open SQLite database: {exc}") from exc
            connection.execute("PRAGMA foreign_keys = ON")
            return "sqlite", connection
        if url.startswith("mysql://") or url.startswith("mysql+mysqlconnector://"):
            parsed = urlparse(url.replace("mysql+mysqlconnector://", "mysql://", 1))
            if not parsed.hostname or not parsed.path.strip("/"):
                raise DatabaseError("MySQL URL must include a host and database name")
            try:
                import mysql.connector  # type: ignore[import-not-found]
            except ImportError as exc:
                raise DatabaseError(
                    "MySQL support requires mysql-connector-python; install "
                    "the 'mysql' extra (pip install .[mysql])"
                ) from exc
            try:
                connection = mysql.connector.connect(
                    host=parsed.hostname,
                    port=parsed.port or 3306,
                    user=unquote(parsed.username or ""),
                    password=unquote(parsed.password or ""),
                    database=unquote(parsed.path.lstrip("/")),
                    charset="utf8mb4",
                    use_unicode=True,
                )
            except mysql.connector.Error as exc:
                raise DatabaseError(f"Cannot connect to MySQL: {exc}") from exc
            return "mysql", connection
        raise DatabaseError(
            "database URL must use sqlite:///PATH or mysql://USER:PASSWORD@HOST/DB"
        )

    def _execute(self, sql: str, values: tuple[Any, ...] = ()) -> Any:
        try:
            cursor = self.connection.cursor()
            cursor.execute(sql, values)
            return cursor
        except Exception as exc:
            raise DatabaseError(f"Database query failed: {exc}") from exc

    def _create_tables(self) -> None:
        if self.dialect == "sqlite":
            statements = (
                """CREATE TABLE IF NOT EXISTS TERMDAT (
                    TABLE_ID INTEGER NOT NULL,
                    VERSION_TIMESTAMP INTEGER NOT NULL,
                    DATA_LENGTH INTEGER NOT NULL,
                    TABLE_DATA BLOB NOT NULL,
                    PRIMARY KEY (TABLE_ID, VERSION_TIMESTAMP)
                )""",
                """CREATE TABLE IF NOT EXISTS TERMTYP (
                    ID INTEGER PRIMARY KEY AUTOINCREMENT,
                    TERMINAL_TYPE INTEGER NOT NULL,
                    CONTROL_ROM_EDITION VARCHAR(7) UNIQUE,
                    DESCRIPTION VARCHAR(255)
                )""",
            )
        else:
            statements = (
                """CREATE TABLE IF NOT EXISTS TERMDAT (
                    TABLE_ID INTEGER NOT NULL,
                    VERSION_TIMESTAMP BIGINT NOT NULL,
                    DATA_LENGTH SMALLINT NOT NULL,
                    TABLE_DATA LONGBLOB NOT NULL,
                    PRIMARY KEY (TABLE_ID, VERSION_TIMESTAMP)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
                """CREATE TABLE IF NOT EXISTS TERMTYP (
                    ID INTEGER NOT NULL AUTO_INCREMENT PRIMARY KEY,
                    TERMINAL_TYPE TINYINT NOT NULL,
                    CONTROL_ROM_EDITION VARCHAR(7) UNIQUE,
                    DESCRIPTION VARCHAR(255)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
            )
        for statement in statements:
            self._execute(statement).close()
        if self.dialect == "mysql":
            self._execute(
                "ALTER TABLE TERMTYP MODIFY DESCRIPTION VARCHAR(255)"
            ).close()
        self.connection.commit()

    def _load_terminal_types(self) -> None:
        candidates = (
            Path.cwd() / "config/control_rom_versions.csv",
            Path(__file__).resolve().parent.parent / "config/control_rom_versions.csv",
            Path(sys.prefix) / "share/mm_manager/config/control_rom_versions.csv",
        )
        csv_path = next((path for path in candidates if path.is_file()), None)
        if csv_path is None:
            raise DatabaseError("cannot find config/control_rom_versions.csv")
        if self.dialect == "sqlite":
            query = (
                "INSERT INTO TERMTYP "
                "(TERMINAL_TYPE, CONTROL_ROM_EDITION, DESCRIPTION) VALUES (?, ?, ?) "
                "ON CONFLICT(CONTROL_ROM_EDITION) DO UPDATE SET "
                "TERMINAL_TYPE=excluded.TERMINAL_TYPE, DESCRIPTION=excluded.DESCRIPTION"
            )
        else:
            query = (
                "INSERT INTO TERMTYP "
                "(TERMINAL_TYPE, CONTROL_ROM_EDITION, DESCRIPTION) VALUES (%s, %s, %s) "
                "ON DUPLICATE KEY UPDATE TERMINAL_TYPE=VALUES(TERMINAL_TYPE), "
                "DESCRIPTION=VALUES(DESCRIPTION)"
            )
        with csv_path.open(newline="", encoding="utf-8-sig") as source:
            rows = list(csv.DictReader(source))
        if not rows:
            return
        for row in rows:
            values = (
                int(row.get("TERMINAL_TYPE", "0") or "0"),
                row.get("CONTROL_ROM_EDITION", ""),
                row.get("DESCRIPTION", ""),
            )
            self._execute(query, values).close()
        self.connection.commit()

    def save_table(self, table_id: int, version_timestamp: int, data: bytes) -> None:
        if not 0 <= table_id <= 255:
            raise ValueError("table ID must be in the range 0..255")
        if self.dialect == "sqlite":
            sql = (
                "INSERT INTO TERMDAT (TABLE_ID, VERSION_TIMESTAMP, DATA_LENGTH, TABLE_DATA) "
                "VALUES (?, ?, ?, ?) ON CONFLICT(TABLE_ID, VERSION_TIMESTAMP) DO UPDATE SET "
                "DATA_LENGTH=excluded.DATA_LENGTH, TABLE_DATA=excluded.TABLE_DATA"
            )
            params = (table_id, version_timestamp, len(data), data)
        else:
            sql = (
                "INSERT INTO TERMDAT (TABLE_ID, VERSION_TIMESTAMP, DATA_LENGTH, TABLE_DATA) "
                "VALUES (%s, %s, %s, %s) ON DUPLICATE KEY UPDATE "
                "DATA_LENGTH=VALUES(DATA_LENGTH), TABLE_DATA=VALUES(TABLE_DATA)"
            )
            params = (table_id, version_timestamp, len(data), data)
        self._execute(sql, params).close()
        self.connection.commit()

    def load_table(self, table_id: int, version_timestamp: int) -> bytes | None:
        placeholder = "?" if self.dialect == "sqlite" else "%s"
        cursor = self._execute(
            f"SELECT TABLE_DATA FROM TERMDAT WHERE TABLE_ID={placeholder} "
            f"AND VERSION_TIMESTAMP={placeholder}",
            (table_id, version_timestamp),
        )
        row = cursor.fetchone()
        cursor.close()
        if row is None:
            return None
        return bytes(row[0])

    def terminal_type(self, control_rom_edition: str) -> int | None:
        placeholder = "?" if self.dialect == "sqlite" else "%s"
        cursor = self._execute(
            f"SELECT TERMINAL_TYPE FROM TERMTYP WHERE CONTROL_ROM_EDITION={placeholder}",
            (control_rom_edition[:7],),
        )
        row = cursor.fetchone()
        cursor.close()
        return None if row is None else int(row[0])

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> "Database":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


def database_url_from_env() -> str:
    """Return the configured database URL, defaulting to the legacy file."""
    return os.environ.get("MM_MANAGER_DATABASE_URL", "sqlite:///mm_manager.db")
