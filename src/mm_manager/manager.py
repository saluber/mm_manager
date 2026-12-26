"""Command-line entry point for the Python Millennium Manager."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from .database import Database, DatabaseError, database_url_from_env
from .paths import ensure_distinct_paths
from .pcap import PcapWriter
from .protocol import PacketDecoder, encode_packet
from .serial import dialog_bytes

LOG = logging.getLogger("mm_manager")


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="mm_manager",
        description="Inspect Millennium dialog logs (live management is not ported yet).",
        epilog="Database URL: sqlite:///mm_manager.db or mysql://USER:PASSWORD@HOST/DB",
    )
    parser.add_argument("-f", required=True, metavar="DEVICE_OR_DLOG", help="modem device or dialog log")
    parser.add_argument("-m", action="store_true", help="live modem mode (not ported yet)")
    parser.add_argument("-b", type=int, default=19200, metavar="BAUD", help="modem baud rate")
    parser.add_argument("-i", default="ATE=1 S0=1 S7=3 &D2 +MS=B212", metavar="STRING", help="modem init string")
    parser.add_argument("-l", metavar="LOGFILE", help="write the processed dialog bytes")
    parser.add_argument("-p", metavar="PCAPFILE", help="save packets in a USER0 pcap file")
    parser.add_argument("-n", action="append", default=[], metavar="NCC", help="NCC phone number (up to twice)")
    parser.add_argument("-a", default="2727378", metavar="ACCESS_CODE", help="7-digit craft access code")
    parser.add_argument("-k", default="4012888888", metavar="KEY_CODE", help="10-digit key card number")
    parser.add_argument("-d", default="tables/default", metavar="TABLE_DIR", help="default table directory")
    parser.add_argument("-t", default="tables", metavar="TABLE_DIR", help="terminal-specific table directory")
    parser.add_argument("-c", action="store_true", help="always download the complete table set")
    parser.add_argument("-q", action="store_true", help="suppress the sign-on banner")
    parser.add_argument("-v", action="count", default=0, help="increase verbosity")
    parser.add_argument("--database-url", default=database_url_from_env(), metavar="URL",
                        help="database URL (or set MM_MANAGER_DATABASE_URL)")
    return parser.parse_args()


def _validate(args: argparse.Namespace) -> None:
    if args.b < 1200:
        raise ValueError("baud rate must be 1200 bps or faster")
    if len(args.n) > 2:
        raise ValueError("-n may only be specified twice")
    if args.m:
        raise ValueError(
            "live modem sessions and provisioning are not ported yet; use the C mm_manager"
        )
    if len(args.a) != 7 or not args.a.isdigit():
        raise ValueError("-a takes a 7-digit access code")
    if len(args.k) != 10 or not args.k.isdigit():
        raise ValueError("-k takes a 10-digit key code")
    if any(not (1 <= len(number) <= 15 and number.isdigit()) for number in args.n):
        raise ValueError("-n takes a 1- to 15-digit NCC number")


def _log_packet(stream: object, direction: str, raw: bytes) -> None:
    if stream is None:
        return
    for byte in raw:
        stream.write(f"UART: {direction}X: {byte:02X}\n")
    stream.flush()


def _playback(args: argparse.Namespace, database: Database, log_stream: object, pcap: PcapWriter | None) -> int:
    decoder = PacketDecoder()
    for direction, value in dialog_bytes(args.f):
        if log_stream is not None:
            _log_packet(log_stream, direction, bytes((value,)))
        if direction != "R":
            continue
        for packet in decoder.feed(bytes((value,))):
            raw = encode_packet(packet.payload, packet.flags)
            if pcap is not None:
                pcap.write(raw, transmit=False)
            if args.v:
                LOG.info("RX flags=0x%02x payload=%s", packet.flags, packet.payload.hex(" "))
    return 0


def main() -> int:
    args = _arguments()
    logging.basicConfig(
        level=logging.DEBUG if args.v > 1 else logging.INFO if args.v else logging.WARNING,
        format="%(message)s",
    )
    try:
        _validate(args)
        if not Path(args.f).is_file() and not args.m:
            raise ValueError(f"dialog log does not exist: {args.f}")
        ensure_distinct_paths(args.f, (args.l, args.p))
        if not args.q:
            print(f"mm_manager Python {__import__('mm_manager').__version__}")
        print(f"Default Table directory: {args.d}")
        print(f"Terminal-specific Table directory: {args.t}/<terminal_id>")
        database = Database(args.database_url)
    except (ValueError, DatabaseError) as exc:
        print(f"mm_manager: {exc}", file=sys.stderr)
        return 2

    log_stream = open(args.l, "w", encoding="ascii") if args.l else None
    pcap = PcapWriter(args.p) if args.p else None
    try:
        return _playback(args, database, log_stream, pcap)
    except (OSError, RuntimeError, ValueError, DatabaseError) as exc:
        print(f"mm_manager: {exc}", file=sys.stderr)
        return 1
    finally:
        database.close()
        if log_stream is not None:
            log_stream.close()
        if pcap is not None:
            pcap.close()


if __name__ == "__main__":
    raise SystemExit(main())
