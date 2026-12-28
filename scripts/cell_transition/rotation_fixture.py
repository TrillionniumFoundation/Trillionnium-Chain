"""Only in-memory variants of the candidate synthetic tests. No records for export."""
from copy import deepcopy
from unittest.mock import patch

import test_pn5_continuity as F

T, H, HOUR = F.T, F.H, F.HOUR


def series(index, shift, *, bridge=True, early=True, offset=0, base="base", drift=False):
    original = F.previous.rotated
    put = F.F.Synthetic.put

    def shifted(self, obj):
        if isinstance(obj, dict) and obj.get("schema") == "local-pn5-storage-v1":
            obj["shared_base_sha256"] = H(base)
            for i, item in enumerate(obj["versions"], offset):
                item.update(id=f"test{i}", payload_sha256=H(i), payload_bytes=100+i,
                            dependency_sha256=H(["dependency", i, "other"] if drift else ["dependency", i]))
        elif isinstance(obj, str) and obj in ("manifest0", "manifest1"):
            obj = f"manifest{int(obj[-1])+offset}"
        return put(self, obj)

    def prepared(count):
        manifest, rows, side = original(count)
        for task, row in list(zip(manifest["schedule"], rows, strict=True)):
            if early and task["id"] == "recovery-o0-early-0":
                delta = 3000
            elif bridge and task["cohort"] in T.KINDS and task["window"] == ("early" if index else "late"):
                task, row = deepcopy(task), deepcopy(row)
                key = task["id"].replace(task["window"], "overlap")
                task["id"] = row["id"] = key
                task["operation_sha256"] = row["operation_sha256"] = H([index, key])
                if "effect_sha256" in task["expected"]:
                    task["expected"]["effect_sha256"] = row["result"]["effect_sha256"] = H([key,"effect",index])
                manifest["schedule"].append(task)
                rows.append(row)
                delta = HOUR if index else -HOUR
            else:
                continue
            task["scheduled_unix_ms"] += delta
            for key in ("started_unix_ms","terminal_unix_ms","recorded_unix_ms"):
                row[key] += delta
        return manifest, rows, side

    dst = "recovery-o0-early-0" if early else F.F.DST
    with patch.object(F.previous,"rotated",prepared), patch.object(F.F,"DST",dst), \
         patch.object(F.F.Synthetic,"put",shifted):
        sample = F.instance(index, shift)
    with patch.object(F,"instance",return_value=sample):
        return F.Toy()


class Rotation:
    def __init__(self,shift=71*HOUR,bridge=True,early=True,offset=1,base="base",drift=False):
        self.old = series(0,0,bridge=bridge,early=early)
        self.new = series(1,shift,bridge=bridge,early=early,offset=offset,base=base,drift=drift)
        self.packets = dict(old=self.old.packets,new=self.new.packets)
        start = self.old.samples[0].m[T.S]
        self.plan = dict(schema="local-pn5-rotation-v1",old=self.old.config,new=self.new.config,
                         switch_unix_ms=start+71*HOUR+HOUR//2, retain_until_unix_ms=start+73*HOUR,
                         min_overlap_ms=2*HOUR, max_handoff_gap_ms=HOUR)

    def fetch(self,key):
        return self.old.fetch(key) or self.new.fetch(key)

    def run(self):
        from pn5_rotation import review
        return review(self.plan,self.packets,H(self.plan),self.fetch)


def delayed(x, side, task, clock):
    series = getattr(x,side)
    sample = series.samples[0]
    packet = series.packets[0]
    ack = next(i for i,row in enumerate(packet["observations"]) if row["id"]==task)
    packet["acknowledgments"][ack] = series.ack(sample,sample.rows[task],clock)


def last_ms(x):
    old = x.old.samples[0]
    segment = old.side["monitoring"][1]
    segment[T.E] -= 1
    old.monitor(segment,list(range(segment[T.S],segment[T.E],HOUR))+[segment[T.E]])


def absent_old_read(x):
    old = x.old.samples[0]
    del old.store[old.rows["cell_retrieval-o0-late-0"]["raw_receipt_sha256"]]


def extend_new(x):
    more=series(2,144*HOUR,bridge=False,offset=1)
    x.new.samples.extend(more.samples)
    x.new.config["epochs"].extend(more.config["epochs"])
    x.new.packets.extend(more.packets)
    x.new.seal()
