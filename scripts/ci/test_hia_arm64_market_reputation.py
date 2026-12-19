"""Corpus/typed packing/ELF admission controls, not native ARM execution."""
import os
import struct
import unittest

from hia_arm64_market_reputation import ROWS, TIERS, corpus, elf, pack_outputs, same_outputs, score_rows


class MarketDiagnosticControls(unittest.TestCase):
    def control_outputs(self):
        # Inert parser input only; actual verdicts must come from executables.
        tiers = [2]*TIERS
        tiers[5000:8000] = [1]*3000
        tiers[8000:10001] = [0]*2001
        return ("\n".join(map(str, tiers + [10000,9100,8500,200,0,0,0,1,0,0]
                                      + [0]*(ROWS-TIERS-10)))+"\n").encode()

    def test_exact_compact_extent_and_determinism(self):
        request, data = corpus()
        self.assertEqual((len(request), len(data)), (484483, 45136))
        self.assertEqual(len(request.splitlines()), ROWS)
        self.assertEqual(tuple(struct.iter_unpack("<4H", data)), tuple(score_rows()))

    def test_refuse_truncated_noncanonical_mismatch(self):
        raw = self.control_outputs()
        out = pack_outputs(raw)
        same_outputs(out, out)
        for bad in (raw[:-1], b"02"+raw[1:], b"3"+raw[1:], raw.replace(b"\n", b"\r\n", 1), raw+b"0\n"):
            with self.assertRaises(ValueError):
                pack_outputs(bad)
        with self.assertRaises(ValueError):
            same_outputs(out, out[:-1]+bytes([out[-1]^1]))

    def test_object_architecture_gate(self):
        raw = bytearray(64)
        raw[:7] = b"\x7fELF\x02\x01\x01"
        struct.pack_into("<HHI", raw, 16, 1, 183, 1)
        self.assertEqual(elf(raw, {1})["machine"], 183)
        struct.pack_into("<H", raw, 18, 62)
        with self.assertRaises(ValueError):
            elf(raw, {1})

    @unittest.skipUnless(os.uname().machine == "x86_64", "local no-ARM guard only")
    def test_x64_cannot_claim_hosted_arm(self):
        from hia_arm64_market_reputation import require_arm
        with self.assertRaisesRegex(ValueError, "actual hosted Linux AArch64"):
            require_arm()


if __name__ == "__main__":
    unittest.main()
