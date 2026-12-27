// Offline evidence for one fixed policy, scored on new paired binary outcomes.
function requireValid(ok) {
  if (!ok) throw new Error('paired evidence');
}

export function upper(wins, losses) {
  for (const n of [wins, losses])
    requireValid(Number.isInteger(n) && n >= 0 && n <= 4096);
  const n = wins + losses;
  requireValid(n <= 4096);
  const den = 1n << BigInt(n);
  let p = 1n, a = 0n;
  // Tail from wins through n, by symmetry equal to 0 through losses.
  for (let i = 0; i <= losses; ++i) {
    a += p;
    p = p * BigInt(n-i) / BigInt(i+1);
  }
  return {num: a, den};
}

export function joint(f, rows) {
  const n = f.length - 1;
  requireValid([1,3,7,15].includes(n) && f[0] === 0 && f[n] === n);
  const d = rows[1]?.[0]?.length;
  requireValid(rows.length === n + 1 && rows[0] === null &&
               Number.isInteger(d) && d >= 1 && d <= 128);
  const m = rows[1].length;
  requireValid(m >= 1 && m <= 4096);
  for (let i=1; i<=n; ++i) {
    requireValid(Number.isInteger(f[i]) && f[i] > 0 && f[i] <= i && (f[i]&i) === f[i]);
    requireValid(Array.isArray(rows[i]) && rows[i].length === m);
    for (const r of rows[i]) {
      requireValid(Array.isArray(r) && r.length === d);
      for (const a of r) requireValid(a === 0 || a === 1 || a === null);
    }
  }
  let weakest = null, protectedEdges = 0, pass = 0, declines = 0, evidence = 0, worst = 0;
  const edges = [];
  for (let i=1; i<=n; ++i) for (let j=i+1; j<=n; ++j) {
    const bit = j ^ i;
    if ((bit & (bit-1)) !== 0) continue;
    const a = f[i], b = f[j], pairs = [];
    for (let k=0; k<d; ++k) {
      let wins = 0, losses = 0, seen = 0;
      for (let h=0; h<m; ++h) {
        const x = rows[a][h][k], y = rows[b][h][k];
        requireValid((x === null) === (y === null));
        if (x === null) continue;
        seen++;
        wins += Number(y > x);
        losses += Number(x > y);
      }
      requireValid(seen > 0);
      pairs.push([seen,wins,losses]);
      if (a === b) continue;
      evidence++;
      declines += Number(losses > wins);
      worst = Math.min(worst,wins-losses);
      const {num,den} = upper(wins,losses);
      if (20n*num <= den) pass++;
      if (!weakest || weakest.num * den < num * weakest.den)
        weakest = {i,j,k,num,den};
    }
    if (a === b) protectedEdges++;
    edges.push({i,j,a,b,pairs});
  }
  if (weakest) {
    weakest.num = String(weakest.num);
    weakest.den = String(weakest.den);
  }
  return {edges,protectedEdges,evidence,pass,declines,worst,weakest,accepted: pass === evidence};
}
