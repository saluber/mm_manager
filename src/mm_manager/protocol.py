"""Low-level framing for the Millennium terminal protocol."""

from __future__ import annotations

from dataclasses import dataclass

START_BYTE = 0x02
STOP_BYTE = 0x03
FLAG_DISCONNECT = 1 << 5
FLAG_STATUS = 1 << 4
FLAG_ACK = 1 << 3
FLAG_RETRY = 1 << 2
FLAG_SEQUENCE = 0x03
MAX_PAYLOAD = 255 - 5


class PacketError(ValueError):
    """Raised when a packet is malformed or has an invalid checksum."""


def crc16(data: bytes, crc: int = 0) -> int:
    """Calculate the protocol's CRC-16 (polynomial 0xA001)."""
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0xA001 if crc & 1 else 0)
    return crc


@dataclass(frozen=True)
class Packet:
    flags: int
    payload: bytes

    @property
    def sequence(self) -> int:
        return self.flags & FLAG_SEQUENCE


def encode_packet(payload: bytes = b"", flags: int = 0) -> bytes:
    """Frame a payload; ``flags`` is used directly for ACK/NACK packets."""
    if len(payload) > MAX_PAYLOAD:
        raise ValueError(f"payload exceeds {MAX_PAYLOAD} bytes")
    header = bytes((START_BYTE, flags & 0xFF, len(payload) + 5))
    checksum = crc16(header + payload)
    return header + payload + checksum.to_bytes(2, "little") + bytes((STOP_BYTE,))


def decode_packet(frame: bytes) -> Packet:
    """Validate and decode one complete protocol frame."""
    if len(frame) < 6 or frame[0] != START_BYTE:
        raise PacketError("invalid packet start or truncated frame")
    if frame[-1] != STOP_BYTE:
        raise PacketError("invalid packet terminator")
    if frame[2] != len(frame) - 1:
        raise PacketError("packet length does not match frame")
    payload = frame[3:-3]
    received_crc = int.from_bytes(frame[-3:-1], "little")
    if received_crc != crc16(frame[:3] + payload):
        raise PacketError("packet CRC mismatch")
    return Packet(frame[1], payload)


class PacketDecoder:
    """Incrementally extracts frames from a byte stream."""

    def __init__(self) -> None:
        self._buffer = bytearray()

    def feed(self, data: bytes) -> list[Packet]:
        self._buffer.extend(data)
        packets: list[Packet] = []
        while True:
            try:
                start = self._buffer.index(START_BYTE)
            except ValueError:
                self._buffer.clear()
                break
            if start:
                del self._buffer[:start]
            if len(self._buffer) < 3:
                break
            frame_length = self._buffer[2] + 1
            if frame_length < 6:
                del self._buffer[0]
                continue
            if len(self._buffer) < frame_length:
                break
            frame = bytes(self._buffer[:frame_length])
            del self._buffer[:frame_length]
            try:
                packets.append(decode_packet(frame))
            except PacketError:
                # Resynchronize at the next start byte rather than losing all
                # subsequent packets from this read.
                self._buffer[:0] = frame[1:]
        return packets
