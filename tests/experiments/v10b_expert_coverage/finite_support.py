"""Independent free-row assignment check with both internal and external references."""
from itertools import product
from fractions import Fraction

from replay_coverage import audit
from coverage_fit import check,compact


def sweep():
    # The first two rows share one file. Relabeling success by one loses no correctness pattern.
    rows = [dict(label=1,file=k) for k in ("a","a","b")]
    options = list(product((0,1),repeat=3))
    absent,internal,external,total = 0,0,0,0
    for experts in product(options,repeat=3):
        for ref in options:
            predicted = experts[0]
            result = audit(rows,predicted,experts,ref)
            top = None
            for assignment in product(range(3),repeat=3):
                d = [experts[j][i]-ref[i] for i,j in enumerate(assignment)]
                a,b = d[0]+d[1],d[2]
                item = (int(a>0)+int(b>0),-int(a<0)-int(b<0),a+2*b)
                if top is None or item>top:
                    top = item
                total += 1
            wins,losses,gain,_,_ = result["ceiling"]
            check(top==(wins,-losses,4*Fraction(*gain)),"all feasible row assignments")
            if ref in experts:
                internal += 1
                check(not losses and result["possible_files"]==wins,"retained reference")
            else:
                external += 1
                absent += losses>0
    return dict(assignments=total,internal=internal,external=external,external_forced_loss=absent)


if __name__=="__main__":
    import sys
    sys.stdout.buffer.write(compact(sweep()))
