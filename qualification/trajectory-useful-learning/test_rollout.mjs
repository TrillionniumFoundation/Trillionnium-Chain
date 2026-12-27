import { qualify, validate } from './rollout.mjs';

function expect(x) {
  if (!x) throw new Error('fixture');
}
function rejects(fn) {
  let threw = false;
  try { fn(); } catch { threw = true; }
  expect(threw);
}

// Independent Cartesian product. Compare every pair, with no partial pruning.
export function audit(v) {
  const n = v.length - 1;
  const f = [0];
  const metrics = [[], []];
  const totals = v.map(row => row ? row.reduce((a,b) => a+b, 0) : 0);
  let visited = 0;
  const pairs = [];
  for (let a=1; a<n; a++) for (let b=a+1; b<=n; b++)
    if ((a|b)===b) pairs.push([a,b]);
  function visit(i) {
    if (i < n) {
      for (let a=i; a; a=(a-1)&i) {
        f[i] = a;
        visit(i+1);
      }
      return;
    }
    visited++;
    f[n] = n;
    let nested = true;
    for (const [a,b] of pairs) {
      const x = f[a], y = f[b];
      if ((x|y)!==y) nested = false;
      for (let j=0; j<v[x].length; j++) if (v[x][j]>v[y][j]) return;
    }
    const t = f.map(a=>totals[a]);
    const pair = [t.reduce((a,b)=>a+b),Math.max(...totals.map((s,k)=>s-t[k]))];
    metrics[0].push(pair);
    if (nested) metrics[1].push(pair);
  }
  visit(1);
  for (let j=0; j<2; j++) {
    const r = qualify(v,!!j), m = metrics[j];
    expect(m.length===r.count);
    if (m.length) {
      const frontier = [];
      for (const [total,d] of m.sort((a,b)=>a[1]-b[1] || b[0]-a[0])) {
        if (!frontier.length || frontier.at(-1)[1]<total) frontier.push([d,total]);
      }
      expect(JSON.stringify(frontier)===JSON.stringify(r.frontier));
      expect(r.maximum.total===frontier.at(-1)[1] && r.minimax.shortfall===frontier[0][0]);
    } else expect(!r.maximum && !r.minimax && !r.frontier.length);
  }
  return visited;
}

for (let t=0;t<128;t++) {
  const table = [null,...Array.from({length:7},(_,j)=>[(t>>j)&1])];
  expect(audit(table)===27);
}
const bad = [null,[2,1],[1,2],[1,1]];
expect(qualify(bad).count===0);
expect(qualify([null,[4]]).count===1);
const equal = [null,...Array.from({length:7},()=>[4,0])];
expect(qualify(equal).count===27 && qualify(equal,true).count===1);
expect(audit(equal)===27);
rejects(()=>qualify([null,[1],[2]]));
rejects(()=>qualify([null,[-1]]));
rejects(()=>qualify([null,[1],[],[3]]));
rejects(()=>qualify([null,[NaN]]));
rejects(()=>validate(equal,[0,1,2,5,4,5,6,7]));
rejects(()=>validate(equal,[0,1,2,3,4,1,6,7],true));
