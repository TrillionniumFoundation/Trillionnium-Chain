"""Synthetic isolation controls and aggregate checks. Use the full CLI to replay actual rows."""
from fractions import Fraction as F
import json
import unittest

import public_native_fit as fit
import public_native_fit_full as full
import public_native_fit_run as first


def fixture(names):
    return [dict(label=0,file=name,id=str(i)) for i,name in enumerate(names)]


class Files(unittest.TestCase):
    def test_groups_cut_in_order_without_sharing_memory(self):
        rows = fixture(["a","b"]*13+["c"])
        items = [(row,b"") for row in rows]
        self.assertEqual(full.segments(items,12),[list(range(0,24,2)),[24],list(range(1,24,2)),[25],[26]])
        self.assertEqual(full.segments(items,1),[[i] for i in [*range(0,26,2),*range(1,26,2),26]])
        for limit in (-1,0,True,1.0,13):
            self.assertRaises(ValueError,full.segments,items,limit)

    def test_row_and_file_effects_can_disagree(self):
        rows = fixture(["a","a","a","a","b"])
        before,after = [1,1,1,0,0],[0,0,2,0,1]
        self.assertEqual(full.delta(rows,before,after),
                         dict(changed=4,helped=2,harmed=1,changed_both_wrong=1,
                              correct_delta=1,equal_file_delta="-1/4"))
        self.assertEqual(full.score(rows,before)["equal_file_accuracy"],"5/8")
        self.assertEqual(full.score(rows,after)["equal_file_accuracy"],"3/8")
        self.assertRaises(ValueError,full.delta,rows,before,after[:-1])
        self.assertRaises(ValueError,full.score,rows,after+[1])
        self.assertRaises(ValueError,full.score,[*rows,rows[-1]],after+[1])
        self.assertRaises(ValueError,full.score,[dict(rows[0],source_group="b")],[0])

    def test_not_an_arbitrary_partition(self):
        with self.assertRaisesRegex(ValueError,"wrong source owner"):
            full.material([dict(file="synthetic.rs",label=1,split="consumer")])
        with self.assertRaisesRegex(ValueError,"fixed partition"):
            full.material([])


class Report(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        def read(name):
            return json.loads((fit.HERE/name).read_bytes(),object_pairs_hook=fit.unique)
        cls.report = read("public_native_fit_full_results.json")
        cls.previous = read("public_native_fit_results.json")
        cls.times = read("public_native_fit_full_times.json")

    def test_receipt_and_scope(self):
        r = self.report
        self.assertEqual(r["plan"],full.PLAN)
        self.assertEqual(r["protocol"],first.sha(fit.HERE/"public_native_fit_full_protocol.md"))
        self.assertEqual(r["protocol"],full.PROTOCOL)
        self.assertEqual(r["runner"],first.sha(fit.HERE/"public_native_fit_full.py"))
        self.assertEqual(r["pins"],first.pins())
        for key in ("pins","builds"):
            self.assertEqual(r[key],self.previous[key])
        self.assertEqual((r["artifact"],r["bundle"],r["reference"]),(first.ARTIFACT,first.BUNDLE,"best_single"))
        self.assertEqual(r["partition"],dict(rows=430,files=34))
        self.assertEqual(r["non_ascii_rows"],31)
        self.assertTrue(r["both_version_predictions_identical"])
        self.assertEqual(r["independent_new_files"],0)
        for key in ("statistical_authority","production","payment","authority","external_execution"):
            self.assertIs(r[key],False)
        text = json.dumps(r["observations"])
        for forbidden in ("/src/","content_hex","labels","predictions","logits","memory_values"):
            self.assertNotIn(forbidden,text)

    def test_complete_modes_and_traffic(self):
        values = self.report["observations"]
        self.assertEqual(set(values),{"historical","current"})
        self.assertEqual(values["historical"],values["current"])
        result = values["current"]
        for field in ("verified_rows_by_mode","cold_vs_formal_matches"):
            self.assertEqual(result[field],430)
        for field in ("rejected","feature_mismatch","unavailable"):
            self.assertEqual(result[field],0)
        self.assertEqual(result["repeated_one_row_requests_across_modes"],result["file_memory"]["lengths"]["1"])
        for name,requests in (("cold",430),("file_memory",61)):
            mode = result[name]
            self.assertEqual((mode["rows"],mode["rows_verified"]),(430,430))
            self.assertEqual((mode["requests"],mode["history_checks"]),(requests,requests))
            self.assertTrue(mode["state_unchanged"])
            lengths = mode["lengths"]
            self.assertTrue(all(1<=int(k)<=12 and n>0 for k,n in lengths.items()))
            self.assertEqual(sum(lengths.values()),requests)
            self.assertEqual(sum(int(k)*n for k,n in lengths.items()),430)
            io = mode["io"]
            self.assertEqual(io["process_input_bytes"],2*io["owner_bytes"]+io["claim_bytes"])
            self.assertEqual(io["process_output_bytes"],io["claim_bytes"]+io["command_stdout_bytes"])
            self.assertTrue(all(type(n) is int and n>0 for n in io.values()))

    def test_effects(self):
        res = self.report["observations"]["current"]
        for name,per_class in (("cold",[40,48,189]),("file_memory",[44,56,186]),("reference",[42,52,193])):
            self.assertEqual(res[name]["correct"],sum(per_class))
            self.assertEqual([s["correct"] for s in res[name]["classes"]],per_class)
            self.assertEqual([s["rows"] for s in res[name]["classes"]],[71,115,244])
        baseline = self.previous["controlled_training"]["assessments"]["consumer"]
        for name,key in (("cold","group_accuracy"),("reference","reference_accuracy")):
            self.assertEqual(F(res[name]["equal_file_accuracy"]),F(*map(int,baseline[key])))
        for key,left,right,counts in (
                ("memory_change","cold","file_memory",(31,22,17)),
                ("reference_to_memory","reference","file_memory",(37,38,16)),
                ("reference_to_cold","reference","cold",(14,24,3))):
            change = res[key]
            self.assertEqual((change["helped"],change["harmed"],change["changed_both_wrong"]),counts)
            self.assertEqual(change["changed"],sum(counts))
            self.assertEqual(change["correct_delta"],counts[0]-counts[1])
            self.assertEqual(change["correct_delta"],res[right]["correct"]-res[left]["correct"])
            self.assertEqual(F(change["equal_file_delta"]),
                             F(res[right]["equal_file_accuracy"])-F(res[left]["equal_file_accuracy"]))
        self.assertLess(F(res["memory_change"]["equal_file_delta"]),0)

    def test_timers_have_units_without_requiring_an_order(self):
        self.assertEqual(set(self.times),{"fit_and_prepare","historical","current"})
        entries = [self.times["fit_and_prepare"]]
        for name in ("historical","current"):
            self.assertEqual(set(self.times[name]),{"cold","file_memory"})
            entries.extend(self.times[name].values())
        for entry in entries:
            self.assertEqual(set(entry),{"driver_cpu_ns","child_cpu_us","wall_ns"})
            self.assertTrue(all(type(value) is int and value>0 for value in entry.values()))
