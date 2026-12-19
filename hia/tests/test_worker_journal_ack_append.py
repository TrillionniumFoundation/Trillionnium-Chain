"""Real clock, genuine HIA encoding and complete original Ack append composition."""
from pathlib import Path
import json
import os
import tempfile
import time
import unittest
from hia.platform.worker_journal_ack_append import build as owner
from hia.platform.worker_journal_ack_append import qualify as q
from hia.platform.worker_journal_ack_append import original
from hia.platform.worker_journal_log_append.cases import filesystem_cases


class WorkerJournalAckAppend(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        name = os.environ.get('HIA_WORKER_JOURNAL_ACK_APPEND_EVIDENCE')
        if name:
            cls.out = Path(name).absolute(); cls.out.mkdir(parents=True, exist_ok=False)
        else:
            cls.temporary = tempfile.TemporaryDirectory(prefix='trnm-ack-append-')
            cls.addClassCleanup(cls.temporary.cleanup); cls.out = Path(cls.temporary.name)
        cls.before = owner.sources();owner.save(cls.out/'qualification-source-before.json',cls.before)
        cls.library, cls.proof = owner.build(cls.out/'native')
        cls.clock = q.compile_fixture(cls.out/'clock-observer')
        cls.clients = {}
        (cls.out/'clients').mkdir()
        for language in ('c','c++'):
            for optimization in ('O0','O2'):
                name=('c11' if language=='c' else 'cpp17')+'-'+optimization
                cls.clients[name] = q.compile_client(cls.out/'clients'/name,cls.library,cls.clock,language,optimization)
        cls.native = cls.clients['c11-O2']; cls.original = None

    @classmethod
    def tearDownClass(cls):
        after=owner.sources();owner.save(cls.out/'qualification-source-after.json',after)
        owner.require(cls.before==after,'Complete Ack qualification sources changed')
        if cls.original is not None:
            bound=cls.original_proof['clock_inputs']
            owner.require(bound=={n:owner.identity(n) for n in bound},'Actual original clock inputs changed')
        owner.save(cls.out/'source-comparison.json',{'source_unchanged':True,'source_count':len(after),
                    'scope':'source identity only; individual unittest results remain authoritative'})

    def reference(self):
        cls=type(self)
        if cls.original is None:
            cls.original,cls.original_proof=original.compile_original(cls.out/'original',cls.clock)
        return cls.original

    def test_ordinary_c11_cpp17_complete_owned_calls(self):
        rows=q.ordinary();self.assertEqual(len(rows),117)
        for name,binary in self.clients.items():
            observed=q.observe(binary,q.fixtures.case(name),self.out/('consumer-'+name),rows)
            self.assertTrue(all(r[1]==0 and r[-1]==1 and r[3]==3 for r in observed['replies']))
            files=q.verify_files(self.out/('consumer-'+name),'after')['entries']
            self.assertEqual(sum(v['bytes']>0 for v in files.values() if v['type']=='file'),1)

        start=time.time_ns()//1000000
        directory=self.out/'native-live-clock'
        row=q.observe(self.native,q.fixtures.case('live'),directory,[q.request(q.packet(),mode=0)])['replies'][0]
        end=time.time_ns()//1000000
        value=row[11] | (row[12]<<64)
        self.assertEqual((row[1],row[-1]),(0,1));self.assertLessEqual(start,value);self.assertLessEqual(value,end)
        self.assertEqual(json.loads((directory/'fs/nested/log').read_bytes())['ts_unix_ms'],value)

    def test_complete_unchanged_original_timestamp_strings_and_options(self):
        proof=q.pair(self.reference(),self.native,q.fixtures.case('ordinary'),self.out/'ordinary',q.ordinary())
        self.assertEqual(proof['requests'],117)
        self.assertTrue(all(row[1]==0 for row in proof['replies']))

    def test_complete_filesystem_error_order_and_locking(self):
        rows=filesystem_cases();self.assertEqual(len(rows),35)
        for spec in rows:
            q.pair(self.reference(),self.native,spec,self.out/'filesystem'/spec['name'],[q.request(q.packet())])

    def test_full_original_byte_capacity_and_late_history_precedence(self):
        cap=64<<20
        for size in (cap-1,cap,cap+1):
            spec=q.fixtures.case('encoded-'+str(size),expect_status=0 if size==cap-1 else (3<<32)|8)
            proof=q.pair(self.reference(),self.native,spec,self.out/'capacity'/spec['name'],[q.request(q.full_record(size))])
            self.assertEqual(proof['replies'][0][4],size)
        for name,history,status in (
            ('malformed-before-cap',b'x\n',(9<<32)|9),
            ('record-limit-before-cap',q.fixtures.repeated(b'',b'0\n',100000),(3<<32)|10)):
            spec=q.fixtures.case(name,history=history,expect_status=status)
            q.pair(self.reference(),self.native,spec,self.out/'capacity'/name,[q.request(q.full_record(cap+1))])

    def test_clock_failure_precedes_files_and_original_panic_stays_distinct(self):
        for error in (5,13,22):
            spec=q.fixtures.case('errno-'+str(error),path=b'fresh/ack')
            failure=q.request(q.packet(),mode=2,error=error)
            for role,binary in (('original',self.reference()),('native',self.native)):
                directory=self.out/'clock-failure'/str(error)/role
                r=q.observe(binary,spec,directory,[failure])['replies'][0]
                self.assertEqual(r[1],(11<<32)|1 if role=='original' else (6<<32)|error)
                self.assertEqual(r[-1],1);self.assertEqual(r[3],1)
                self.assertEqual(q.verify_files(directory,'before')['entries'],{})
                self.assertEqual(q.verify_files(directory,'after')['entries'],{})
                self.assertEqual(bool((directory/'stderr.raw').read_bytes()),role=='original')
            recovered={}
            for role,binary in (('original',self.reference()),('native',self.native)):
                directory=self.out/'clock-recovery'/str(error)/role
                recovered[role]=q.observe(binary,spec,directory,[failure,q.request(q.packet())])['replies']
                self.assertEqual(recovered[role][1][1],0);self.assertEqual(recovered[role][1][-1],1)
            self.assertEqual(recovered['original'][1],recovered['native'][1])
            for label in ('before','after'):
                q.compare_files(self.out/'clock-recovery'/str(error)/'original',
                                self.out/'clock-recovery'/str(error)/'native',label)

    def test_private_frames_fail_without_files_and_preserve_clock_order(self):
        raw=q.packet();bad=[raw[:n] for n in (0,1,255)]
        bad += [q.mutate(raw,w,q.U64) for w in (0,1,2,11,15,16,17,26,27)]
        bad += [raw+b'x',q.packet(strings=(b'\xff',None,None,None,None))]
        rows=[q.request(value) for value in bad]
        directory=self.out/'private-refusals'
        result=q.observe(self.native,q.fixtures.case('private'),directory,rows)
        for value,r in zip(bad,result['replies'],strict=True):
            self.assertEqual(r[1],(10<<32)|102)
            self.assertEqual(r[-1],0 if len(value)<256 else 1)
            self.assertEqual(r[3],0 if len(value)<256 else 2)
        self.assertEqual(q.verify_files(directory,'after')['entries'],{})
        directory=self.out/'private-clock-precedence'
        r=q.observe(self.native,q.fixtures.case('private-clock'),directory,
                    [q.request(q.mutate(raw,15,0),mode=2,error=5)])['replies'][0]
        self.assertEqual((r[1],r[3],r[-1]),((6<<32)|5,1,1))
        self.assertEqual(q.verify_files(directory,'after')['entries'],{})

    def test_retained_sources_and_genuine_linked_products(self):
        self.assertEqual(self.proof['source_inputs'],self.proof['source_after'])
        self.assertEqual(self.proof['inspection']['imports'],['__errno_location','clock_gettime'])
        self.assertEqual(set(self.proof['inspection']['genuine_hia_text']),{'f0','wjaa_encode_hia','wnow_millis_hia'})
        projection=self.proof['append_shared_projection']['projection']
        self.assertEqual((projection['retained_text']['bytes'],len(projection['retained_relocations'])),(2681,16))
        self.assertEqual(projection['imports'],['f0'])
        self.assertTrue(projection['retained_symbols_equal'] and projection['embedded_reader_equal'])
        linked=self.proof['inspection']['append_shared_text']
        self.assertTrue(linked['all_retained_bytes_read_back'])
        self.assertEqual(len(linked['resolved_relocations']),16)
        self.assertFalse(self.proof['runtime_host_business_proxy'])
        self.assertFalse(self.proof['panic_unwind_equivalence'])
        for n,v in self.before.items():self.assertEqual(owner.identity(self.out/'native/source'/n),v)


if __name__=='__main__':unittest.main()
