import {joint, upper} from './paired_admission.mjs';

function check(ok) {
  if (!ok) throw new Error('test failure');
}
function reject(fn) {
  let failed = false;
  try { fn(); } catch { failed = true; }
  check(failed);
}
for (let n=0; n<=13; ++n) {
  const h = Array(n+1).fill(0n);
  for (let i=0; i<2**n; ++i) {
    let k = 0;
    for (let t=i; t; t &= t-1) ++k;
    h[k]++;
  }
  for (let w=0; w<=n; ++w) {
    const {num,den} = upper(w,n-w);
    check(den===BigInt(2**n) && num===h.slice(w).reduce((a,b)=>a+b));
  }
}
function panel(n) {
  const make = v => Array.from({length:n},()=>[v,v]);
  return [null,make(0),make(0),make(1)];
}
const f = [0,1,2,3];
const pass = joint(f,panel(5));
check(pass.accepted && pass.pass===4 && pass.evidence===4);
const fail = joint(f,panel(4));
check(!fail.accepted && !fail.pass && !fail.declines);
const tie = panel(6);
for (const r of tie[2]) r[1]=1;
const b = joint(f,tie);
check(!b.accepted && b.pass===3 && b.weakest.k===1 &&
      b.weakest.num==='1' && b.weakest.den==='1');
const drop = panel(10);
for (const r of drop[1]) r[0]=1;
for (const r of drop[3]) r[0]=0;
check(joint(f,drop).worst===-10);
const omit = panel(6);
omit[1][1][0]=null;
reject(()=>joint(f,omit));
for (const t of omit.slice(1)) t[1][0]=null;
check(joint(f,omit).accepted);
for (const t of omit.slice(1)) for (const r of t) r[0]=null;
reject(()=>joint(f,omit));
reject(()=>joint([0,1,1,3],panel(6)));
reject(()=>joint(f,panel(0)));
reject(()=>upper(-1,1));
reject(()=>upper(2048,2049));
check(upper(4096,0).num===1n);
check(upper(0,4096).num===2n**4096n);
const q = [0,1,2,1,4,1,2,7];
const data = [null,...Array.from({length:7},()=>[[0]])];
const s = joint(q,data);
check(s.protectedEdges===3 && s.evidence===6 && s.edges.length===9 && !s.accepted);
