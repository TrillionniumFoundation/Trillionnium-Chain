"""Check the existing development observers without running any native workload."""
from hashlib import sha256
import sys
from pathlib import Path

from client_calendar import Pattern, check


def verify(root):
    source = root / "v10b_continuous_batches"
    sys.path.insert(0, str(source))
    import dense
    check(Path(dense.__file__).resolve() == (source/"dense.py").resolve(), "selected dense source")
    queries = dense.base.generate()
    compact = dense.generate()
    check(sha256(queries).hexdigest() ==
          "22246632114673206774b80e9bab551bfc42c5c7055cb0a961884857c8d53dcb", "sparse reader")
    check(sha256(compact).hexdigest() ==
          "a70b5e1295656d4c226ab2c63bb9f58f804af2885c4aab2f12b333ad40bdb353", "dense reader")
    for source_text in [queries.decode(), compact.decode()]:
        for text in [
            "let due=10_000_000_000+(h-base-1)*cadence;",
            "let threshold=(10*(h-base)).saturating_sub(120)*1_000_000_000;",
            "if time>=threshold {break;}",
            "let now=cfg.genesis_time()+10*h;",
            "assert!(last>n && last<=208 && last%16==0 && size==256);",
            "let confirmed = depth >= 6 && delta >= required;",
            "let required = 6 * batch.unit;",
            "assert_eq!(number(&consensus::required_work(target).unwrap().bytes()),2);",
            "assert_eq!(o.confirmed, confirmed);",
            'reread("active",&peer,request,&view,cfg,base,anchor);',
            "assert!(refview.now<=now+120);",
        ]:
            check(text in source_text, "clock or check " + text)
        for tag in ["source-admit", "source-activate", "reader-admit", "reader-activate"]:
            check('wall("' + tag + '-before",h,anchor)/1_000_000_000;' in source_text,
                  "elapsed call " + tag)
    check(queries.count(b"if (h-1)%16<10 {size} else {0}") == 2, "sparse loading")
    check(compact.count(b"if carries(h) {size} else {0}") == 2 and
          b"80 + h.min(*LIVE_END.get().unwrap()-6)-128" in compact, "interior loading")
    for j in range(1, 81):
        h = 128 + j
        check(Pattern(10, 6).open(j) == ((h-1) % 16 < 10), "sparse alignment")
        check(Pattern(74, 6).open(j) == (min(h, 208-6) > min(h-1, 208-6)), "interior alignment")
        check(max(10 + (j-1)*10, 10*j-120) == 10*j, "conditional unit-rate clock")
    print("verified both generated observers and 80 nominal opportunities each")


if __name__ == "__main__":
    verify(Path(__file__).resolve().parent.parent)
