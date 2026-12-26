"""Read stable copies only. Rebuild M12 event roots and cross-check TCA3/TCR1 counters."""
from contextlib import closing
import hashlib
from pathlib import Path
import shutil
import sqlite3
import tempfile

from build import require


def copy_db(original, work):
    p = work / original.name
    for suffix in ("", "-wal", "-journal"):
        candidate = Path(str(original) + suffix)
        if candidate.is_file():
            shutil.copyfile(candidate, Path(str(p) + suffix))
    # No child has the database open. SQLite may create a new shared-memory
    # index in this throwaway directory. The observed owner is untouched.
    db = sqlite3.connect(p.as_uri()+"?mode=ro", uri=True)
    db.execute("pragma query_only=on")
    require(db.execute("pragma quick_check").fetchall()==[("ok",)], "SQLite copy")
    return closing(db)


def snapshot(owner):
    with tempfile.TemporaryDirectory(prefix="budget-copy-") as tmp:
        work = Path(tmp)
        with copy_db(owner/"journal.sqlite", work) as db:
            seq, root = db.execute("select sequence,root from native_budget_meta_v1").fetchone()
            prev = bytes(32)
            codes = []
            for i, payload, recorded in db.execute(
                    "select sequence,payload,root from native_budget_events_v1 order by sequence"):
                require(i == len(codes)+1, "journal sequence")
                wire = (b"pon-native-owner-six-lane-budget-v1" + prev + i.to_bytes(8,"little")
                        + len(payload).to_bytes(8,"little") + payload)
                prev = hashlib.sha256(wire).digest()
                require(prev == recorded, "journal root")
                codes.append(str(payload[0]))
            require(len(codes) == seq and root == prev, "final journal root")
        with copy_db(owner/"owner/versions.sqlite", work) as db:
            generation, = db.execute("select generation from metadata").fetchone()
            events = [r[0] for r in db.execute("select status from version_events order by generation")]
            duties = [r[0] for r in db.execute("select status from version_duties")]
            require(events == [0,1][:generation] and len(events) == generation, "catalog transition")
            require(duties == events[-1:], "catalog duty")
        with copy_db(owner/"owner/objects/retention.sqlite", work) as db:
            rows = db.execute("select status,initial_bytes,repair_bytes,reserved from obligations order by position").fetchall()
            repair = db.execute("select amount,complete from repairs order by rowid").fetchall()
            require(all(r[1]==1 for r in repair), "uncommitted repair")
            require(sum(r[0] for r in repair)==sum(r[2] for r in rows), "repair conservation")
        return dict(sequence=seq, journal=root.hex(), events="".join(codes), generation=generation,
                    objects=[list(x) for x in rows], repairs=sorted(r[0] for r in repair))
