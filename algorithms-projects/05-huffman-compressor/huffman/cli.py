"""Command line front end for the Huffman compressor.

    python3 -m huffman.cli compress data/sample.txt -o /tmp/sample.huf
    python3 -m huffman.cli decompress /tmp/sample.huf -o /tmp/back.txt
    python3 -m huffman.cli table data/sample.txt --limit 12
    python3 -m huffman.cli verify data/sample.txt
"""

from __future__ import annotations

import argparse
import os
import sys

from .core import analyse, build_frequencies, code_table_text, decode, encode


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="huffman",
        description="Compress and decompress files with Huffman coding.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    compress = subparsers.add_parser("compress", help="compress a file")
    compress.add_argument("input")
    compress.add_argument("-o", "--output", help="output path (default: <input>.huf)")

    decompress = subparsers.add_parser("decompress", help="decompress a .huf file")
    decompress.add_argument("input")
    decompress.add_argument("-o", "--output", help="output path (default: strip .huf)")

    table = subparsers.add_parser("table", help="print the code table for a file")
    table.add_argument("input")
    table.add_argument("--limit", type=int, default=20, help="rows to show (default: 20)")

    verify = subparsers.add_parser(
        "verify", help="compress, decompress and check the round trip"
    )
    verify.add_argument("input")

    return parser


def _read(path: str) -> bytes:
    with open(path, "rb") as handle:
        return handle.read()


def _write(path: str, payload: bytes) -> None:
    with open(path, "wb") as handle:
        handle.write(payload)


def command_compress(args) -> int:
    data = _read(args.input)
    blob = encode(data)
    output = args.output or args.input + ".huf"
    _write(output, blob)
    stats = analyse(data)
    ratio = stats["container_ratio"] if data else 0.0
    print(f"compressed {len(data)} bytes -> {len(blob)} bytes ({ratio:.3f} of the original)")
    print(f"wrote {output}")
    return 0


def command_decompress(args) -> int:
    blob = _read(args.input)
    try:
        data = decode(blob)
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    output = args.output or (
        args.input[: -len(".huf")] if args.input.endswith(".huf") else args.input + ".out"
    )
    _write(output, data)
    print(f"decompressed {len(blob)} bytes -> {len(data)} bytes")
    print(f"wrote {output}")
    return 0


def command_table(args) -> int:
    data = _read(args.input)
    frequencies = build_frequencies(data)
    if not frequencies:
        print("the file is empty: there is no code table")
        return 0
    lines = code_table_text(frequencies).splitlines()
    print("\n".join(lines[: args.limit + 1]))
    if len(lines) > args.limit + 1:
        print(f"... {len(lines) - args.limit - 1} more symbols")
    return 0


def command_verify(args) -> int:
    data = _read(args.input)
    stats = analyse(data)
    blob = encode(data)
    ok = decode(blob) == data
    print(f"file            : {args.input}")
    print(f"size            : {stats['size_bytes']} bytes")
    print(f"distinct symbols: {stats['distinct_symbols']}")
    print(f"entropy         : {stats['entropy_bits_per_symbol']} bits/symbol")
    print(f"average code    : {stats['average_code_length']} bits/symbol")
    print(f"tree depth      : {stats['tree_depth']}")
    print(f"fixed 8-bit     : {stats['fixed_8bit_bits'] // 8} bytes")
    print(f"huffman payload : {stats['payload_bytes']} bytes "
          f"({stats['ratio_vs_fixed']:.3f} of the original)")
    print(f"with container  : {stats['container_bytes']} bytes "
          f"({stats['container_ratio']:.3f} of the original)")
    print(f"round trip      : {'byte-exact' if ok else 'MISMATCH'}")
    return 0 if ok else 1


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    handlers = {
        "compress": command_compress,
        "decompress": command_decompress,
        "table": command_table,
        "verify": command_verify,
    }
    try:
        return handlers[args.command](args)
    except OSError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
