import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mm_manager.dlog2pcap import convert
from mm_manager.paths import ensure_distinct_paths


class PathCollisionTests(unittest.TestCase):
    def test_converter_rejects_identical_input_and_output_without_truncation(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "session.dlog"
            source.write_bytes(b"UART: RX: 02\n")
            original = source.read_bytes()

            with self.assertRaisesRegex(ValueError, "aliases input"):
                convert(str(source), str(source))

            self.assertEqual(source.read_bytes(), original)

    def test_converter_rejects_symlink_output_alias_without_truncation(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "session.dlog"
            alias = Path(directory) / "alias.dlog"
            source.write_bytes(b"UART: RX: 02\n")
            alias.symlink_to(source)
            original = source.read_bytes()

            with self.assertRaisesRegex(ValueError, "aliases input"):
                convert(str(source), str(alias))

            self.assertEqual(source.read_bytes(), original)

    @unittest.skipUnless(hasattr(os, "link"), "hard links are unavailable")
    def test_converter_rejects_hard_link_output_alias(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "session.dlog"
            alias = Path(directory) / "alias.dlog"
            source.write_bytes(b"UART: RX: 02\n")
            os.link(source, alias)
            with self.assertRaisesRegex(ValueError, "aliases input"):
                convert(str(source), str(alias))

    def test_distinct_outputs_must_not_alias(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.dlog"
            output = root / "output"
            source.write_bytes(b"source")

            with self.assertRaisesRegex(ValueError, "alias each other"):
                ensure_distinct_paths(source, (output, root / "." / "output"))

    def test_distinct_outputs_must_not_be_hard_links(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.dlog"
            output = root / "output"
            alias = root / "alias"
            source.write_bytes(b"source")
            output.write_bytes(b"output")
            os.link(output, alias)

            with self.assertRaisesRegex(ValueError, "alias each other"):
                ensure_distinct_paths(source, (output, alias))


if __name__ == "__main__":
    unittest.main()
