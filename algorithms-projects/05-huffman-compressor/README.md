# 05 - Huffman Compressor

A byte-exact Huffman compressor and decompressor written in plain Python, with
the code table, the tree and the measurements the report talks about.

## What it does

* Counts symbol frequencies in a file, builds the Huffman tree by repeatedly
  merging the two lightest nodes, and reads the prefix-free code table off it.
* Encodes the input to a bit stream, packs it into a small container and
  decodes it back. The round trip is verified byte for byte, including an
  empty file, a one-symbol file and arbitrary binary data.
* Stores the tree inside the container (`HUF1`), so a `.huf` file decodes on
  its own with no side table.
* Reports the compression ratio, the Shannon entropy and the comparison with
  the fixed eight-bit encoding, for a whole file and for the payload alone.

## Layout

```
05-huffman-compressor/
  huffman/core.py        frequencies, tree, code table, bit IO, encode, decode, analysis
  huffman/cli.py         compress / decompress / table / verify
  data/sample.txt        English prose corpus used by the experiments
  tests/                 37 unit tests (unittest)
  experiments/run_experiments.py
  experiments/results/   compression.csv, frequencies.png, tree.png
```

## How to run

Python 3.9+, standard library only; `matplotlib` is needed only for the plots.

```bash
python3 -m huffman.cli compress data/sample.txt -o /tmp/sample.huf
python3 -m huffman.cli decompress /tmp/sample.huf -o /tmp/sample.out
cmp data/sample.txt /tmp/sample.out && echo "byte-exact round trip"
python3 -m huffman.cli table data/sample.txt --limit 10
python3 -m huffman.cli verify data/sample.txt
python3 -m unittest discover -s tests -t . -v      # 37 tests
python3 experiments/run_experiments.py            # rewrites results/
```

## Container format

```
magic      4 bytes   b"HUF1"
length     8 bytes   original size in bytes, big-endian
tree_len   4 bytes   size of the serialised tree
tree       pre-order bits: 0 = internal node, 1 = leaf followed by 8 bits symbol
payload    Huffman codes, most significant bit first, zero-padded to a byte
```

The stored length is what lets the decoder ignore the padding of the last
byte. A single distinct symbol is coded with one bit (`0`) per byte, and an
empty file stores no tree and no payload: 16 bytes in total.

## What the results show

From `experiments/results/compression.csv` (payload ratio excludes the header,
container ratio includes it):

| corpus | bytes | symbols | entropy | avg code | payload ratio | container ratio |
|---|---|---|---|---|---|---|
| english_prose | 1 612 | 47 | 4.361 | 4.393 | 0.549 | 0.596 |
| python_source | 13 044 | 85 | 4.657 | 4.675 | 0.584 | 0.594 |
| dna_sequence | 6 000 | 4 | 1.869 | 1.965 | 0.246 | 0.249 |
| uniform_random | 4 000 | 256 | 7.953 | 7.981 | 0.998 | 1.082 |
| single_symbol | 5 000 | 1 | 0.000 | 1.000 | 0.125 | 0.129 |
| skewed_text | 6 620 | 5 | 1.521 | 1.613 | 0.202 | 0.205 |

Every round trip in the table was byte-exact. Two lessons are visible: the
average code length sits within about 0.1 bit of the entropy on real text, and
incompressible data (uniform bytes) grows slightly because of the 336-byte
header. That is the honest cost of shipping the code table with the data.

![frequencies](experiments/results/frequencies.png)

![tree](experiments/results/tree.png)

## Notes

* The implementation is byte oriented, so it compresses bytes rather than
  Unicode characters; that is what makes the round trip exact for any file.
* Ties in the priority queue are broken by insertion order, so the same input
  always produces the same tree and the same file.
* `analyse()` is the single source of truth for the numbers in the report and
  the CLI's `verify` output.
