import unittest
import tempfile
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mm_manager.dlog2pcap import convert
from mm_manager.pcap import LINKTYPE_USER0
from mm_manager.protocol import (
    FLAG_ACK,
    PacketDecoder,
    PacketError,
    crc16,
    decode_packet,
    encode_packet,
)


class ProtocolTests(unittest.TestCase):
    def test_crc_matches_modbus_polynomial(self):
        self.assertEqual(crc16(b"123456789"), 0xBB3D)

    def test_packet_round_trip_including_empty_ack(self):
        for payload, flags in ((b"hello", 2), (b"", FLAG_ACK | 3)):
            with self.subTest(payload=payload, flags=flags):
                frame = encode_packet(payload, flags)
                self.assertEqual(decode_packet(frame).payload, payload)
                self.assertEqual(decode_packet(frame).flags, flags)

    def test_incremental_decoder_resynchronizes_after_noise(self):
        decoder = PacketDecoder()
        frame = encode_packet(b"terminal data")
        self.assertEqual(decoder.feed(b"noise" + frame[:4]), [])
        self.assertEqual(decoder.feed(frame[4:])[0].payload, b"terminal data")

    def test_decode_rejects_bad_crc(self):
        frame = bytearray(encode_packet(b"bad"))
        frame[-2] ^= 0x01
        with self.assertRaises(PacketError):
            decode_packet(bytes(frame))

    def test_dialog_conversion_emits_user0_capture(self):
        frame = encode_packet(b"\x12\x34")
        with tempfile.TemporaryDirectory() as directory:
            dialog = Path(directory) / "session.dlog"
            capture = Path(directory) / "session.pcap"
            dialog.write_text(
                "".join(f"UART: RX: {byte:02X}\n" for byte in frame),
                encoding="ascii",
            )
            self.assertEqual(convert(str(dialog), str(capture)), 1)
            data = capture.read_bytes()
            header = struct.unpack("<IHHIIII", data[:24])
            self.assertEqual(header[-1], LINKTYPE_USER0)
            self.assertEqual(data[40:], frame)


if __name__ == "__main__":
    unittest.main()
