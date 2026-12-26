# Huffman Compressor - Report

**Course:** CS314 Design and Analysis of Algorithms
**Project:** 05 - Huffman Compressor

## 1. Problem

A file is a sequence of bytes. With a fixed-width encoding every byte costs
exactly eight bits, no matter how often it occurs, so a text file that uses
twenty different letters wastes most of its bits. Huffman coding replaces the
fixed code with a variable-length prefix code: frequent symbols get short
codes, rare symbols get long ones, and no code is a prefix of another, so a
bit stream can be decoded without separators.

The project has to build the tree from real frequencies, emit the code table,
encode and decode, and prove the round trip is byte-exact - including the two
degenerate cases that break naive implementations: an empty file, and a file
with a single distinct symbol. It also has to quantify the gain against the
fixed eight-bit encoding.

## 2. Method

**Frequencies.** One pass over the input counts every byte value, `f[s]` for
`s` in `0..255`. This is the only place the input is read.

**Tree construction.** Every symbol becomes a leaf whose weight is its
frequency. A min-heap repeatedly pops the two lightest nodes, merges them into
an internal node whose weight is their sum, and pushes the result back. After
`n - 1` merges one node remains: the root. Ties are broken by insertion order,
which makes the tree - and therefore the compressed file - deterministic for a
given input.

**Code table.** A walk of the tree appends `0` for a left edge and `1` for a
right edge, so the code of a symbol is the path to its leaf. The walk is
iterative to avoid recursion limits on deep trees. Because every symbol sits
at a leaf, no code can be a prefix of another: the prefix property is a
structural consequence, not something the code checks at run time.

**Encoding.** Codes are written into a bit buffer, most significant bit first,
and the last byte is zero-padded. The payload is preceded by a header holding
the original length, the size of the serialised tree, and the tree itself in
pre-order (one bit for "internal", one bit plus eight bits for "leaf"). The
stored length is what tells the decoder where to stop; without it the padding
of the final byte would decode as extra symbols.

**Decoding.** The decoder rebuilds the tree from the header, then walks it one
bit at a time, emitting a symbol whenever it reaches a leaf and restarting at
the root. It stops as soon as it has produced the stored number of bytes.

**Degenerate cases.** A single distinct symbol cannot be given a code of length
zero, so it is assigned the one-bit code `0`; decoding a one-leaf tree simply
repeats that symbol. An empty input stores neither tree nor payload, and the
decoder returns an empty result from the header alone.

## 3. Complexity analysis

Let `n` be the input length in bytes, `k` the number of distinct symbols
(`k <= 256`), and `d` the depth of the tree (`d <= k - 1`).

| Stage | Time | Space |
|---|---|---|
| Frequency count | O(n) | O(k) |
| Heap build | O(k) | O(k) |
| Tree construction | O(k log k) | O(k) |
| Code table | O(k) | O(k) |
| Serialise tree | O(k) | O(k) |
| Encode | O(n · L) with L the average code length, bounded by O(n · k) | O(n) output bits |
| Decode | same as encode | O(n) output |
| **Total** | **O(n · L + k log k)** | **O(n)** |

Because `k <= 256` for byte input, `k log k` is at most a few thousand
operations and the cost is dominated by the linear pass over the data. In
practice `L` is between 1 and 8, so encoding is effectively `O(n)` with a
constant between one and eight bit operations per byte. The optimality of the
tree follows from the greedy exchange argument: in an optimal prefix code the
two least frequent symbols can always be placed as siblings at maximum depth,
so merging them loses nothing.

## 4. Experiments

`experiments/run_experiments.py` runs seven corpora through the compressor,
times encode and decode as the median of five runs, asserts the round trip for
each one, and writes `results/compression.csv`. Ratios are payload bits
divided by `8n`; the container ratio includes the header.

| corpus | bytes | k | entropy | avg code | payload ratio | container ratio | encode ms | decode ms |
|---|---|---|---|---|---|---|---|---|
| english_prose | 1 612 | 47 | 4.361 | 4.393 | 0.549 | 0.596 | 0.59 | 1.96 |
| python_source | 13 044 | 85 | 4.657 | 4.675 | 0.584 | 0.594 | 3.91 | 15.79 |
| dna_sequence | 6 000 | 4 | 1.869 | 1.965 | 0.246 | 0.249 | 1.62 | 3.26 |
| uniform_random | 4 000 | 256 | 7.953 | 7.981 | 0.998 | 1.082 | 1.91 | 8.88 |
| single_symbol | 5 000 | 1 | 0.000 | 1.000 | 0.125 | 0.129 | 1.19 | 0.00 |
| skewed_text | 6 620 | 5 | 1.521 | 1.613 | 0.202 | 0.205 | 1.73 | 2.81 |
| empty | 0 | 0 | - | - | - | 16 bytes | 0.00 | 0.00 |

Timings are from one machine and move by a few percent between runs; the
committed `results/compression.csv` is the run quoted here.

Three observations. First, the average code length tracks the entropy closely
(4.393 vs 4.361 bits on prose, 1.965 vs 1.869 on DNA), which is the expected
one-bit-per-symbol-or-less gap: Huffman codes are constrained to whole bits
per symbol, so they cannot reach the entropy exactly unless all probabilities
are powers of two. Second, the header matters at small sizes: on prose it adds
75 bytes, 7.8 % of the original, and on uniform random bytes it turns a 0.2 %
"win" into an 8 % loss. Third, decoding is slower than encoding because it
walks the tree bit by bit; a table-driven decoder would close that gap.

## 5. Conclusion

Huffman coding delivers most of the available redundancy on real text - 45 %
smaller payloads on prose, 75 % on a skewed four-symbol DNA alphabet - and the
implementation is exact: every corpus, including the empty file, the
single-symbol file and 256 distinct byte values, round-tripped byte for byte.
The two engineering details that decide whether it works are both in the
container: the tree travels with the data, and the original length removes any
ambiguity about padding.

The limitation is that a static Huffman code is optimal only per file and only
among prefix codes of whole bits. Two standard extensions are the natural next
step: a canonical code table (only code lengths stored, which shrinks the
header a lot) and adaptive Huffman or arithmetic coding, which removes both
the header and the whole-bit restriction at the cost of a more complex
decoder.
