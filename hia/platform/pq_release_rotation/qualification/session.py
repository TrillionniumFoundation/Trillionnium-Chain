"""Typed fixture replay; all authorization decisions are actual native calls."""
import copy
from hia.platform.pq_release_rotation.qualification.api import Api


class Session:
    def __init__(self, image, expected_sha256=None):
        self.api = Api(image, expected_sha256)
        self.owner = None
        self.events = {}

    def apply(self, row):
        api = self.api
        kind = row["kind"]
        if kind == "reset":
            candidate = api.bootstrap(bytes.fromhex(row["root"]), bytes.fromhex(row["pin"]), row["at"])
            assert api.r["kind"](candidate) == 1
            if self.owner is not None:
                api.drop_rotation(self.owner)
            self.owner = candidate
            return {"id": row["id"], "state": api.snapshot(self.owner)}
        if kind == "recover":
            events = [copy.deepcopy(self.events[name]) for name in row["events"]]
            for override in row.get("overrides", []):
                assert set(override) == {"index", "at"}
                events[override["index"]]["at"] = override["at"]
            recovered = api.recover(bytes.fromhex(row["root"]), bytes.fromhex(row["pin"]), row["at"],
                                    events, bytes.fromhex(row["checkpoint"]))
            observed = api.rotation_observation(recovered)
            if row["install"] and api.r["kind"](recovered) == 1:
                if self.owner is not None:
                    api.drop_rotation(self.owner)
                self.owner = recovered
            else:
                api.drop_rotation(recovered)
            return {"id": row["id"], "result": observed, "state": api.snapshot(self.owner)}
        assert self.owner is not None
        if kind in ("rotate", "accept"):
            assert row["id"] not in self.events
            self.events[row["id"]] = copy.deepcopy(row)
        if kind == "rotate":
            observed = api.rotate(self.owner, bytes.fromhex(row["root"]), row["old_signatures"],
                                  row["new_signatures"], row["at"])
            return {"id": row["id"], "result": observed, "state": api.snapshot(self.owner)}
        return api.operation(self.owner, row)

    def close(self):
        if self.owner is not None:
            self.api.drop_rotation(self.owner)
            self.owner = None
        assert not self.api.rotation_live and not self.api.live
