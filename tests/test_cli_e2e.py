import os
import sqlite3
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from mm_manager.protocol import encode_packet


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


class CommandLineEndToEndTests(unittest.TestCase):
    def test_dialog_log_to_pcap_and_sqlite_initialization(self):
        terminal_payload = bytes.fromhex("1234567890") + b"\x24"
        frame = encode_packet(terminal_payload)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dialog = root / "session.dlog"
            capture = root / "session.pcap"
            database = root / "manager.db"
            dialog.write_text(
                "".join(f"UART: RX: {byte:02X}\n" for byte in frame),
                encoding="ascii",
            )
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "mm_manager.manager",
                    "-q",
                    "-f",
                    str(dialog),
                    "-p",
                    str(capture),
                    "--database-url",
                    f"sqlite:///{database}",
                ],
                cwd=REPOSITORY_ROOT,
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            capture_data = capture.read_bytes()
            self.assertEqual(struct.unpack("<IHHIIII", capture_data[:24])[-1], 147)
            record_seconds, record_microseconds, incl_len, orig_len = struct.unpack(
                "<IIII", capture_data[24:40]
            )
            self.assertGreaterEqual(record_seconds, 0)
            self.assertGreaterEqual(record_microseconds, 0)
            self.assertEqual(incl_len, len(frame))
            self.assertEqual(orig_len, len(frame))
            self.assertEqual(capture_data[40:], frame)

            with sqlite3.connect(database) as connection:
                tables = {
                    row[0]
                    for row in connection.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    )
                }
                self.assertTrue({"TERMDAT", "TERMTYP"}.issubset(tables))
                self.assertGreater(
                    connection.execute("SELECT COUNT(*) FROM TERMTYP").fetchone()[0],
                    0,
                )


if __name__ == "__main__":
    unittest.main()
