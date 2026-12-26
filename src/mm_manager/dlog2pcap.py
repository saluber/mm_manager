"""Convert an mm_manager UART transcript to a USER0 pcap."""

from __future__ import annotations

import argparse
import re
import sys

from .pcap import PcapWriter
from .paths import ensure_distinct_paths
from .protocol import PacketDecoder, encode_packet

RECORD = re.compile(
    r"(?:(?P<start>\d+)-(?P<stop>\d+)\s+)?UART:\s+(?P<direction>[RT])X:\s+(?P<byte>[0-9a-fA-F]{2})"
)


def convert(source: str, destination: str) -> int:
    ensure_distinct_paths(source, (destination,))
    decoders = {"R": PacketDecoder(), "T": PacketDecoder()}
    count = 0
    with open(source, encoding="utf-8", errors="replace") as stream, PcapWriter(destination) as pcap:
        for line_number, line in enumerate(stream, 1):
            if "UART:" not in line:
                continue
            match = RECORD.search(line)
            if match is None:
                raise ValueError(f"invalid UART record on line {line_number}")
            direction = match.group("direction")
            packets = decoders[direction].feed(bytes((int(match.group("byte"), 16),)))
            for packet in packets:
                frame = encode_packet(packet.payload, packet.flags)
                timestamp = None
                if match.group("stop") is not None:
                    ticks = int(match.group("stop"))
                    timestamp = ticks // 20_000 + (ticks % 20_000) / 1_000_000
                pcap.write(frame, transmit=direction == "T", timestamp=timestamp)
                count += 1
    return count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dialog", help="input .dlog file")
    parser.add_argument("pcap", help="output .pcap file")
    args = parser.parse_args()
    try:
        count = convert(args.dialog, args.pcap)
    except (OSError, ValueError) as exc:
        print(f"mm-dlog2pcap: {exc}", file=sys.stderr)
        return 1
    print(f"Processed {count} packets")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
