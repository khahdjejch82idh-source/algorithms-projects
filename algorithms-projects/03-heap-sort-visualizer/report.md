# Visualizing Heapsort: Making the Invariant Visible

## 1. Problem

Heapsort is the algorithm students can execute on paper and still not believe.
The code is short, the proof is a two-line induction, and yet the relationship
between the array and the tree it is supposed to represent stays abstract: node
`i` has children `2i+1` and `2i+2`, the heap shrinks from the right, the sorted
region grows from the right, and at no point is anything where it looks like it
should be.

A static diagram cannot show this, because the interesting thing is the
transition. What is needed is a view that shows the array and the tree at the
same instant, and that can be stopped at the exact moment a comparison or a swap
happens.

The questions for this project:

1. Can the algorithm's state be captured at a granularity fine enough that each
   operation is individually visible, without re-running the sort during
   playback?
2. Does the visualization actually help, that is, are the invariants visible at
   a glance rather than only inferable?
3. Does the animation stay correct? A wrong animation is worse than no
   animation, because it teaches a false invariant.

## 2. Method

The page is one file, `index.html`, with no build step and no dependencies. It
has three parts.

**Trace generation.** When an array is created, heapsort runs once and records a
snapshot at every operation worth seeing: entering a sift-down, each child
comparison, each swap, each settled node, each extraction from the root. Each
snapshot holds the whole array, the current heap size, where the sorted region
begins, the indices `i`, `l`, `r`, the comparison and swap counters, and a
one-line description of what just happened.

Generating the trace up front, rather than computing the state on each frame, is
what makes the rest simple: stepping backwards is just a smaller index, changing
the speed does not require replaying anything, and a given seed always produces
the same sequence of frames. The cost is memory, one array copy per step, which
at n = 20 is 317 copies of 20 integers and does not matter.

**Rendering.** Two views of the same snapshot. On the left, the array as bars,
with the sorted suffix shaded, and each element carrying small `i` / `l` / `r`
badges when it plays that role. On the right, the same elements as a complete
binary tree in a fixed layout, so nodes never move between frames and the eye
can track one element from the array into the tree. Nodes outside the current
heap are drawn with a dashed outline, which makes the shrinking heap directly
visible rather than something the viewer has to infer from a number.

**Playback.** Play, pause, step forward, step back, reset, a speed slider and an
optional loop. Space and the arrow keys work too.

Correctness is tested separately. `verify_trace.mjs` extracts the trace
generator from `index.html`, runs it on 70 arrays, and checks the invariants that
the animation is supposed to be teaching: at every settled frame the heap is a
valid max-heap, the sorted suffix is sorted and holds the largest values, the
final frame is fully sorted, and the counters never decrease. That is 770
assertions. The point is that the picture cannot silently drift away from the
algorithm it claims to show.

## 3. Complexity analysis

Heapsort runs in two phases.

**Build a max-heap**, by sifting down every internal node from `n/2 - 1` down to
0. The naive bound is O(n log n), but the tighter analysis is O(n): a node at
height `h` costs at most `h` comparisons, and there are only about `n/2^h` nodes
at height `h`, so the total is bounded by a geometric series summing to O(n).

**Extract repeatedly.** For each of the `n-1` remaining elements: swap the root
with the last element of the heap, shrink the heap by one, and sift the new root
down. Each sift-down is O(log n), so this phase is O(n log n) and it dominates.

Overall O(n log n) time in every case, best, average and worst, which is
heapsort's main selling point: it has no bad input. It sorts in place with O(1)
extra memory, and it is not stable.

Comparison count: at most two per level of a sift-down, so the extraction phase
does at most about 2·n·log2(n) comparisons, plus O(n) for the build. The
visualizer's comparison counter is that count made observable, so the theoretical
bound can be checked against a real run of the algorithm.

## 4. Experiments

The visualization is itself the experiment, so the measurements here are about
what it shows rather than how fast it runs.

**Comparison counts match the bound.** Running the trace generator on seeded
arrays gives:

| n | Steps in the trace | Comparisons | Swaps | Comparisons / (n·log2 n) |
| --- | --- | --- | --- | --- |
| 8 | 86 | 26 | 19 | 1.08 |
| 12 | 169 | 57 | 40 | 1.32 |
| 16 | 221 | 77 | 51 | 1.20 |
| 20 | 317 | 117 | 74 | 1.35 |

The normalised comparison count stays between 1.0 and 1.4 while n grows by a
factor of 2.5, which is what "comparisons grow like n log n" means when it is
measured rather than asserted, and it sits comfortably under the 2n·log2(n)
worst-case bound.

**The invariants are visible, not just stated.** Three things the animation makes
obvious that a static diagram does not:

1. *The heap and the array are the same data.* As the tree's nodes are sifted,
   the bars move in exactly the mirrored positions. After a few frames the
   mapping from index to tree position stops needing to be remembered.
2. *The sorted region grows from the right and never moves again.* The grey
   suffix only ever gets longer, and the dashed nodes in the tree are always the
   ones at the far right of the array. The two facts are the same fact.
3. *The heap shrinks while the tree stays put.* Because the layout is fixed, the
   boundary between solid and dashed nodes moves left one node at a time, which
   is the `heapSize` parameter made visible instead of printed.

**A concrete frame.** The screenshot in this folder is step 107 of 169 for
n = 12: heap size 8, four elements already sorted, and the algorithm comparing
node 1 with its left child 3. Both views agree, the readout says `i = 1`,
`l = 3`, `r = 4`, and the four rightmost bars are grey. That is one frame
carrying the whole state of the algorithm.

**The tests caught a real mistake.** The first version of `verify_trace.mjs`
asserted that the array is a max-heap at every settled frame, and 51 checks
failed during the build phase. The tests were wrong, not the code: after sifting
down node `i`, only the subtree rooted at `i` is a heap, because the nodes to its
left have not been processed yet. The assertion was corrected to check the
subtree during the build and the whole heap during extraction, and all 770
checks pass. This is worth stating because it is the sort of thing a visualizer
is supposed to make clear, and here the test suite made it clear first.

## 5. Conclusion

Heapsort can be made legible. With a fixed tree layout, a trace captured at
operation granularity, and a side-by-side array view, every step of the
algorithm is visible as a change in a picture rather than as a line in a proof:
the heap is the prefix, the sorted region is the suffix, and the two boundaries
move in opposite directions for the whole second phase.

The comparison counter in the readout is not decoration. It is the quantity the
complexity analysis is about, and watching it climb by two per level of a
sift-down is a better argument for O(n log n) than the recurrence is, at least
the first time.

The one design decision worth repeating: the trace is generated once and played
back, not recomputed per frame. That is what makes stepping backwards and
scrubbing the speed work, and it is also what makes the animation testable,
because the thing under test is a plain data structure rather than a sequence of
timed DOM updates. A visualizer that cannot be tested is a visualizer that will
eventually show the wrong thing.
