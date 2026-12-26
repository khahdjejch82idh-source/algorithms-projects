"""Reproduce the measurements and figures quoted in report.md.

    python3 experiments/run_experiments.py

Writes experiments/results/compression.csv, frequencies.png and tree.png.
Deterministic: the synthetic corpora use fixed seeds.
"""

from __future__ import annotations

import csv
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RESULTS = os.path.join(HERE, "results")
sys.path.insert(0, ROOT)

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from huffman.core import (  # noqa: E402
    Node,
    analyse,
    build_codes,
    build_frequencies,
    build_tree,
    decode,
    encode,
)


def corpora() -> list:
    """Name and bytes for each input used in the comparison."""
    with open(os.path.join(ROOT, "data", "sample.txt"), "rb") as handle:
        prose = handle.read()
    with open(os.path.join(ROOT, "huffman", "core.py"), "rb") as handle:
        source = handle.read()

    rng = random.Random(2024)
    dna = "".join(rng.choices("ACGT", weights=[35, 35, 20, 10], k=6000)).encode()
    uniform = bytes(rng.randrange(256) for _ in range(4000))
    single = b"a" * 5000
    skewed = b"e" * 4000 + b"t" * 1500 + b"a" * 800 + b"o" * 300 + b"z" * 20

    return [
        ("english_prose", prose),
        ("python_source", source),
        ("dna_sequence", dna),
        ("uniform_random", uniform),
        ("single_symbol", single),
        ("skewed_text", skewed),
        ("empty", b""),
    ]


def timed(function, *args, repeats: int = 5):
    samples = []
    result = None
    for _ in range(repeats):
        start = time.perf_counter()
        result = function(*args)
        samples.append((time.perf_counter() - start) * 1000.0)
    samples.sort()
    return samples[len(samples) // 2], result


def measure() -> list:
    rows = []
    for name, data in corpora():
        stats = analyse(data)
        encode_ms, blob = timed(encode, data)
        decode_ms, restored = timed(decode, blob)
        assert restored == data, f"round trip failed for {name}"
        row = {"corpus": name}
        row.update(stats)
        row["encode_ms"] = round(encode_ms, 3)
        row["decode_ms"] = round(decode_ms, 3)
        rows.append(row)
        print(row)
    return rows


def write_csv(rows: list) -> str:
    path = os.path.join(RESULTS, "compression.csv")
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    return path


def plot_frequencies(data: bytes, path: str, top: int = 24) -> None:
    frequencies = build_frequencies(data)
    codes = build_codes(build_tree(frequencies))
    items = sorted(frequencies.items(), key=lambda item: -item[1])[:top]
    labels = [
        repr(chr(symbol)) if 32 <= symbol < 127 else f"0x{symbol:02x}"
        for symbol, _ in items
    ]
    counts = [count for _, count in items]

    figure, (left, right) = plt.subplots(1, 2, figsize=(11, 4.4))
    left.bar(range(len(items)), counts, color="#3b6ea5")
    left.set_xticks(range(len(items)))
    left.set_xticklabels(labels, rotation=90, fontsize=8)
    left.set_ylabel("occurrences")
    left.set_title(f"Top {len(items)} symbol frequencies (data/sample.txt)")
    left.grid(axis="y", alpha=0.3)

    right.scatter(counts, [len(codes[symbol]) for symbol, _ in items], color="#b23b3b")
    # Label only the most frequent few: the rest sit on top of each other.
    for count, (symbol, _) in list(zip(counts, items))[:5]:
        label = repr(chr(symbol)) if 32 <= symbol < 127 else f"0x{symbol:02x}"
        right.annotate(
            label,
            (count, len(codes[symbol])),
            fontsize=8,
            xytext=(5, 3),
            textcoords="offset points",
        )
    right.set_xscale("log")
    right.set_xlabel("occurrences (log scale)")
    right.set_ylabel("code length, bits")
    right.set_title("Code length falls as frequency rises")
    right.grid(alpha=0.3)

    figure.tight_layout()
    figure.savefig(path, dpi=150)
    plt.close(figure)


def _layout(root: Node):
    """Assign (x, y) to every node: leaves left to right, y = -depth."""
    positions = {}
    counter = [0]

    def walk(node: Node, depth: int) -> float:
        if node.is_leaf:
            x = float(counter[0])
            counter[0] += 1
            positions[id(node)] = (x, -float(depth))
            return x
        left = walk(node.left, depth + 1)
        right = walk(node.right, depth + 1)
        x = (left + right) / 2.0
        positions[id(node)] = (x, -float(depth))
        return x

    walk(root, 0)
    return positions


def plot_tree(text: bytes, path: str) -> None:
    frequencies = build_frequencies(text)
    root = build_tree(frequencies)
    codes = build_codes(root)
    positions = _layout(root)

    figure, axis = plt.subplots(figsize=(11, 5.4))
    stack = [root]
    while stack:
        node = stack.pop()
        x, y = positions[id(node)]
        for child, bit in ((node.left, "0"), (node.right, "1")):
            if child is None:
                continue
            cx, cy = positions[id(child)]
            axis.plot([x, cx], [y, cy], color="#555555", linewidth=1.2, zorder=1)
            axis.annotate(
                bit,
                ((x + cx) / 2, (y + cy) / 2),
                fontsize=9,
                color="#b23b3b",
                ha="center",
                va="center",
            )
            stack.append(child)

    for node in _all_nodes(root):
        x, y = positions[id(node)]
        if node.is_leaf:
            label = chr(node.symbol) if 32 <= node.symbol < 127 else f"0x{node.symbol:02x}"
            axis.scatter([x], [y], s=520, color="#cfe0f0", edgecolor="#3b6ea5", zorder=2)
            axis.annotate(
                f"{label}\n{node.weight}\n{codes[node.symbol]}",
                (x, y),
                ha="center",
                va="center",
                fontsize=8,
                zorder=3,
            )
        else:
            axis.scatter([x], [y], s=420, color="#f3d9d9", edgecolor="#b23b3b", zorder=2)
            axis.annotate(
                str(node.weight), (x, y), ha="center", va="center", fontsize=8, zorder=3
            )

    axis.set_title(
        f"Huffman tree for {text.decode('latin-1')!r} - leaves show symbol, weight and code"
    )
    axis.set_ylim(-max(1, max(-y for _, y in positions.values())) - 0.8, 0.7)
    axis.set_xlim(-0.6, max(x for x, _ in positions.values()) + 0.6)
    axis.axis("off")
    figure.tight_layout()
    figure.savefig(path, dpi=150)
    plt.close(figure)


def _all_nodes(root: Node):
    stack = [root]
    while stack:
        node = stack.pop()
        yield node
        if node.left is not None:
            stack.append(node.left)
        if node.right is not None:
            stack.append(node.right)


def main() -> int:
    os.makedirs(RESULTS, exist_ok=True)
    rows = measure()
    csv_path = write_csv(rows)

    with open(os.path.join(ROOT, "data", "sample.txt"), "rb") as handle:
        prose = handle.read()
    plot_frequencies(prose, os.path.join(RESULTS, "frequencies.png"))
    plot_tree(b"abracadabra", os.path.join(RESULTS, "tree.png"))

    print(f"wrote {csv_path}")
    print("wrote experiments/results/frequencies.png")
    print("wrote experiments/results/tree.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
