// Offline finite table. No links to consensus, balances or model loading.
function check(ok, name) {
  if (!ok) throw new Error(name);
}

function dimensions(values) {
  const full = values.length - 1;
  check(values[0] === null && [1, 3, 7, 15].includes(full), 'mask count');
  const d = values[1]?.length;
  check(d >= 1 && d <= 128, 'cohorts');
  for (let i = 1; i <= full; i++) {
    const v = values[i];
    check(Array.isArray(v) && v.length === d, 'shape');
    for (const x of v) check(Number.isInteger(x) && x >= 0 && x <= 1e9, 'score');
  }
  return full;
}

function covers(upper, lower) {
  return lower.every((v, k) => upper[k] >= v);
}

export function validate(values, f, nested = false) {
  const n = dimensions(values);
  check(Array.isArray(f) && f.length === n+1 && f[0] === 0 && f[n] === n, 'boundary');
  for (let i = 1; i <= n; i++) {
    const a = f[i];
    check(Number.isInteger(a) && a >= 1 && a <= i && (a & i) === a, 'availability');
    for (let j = 1; j < i; j++) if ((j & i) === j) {
      check(covers(values[a], values[f[j]]), 'cohort loss');
      if (nested) check((a & f[j]) === f[j], 'dropped source');
    }
  }
  return true;
}

export function qualify(values, nested = false) {
  const n = dimensions(values);
  const sums = values.map(v => v ? v.reduce((a,b) => a+b, 0) : 0);
  const candidates = [[]], parents = [[]], f = [0];
  let edges = 0, bad = 0;
  for (let i = 1; i <= n; i++) {
    const lower = [], options = [];
    for (let bit = 1; bit <= i; bit *= 2) if ((bit & i) && i !== bit) {
      lower.push(i ^ bit);
      edges++;
      if (!covers(values[i], values[i ^ bit])) bad++;
    }
    parents.push(lower);
    for (let a = 1; a <= i; a++) {
      if ((a & i) !== a || (i === n && a !== n)) continue;
      if (!covers(values[n], values[a])) continue;
      options.push(a);
    }
    candidates.push(options);
  }
  let count = 0, maximum = null, minimax = null;
  const measures = new Map();
  function visit(i, total, shortfall) {
    if (i > n) {
      count++;
      if (!maximum || total > maximum.total ||
          (total === maximum.total && shortfall < maximum.shortfall))
        maximum = {total, shortfall, f: f.slice()};
      if (!minimax || shortfall < minimax.shortfall ||
          (shortfall === minimax.shortfall && total > minimax.total))
        minimax = {total, shortfall, f: f.slice()};
      measures.set(shortfall, Math.max(total, measures.get(shortfall) ?? 0));
      return;
    }
    outer: for (const a of candidates[i]) {
      for (const j of parents[i]) {
        const b = f[j];
        if (nested && (a & b) !== b) continue outer;
        if (!covers(values[a], values[b])) continue outer;
      }
      f[i] = a;
      visit(i+1, total+sums[a], Math.max(shortfall, sums[i]-sums[a]));
    }
  }
  visit(1, 0, 0);
  let best = -1;
  const frontier = [];
  for (const [limit, total] of [...measures].sort((a,b) => a[0]-b[0])) {
    if (total > best) frontier.push([limit, total]);
    best = Math.max(best, total);
  }
  for (const x of [maximum, minimax]) if (x) validate(values, x.f, nested);
  return {nested, edges, bad, raw: sums.reduce((a,b) => a+b), count, maximum, minimax, frontier};
}
