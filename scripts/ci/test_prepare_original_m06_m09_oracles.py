"""Structural negative controls for original oracle provisioning."""
import json
import tomllib
import unittest

from scripts.ci.prepare_original_m06_m09_oracles import (LOCK, M06, SHA_LOCK, cargo_artifacts,
                                                        locked_projection, m06_roster)


class OriginalOracleProvisioning(unittest.TestCase):
    def test_projected_ordinary_sha2_binds_every_real_checksum(self):
        original=tomllib.loads(LOCK.read_text())["package"]
        projected=tomllib.loads(locked_projection(original).decode())["package"]
        for row in projected:
            if row["name"] not in SHA_LOCK:
                self.assertEqual(row["dependencies"],["sha2"])
                continue
            [old]=[o for o in original if o["name"]==row["name"] and o["version"]==row["version"]]
            self.assertEqual((row["source"],row["checksum"]),(old["source"],old["checksum"]))
        [sha2]=[row for row in projected if row["name"]=="sha2"]
        self.assertEqual(sha2["dependencies"],["cfg-if","cpufeatures","digest"])
        changed=[dict(o,dependencies=["cfg-if"]) if (o["name"],o["version"])==("sha2","0.10.9") else o
                 for o in original]
        with self.assertRaisesRegex(ValueError,"ordinary lock edges"):
            locked_projection(changed)

    def test_missing_unsuccessful_and_ambiguous_cargo_events_cannot_provision(self):
        def raw(*events):
            return b"\n".join(json.dumps(o).encode() for o in events)
        good={"reason":"build-finished","success":True}
        failed={"reason":"build-finished","success":False}
        msg={"reason":"compiler-artifact","target":{"name":"serde_json"}}
        self.assertEqual(cargo_artifacts(raw(msg,good)),[msg])
        for s in (raw(msg),raw(msg,failed),raw(msg,good,good),raw(good,msg),b"--fake"):
            with self.subTest(s=s),self.assertRaises(ValueError):
                cargo_artifacts(s)

    def test_exact_current_m06_roster_preserves_historical_semantic_profile(self):
        old = LOCK.parent.parent / "tests/fixtures/w1-lifetime-current-v4-lock-d0d9/Cargo.lock"
        old_bytes = old.read_bytes()
        label, historical = m06_roster(old_bytes)
        self.assertEqual((label, historical), ("historical-serde149", M06))
        current_bytes = LOCK.read_bytes()
        label, current = m06_roster(current_bytes)
        if current_bytes == old_bytes:
            self.assertEqual((label, current), ("historical-serde149", M06))
        else:
            self.assertEqual(label, "current-serde157")
            self.assertEqual(current, {**M06, "serde_json": ("1.0.157", ("default", "std"))})
        for changed in (current_bytes + b"\n", old_bytes + b"\n",
                        old_bytes.replace(b'1.0.149', b'1.0.157', 1)):
            with self.subTest(changed=changed[:12]), self.assertRaisesRegex(ValueError, "unknown M06"):
                m06_roster(changed)
