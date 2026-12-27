import { radius, mayWin } from "./quadratic_bound.mjs";
import assert from "node:assert/strict";

const z = [[0n, 0n], [0n, 0n]];
const e = [[3n, 4n], [4n, -3n]];
const p = [[4n, 0n], [2n, 0n]];
const m = [[0n, -2n], [0n, 4n]];
// 2*(5I+E) = pp', 2*(5I-E) = mm'. Repeat each nonzero column for d=2.
const u = p.map(x => [x[0], x[0]]);
const v = m.map(x => [x[1], x[1]]);
assert.equal(radius(e, 5n, 2n, u, v), 5n);
assert.equal(radius(e, 0n, 1n, z, z), 7n);
assert.equal(radius(e, 5n, 2n, v, u), 7n);
assert.equal(radius([[-99n]], 0n, 1n, [[0n]], [[0n]]), 99n);
assert.equal(radius([[99n]], 0n, 1n, [[0n]], [[0n]]), 99n);
assert.equal(radius(z, 1n, 2n, u, v), 0n);
assert(mayWin(-3n, 7n, 2n, 5n));
assert(!mayWin(-3n, 8n, 2n, 5n));
assert(mayWin(-(2n ** 119n), 0n, 2n ** 60n, 2n ** 59n));
const big = 2n ** 63n;
assert.equal(radius([[big]], 0n, big, [[big]], [[big]]), big);

for (const input of [
  [z, -1n, 1n, u, v], [z, 1n, 0n, u, v], [z, 1, 1n, u, v],
  [[], 1n, 1n, u, v], [[[3n, 2n], [1n, 0n]], 1n, 1n, u, v],
  [z, 1n, 1n, [[], []], v], [z, 1n, 1n, u, [[0n,,], [1n, 1n]]],
  [[[2n ** 64n]], 1n, 1n, [[1n]], [[1n]]],
]) assert.throws(() => radius(...input), RangeError);
assert.throws(() => mayWin(0n, 1n, 1n, -1n), RangeError);

let cases = 0;
for (let a = -3n; a <= 3n; a++) {
  for (let b = -3n; b <= 3n; b++) {
    for (let c = -3n; c <= 3n; c++) {
      for (const [i, d, l, r] of [[0n, 1n, z, z], [3n, 2n, u, v], [2n, 3n, m, p]]) {
        const h = radius([[a, b], [b, c]], i, d, l, r);
        // For a real symmetric 2x2 matrix, both shifted forms must be PSD.
        for (const s of [1n, -1n]) {
          assert(h + s * a >= 0n && h + s * c >= 0n);
          assert((h + s * a) * (h + s * c) >= b * b);
        }
        cases++;
      }
    }
  }
}
assert.equal(cases, 1029);
console.log("Both signs checked for", cases, "matrix/witness combinations");
