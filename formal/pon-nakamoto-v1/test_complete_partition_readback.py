"""Complete producer/reader partition relation and actual immutable file inputs."""
from __future__ import annotations
import copy,itertools,json,os,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import evaluation_bundle as subject
from contract_wire import H,canonical
from evaluation import CONTROL_ORDER,MAX_ROWS
from test_evaluation_bundle import model,rows

class CompletePartitionReadbackTests(unittest.TestCase):
    def setUp(self):
        self.parts={name:rows(name) for name in ['train','calibration','evaluation_a','evaluation_b','consumer']}
        self.current=model(0);self.candidate=model(1)
        self.raw,self.identity=subject.freeze_bundle(source_commit='ab'*20,round_number=1,
            parent_release='00'*32,current=self.current,candidate=self.candidate,
            controls={name:copy.deepcopy(self.current) for name in CONTROL_ORDER},partitions=self.parts)
        self.bundle=subject.verify_bundle(self.raw,self.identity)
    def write(self,root,parts=None):
        for name,data in (self.parts if parts is None else parts).items():
            (root/(name+'.json')).write_bytes(canonical(data))
    def test_all_declared_role_pairs_reject_partial_and_complete_id_or_content_reuse(self):
        for first,second in itertools.combinations(self.parts,2):
            for field in ['id','source_content_sha256']:
                for count in [1,24]:
                    with self.subTest(first=first,second=second,field=field,count=count):
                        parts=copy.deepcopy(self.parts)
                        for i in range(count):parts[second][i][field]=parts[first][i][field]
                        bundle=copy.deepcopy(self.bundle)
                        bundle['partitions']={name:subject.partition_manifest(data) for name,data in parts.items()}
                        raw=canonical(bundle)
                        checked=subject.verify_bundle(raw,H('evaluation-bundle-v3',raw).hex())
                        with self.assertRaisesRegex(ValueError,'PARTITION_OVERLAP'):
                            subject.verify_partition_set(checked,parts)
    def test_equal_features_and_labels_with_distinct_source_identities_remain_legal(self):
        subject.verify_partition_set(self.bundle,self.parts)
        self.assertEqual(self.parts['train'][0]['x'],self.parts['consumer'][0]['x'])
        self.assertEqual(self.parts['train'][0]['label'],self.parts['consumer'][0]['label'])
    def test_exact_declared_coverage_has_no_missing_or_extra_partition(self):
        for changed in [dict(self.parts,undeclared=rows('extra')),
                        {k:v for k,v in self.parts.items() if k!='train'}]:
            with self.assertRaisesRegex(ValueError,'PARTITION_COVERAGE'):
                subject.verify_partition_set(self.bundle,changed)
    def test_consumer_only_evaluation_family_does_not_require_absent_evaluator_roles(self):
        parts={k:self.parts[k] for k in ['train','calibration','consumer']}
        bundle=copy.deepcopy(self.bundle)
        bundle['partitions']={name:subject.partition_manifest(data) for name,data in parts.items()}
        subject.verify_partition_set(bundle,parts)
    def test_training_payload_change_is_not_hidden_by_same_id_and_content_fields(self):
        changed=copy.deepcopy(self.parts);changed['train'][0]['x'][0]=1
        with self.assertRaisesRegex(ValueError,'PARTITION_TASKS'):
            subject.verify_partition_set(self.bundle,changed)
    def test_original_row_bound_applies_before_row_traversal(self):
        changed=dict(self.parts,train=[{}]*(MAX_ROWS+1))
        with self.assertRaisesRegex(ValueError,'EVALUATION_LIMIT'):
            subject.verify_partition_set(self.bundle,changed)
    def test_all_files_are_required_even_when_training_will_not_be_inferred(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.write(root);(root/'train.json').unlink()
            with patch('evaluation_bundle.infer') as infer:
                with self.assertRaises(FileNotFoundError):subject.read_partition_set(self.bundle,root)
                infer.assert_not_called()
    def test_task_file_symlinks_are_not_followed(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.write(root);(root/'train.json').rename(root/'original.json')
            (root/'train.json').symlink_to(root/'original.json')
            with self.assertRaises(OSError):subject.read_partition_set(self.bundle,root)
    def test_non_regular_input_does_not_block_or_enter_parser(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.write(root);(root/'train.json').unlink();os.mkfifo(root/'train.json')
            with self.assertRaisesRegex(ValueError,'PARTITION_FILE_TYPE'):
                subject.read_partition_set(self.bundle,root)
    def test_oversize_file_rejects_before_json_parser(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.write(root)
            with patch('evaluation_bundle.MAX_TASK_BYTES',1),patch('evaluation_bundle.json.loads') as parse:
                with self.assertRaisesRegex(ValueError,'INPUT_LIMIT'):subject.read_partition_set(self.bundle,root)
                parse.assert_not_called()
    def test_changed_descriptor_metadata_rejects_before_parsing(self):
        real=os.fstat;calls=0
        def changed(fd):
            nonlocal calls
            calls+=1;value=real(fd)
            if calls==2:
                fields=['st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns','st_mode']
                copied={name:getattr(value,name) for name in fields};copied['st_mtime_ns']+=1
                return SimpleNamespace(**copied)
            return value
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.write(root)
            with patch('evaluation_bundle.os.fstat',side_effect=changed),patch('evaluation_bundle.json.loads') as parse:
                with self.assertRaisesRegex(ValueError,'PARTITION_FILE_CHANGED'):
                    subject.read_partition_set(self.bundle,root)
                parse.assert_not_called()
    def test_duplicate_json_object_keys_reject(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.write(root)
            raw=(root/'train.json').read_bytes()
            raw=raw.replace(b'"label":1',b'"label":1,"label":1',1)
            (root/'train.json').write_bytes(raw)
            with self.assertRaisesRegex(ValueError,'duplicate'):subject.read_partition_set(self.bundle,root)
    def test_invalid_json_or_encoding_rejects_as_partition_input(self):
        for raw in [b'[',b'\xff']:
            with self.subTest(raw=raw),tempfile.TemporaryDirectory() as d:
                root=Path(d);self.write(root);(root/'train.json').write_bytes(raw)
                with self.assertRaisesRegex(ValueError,'PARTITION_JSON'):
                    subject.read_partition_set(self.bundle,root)
    def test_unknown_path_role_rejects_before_open(self):
        bundle=copy.deepcopy(self.bundle);bundle['partitions']['../outside']=bundle['partitions']['train']
        with patch('evaluation_bundle.os.open') as opened:
            with self.assertRaisesRegex(ValueError,'PARTITIONS'):subject.read_partition_set(bundle,'.')
            opened.assert_not_called()
    def test_path_replacement_after_collection_does_not_change_frozen_snapshots(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.write(root);snapshots=subject.read_partition_set(self.bundle,root)
            for name in snapshots:(root/(name+'.json')).write_bytes(b'[]')
            subject.verify_partition_set(self.bundle,snapshots)
            result=subject.evaluate_bundle(self.raw,self.identity,snapshots['evaluation_a'],'evaluation_a',
                calibration_rows=snapshots['calibration'])
            self.assertEqual(result['predictions'],[1]*24)
            self.assertFalse(result['public_reward_eligible'])

    def test_owned_host_driver_consumes_complete_snapshot_and_rejects_unselected_overlap(self):
        import hashlib,subprocess,sys
        from experiments.evaluation_host_parity import DRIVER
        for overlap in [False,True]:
            with self.subTest(overlap=overlap),tempfile.TemporaryDirectory() as d:
                root=Path(d);inputs=root/'inputs';inputs.mkdir()
                parts=copy.deepcopy(self.parts)
                if overlap:parts['train'][0]['id']=parts['consumer'][0]['id']
                bundle=copy.deepcopy(self.bundle)
                bundle['partitions']={name:subject.partition_manifest(data) for name,data in parts.items()}
                raw=canonical(bundle);identity=H('evaluation-bundle-v3',raw).hex()
                (inputs/'evaluation-bundle.json').write_bytes(raw);self.write(inputs,parts)
                expected={}
                for name in ['evaluation_a','evaluation_b','consumer']:
                    value=subject.evaluate_bundle(raw,identity,parts[name],name,calibration_rows=parts['calibration'])
                    encoded=json.dumps(value,sort_keys=True,separators=(',',':')).encode()
                    expected[name]=hashlib.sha256(encoded).hexdigest()
                (inputs/'expected.json').write_bytes(canonical(expected))
                files={str(path.relative_to(root)):hashlib.sha256(path.read_bytes()).hexdigest() for path in inputs.iterdir()}
                (root/'manifest.json').write_bytes(canonical(dict(files=files,bundle_hash=identity)))
                (root/'run.py').write_text(DRIVER)
                env=os.environ.copy();env['PYTHONPATH']=str(Path(subject.__file__).parent)
                result=subprocess.run([sys.executable,str(root/'run.py')],env=env,capture_output=True,text=True,timeout=30)
                if overlap:
                    self.assertNotEqual(result.returncode,0);self.assertIn('PARTITION_OVERLAP',result.stderr)
                else:
                    self.assertEqual(result.returncode,0,result.stderr)
                    self.assertTrue(json.loads(result.stdout)['parity_passed'])

if __name__=='__main__':unittest.main(verbosity=2)
