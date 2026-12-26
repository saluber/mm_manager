import os
import sqlite3
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT / "src"))

from mm_manager.dlog2pcap import convert
from mm_manager.protocol import encode_packet
from mm_manager.serial import dialog_bytes


class CommandLineEndToEndTests(unittest.TestCase):
    def test_manager_rejects_output_alias_to_input_before_truncating(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dialog = root / "session.dlog"
            original = b"UART: RX: 02\n"
            dialog.write_bytes(original)
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "mm_manager.manager",
                    "-q",
                    "-f",
                    str(dialog),
                    "-p",
                    str(dialog),
                    "--database-url",
                    f"sqlite:///{root / 'manager.db'}",
                ],
                cwd=REPOSITORY_ROOT,
                env={
                    **os.environ,
                    "PYTHONDONTWRITEBYTECODE": "1",
                    "PYTHONPATH": str(REPOSITORY_ROOT / "src"),
                },
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 2)
            self.assertIn("aliases input", result.stderr)
            self.assertEqual(dialog.read_bytes(), original)
            self.assertFalse((root / "manager.db").exists())

    def test_dialog_log_to_pcap_and_sqlite_initialization(self):
        terminal_payload = bytes.fromhex("1234567890") + b"\x24"
        rx_frame = encode_packet(terminal_payload)
        tx_frame = encode_packet(terminal_payload + b"\x25", flags=1)
        transcript = [
            *(("R", byte) for byte in rx_frame),
            *(("T", byte) for byte in tx_frame),
        ]

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dialog = root / "session.dlog"
            capture = root / "session.pcap"
            database = root / "manager.db"
            dialog.write_text(
                "".join(f"UART: {direction}X: {byte:02X}\n" for direction, byte in transcript),
                encoding="ascii",
            )
            replay = root / "replay.dlog"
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
                    "-l",
                    str(replay),
                    "--database-url",
                    f"sqlite:///{database}",
                ],
                cwd=REPOSITORY_ROOT,
                env={
                    **os.environ,
                    "PYTHONDONTWRITEBYTECODE": "1",
                    "PYTHONPATH": str(REPOSITORY_ROOT / "src"),
                },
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
            self.assertEqual(incl_len, len(rx_frame))
            self.assertEqual(orig_len, len(rx_frame))
            self.assertEqual(capture_data[40:], rx_frame)
            self.assertEqual(list(dialog_bytes(str(replay))), transcript)

            replay_capture = root / "replay.pcap"
            self.assertEqual(convert(str(replay), str(replay_capture)), 2)
            replay_data = replay_capture.read_bytes()
            rx_length = struct.unpack("<I", replay_data[32:36])[0]
            second_header_offset = 24 + 16 + rx_length
            self.assertEqual(replay_data[40:40 + rx_length], rx_frame)
            self.assertEqual(replay_data[second_header_offset + 16] & 0x80, 0x80)
            self.assertEqual(
                replay_data[second_header_offset + 16:],
                bytes((tx_frame[0] | 0x80,)) + tx_frame[1:],
            )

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
