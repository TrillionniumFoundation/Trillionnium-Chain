"""Independent finite checks for the workload, predictions and retained native measurements."""
import json
import unittest

from growth import LIMIT, budget, fit, forecast, predicted
from run import digest
from archive import decode,encode
from verify import (HERE, OLD, ORDER, counters, describe, generated, packed, pool_progress,
                    populated, sample, verified, verify_history)


class Schedule(unittest.TestCase):
    def test_original_failure_record(self):
        failed=json.loads((HERE/"first-attempt.json").read_bytes())
        src=(HERE/"run.py").read_text()
        previous=src[:src.index('        ("fn ledger(state: &State,')] + (
            '        ("h.min(10) * count","loaded(h) * count"),\n') + src[src.index('        ("let restart=arm'):]
        self.assertEqual(digest(previous.encode()),failed["script"])
        now=generated(OLD).decode()
        restored=(now[:now.index("        h.min(20) as usize")]+"        h as usize\n    );"+now[now.index("\n}\n\nstruct Batch"):])
        restored=restored.replace(", archive:&[(Hash,Vec<u8>)], genesis:Hash","")
        restored=restored.replace("ledger(&x.2,h,size,&archive,cfg.genesis());","ledger(&x.2, h, size);")
        self.assertEqual(digest(restored.encode()),failed["caller"])
        self.assertEqual(restored.splitlines()[58].strip(),"assert_eq!(")
        self.assertEqual((failed["left"],failed["right"]),(20,21))
        self.assertFalse(failed["included_in_measurements"])

    def test_exact_rewards(self):
        for b in set(ORDER):
            pending={}
            realized=0
            for h in range(1,129):
                realized+=pending.pop(h-20,0)
                pending[h]=1000+299*b*populated(h)
                k=max(0,h-20)
                self.assertEqual(len(pending),min(h,20))
                self.assertEqual(realized,1000*k+299*b*(10*(k//16)+min(k%16,10)))
                self.assertEqual(set(pending),set(range(k+1,h+1)))

    def test_nonce_and_query_indices(self):
        for n in (16,32,64,128):
            batches=[]
            due={5:[],6:[]}
            for h in range(1,n+1):
                num=lambda j:10*(j//16)+min(10,j%16)
                self.assertEqual(len(batches),num(h-1))
                if populated(h):
                    batches.append(h)
                for lag in (5,6):
                    if populated(h-lag):
                        self.assertEqual(batches[num(h-lag-1)],h-lag)
                        due[lag].append(h-lag)
            self.assertEqual(len(batches),10*(n//16))
            self.assertEqual(due,{5:batches,6:batches})

    def test_no_changed_assertion_on_nodes(self):
        old=OLD.generated(OLD.REPLAY).decode()
        new=generated(OLD).decode()
        for token in (".admit(", ".activate_observed(", ".confirmations(", ".expected_target(",
                      "assert_eq!(x, y)", "assert_eq!(all, done)", "assert_eq!(o.confirmed, confirmed)",
                      "assert_eq!(root(&x.2)", "assert_eq!(node.packet(*block)", "assert_eq!(o.required_work_delta"):
            self.assertGreater(old.count(token),0)
            self.assertEqual(old.count(token),new.count(token))

    def test_fit_holds_out_later_data(self):
        series=[dict(h=h,stage_wall_ns=(20 if populated(h) else 11)+3*h) for h in range(1,129)]
        series[0]["stage_wall_ns"]=1000
        beta=fit(series,"stage")
        self.assertEqual(beta,[11,20,3])
        for x in series[16:]:
            self.assertEqual(forecast(beta,x["h"]),x["stage_wall_ns"])
            x["stage_wall_ns"]*=10
        self.assertEqual(fit(series,"stage"),beta)

    def test_cumulative_shape(self):
        for batch in (64,256):
            model=list(predicted(batch,128,1600))
            visits=0
            windows=[]
            for n,x in enumerate(model,1):
                visits+=sum(x["packet_lookups"])
                self.assertEqual(visits,3*n*(n-1)//2+11*n-5)
                if n%16==0:
                    windows.append(sum(sum(p["packet_bytes_observed"]) for p in model[n-16:n]))
            step=48*(49508*16+201*batch*10)
            self.assertEqual(windows[1]-windows[0],step+5*49508)
            for j in range(2,len(windows)):
                self.assertEqual(windows[j]-windows[j-1],step)

    def test_small_subset_enumeration(self):
        from itertools import product
        # A large synthetic per-entry charge forces choices within the first cycle.
        n=14
        overhead=340000
        for batch in (64,256):
            selections=[]
            lookups=[]
            for h in range(1,n+1):
                visits=list(range(1,h))
                lookups.extend(visits*3+visits[-1:]*5+[h]*6)
            score=[lookups.count(h)-1 for h in range(1,n+1)]
            for flags in product((0,1),repeat=n):
                cost=sum(f*(overhead+49508+201*batch*populated(i+1)) for i,f in enumerate(flags))
                if cost<=LIMIT:
                    selections.append(len(lookups)-sum(f*s for f,s in zip(flags,score,strict=True)))
            self.assertEqual(min(selections),budget(batch,n,overhead)["fixed_subset_miss_floor"])

    def test_explicit_lookup_lists(self):
        # Enumerate the fitted multiplicities without any prefix formula.
        for b in (64,256):
            for overhead in (1024,1408,1600,2100,10120):
                held=set()
                used=0
                width=lambda h:49508+b*201*populated(h)
                for h,x in enumerate(predicted(b,128,overhead),1):
                    before=list(range(1,h))
                    previous=before[-1:]
                    misses=[]
                    for i,visits in enumerate((before*2+previous*5+[h]*4,before+[h]*2)):
                        self.assertEqual(x["packet_lookups"][i],len(visits))
                        self.assertEqual(x["packet_bytes_observed"][i],sum(map(width,visits)))
                        fresh=0
                        for entry in visits:
                            if entry in held:
                                continue
                            fresh+=1
                            charge=width(entry)+overhead
                            if len(held)<64 and charge+used<=LIMIT:
                                held.add(entry)
                                used+=charge
                        misses.append(fresh)
                    self.assertEqual(misses,x["packet_computations"])
                    self.assertEqual([len(held),used],x["packet_pool"])


class Native(unittest.TestCase):
    def test_original_short_model(self):
        for batch in (64,256):
            predictions=list(predicted(batch,16,1600))
            for i in range(8):
                group=packed(OLD.HERE/f"observations/group-{i}.json")
                s=next(v for v in group if v["arm"]==1)
                if s["batch"]!=batch:
                    continue
                for h,(p,values) in enumerate(zip(s["probes"],s["rows"],strict=True)):
                    for phase in (0,1):
                        row=counters(p[2+phase],phase,values[5+phase])
                        for k in ("packet_bytes_observed","delta_rows_observed","record_calls","packet_computations"):
                            self.assertEqual(predictions[h][k][phase],row[k])

    def test_unavailable_pool(self):
        bad=[0]*6
        bad[3]=LIMIT+1
        with self.assertRaises(ValueError):
            pool_progress(None,[[0]*6,bad,bad])
        with self.assertRaises(ValueError):
            pool_progress([2]*6,[[1]*6]*3)

    def test_native(self):
        records,same=verified(HERE/"observations")
        self.assertEqual([n for n,_ in records],list(ORDER))
        self.assertTrue(all(same.values()))
        self.assertEqual(describe(HERE/"observations"),json.loads((HERE/"summary.json").read_bytes()))

    def test_held_out_counts(self):
        runs,_=verified(HERE/"observations")
        for n,rows in runs:
            self.assertEqual(len(rows),128)
            self.assertEqual(sum(r["packet_hits"]+r["packet_computations"] for r in rows),25787)
            for r in rows:
                a,b=r["admit"],r["activate"]
                self.assertEqual((a["verify_history_calls"],b["verify_history_calls"]),(2,1))
                for k in ("publish_calls","execute_calls","execution_parent_checked_apply"):
                    self.assertEqual((a[k],b[k]),(1,0))
            if n==256:
                self.assertEqual([rows[i-1]["pools"][-1][2] for i in (49,50,58,59,128)],
                                 [49,49,49,50,50])
            else:
                self.assertEqual([rows[i-1]["pools"][-1][2] for i in (63,64,65,128)],[63,64,64,64])
        for b,r in describe(HERE/"observations")["loads"].items():
            for key,x in r["predictions"]["disagreements"].items():
                self.assertEqual(x["holdout"],108 if key=="delta_rows_observed" else 0)
            self.assertEqual(r["secondary_maturity_model"],dict(new_rows=792,first=None,heights=0))
            self.assertEqual(r["walks"]["non_genesis_visits"],24640)

    def test_encoded_records(self):
        paths=list((HERE/"observations").glob("*.z64"))
        self.assertEqual(len(paths),6)
        for file in paths:
            text=file.read_bytes()
            original=decode(text)
            self.assertEqual(decode(encode(original)),original)
            with self.assertRaises(ValueError):
                decode(text.replace(digest(original).encode(),b"0"*64,1))

    def test_independent_rejections(self):
        folder=HERE/"observations"
        meta=packed(folder/"receipt.json")
        hist=packed(folder/"history-64.json")
        s=packed(folder/"sample-0.json")
        s["probes"][-1][-1][-1][0]+=1
        with self.assertRaises(ValueError):
            sample(s,meta["runs"][0],hist,meta["height"])
        hist["final"][0][4]=False
        with self.assertRaises(ValueError):
            verify_history(hist,meta["height"],64)


if __name__=="__main__":
    unittest.main()
