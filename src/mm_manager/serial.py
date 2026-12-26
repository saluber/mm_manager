"""Serial and legacy dialog-log byte streams."""

from __future__ import annotations

import re
import time
from collections.abc import Iterator

LOG_BYTE = re.compile(r"(?:\d+-\d+\s+)?UART:\s+([RT])X:\s+([0-9a-fA-F]{2})")


def dialog_bytes(path: str) -> Iterator[tuple[str, int]]:
    """Yield terminal-perspective RX/TX bytes from a .dlog transcript."""
    with open(path, encoding="utf-8", errors="replace") as source:
        for line_number, line in enumerate(source, 1):
            match = LOG_BYTE.search(line)
            if match is None:
                if "UART:" in line:
                    raise ValueError(f"invalid UART record on line {line_number}")
                continue
            yield match.group(1), int(match.group(2), 16)


class SerialPort:
    """Thin optional pySerial wrapper with the modem's 8-N-1 flow control."""

    def __init__(self, device: str, baudrate: int, timeout: float = 1.0) -> None:
        try:
            import serial  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError(
                "Serial modem support requires pyserial; install the 'serial' extra "
                "(pip install .[serial])"
            ) from exc
        self._port = serial.Serial(
            device,
            baudrate=baudrate,
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
            timeout=timeout,
            rtscts=True,
            dsrdtr=False,
        )

    def read(self, size: int = 1) -> bytes:
        return self._port.read(size)

    def write(self, data: bytes) -> int:
        return self._port.write(data)

    def flush(self) -> None:
        self._port.flush()

    def close(self) -> None:
        self._port.close()

    def set_dtr(self, value: bool) -> None:
        self._port.dtr = value

    def __enter__(self) -> "SerialPort":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


def modem_response(port: SerialPort, timeout: float = 5.0) -> str:
    end = time.monotonic() + timeout
    response = bytearray()
    while time.monotonic() < end:
        byte = port.read(1)
        if not byte:
            continue
        response.extend(byte)
        text = response.decode("ascii", errors="ignore").upper()
        for token in ("NO CARRIER", "CONNECT", "RING", "ERROR", "OK"):
            if token in text:
                return token
    return ""
