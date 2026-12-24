from unittest import TestCase
from hia.platform.worker_journal_owner_value_admission_current_v1 import admission as m

class CurrentOwnerValueSourceAdmission(TestCase):
    def test_exact_current_scope_historical_cli_refusal(self):
        result=m.verify()
        self.assertEqual(result["authority"],m.HOLD)
        self.assertFalse(result["selected_owner_qualified"])
        self.assertFalse(result["ordinary_cli_current_qualified"])
        self.assertEqual(set(result["historical_cli_current_drift"]),{m.LOCK})
        with self.assertRaisesRegex(ValueError,"HOLD"):
            m.require_current_selected_owner()

    def test_old_lock_cannot_be_relabelled_and_extra_drift_refused(self):
        old={str(n):{"bytes":1,"sha256":"a"*64} for n in range(1196)}
        old[m.LOCK]={"bytes":42774,"sha256":"1dc203690b40add73f5cb5a518d4a539af5394e2fe71d8371823947017d40af2"}
        new={**old,m.LOCK:{"bytes":42774,"sha256":"7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae"}}
        expect={"historical":old[m.LOCK],"current":new[m.LOCK]}
        self.assertEqual(set(m.classify_cli_delta(old,new,expect)),{m.LOCK})
        for wrong in (old,{**new,"0":{"bytes":1,"sha256":"b"*64}}, {**new,"unexpected":new[m.LOCK]}):
            with self.assertRaises(ValueError):
                m.classify_cli_delta(old,wrong,expect)
