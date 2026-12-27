// Off-chain qualification of a symmetric integer quadratic error bound.
// All arithmetic after the type checks is exact. Inputs are small, local arrays.
function check(ok) {
  if (!ok) throw new RangeError("invalid quadratic witness");
}
function natural(z) {
  check(typeof z === "bigint" && z >= 0n && z < 2n ** 64n);
}
function magnitude(z) {
  return z < 0n ? -z : z;
}
function matrix(x, n) {
  check(Array.isArray(x) && x.length === n);
  for (let i = 0; i < n; i++) {
    check(Array.isArray(x[i]) && x[i].length === n);
    for (let j = 0; j < n; j++) {
      const v = x[i][j];
      check(typeof v === "bigint" && magnitude(v) < 2n ** 64n);
    }
  }
}

// E is independently reconstructed from trusted weights and the served index.
// plus and minus are arbitrary integer factors, each with denominator d.
export function radius(E, guess, d, plus, minus) {
  natural(guess);
  natural(d);
  check(d > 0n && Array.isArray(E) && E.length >= 1 && E.length <= 64);
  const size = E.length;
  for (const x of [E, plus, minus]) matrix(x, size);
  const scale = d * d;
  let deficit = 0n;
  let rowBound = 0n;
  for (let i = 0; i < size; i++) {
    let row = 0n;
    for (let j = 0; j < size; j++) {
      check(E[i][j] === E[j][i]);
      row += magnitude(E[i][j]);
    }
    if (row > rowBound) rowBound = row;
    for (const [s, B] of [[1n, plus], [-1n, minus]]) {
      let shortfall = 0n;
      for (let j = 0; j < size; j++) {
        let v = ((i === j ? guess : 0n) + s * E[i][j]) * scale;
        for (let k = 0; k < size; k++) v -= B[i][k] * B[j][k];
        shortfall += i === j ? -v : magnitude(v);
      }
      if (shortfall > deficit) deficit = shortfall;
    }
  }
  const witnessBound = guess + (deficit + scale - 1n) / scale;
  return witnessBound < rowBound ? witnessBound : rowBound;
}

// Keep ties. Inputs must already share the same positive score denominator.
export function mayWin(left, right, multiplier, differenceRadius) {
  check(typeof left === "bigint" && typeof right === "bigint");
  natural(multiplier);
  natural(differenceRadius);
  return left + multiplier * differenceRadius >= right;
}
