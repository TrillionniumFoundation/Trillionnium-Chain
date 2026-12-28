"""Compare the eight model budgets with real serial TSF1 + TCJ1 calls.

Run from this directory with PYTHONPATH pointing to the checked-out
scripts/cell_transition plus staged_fetch.py. Pass the observations.json
path as the sole argument. This is a fixture check, never a timing test.
"""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import staged_fetch
from cell_transition import _project
from journal import Journal
from staged_fetch import Limits, Stage
from test_cell_transition import SIZE, fixture


def verify_serial(model):
    a, b = fixture(), fixture(84, 3)
    old, new = [_project(*payload[:2]) for payload in (a, b)]
    for key, members in (("old_order", old), ("new_order", new)):
        if [m.locator.hex()[:8] for m in members] != model[key]:
            raise RuntimeError("roster mismatch")
    previous = {k for m in old for k in m.chunks}
    keys = [k for m in new for k in m.chunks if k not in previous]
    if [k.size for k in keys] != model["new_chunk_lengths"]:
        raise RuntimeError("unexpected delta")
    result = {}
    for name, scenario in model["scenarios"].items():
        limits = Limits(**scenario["limits"])
        cases = []
        for stop in (None, 0, 1, 2):
            with TemporaryDirectory() as folder:
                root = Path(folder)
                for k in keys:
                    (root / k.legacy.hex()).write_bytes(b[2](k))
                owner = Journal.create(root / "current", 5 * SIZE)
                owner.switch(0, *a)
                stage = Stage.create(root / "staging", *b[:2], limits)
                real = staged_fetch._read_source
                interrupted = False

                def once(directory, key):
                    nonlocal interrupted
                    if not interrupted and stop is not None and keys[stop] == key:
                        interrupted = True
                        return None
                    return real(directory, key)

                expected_probes = 3 + (stop is not None)
                expected_bytes = 32772 + ((1 + keys[stop].size) if stop is not None else 0)
                expect = (scenario["publication_reachable"]
                          and limits.probes >= expected_probes
                          and limits.reserved >= expected_bytes)
                try:
                    with patch("staged_fetch._read_source", once):
                        try:
                            stage.switch(owner, 1, [root])
                        except FileNotFoundError:
                            owner = Journal.open(root / "current", 5 * SIZE, 1, a[1])
                            stage = Stage.open(root / "staging", *b[:2], limits)
                            stage.switch(owner, 1, [root])
                    published = True
                except ValueError as e:
                    if str(e) != "stage budget":
                        raise
                    published = False
                if published != expect:
                    raise RuntimeError(name, stop, published, expect)
                Journal.open(root / "current", 5 * SIZE, 1 + int(published),
                             b[1] if published else a[1])
                usage = stage.usage()
                if published and (usage.probes, usage.reserved, usage.retained) != (
                        expected_probes, expected_bytes, 32769):
                    raise RuntimeError("serial receipt", name, stop, usage)
                cases.append(dict(interrupted_ordinal=stop, reached_interruption=interrupted,
                                  expected=expect, published=published, **usage.__dict__))
        result[name] = cases
    return {"scope": "Serial fixture paths only. No exhaustive refinement claim.",
            "scenarios": result, "checked": sum(map(len, result.values()))}


if __name__ == "__main__":
    print(json.dumps(verify_serial(json.loads(Path(sys.argv[1]).read_text())),
                     sort_keys=True, indent=2))
