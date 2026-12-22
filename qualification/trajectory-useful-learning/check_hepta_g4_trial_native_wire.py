"""Read saved real native wire bytes, without claiming they are current capabilities.

Usage: python3 -B check_hepta_g4_trial_native_wire.py NATIVE_OUTPUT_DIRECTORY
No model forward, fit, owner mutation or measurement is performed here.
"""
import hashlib
import json
from pathlib import Path
import sys

import hepta_g4_trial_record as record
import hepta_g4_trial_bridge as bridge
from test_hepta_g4_trial_bridge import Fixture, pin

def main(directory):
    directory = Path(directory)
    names = ("native-g4-initial.json", "native-g4-current.json", "native-g4-no-change.json")
    raw = {name: (directory / name).read_bytes() for name in names}
    initial, current = record.current_pair(raw[names[0]], raw[names[1]])
    unchanged = record.read_record(raw[names[2]])
    if not initial["binding"]["has_action_change"] or unchanged["binding"]["has_action_change"]:
        raise ValueError("actual native cases do not cover both action-change outcomes")
    fixture = Fixture(native=initial)
    # Use the actual saved second observation instead of Fixture's synthetic tail.
    frozen = bridge.prepare_reservation_payload(
        fixture.plan, raw[names[0]], raw[names[1]], fixture.inventory, fixture.schema, pin("native-wire"))
    try:
        bridge.prepare_reservation_payload(
            fixture.plan, raw[names[2]], raw[names[2]], fixture.inventory, fixture.schema, pin("no-change"))
    except record.Unavailable as error:
        if "NoActionChange" not in str(error):
            raise
    else:
        raise ValueError("NoActionChange incorrectly created a gain trial")
    result = dict(schema="hepta.g4-trial-saved-native-wire-check.v1", result="PASS",
                  input_files={name: dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
                               for name, data in raw.items()},
                  parameter_update=frozen["reserve_payload"]["proposal"]["update_digest"],
                  observed_tail_advanced=int(current["observation"]["journal_sequence"]) >
                                         int(initial["observation"]["journal_sequence"]),
                  only_saved_wire_interoperability=True, current_owner_authority=False,
                  new_model_execution=False, new_measurement=False,
                  production_activation=False)
    if not result["observed_tail_advanced"]:
        raise ValueError("native observation did not cover actual inference tail advancement")
    print(json.dumps(result, indent=2, sort_keys=True))

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("native evidence directory required")
    main(sys.argv[1])
