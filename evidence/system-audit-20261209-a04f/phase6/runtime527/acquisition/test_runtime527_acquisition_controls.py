"""Small local transport controls; none is a model/qualification test."""
import ast
import base64
from contextlib import redirect_stdout
import copy
from email.message import Message
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import stat
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import zipfile

HERE=Path(__file__).resolve().parent


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


acq=load('runtime527_acq_controls_candidate',HERE/'acquire_runtime527_ai395_v3_once.py')
offline=load('runtime527_offline_controls_candidate',HERE/'run_runtime527_cpu312_offline_v3_once.py')
manifest=json.loads((HERE/'runtime527-acquisition-native-v3-input.json').read_text())


class Response:
    def __init__(self,payload,status=200,content_range=None,declared=None):
        self.stream=io.BytesIO(payload)
        self.status=status
        self.headers={'Content-Length':str(len(payload)) if declared is None else declared,'ETag':'"fixed"'}
        if content_range is not None:
            self.headers['Content-Range']=content_range
        self.read_calls=0
    def __enter__(self): return self
    def __exit__(self,*args): return False
    def geturl(self): return 'https://download.pytorch.org/whl/cpu/control.whl'
    def read(self,n):
        self.read_calls+=1
        return self.stream.read(n)


class AcquisitionControls(unittest.TestCase):
    def setUp(self):
        self.temporary=tempfile.TemporaryDirectory(prefix='trnm-runtime527-transport-controls-')
        self.root=Path(self.temporary.name)
        acq.STOP.clear()
        acq.HTTP_RECORDS.clear()
        acq.DEADLINE=time.monotonic()+30
    def tearDown(self): self.temporary.cleanup()
    def fetch(self,response,**kwargs):
        opener=SimpleNamespace(open=lambda *args,**options:response)
        with patch.object(acq.urllib.request,'build_opener',return_value=opener),redirect_stdout(io.StringIO()):
            return acq.fetch('local-control',response.geturl(),self.root/'control.whl',4,**kwargs)

    def test_original_14_sources_and_28_test_code_are_unchanged(self):
        capsule_raw=(HERE.parent/'runtime527-cpu312-v2-source-capsule.json').read_bytes()
        self.assertEqual(hashlib.sha256(capsule_raw).hexdigest(),offline.CAPSULE_SHA256)
        capsule=json.loads(capsule_raw)
        self.assertEqual(len(capsule['files']),14)
        for entry in capsule['files'].values():
            raw=base64.b64decode(entry['base64'],validate=True)
            self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest()),(entry['bytes'],entry['sha256']))
        self.assertEqual(sum(map(len,capsule['expected_tests'].values())),28)
        old=ast.parse((HERE.parent/'run_runtime527_cpu312_v2_once.py').read_text())
        new=ast.parse((HERE/'run_runtime527_cpu312_offline_v3_once.py').read_text())
        def constant(tree):
            return ast.literal_eval(next(x.value for x in tree.body if isinstance(x,ast.Assign) and isinstance(x.targets[0],ast.Name) and x.targets[0].id=='TEST_CODE'))
        self.assertEqual(constant(old),constant(new))
        def guard(tree):
            return ast.dump(next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='final_source_integrity'),include_attributes=False)
        self.assertEqual(guard(old),guard(new))

    def test_complete_acquisition_manifest_matches_frozen_model_payloads(self):
        capsule=json.loads((HERE.parent/'runtime527-cpu312-v2-source-capsule.json').read_text())
        self.assertEqual(manifest['model_wheels'],capsule['expected_wheels'])
        records=acq.validate_input(manifest)
        self.assertEqual(len(records),47)
        self.assertEqual(sum(x['bytes'] for x in records),254272932)

    def test_overlapping_or_gapped_resume_ranges_are_rejected(self):
        for delta in (-1,1):
            value=copy.deepcopy(manifest)
            value['torch_resume_ranges'][1]['start']+=delta
            with self.assertRaisesRegex(RuntimeError,'overlap, leave a gap'):
                acq.validate_input(value)

    def test_range_ignored_200_refuses_before_reading_body(self):
        response=Response(b'abcd',status=200)
        with self.assertRaisesRegex(RuntimeError,'resume response range'):
            self.fetch(response,byte_range='bytes=66846720-66846723',etag='"fixed"')
        self.assertEqual(response.read_calls,0)
        self.assertEqual(acq.HTTP_RECORDS[0]['body_bytes'],0)
        self.assertFalse((self.root/'control.whl').exists())

    def test_actual_redirect_handler_refuses_even_allowlisted_targets_without_followup_get(self):
        handler=acq.FrozenRedirects()
        handler.parent=Mock()
        request=acq.urllib.request.Request('https://download.pytorch.org/whl/cpu/control.whl')
        headers=Message()
        headers['Location']='https://download-r2.pytorch.org/whl/cpu/control.whl'
        for code in (301,302,303,307,308):
            with self.assertRaisesRegex(RuntimeError,'HTTP redirect refused'):
                getattr(handler,'http_error_'+str(code))(request,io.BytesIO(b''),code,'Redirect',headers)
        handler.parent.open.assert_not_called()

    def test_wrong_206_extent_refuses_before_reading_body(self):
        response=Response(b'abcd',status=206,content_range='bytes 0-3/184378187')
        with self.assertRaisesRegex(RuntimeError,'resume response range'):
            self.fetch(response,byte_range='bytes=66846720-66846723',etag='"fixed"')
        self.assertEqual(response.read_calls,0)

    def test_complete_local_payload_requires_and_preserves_full_hash(self):
        expected=hashlib.sha256(b'abcd').hexdigest()
        record=self.fetch(Response(b'abcd'),expected_sha=expected)
        self.assertEqual(record['status'],'PASS')
        self.assertEqual(record['payload_sha256'],expected)
        self.assertEqual((self.root/'control.whl').read_bytes(),b'abcd')

    def test_short_and_wrong_hash_payloads_never_publish_complete_member(self):
        for response,expected in [(Response(b'abc',declared='4'),hashlib.sha256(b'abcd').hexdigest()),
                                  (Response(b'abcd'),'0'*64)]:
            acq.STOP.clear()
            partial=self.root/'control.whl.part'
            if partial.exists(): partial.unlink()
            with self.assertRaises(RuntimeError): self.fetch(response,expected_sha=expected)
            self.assertFalse((self.root/'control.whl').exists())
            self.assertTrue(partial.exists())

    def test_both_descriptor_hash_guards_reject_aliases_and_size_mismatch(self):
        path=self.root/'plain';path.write_bytes(b'abcd')
        for function in (acq.file_sha,offline.checked_regular_sha256):
            self.assertEqual(function(path,4),hashlib.sha256(b'abcd').hexdigest())
            with self.assertRaises(RuntimeError): function(path,3)
            link=self.root/'symbolic';link.symlink_to(path)
            with self.assertRaises(OSError): function(link,4)
            link.unlink()
            hard=self.root/'hard';os.link(path,hard)
            with self.assertRaises(RuntimeError): function(path,4)
            hard.unlink()

    def test_stored_zip_wire_shape_for_the_reviewed_47_filenames(self):
        # A tiny ZIP-format control, not an acquisition/validation of any wheel.
        names=sorted(x['filename'] for x in manifest['model_wheels']+[manifest['bootstrap']])
        output=self.root/'synthetic.zip'
        with zipfile.ZipFile(output,'x',compression=zipfile.ZIP_STORED,allowZip64=False) as archive:
            for name in names:
                info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
                info.compress_type=zipfile.ZIP_STORED;info.create_system=3
                info.external_attr=(stat.S_IFREG|0o600)<<16
                with archive.open(info,'w') as destination: destination.write(b'x')
        self.assertEqual(output.stat().st_size,47+sum(76+2*len(n.encode('ascii')) for n in names)+22)
        with zipfile.ZipFile(output) as archive:
            self.assertEqual(len(archive.infolist()),47)
            for item in archive.infolist():
                self.assertEqual((item.flag_bits,item.extra,item.comment,item.compress_type),(0,b'',b'',zipfile.ZIP_STORED))
                self.assertTrue(stat.S_ISREG(item.external_attr>>16))
                self.assertEqual((item.external_attr>>16)&0o7777,0o600)


if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(AcquisitionControls)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    receipt=dict(schema='trnm-runtime527-local-transport-controls-v1',tests_run=result.testsRun,
        skipped=len(result.skipped),failures=len(result.failures),errors=len(result.errors),
        passed=result.wasSuccessful() and result.testsRun==10 and not result.skipped,
        native_model_tests_run=0,downloads_executed=False,qualification=False,
        source_hashes={name:hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in
            ('acquire_runtime527_ai395_v3_once.py','run_runtime527_cpu312_offline_v3_once.py')})
    (HERE/'runtime527-local-transport-controls.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
    print(json.dumps(receipt,sort_keys=True))
    raise SystemExit(0 if receipt['passed'] else 1)
