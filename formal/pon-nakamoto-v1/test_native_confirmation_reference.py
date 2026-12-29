"""Positive local accounting fixtures. No consensus or deployment claims."""
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from native_confirmation_reference import active_segment, anchored_document, reference


def schedules(source_commit, observation, segment):
    """Two synthetic completions, one join and its inherited deadline."""
    origin = reference(observation, segment)["reference_score"]
    for delay in (1, 2, 3):
        for gamma in (1, 2):
            first = delay + gamma + 1
            second = 2 * first
            for join in range(delay + 1):
                for receive in range(join, delay + 1):
                    for returning in range(delay + 1):
                        events = []

                        def emit(time, kind, **fields):
                            events.append(dict(seq=len(events) + 1, time=time, kind=kind, **fields))

                        def completion(t, node, task, parent, increment):
                            emit(t-1, "bind", node=node, generation=1, task=task,
                                 parent_score=parent, resource_units=1)
                            emit(t, "ready", task=task, weight=increment,
                                 provider_available=True, resource_units=2)
                            emit(t, "view", node=node, generation=1, view_score=parent+increment)

                        completion(first, "a", "one", origin, 2)
                        emit(first+join, "join", node="b", generation=1, view_score=origin)
                        emit(first+join, "qualify", node="b", generation=1)
                        emit(first+receive, "view", node="b", generation=1, view_score=origin+2)
                        completion(second, "b", "two", origin+2, 3)
                        emit(second+returning, "view", node="a", generation=1, view_score=origin+5)
                        declared = dict(
                            schema="pon-dynamic-participation-v1", source_commit=source_commit,
                            clock_domain="declared_model_ticks", events=events,
                            window=dict(start=0, end=second+delay, complete_events_as_declared=True),
                            bounds=dict(delta_pub=delay, gamma=gamma, maximum_weight=3),
                            initial=dict(reference_score=None, resource_units=0, carry_in_tasks=[],
                                         active=[dict(node="a", generation=1, view_score=origin)]))
                        model = anchored_document(declared, observation, segment)
                        yield model, [first + delay, second + delay]


class ConfirmedReferenceTests(unittest.TestCase):
    def test_nonzero_parent_and_generation(self):
        # The synthetic parent score makes reference, inclusion and delta distinct.
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript("""
                CREATE TABLE blocks(id BLOB PRIMARY KEY,parent BLOB,height INTEGER,chainwork BLOB);
                CREATE TABLE active(tip BLOB,generation INTEGER);
            """)
            score = 0
            for height, weight in enumerate((0, 9, 4, 3, 5, 3, 5, 3, 5)):
                score += weight
                db.execute("INSERT INTO blocks VALUES(?,?,?,?)",
                           (height.to_bytes(32, "big"), (height-1).to_bytes(32, "big") if height else None,
                            height, score.to_bytes(64, "big")))
            tip = (8).to_bytes(32, "big")
            db.execute("INSERT INTO active VALUES(?,?)", (tip, 1))
            db.commit()
            ob = dict(policy="installed-depth-and-required-work", confirmed=True, reorged=False,
                      finalized=False, execution_authority=False, observed_tip=tip.hex(),
                      included_height=2, included_block=(2).to_bytes(32, "big").hex(), observed_height=8,
                      work_delta=f"{24:0128x}", required_work_delta=f"{24:0128x}", depth=6)
            for version in (1, 4, 8):
                db.execute("UPDATE active SET generation=?", (version,))
                db.commit()
                db.execute("BEGIN")
                ob["active_generation"] = version
                segment = active_segment(db, ob)
                db.rollback()
                result = reference(ob, segment)
                self.assertEqual([result[k] for k in ("reference_score", "confirmed_segment_score",
                                                       "successor_delta", "native_generation")],
                                 [37, 28, 24, version])
                self.assertEqual(result["inclusion_parent_score"], 9)
                self.assertEqual(result["inclusion_increment"], 4)
                cases = list(schedules("0"*40, ob, segment))
                self.assertEqual(len(cases), 128)
                for doc, deadlines in cases:
                    self.assertEqual(doc["initial"]["reference_score"], 37)
                    self.assertEqual(doc["window"]["end"], deadlines[-1])
                    self.assertEqual(doc["events"][-1]["view_score"], 42)


if __name__ == "__main__":
    unittest.main()
