"""Huffman coding: tree construction, code table, encoding, decoding."""

from .core import (
    MAGIC,
    Node,
    analyse,
    build_codes,
    build_frequencies,
    build_tree,
    decode,
    deserialize_tree,
    encode,
    serialize_tree,
)

__all__ = [
    "MAGIC",
    "Node",
    "analyse",
    "build_codes",
    "build_frequencies",
    "build_tree",
    "decode",
    "deserialize_tree",
    "encode",
    "serialize_tree",
]
