# Heap Sort Visualizer

A single self-contained HTML page that animates heapsort. The array and the
binary heap are shown side by side, and every step of the algorithm is visible:
which node is being sifted, which children are being compared, what is being
swapped, how big the heap still is, and which part of the array is already
sorted.

No build step, no server, no dependencies. Open `index.html` in a browser by
double-clicking it.

![A mid-sort frame: heap size 8, four elements sorted, comparing node 1 with its children](screenshot.png)

## Files

| File | What it is |
| --- | --- |
| `index.html` | The whole visualizer: markup, styles, heapsort trace generator, renderer, playback. |
| `verify_trace.mjs` | Tests for the trace generator, run with node. No dependencies. |
| `screenshot.png` | The frame above, captured from headless Chrome at a mid-sort state. |
| `report.md` | Two-page write-up: problem, method, complexity, experiments, conclusion. |

## Controls

| Control | What it does |
| --- | --- |
| Play / Pause | Starts and stops playback. Space does the same. |
| Step | Advances one operation. The right arrow key does the same. |
| Back | Goes back one operation. The left arrow key does the same. |
| Reset | Returns to the first frame. |
| n | Array size, 4 to 20. Changing it starts a new random array. |
| New array | Shuffles a fresh array of the current size. |
| speed | 700 ms per step at the left end, 40 ms at the right. |
| loop | Replay from the start when the animation reaches the end. |

## What you are looking at

**Left panel, the array.** Bar height is proportional to value. Grey bars are
already in their final position (the sorted region, always a suffix). Blue is
the node currently being sifted, green its left child, amber its right child,
red a pair being swapped.

**Right panel, the binary heap.** The same elements as a complete binary tree,
which is exactly how heapsort stores a heap in an array: node `i` has children
`2i+1` and `2i+2`. Each node shows its value, its array index underneath, and an
`i` / `l` / `r` pill when it plays one of those roles. Nodes drawn with a dashed
outline are outside the heap, meaning they have already been extracted and are
part of the sorted region.

**The readout strip** below the panels shows `i`, `l`, `r`, the current heap
size, how many elements are sorted, the comparison counter, the swap counter,
and the step number.

The animation is generated from a trace, not recomputed frame by frame: the
whole heapsort runs once when the array is created, recording a snapshot at
every meaningful operation. Playback then walks the snapshot list. That is why
stepping backwards works, why the speed slider is instant, and why the same seed
always produces the same frames.

## Reproducible frames

The page accepts query parameters, which is how the screenshot above was made:

| Parameter | Meaning |
| --- | --- |
| `?n=12` | array size |
| `?seed=7` | deterministic shuffle instead of `Math.random` |
| `?seek=42` | jump to one exact step index |
| `?at=extract-compare` | jump to the middle of a phase |
| `?play=1` | start playing immediately |

Available phases: `start`, `build`, `build-inspect`, `build-compare`,
`build-swap`, `build-settle`, `built`, `extract`, `extract-inspect`,
`extract-compare`, `extract-swap`, `extract-settle`, `done`.

The screenshot in this folder was produced with:

```bash
google-chrome --headless=new --no-sandbox --disable-gpu --hide-scrollbars \
  --window-size=1440,860 --virtual-time-budget=4000 \
  --screenshot=screenshot.png \
  "file://$PWD/index.html?n=12&seed=7&at=extract-compare"
```

That frame is step 107 of 169: heap size 8, four elements sorted, comparing node
1 with its left child.

## Tests

`index.html` has to stay a single file, so the trace generator lives inside it.
`verify_trace.mjs` pulls that function out of the page and tests it in node:

```bash
node verify_trace.mjs
```

It builds 70 traces (n = 4 to 20, each with two seeded shuffles plus a sorted
and a reversed array, plus n = 1 and n = 2) and runs 770 checks:

* the final frame is sorted, the heap is empty and everything is marked sorted;
* no frame ever loses or invents an element;
* at every settled frame the heap really is a max-heap and the sorted region
  really is sorted and holds the largest values;
* comparison and swap counters never go backwards;
* comparison counts stay inside heapsort's O(n log n) band.

## Caveats

* Tested in Chrome. The page uses plain modern JavaScript (no framework, no
  modules, no build), inline SVG and CSS grid, so any current browser should
  render it, but only Chrome was verified.
* The size limit is 20 because the tree stops being readable past that, not
  because of a performance limit. Raising the `max` on the size input works.
* The trace stores a full array copy per step. At n = 20 that is 317 snapshots,
  which is nothing; it would not scale to n = 100,000, and it is not meant to.
