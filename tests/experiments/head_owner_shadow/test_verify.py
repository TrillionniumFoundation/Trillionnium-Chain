"""Counter checks run on independent local copies of the evidence."""
import unittest
from verify import ROOT, read_logs, summarise


class Check(unittest.TestCase):
    def setUp(self):
        self.rows,self.events=read_logs(ROOT)

    def summary(self):
        return summarise(self.rows,self.events)

    def test_identity(self):
        result=self.summary()
        self.assertEqual(result['dual_comparisons'],2*(255+256+3)+result['direct_sql_pending'])
        self.assertEqual(result['direct_sql_pending']+result['missed_sql_pending'],512)

    def test_owner(self):
        self.rows[255]['owner']='authenticated_v1'
        with self.assertRaisesRegex(ValueError,'profile separation'):
            self.summary()

    def test_gap(self):
        self.rows[14]['start_ns']-=160_000_000
        with self.assertRaisesRegex(ValueError,'client gap'):
            self.summary()

    def test_pending_provenance(self):
        miss=next(r for r in self.rows if r['sql_pending_seen']==0)
        miss['sql_pending_seen']=1
        with self.assertRaisesRegex(ValueError,'comparison count'):
            self.summary()

    def test_reply(self):
        self.rows[16]['signed_pending']=0
        with self.assertRaisesRegex(ValueError,'signed response'):
            self.summary()

    def test_counts(self):
        self.events[5]['metrics']['completed_requests']-=1
        with self.assertRaisesRegex(ValueError,'server metrics'):
            self.summary()

    def test_shadow_steps(self):
        self.rows[5]['shadow_read_steps']+=9
        with self.assertRaisesRegex(ValueError,'shadow counters'):
            self.summary()

    def test_reopen(self):
        self.events[7]['retained']=0
        with self.assertRaisesRegex(ValueError,'final reopen'):
            self.summary()

    def test_vm_accounting(self):
        self.events[0]['prefix_steps']-=1
        with self.assertRaisesRegex(ValueError,'segment totals'):
            self.summary()


if __name__=='__main__':
    unittest.main()
