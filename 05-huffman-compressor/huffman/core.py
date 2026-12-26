"""A Huffman compressor for bytes, written against the standard library only.

The module is deliberately explicit about the three stages of Huffman coding:

1. **Count** symbol frequencies (:func:`build_frequencies`).
2. **Build** the tree by repeatedly merging the two lightest nodes
   (:func:`build_tree`) and read the code table off it (:func:`build_codes`).
3. **Encode** to a bit stream and **decode** back (:func:`encode`,
   :func:`decode`).

Container format (``HUF1``)::

    magic       4 bytes  b"HUF1"
    length      8 bytes  original payload length, big-endian
    tree_len    4 bytes  length of the serialised tree, big-endian
    tree        tree_len bytes  pre-order bits: 0 = internal, 1 = leaf + 8 bits symbol
    payload     the remaining bytes: Huffman codes, zero-padded to a byte boundary

The tree travels with the data, so decoding needs nothing else. A single
distinct symbol gets the one-bit code ``0``; an empty input stores no tree and
no payload.
"""

from __future__ import annotations

import heapq
import math
import struct
from typing import Dict, Iterable, List, Optional, Tuple

MAGIC = b"HUF1"
HEADER = struct.Struct(">QI")  # original length, serialised tree length


class Node:
    """A node of the Huffman tree.

    ``symbol`` is ``None`` for internal nodes. ``order`` is the creation index
    and exists only so that two nodes with equal weight still compare
    deterministically inside the heap.
    """

    __slots__ = ("symbol", "weight", "left", "right", "order")

    def __init__(
        self,
        weight: int,
        symbol: Optional[int] = None,
        left: Optional["Node"] = None,
        right: Optional["Node"] = None,
        order: int = 0,
    ):
        self.weight = weight
        self.symbol = symbol
        self.left = left
        self.right = right
        self.order = order

    @property
    def is_leaf(self) -> bool:
        return self.symbol is not None

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        if self.is_leaf:
            return f"Node({self.symbol!r}, {self.weight})"
        return f"Node(*, {self.weight})"


# ----------------------------------------------------------------------
# bit level helpers
# ----------------------------------------------------------------------
class BitWriter:
    """Accumulates bits, most significant first, and pads the last byte."""

    __slots__ = ("buffer", "acc", "nbits")

    def __init__(self) -> None:
        self.buffer = bytearray()
        self.acc = 0
        self.nbits = 0

    def write(self, value: int, length: int) -> None:
        if length == 0:
            return
        self.acc = (self.acc << length) | value
        self.nbits += length
        while self.nbits >= 8:
            self.nbits -= 8
            self.buffer.append((self.acc >> self.nbits) & 0xFF)
        self.acc &= (1 << self.nbits) - 1

    def write_bit(self, bit: int) -> None:
        self.write(bit & 1, 1)

    def finish(self) -> bytes:
        if self.nbits:
            self.buffer.append((self.acc << (8 - self.nbits)) & 0xFF)
            self.acc = 0
            self.nbits = 0
        return bytes(self.buffer)


class BitReader:
    """Reads bits most significant first from a bytes object."""

    __slots__ = ("data", "position", "bit")

    def __init__(self, data: bytes) -> None:
        self.data = data
        self.position = 0
        self.bit = 0

    def read_bit(self) -> int:
        if self.position >= len(self.data):
            raise ValueError("unexpected end of bit stream")
        byte = self.data[self.position]
        value = (byte >> (7 - self.bit)) & 1
        self.bit += 1
        if self.bit == 8:
            self.bit = 0
            self.position += 1
        return value

    def read(self, length: int) -> int:
        value = 0
        for _ in range(length):
            value = (value << 1) | self.read_bit()
        return value


# ----------------------------------------------------------------------
# stage 1: frequencies
# ----------------------------------------------------------------------
def build_frequencies(data: bytes) -> Dict[int, int]:
    """Count occurrences of every byte value. Order is irrelevant to Huffman."""
    frequencies: Dict[int, int] = {}
    for symbol in data:
        frequencies[symbol] = frequencies.get(symbol, 0) + 1
    return frequencies


# ----------------------------------------------------------------------
# stage 2: tree and codes
# ----------------------------------------------------------------------
def build_tree(frequencies: Dict[int, int]) -> Optional[Node]:
    """Merge the two lightest nodes until one remains.

    Ties are broken by insertion order, so the tree for a given frequency
    table is always the same. Returns ``None`` for an empty table.
    """
    if not frequencies:
        return None
    heap: List[Tuple[int, int, Node]] = []
    counter = 0
    for symbol in sorted(frequencies):
        weight = frequencies[symbol]
        if weight <= 0:
            raise ValueError(f"symbol {symbol!r} has non-positive frequency")
        heap.append((weight, counter, Node(weight, symbol=symbol, order=counter)))
        counter += 1
    heapq.heapify(heap)

    while len(heap) > 1:
        weight_a, _, node_a = heapq.heappop(heap)
        weight_b, _, node_b = heapq.heappop(heap)
        merged = Node(
            weight_a + weight_b,
            left=node_a,
            right=node_b,
            order=counter,
        )
        counter += 1
        heapq.heappush(heap, (merged.weight, counter, merged))

    return heap[0][2]


def build_codes(root: Optional[Node]) -> Dict[int, str]:
    """Walk the tree and return ``{symbol: code string}``.

    Left edges append ``0``, right edges append ``1``. The walk is iterative so
    that a pathologically deep tree cannot hit the recursion limit. A tree with
    a single leaf gives that symbol the one-bit code ``0``.
    """
    if root is None:
        return {}
    if root.is_leaf:
        return {root.symbol: "0"}

    codes: Dict[int, str] = {}
    stack: List[Tuple[Node, str]] = [(root, "")]
    while stack:
        node, prefix = stack.pop()
        if node.is_leaf:
            codes[node.symbol] = prefix
        else:
            if node.right is not None:
                stack.append((node.right, prefix + "1"))
            if node.left is not None:
                stack.append((node.left, prefix + "0"))
    return codes


def tree_depth(root: Optional[Node]) -> int:
    """Height of the tree in edges; 0 for a single leaf, -1 for no tree."""
    if root is None:
        return -1
    depth = 0
    stack: List[Tuple[Node, int]] = [(root, 0)]
    while stack:
        node, level = stack.pop()
        depth = max(depth, level)
        if node.left is not None:
            stack.append((node.left, level + 1))
        if node.right is not None:
            stack.append((node.right, level + 1))
    return depth


# ----------------------------------------------------------------------
# tree serialisation
# ----------------------------------------------------------------------
def serialize_tree(root: Optional[Node]) -> bytes:
    """Pre-order encoding: 0 for an internal node, 1 plus eight bits for a leaf."""
    writer = BitWriter()
    if root is not None:
        stack: List[Node] = [root]
        while stack:
            node = stack.pop()
            if node.is_leaf:
                writer.write_bit(1)
                writer.write(node.symbol, 8)
            else:
                writer.write_bit(0)
                # Right first so the left subtree is written next.
                if node.right is not None:
                    stack.append(node.right)
                if node.left is not None:
                    stack.append(node.left)
    return writer.finish()


def deserialize_tree(payload: bytes) -> Optional[Node]:
    """Inverse of :func:`serialize_tree`."""
    if not payload:
        return None
    reader = BitReader(payload)

    def parse() -> Node:
        if reader.read_bit() == 1:
            return Node(0, symbol=reader.read(8))
        left = parse()
        right = parse()
        return Node(left.weight + right.weight, left=left, right=right)

    root = parse()
    _recompute_weights(root)
    return root


def _recompute_weights(node: Node) -> int:
    if node.is_leaf:
        return 0
    node.weight = _recompute_weights(node.left) + _recompute_weights(node.right) + 1
    return node.weight


# ----------------------------------------------------------------------
# stage 3: encode and decode
# ----------------------------------------------------------------------
def encode(data: bytes) -> bytes:
    """Compress ``data`` into the HUF1 container."""
    if not data:
        return MAGIC + HEADER.pack(0, 0)

    frequencies = build_frequencies(data)
    root = build_tree(frequencies)
    codes = build_codes(root)

    # Pre-compute (value, length) per symbol so the inner loop stays cheap.
    packed: Dict[int, Tuple[int, int]] = {
        symbol: (int(code, 2) if code else 0, len(code))
        for symbol, code in codes.items()
    }
    writer = BitWriter()
    for symbol in data:
        value, length = packed[symbol]
        writer.write(value, length)
    payload = writer.finish()

    tree = serialize_tree(root)
    return MAGIC + HEADER.pack(len(data), len(tree)) + tree + payload


def decode(blob: bytes) -> bytes:
    """Decompress a HUF1 container, verifying the magic and the lengths."""
    if len(blob) < len(MAGIC) + HEADER.size:
        raise ValueError("not a HUF1 container: header truncated")
    if blob[:4] != MAGIC:
        raise ValueError(f"not a HUF1 container: bad magic {blob[:4]!r}")

    original_length, tree_length = HEADER.unpack(blob[4 : 4 + HEADER.size])
    start = 4 + HEADER.size
    if len(blob) < start + tree_length:
        raise ValueError("not a HUF1 container: tree truncated")
    tree_bytes = blob[start : start + tree_length]
    payload = blob[start + tree_length :]

    if original_length == 0:
        return b""

    root = deserialize_tree(tree_bytes)
    if root is None:
        raise ValueError("not a HUF1 container: missing tree")

    if root.is_leaf:
        # One distinct symbol: every output byte is that symbol.
        return bytes([root.symbol]) * original_length

    out = bytearray()
    reader = BitReader(payload)
    node = root
    while len(out) < original_length:
        try:
            bit = reader.read_bit()
        except ValueError:
            raise ValueError(
                "corrupt stream: ran out of bits before the original length"
            ) from None
        node = node.right if bit else node.left
        if node.is_leaf:
            out.append(node.symbol)
            node = root
    return bytes(out)


# ----------------------------------------------------------------------
# analysis used by the CLI and the experiments
# ----------------------------------------------------------------------
def entropy(frequencies: Dict[int, int]) -> float:
    """Shannon entropy in bits per symbol."""
    total = sum(frequencies.values())
    if total == 0:
        return 0.0
    result = 0.0
    for weight in frequencies.values():
        probability = weight / total
        result -= probability * math.log2(probability)
    return result


def analyse(data: bytes) -> dict:
    """Compare Huffman coding against the fixed eight-bit encoding."""
    frequencies = build_frequencies(data)
    root = build_tree(frequencies)
    codes = build_codes(root)
    bits = sum(frequencies[symbol] * len(codes[symbol]) for symbol in frequencies)
    symbols = len(frequencies)
    size = len(data)
    blob = encode(data)
    return {
        "size_bytes": size,
        "distinct_symbols": symbols,
        "entropy_bits_per_symbol": round(entropy(frequencies), 4),
        "average_code_length": round(bits / size, 4) if size else 0.0,
        "huffman_bits": bits,
        "fixed_8bit_bits": size * 8,
        "payload_bytes": (bits + 7) // 8,
        "container_bytes": len(blob),
        "header_bytes": len(blob) - (bits + 7) // 8,
        "tree_depth": tree_depth(root),
        "ratio_vs_fixed": round((bits / 8) / size, 4) if size else 0.0,
        "container_ratio": round(len(blob) / size, 4) if size else 0.0,
        "roundtrip_ok": decode(blob) == data,
    }


def code_table_text(frequencies: Dict[int, int]) -> str:
    """Render the code table as printable text, one symbol per line."""
    codes = build_codes(build_tree(frequencies))
    total = sum(frequencies.values()) or 1
    lines = [f"{'symbol':<8}{'count':>8}{'prob':>9}{'code':>18}{'bits':>6}"]
    for symbol in sorted(codes, key=lambda s: (len(codes[s]), s)):
        code = codes[symbol]
        label = repr(chr(symbol)) if 32 <= symbol < 127 else f"0x{symbol:02x}"
        lines.append(
            f"{label:<8}{frequencies[symbol]:>8}{frequencies[symbol] / total:>9.4f}"
            f"{code:>18}{len(code):>6}"
        )
    return "\n".join(lines)
