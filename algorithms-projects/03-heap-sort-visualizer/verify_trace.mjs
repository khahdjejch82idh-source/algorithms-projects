/**
 * Tests for the heapsort trace that drives the visualizer.
 *
 * index.html has to stay a single self-contained file, so the algorithm lives
 * inside it.  This script pulls the `buildTrace` function out of index.html
 * (the block between the `trace-begin` and `trace-end` comments) and runs real
 * checks against it in node:
 *
 *   * the final snapshot is sorted and the heap is empty;
 *   * no snapshot ever loses or invents an element;
 *   * wherever the trace reports a settled state, a[0 .. heapSize-1] really is
 *     a max-heap and a[sortedFrom .. n-1] is sorted and holds the largest
 *     values;
 *   * the comparison and swap counters never go backwards;
 *   * the comparison count stays inside heapsort's O(n log n) band.
 *
 * Run with:
 *     node verify_trace.mjs
 */

import { readFileSync } from "node:fs";

const html = readFileSync(new URL("./index.html", import.meta.url), "utf8");

const BEGIN = "/* trace-begin";
const END = "/* trace-end */";

const beginAt = html.indexOf(BEGIN);
const endAt = html.indexOf(END);
if (beginAt === -1 || endAt === -1 || endAt < beginAt) {
  console.error("FAIL: could not find the trace-begin / trace-end markers in index.html");
  process.exit(1);
}

const source = html.slice(html.indexOf("\n", beginAt) + 1, endAt);
const buildTrace = new Function(source + "\nreturn buildTrace;")();

/* ------------------------------------------------------------------ */

let checks = 0;
let failures = 0;

function check(condition, message) {
  checks++;
  if (!condition) {
    failures++;
    console.error("FAIL: " + message);
  }
}

function isSorted(a) {
  for (let i = 1; i < a.length; i++) {
    if (a[i - 1] > a[i]) return false;
  }
  return true;
}

function isMaxHeap(a, size) {
  for (let i = 0; i < size; i++) {
    const l = 2 * i + 1;
    const r = 2 * i + 2;
    if (l < size && a[l] > a[i]) return false;
    if (r < size && a[r] > a[i]) return false;
  }
  return true;
}

function isSubtreeHeap(a, root, size) {
  // Only the subtree rooted at `root` is guaranteed to be a heap after one
  // sift-down.  During the build phase the nodes to its left have not been
  // processed yet, so the whole array is not a heap until the build finishes.
  if (root === null || root === undefined || root >= size) return true;
  const stack = [root];
  while (stack.length) {
    const i = stack.pop();
    const l = 2 * i + 1;
    const r = 2 * i + 2;
    if (l < size) {
      if (a[l] > a[i]) return false;
      stack.push(l);
    }
    if (r < size) {
      if (a[r] > a[i]) return false;
      stack.push(r);
    }
  }
  return true;
}

function multiset(a) {
  return a.slice().sort(function (x, y) { return x - y; }).join(",");
}

// Same deterministic shuffle the page uses for ?seed=, so the test data is
// reproducible and matches what a reader sees in the browser.
function seededShuffle(n, seed) {
  const values = [];
  for (let i = 1; i <= n; i++) values.push(i);
  let s = seed >>> 0 || 1;
  for (let i = values.length - 1; i > 0; i--) {
    s = (s * 1664525 + 1013904223) >>> 0;
    const j = s % (i + 1);
    const t = values[i];
    values[i] = values[j];
    values[j] = t;
  }
  return values;
}

/* ------------------------------------------------------------------ */

let traces = 0;

function testOne(values, label) {
  const n = values.length;
  const trace = buildTrace(values);
  traces++;

  check(trace.length > 2, label + ": trace has more than two steps");

  const expectedMultiset = multiset(values);
  let multisetOk = true;
  for (const step of trace) {
    if (multiset(step.array) !== expectedMultiset) {
      multisetOk = false;
      break;
    }
    if (step.array.length !== n) {
      multisetOk = false;
      break;
    }
  }
  check(multisetOk, label + ": every snapshot holds exactly the input elements");

  const last = trace[trace.length - 1];
  check(last.phase === "done", label + ": the last step is the done step");
  check(isSorted(last.array), label + ": the final array is sorted");
  check(last.heapSize === 0, label + ": the final heap is empty");
  check(last.sortedFrom === 0, label + ": the whole array is marked sorted");

  // Settled states are the moments the heap and the sorted tail must be valid.
  let heapOk = true;
  let tailOk = true;
  for (const step of trace) {
    const settled = step.phase === "built" || step.phase.slice(-7) === "-settle";
    if (!settled) continue;

    // After the build phase the whole array is a heap.  After a single
    // sift-down only the subtree that was sifted is a heap (during extraction
    // that subtree is the root, i.e. the whole heap).
    const heapValid = step.phase === "built"
      ? isMaxHeap(step.array, step.heapSize)
      : isSubtreeHeap(step.array, step.i, step.heapSize);
    if (!heapValid) {
      heapOk = false;
      console.error("  heap property broken at phase " + step.phase + " (i=" + step.i + ")");
      break;
    }
    const heap = step.array.slice(0, step.heapSize);
    const tail = step.array.slice(step.sortedFrom);
    if (!isSorted(tail)) {
      tailOk = false;
      console.error("  sorted tail not sorted at phase " + step.phase);
      break;
    }
    if (heap.length && tail.length && Math.min.apply(null, tail) < Math.max.apply(null, heap)) {
      tailOk = false;
      console.error("  sorted tail holds a value smaller than a heap value at phase " + step.phase);
      break;
    }
  }
  check(heapOk, label + ": max-heap property holds at every settled step");
  check(tailOk, label + ": sorted tail is sorted and holds the largest values");

  let monotonic = true;
  for (let i = 1; i < trace.length; i++) {
    if (trace[i].comparisons < trace[i - 1].comparisons || trace[i].swaps < trace[i - 1].swaps) {
      monotonic = false;
      break;
    }
  }
  check(monotonic, label + ": comparison and swap counters never decrease");

  // Loose bound: heapsort does at most about 2n log2(n) comparisons.
  const bound = 3 * n * Math.log2(Math.max(n, 2));
  check(last.comparisons <= bound, label + ": comparisons (" + last.comparisons + ") within 3n log2 n (" + Math.round(bound) + ")");
  check(last.swaps <= n * Math.log2(Math.max(n, 2)) + n, label + ": swaps within the expected band");
}

for (let n = 4; n <= 20; n++) {
  testOne(seededShuffle(n, 7), "n=" + n + " seed=7");
  testOne(seededShuffle(n, 12345 + n), "n=" + n + " seed=" + (12345 + n));

  const sorted = [];
  for (let i = 1; i <= n; i++) sorted.push(i);
  testOne(sorted, "n=" + n + " already sorted");

  const reversed = sorted.slice().reverse();
  testOne(reversed, "n=" + n + " reversed");
}

testOne([2, 1], "n=2");
testOne([1], "n=1");

/* ------------------------------------------------------------------ */

if (failures === 0) {
  console.log("PASS: " + checks + " checks over " + traces + " traces");
} else {
  console.error(failures + " of " + checks + " checks failed");
  process.exit(1);
}
