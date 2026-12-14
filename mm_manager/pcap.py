"""Writer for the USER0 packet captures produced by mm_manager."""

from __future__ import annotations

import struct
import time
from pathlib import Path
from typing import BinaryIO

LINKTYPE_USER0 = 147


class PcapWriter:
    def __init__(self, path: str | Path) -> None:
        self._file: BinaryIO = open(path, "wb")
        self._file.write(struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, 1024, LINKTYPE_USER0))

    def write(self, packet: bytes, *, transmit: bool = False, timestamp: float | None = None) -> None:
        timestamp = time.time() if timestamp is None else timestamp
        seconds = int(timestamp)
        microseconds = int((timestamp - seconds) * 1_000_000)
        frame = bytes((packet[0] | (0x80 if transmit else 0),)) + packet[1:]
        self._file.write(struct.pack("<IIII", seconds, microseconds, len(frame), len(frame)))
        self._file.write(frame)

    def close(self) -> None:
        self._file.close()

    def __enter__(self) -> "PcapWriter":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
