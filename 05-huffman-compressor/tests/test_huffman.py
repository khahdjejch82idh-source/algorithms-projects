"""Unit tests for the Huffman compressor."""

import io
import os
import random
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from huffman.cli import main
from huffman.core import (
    MAGIC,
    BitReader,
    BitWriter,
    analyse,
    build_codes,
    build_frequencies,
    build_tree,
    code_table_text,
    decode,
    deserialize_tree,
    encode,
    entropy,
    serialize_tree,
    tree_depth,
)


class BitStreamTests(unittest.TestCase):
    def test_writer_and_reader_agree(self):
        writer = BitWriter()
        writer.write(0b101, 3)
        writer.write(0b11110000, 8)
        writer.write_bit(1)
        payload = writer.finish()
        reader = BitReader(payload)
        self.assertEqual(reader.read(3), 0b101)
        self.assertEqual(reader.read(8), 0b11110000)
        self.assertEqual(reader.read_bit(), 1)

    def test_reader_reports_the_end_of_the_stream(self):
        reader = BitReader(b"\xff")
        reader.read(8)
        with self.assertRaises(ValueError):
            reader.read_bit()

    def test_partial_byte_is_padded_not_lost(self):
        writer = BitWriter()
        writer.write(0b1, 1)
        self.assertEqual(writer.finish(), b"\x80")


class FrequencyTests(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(build_frequencies(b"aab"), {ord("a"): 2, ord("b"): 1})

    def test_empty_input(self):
        self.assertEqual(build_frequencies(b""), {})

    def test_entropy_of_a_coin_flip_is_one_bit(self):
        self.assertAlmostEqual(entropy({0: 50, 1: 50}), 1.0)

    def test_entropy_of_a_single_symbol_is_zero(self):
        self.assertEqual(entropy({7: 1234}), 0.0)


class TreeTests(unittest.TestCase):
    def test_known_optimal_code_lengths(self):
        # The textbook example: a:5 b:2 c:1 d:1 gives lengths 1, 2, 3, 3.
        frequencies = {ord("a"): 5, ord("b"): 2, ord("c"): 1, ord("d"): 1}
        codes = build_codes(build_tree(frequencies))
        lengths = {symbol: len(code) for symbol, code in codes.items()}
        self.assertEqual(lengths[ord("a")], 1)
        self.assertEqual(lengths[ord("b")], 2)
        self.assertEqual(lengths[ord("c")], 3)
        self.assertEqual(lengths[ord("d")], 3)

    def test_codes_are_prefix_free(self):
        data = b"the quick brown fox jumps over the lazy dog" * 4
        codes = build_codes(build_tree(build_frequencies(data)))
        words = list(codes.values())
        for i, first in enumerate(words):
            for j, second in enumerate(words):
                if i != j:
                    self.assertFalse(
                        second.startswith(first),
                        f"{first!r} is a prefix of {second!r}",
                    )

    def test_every_symbol_is_covered_exactly_once(self):
        data = bytes(range(200))
        frequencies = build_frequencies(data)
        codes = build_codes(build_tree(frequencies))
        self.assertEqual(set(codes), set(frequencies))

    def test_single_symbol_tree_gives_a_one_bit_code(self):
        codes = build_codes(build_tree({ord("x"): 9}))
        self.assertEqual(codes, {ord("x"): "0"})

    def test_empty_frequency_table_gives_no_tree(self):
        self.assertIsNone(build_tree({}))
        self.assertEqual(build_codes(None), {})

    def test_tree_building_is_deterministic(self):
        frequencies = {i: (i * 7) % 5 + 1 for i in range(1, 40)}
        first = serialize_tree(build_tree(frequencies))
        second = serialize_tree(build_tree(dict(reversed(list(frequencies.items())))))
        self.assertEqual(first, second)

    def test_tree_serialisation_round_trip(self):
        root = build_tree(build_frequencies(b"abracadabra abracadabra"))
        restored = deserialize_tree(serialize_tree(root))
        self.assertEqual(build_codes(restored), build_codes(root))

    def test_tree_depth_of_a_single_leaf_is_zero(self):
        self.assertEqual(tree_depth(build_tree({ord("q"): 3})), 0)
        self.assertEqual(tree_depth(None), -1)

    def test_non_positive_frequency_is_rejected(self):
        with self.assertRaises(ValueError):
            build_tree({1: 0})


class RoundTripTests(unittest.TestCase):
    def assert_round_trip(self, data):
        blob = encode(data)
        self.assertEqual(decode(blob), data)
        return blob

    def test_empty_file(self):
        blob = self.assert_round_trip(b"")
        self.assertTrue(blob.startswith(MAGIC))
        self.assertEqual(len(blob), 16)  # magic + length + tree length, no payload

    def test_single_symbol_file(self):
        data = b"z" * 1000
        blob = self.assert_round_trip(data)
        # One bit per byte, so the payload is 125 bytes plus a small header.
        self.assertEqual(len(blob), 16 + len(serialize_tree(build_tree({ord("z"): 1000}))) + 125)
        self.assertLess(len(blob), len(data))

    def test_two_symbol_file(self):
        self.assert_round_trip(b"ab" * 500)

    def test_english_text(self):
        text = (b"the quick brown fox jumps over the lazy dog. " * 20)
        self.assert_round_trip(text)

    def test_every_byte_value(self):
        self.assert_round_trip(bytes(range(256)))

    def test_all_byte_values_with_skewed_frequencies(self):
        data = bytes(range(256)) + b"\x00" * 4000
        self.assert_round_trip(data)

    def test_random_binary_payloads(self):
        rng = random.Random(1234)
        for size in (1, 2, 3, 17, 255, 1024):
            data = bytes(rng.randrange(256) for _ in range(size))
            self.assert_round_trip(data)

    def test_text_with_a_highly_skewed_distribution_compresses(self):
        data = b"a" * 5000 + b"b" * 100 + b"c"
        blob = encode(data)
        self.assertLess(len(blob), len(data) // 5)

    def test_uniform_bytes_do_not_compress(self):
        data = bytes(range(256)) * 4
        stats = analyse(data)
        self.assertGreaterEqual(stats["ratio_vs_fixed"], 1.0)

    def test_analysis_reports_a_byte_exact_round_trip(self):
        stats = analyse(b"banana banana banana")
        self.assertTrue(stats["roundtrip_ok"])
        self.assertLess(stats["ratio_vs_fixed"], 1.0)
        self.assertLessEqual(stats["average_code_length"], 8.0)
        self.assertGreaterEqual(stats["average_code_length"], stats["entropy_bits_per_symbol"] - 1e-9)


class ContainerTests(unittest.TestCase):
    def test_bad_magic_is_rejected(self):
        with self.assertRaises(ValueError) as caught:
            decode(b"XXXX" + b"\x00" * 12)
        self.assertIn("bad magic", str(caught.exception))

    def test_truncated_header_is_rejected(self):
        with self.assertRaises(ValueError):
            decode(b"HUF")

    def test_truncated_tree_is_rejected(self):
        blob = encode(b"hello hello hello")
        with self.assertRaises(ValueError):
            decode(blob[:18])

    def test_truncated_payload_is_reported(self):
        blob = encode(b"hello hello hello hello")
        with self.assertRaises(ValueError):
            decode(blob[:-2])

    def test_code_table_text_lists_symbols(self):
        text = code_table_text(build_frequencies(b"aaabbc"))
        self.assertIn("'a'", text)
        self.assertIn("code", text)


class CliTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.mkdtemp()
        self.source = os.path.join(self.directory, "sample.txt")
        with open(self.source, "wb") as handle:
            handle.write(b"huffman coding is a classic greedy algorithm. " * 30)
        self.archive = os.path.join(self.directory, "sample.huf")
        self.restored = os.path.join(self.directory, "sample.out")

    def run_cli(self, argv):
        buffer = io.StringIO()
        with redirect_stdout(buffer), redirect_stderr(io.StringIO()):
            code = main(argv)
        return code, buffer.getvalue()

    def test_compress_then_decompress_is_byte_exact(self):
        code, output = self.run_cli(["compress", self.source, "-o", self.archive])
        self.assertEqual(code, 0)
        self.assertIn("compressed", output)
        code, _ = self.run_cli(["decompress", self.archive, "-o", self.restored])
        self.assertEqual(code, 0)
        with open(self.source, "rb") as handle:
            original = handle.read()
        with open(self.restored, "rb") as handle:
            self.assertEqual(handle.read(), original)

    def test_verify_reports_a_round_trip(self):
        code, output = self.run_cli(["verify", self.source])
        self.assertEqual(code, 0)
        self.assertIn("byte-exact", output)

    def test_table_prints_rows_and_respects_the_limit(self):
        code, output = self.run_cli(["table", self.source, "--limit", "3"])
        self.assertEqual(code, 0)
        self.assertIn("symbol", output)
        self.assertLessEqual(len(output.strip().splitlines()), 5)

    def test_decompress_rejects_a_non_archive(self):
        code, _ = self.run_cli(["decompress", self.source, "-o", self.restored])
        self.assertEqual(code, 1)

    def test_missing_file_is_reported(self):
        error = io.StringIO()
        with redirect_stderr(error):
            code = main(["verify", os.path.join(self.directory, "nope.bin")])
        self.assertEqual(code, 2)
        self.assertIn("error", error.getvalue())

    def test_empty_file_round_trips_through_the_cli(self):
        empty = os.path.join(self.directory, "empty.bin")
        open(empty, "wb").close()
        archive = os.path.join(self.directory, "empty.huf")
        out = os.path.join(self.directory, "empty.out")
        self.assertEqual(self.run_cli(["compress", empty, "-o", archive])[0], 0)
        self.assertEqual(self.run_cli(["decompress", archive, "-o", out])[0], 0)
        self.assertEqual(os.path.getsize(out), 0)


if __name__ == "__main__":
    unittest.main()
