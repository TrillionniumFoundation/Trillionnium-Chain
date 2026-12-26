"""Retained native evidence and local unit tables. No production data."""
from contextlib import closing
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import audit
import checkpoint as cp
from coordinator import database, read_rows, review, rows_for


def local_unit_source(tmp):
    tips = [f"unit-{h}" for h in range(10)]
    for h in range(1,10):
        sample = None
        if h>6:
            rows = [dict(transaction=f"local-row-{h}-{i}", observed_tip=tips[h],
                         observed_height=h, included_height=h-6, depth=6,
                         confirmed=True, execution_authority=False, finalized=False, reorged=False)
                    for i in range(256)]
            sample = dict(ancestry_checked=h, distinct_bodies_checked=1, observations=rows)
        (tmp/f"answers-{h}").write_text(json.dumps(sample))
    cp.reference(tmp, tips)
    return tips


class Checkpoints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw, cls.prior, *_ = audit.inputs()
        cls.pairs, cls.boundaries = audit.validate(cls.raw, cls.prior)

    def test_native_records(self):
        for _, dual in self.pairs:
            self.assertEqual(dual["native_observations"], [5120,5120])
            self.assertEqual(dual["retry_matches"], 2560)
            self.assertEqual((dual["b_journal"], dual["b_sink"]), (2560,2560))
            self.assertEqual((dual["journal_rereads"],dual["sink_rereads"]), (14080,14080))
        self.assertEqual((self.boundaries["b_journal"],self.boundaries["b_sink"]), (3328,2304))

    def test_native_shared_code(self):
        source = (audit.BASE/"coordinator.py").read_text()
        current = (audit.HERE/"reader.py").read_text()
        for begin, end in (("        workers = ", '        mark("start")'),
                           ("        while a < 16:", "            event[4], event[5] = "),
                           ("            with journal:\n                update = ", "        final = [")):
            block = source[source.index(begin):source.index(end,source.index(begin))]
            self.assertIn(block,current)

    def test_offline_checkpoint_label(self):
        lines = self.raw.splitlines()
        last = json.loads(lines[-1])
        last["episodes"][0]["checkpoint"][-1] += 1
        with self.assertRaises(ValueError):
            audit.validate(b"\n".join(lines[:-1]+[json.dumps(last).encode()]),self.prior)

    def test_startup_cost_formula(self):
        # Logical work lower bound only. No database changes or simulated faults.
        for n in range(1,101):
            rows = list(range(1,n+1))
            self.assertEqual(sum(rows), n*(n+1)//2)
            self.assertEqual(sum(min(k,1) for k in rows), n)
            self.assertLessEqual(n, sum(rows))

    def test_application_transaction(self):
        with tempfile.TemporaryDirectory() as name:
            tmp = Path(name)
            with patch.object(cp,"PLAN",tmp/"reference"):
                tips = local_unit_source(tmp)
                with closing(database(tmp/"journal", "outbox")) as journal:
                    for h in range(1,10):
                        rows = rows_for(h,tips[h],json.loads((tmp/f"answers-{h}").read_bytes()))
                        with journal:
                            journal.execute("INSERT INTO steps VALUES (?,?,?,0)", (h,tips[h],len(rows)))
                            journal.executemany("INSERT INTO outbox VALUES (?,?,?,?)",rows)
                        for label in ("rows", "pending", "sink", "retry"):
                            committed = label in ("sink", "retry")
                            with closing(database(tmp/"app","delivered")) as db:
                                cp.initialize(db)
                                inserted, matched, rollback = cp.apply(db,h,rows,f"{label}{h}")
                                self.assertEqual(rollback,not committed)
                                self.assertEqual(inserted, len(rows)*(label=="sink"))
                                self.assertEqual(matched, len(rows)*(label=="retry"))
                            with closing(database(tmp/"app","delivered")) as db:
                                self.assertEqual(cp.position(db), h if committed else h-1)
                                self.assertEqual(read_rows(db,"delivered",h), rows if committed else [])
                                candidate, _, _ = cp.bounded(journal,db,tmp,tips)
                                self.assertEqual(candidate, review(journal,db,tmp,tips))
                        with journal:
                            journal.execute("UPDATE steps SET ack=1 WHERE h=?", (h,))


if __name__ == "__main__":
    unittest.main()
