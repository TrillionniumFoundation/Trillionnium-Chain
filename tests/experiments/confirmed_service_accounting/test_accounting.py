"""Accounting invariants and exact retained outcomes, including absent evidence."""
from itertools import product
import unittest

from ledger import HERE, calculate, grant_status, possible, receipt, release_key, render


class Semantics(unittest.TestCase):
    def test_same_bytes_can_have_separate_observed_histories(self):
        key=release_key({"network":"n","genesis":"g"},"p","v","a","img")
        obs=[[56,"i",56,0,0,12,False],[61,"j",61,5,10,12,False],[62,"k",62,6,12,12,True]]
        first=receipt(key,"tx",obs)
        duplicate=receipt(key,"tx",obs)
        obs[2][1]="another tip"
        second=receipt(key,"tx",obs)
        self.assertEqual((len({first,duplicate}),len({first,duplicate,second})),(1,2))
        self.assertEqual(len({x[0] for x in (first,second)}),1)
        other=release_key({"network":"n","genesis":"other"},"p","v","a","img")
        self.assertNotEqual(key,other)

    def test_requires_the_full_fixture_observation(self):
        obs=[[56,"i",56,0,0,12,False],[61,"j",61,5,10,12,False]]
        with self.assertRaises(ValueError):
            receipt("v","tx",obs)
        with self.assertRaises(ValueError):
            receipt("v","tx",obs+[[62,"k",62,6,10,12,False]])

    def test_grants_do_not_extend_past_withdrawal(self):
        rows=[[1,120,123,False],[2,124,136,False],[3,126,136,True]]
        self.assertEqual([grant_status(rows,i) for i in (122,123,124,126,136)],
                         [(1,"current"),(1,"lifetime"),(2,"current"),(3,"withdrawn"),(3,"lifetime")])

    def test_all_ternary_evidence_and_required_subsets_of_four(self):
        names=set(range(4))
        runs=0
        for values in product((True,False,None),repeat=4):
            passed={i for i in names if values[i] is True}
            failed={i for i in names if values[i] is False}
            for mask in range(16):
                required={i for i in names if mask & (1<<i)}
                actual=possible(names,required,passed,failed)
                self.assertEqual(sum(actual["assignments_by_count"].values()),2**values.count(None))
                self.assertEqual(actual["support"],[sum(values[i] is True for i in required),
                                                    sum(values[i] is not False for i in required)])
                runs+=1
        self.assertEqual(runs,1296)
        with self.assertRaises(ValueError):
            possible(names,names,{1},{1})


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report,cls.files=calculate()
        cls.main=cls.report["continuous_and_mixed"]
        cls.panel=cls.report["controlled_alternatives"]

    def test_snapshot(self):
        self.assertEqual(render(self.report),(HERE/"results.json").read_bytes())
        self.assertEqual(render(self.files),(HERE/"inputs.json").read_bytes())

    def test_continuous_history(self):
        h=self.main["history"]
        self.assertIsNone(h["pre_intake_submissions"])
        self.assertEqual([e["publication_heights"] for e in h["events"]],[[56,62],[184,190],[]])
        self.assertEqual(h["events"][2]["refusal"],"PUBLIC_EVAL_ADOPTION")
        self.assertEqual((h["blocks"],h["empty"],h["linked_local_compositions"]),(318,307,2))
        self.assertEqual(self.main["between_confirmations_seconds"],1280)
        for label,n in [("0",0),("1",176),("8",1408)]:
            t=self.main["process_samples"][label]
            self.assertEqual((t["confirmed_transfers"],t["confirmed_releases"]),(n,2))

    def test_no_cross_history_join(self):
        p=self.main["prefixes"]
        self.assertEqual((p["confirmed_release_slots"],p["distinct_branch_receipts"],
                          p["distinct_release_models"]),(32,6,2))
        m=self.main["materialization"]
        self.assertEqual((m["exact_read_receipt_pairs"],m["pairs_if_joined_by_release_alone"]),(32,96))
        self.assertEqual(m["other_generation_in_outer_request"],4)
        self.assertEqual(sum(b["linked_reads"] is None for b in p["per_branch"]),4)

    def test_separate_confirmed_children_and_cell_selection(self):
        d=self.panel
        self.assertEqual((d["procedures"],d["raw_confirmed_slots"],d["unique_branch_receipts"]),(7,28,7))
        self.assertEqual((len(d["alternatives"]),len(d["retained_A"]),len(d["historical_gain"])),(6,4,3))
        self.assertEqual(d["both"],["coordinate","joint"])
        self.assertEqual(d["both_and_tied_dictionary_all_three"],["joint"])
        self.assertEqual(d["local_gate_by_height"],{"189":[],"190":["joint"]})
        self.assertTrue(all(not t["strict_wins"] for t in d["quality_comparisons"]["retrospective"]))
        self.assertEqual(d["local_readback"]["child_reads"],4)
        self.assertFalse(d["local_readback"]["selected_child_at_trace_end"])

    def test_repeated_payment_observations_are_local(self):
        s=self.report["independent_storage"]
        self.assertEqual((s["complete"],s["held_unknown"],s["distinct_acceptance_tx"]),(36,4,44))
        self.assertEqual((s["payment_slots"],s["reopened_slots"],s["distinct_confirmation_keys"]),
                         (144,144,144))
        self.assertIsNone(s["model_payable"])
        self.assertIsNone(s["model_paid"])

    def test_recovery_output(self):
        x=self.report["ordinary_transfers"]
        self.assertEqual((x["inserted_across_fresh_sinks"],x["retry_matches"]),(33280,3584))
        self.assertEqual((x["ordinary_receipts_per_replay"],x["distinct_terminal_digests"]),(2560,1))

    def test_unobserved_stays_unknown(self):
        data=self.report["conditional_examples"]
        self.assertEqual(data["plus_unknown_external_use"]["support"],[0,1])
        self.assertEqual(data["continuous_plus_unknown_external_use"]["support"],[0,2])
        self.assertEqual(data["plus_unknown_external_use_and_payment"],{"0":3072,"1":1024})
        for k in ("observed_external_use","observed_external_payment","observed_independent_gain",
                  "common_elapsed_seconds","effective_updates_per_second"):
            self.assertIsNone(data[k])


if __name__=="__main__":
    unittest.main()
