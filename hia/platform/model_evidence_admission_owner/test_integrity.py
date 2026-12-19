"""Adversarial source/shape controls for the actual evidence-stage build."""
from __future__ import annotations
import copy,hashlib,json,re,shutil,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from hia.platform.execution_state.build import declarations
from . import build
from .authoring.compress_fallback import compact_compressor,ORIGINAL_SHA256
from .authoring.static_policy import POLICIES,policy,pack,unpack
from .authoring.layouts import layout
from .rust_oracle import evidence_fragment,FRAGMENT_START,FRAGMENT_END

class EvidenceAdmissionIntegrityTests(unittest.TestCase):
    def test_exact_contiguous_original_boundary(self):
        source=(build.REPOSITORY/'trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs').read_bytes()
        fragment=evidence_fragment(source)
        start=source.index(FRAGMENT_START)+len(FRAGMENT_START);end=source.index(FRAGMENT_END,start)
        self.assertEqual(fragment,source[start:end])
        self.assertEqual(fragment.count(b'crate::model_evolution_v5::admit('),1)
        self.assertEqual(fragment.count(b'crate::model_evidence_v3::admit('),1)
        self.assertEqual(fragment.count(b's.scan("contribution:")'),1)
        self.assertNotIn(b'public_evaluation::freeze',fragment)
        self.assertNotIn(b'evaluation_exclusions(',fragment)
    def test_complete_prior_compressor_and_source_tampering(self):
        source=(build.REPOSITORY/'hia/src/crypto/sha256_stream.hepta').read_bytes()
        current=declarations(source)['tr_sha_compress'];prior,receipt=compact_compressor(current)
        self.assertEqual(hashlib.sha256(prior).hexdigest(),ORIGINAL_SHA256)
        self.assertTrue(receipt['complete_original_function'])
        self.assertIn(b'entry(b0)',prior);self.assertNotIn(b'block fast_',prior)
        for at in (0,len(current)//2,len(current)-2):
            changed=bytearray(current);changed[at]^=1
            with self.assertRaises(ValueError):compact_compressor(bytes(changed))
    def test_immutable_policy_domain_and_decoder_refusals(self):
        p=layout(build.REPOSITORY)
        self.assertEqual(unpack(p['compressed'],len(p['raw'])),p['raw'])
        self.assertEqual(pack(p['raw']),p['compressed'])
        self.assertLessEqual(4096+len(p['compressed']),24576)
        self.assertLessEqual(24576+len(p['raw']),81920)
        self.assertLessEqual(p['canonical_schedule']['maximum_bytes'],8192)
        for raw,size in [(b'\xff\0\0',1),(b'\x7f',128),(b'\0x',0),(b'',1)]:
            with self.assertRaises(ValueError):unpack(raw,size)
        original=json.loads((build.REPOSITORY/POLICIES[0]).read_text())
        variants=[]
        changed=copy.deepcopy(original);changed['tasks'][1]=copy.deepcopy(changed['tasks'][0]);variants.append(changed)
        changed=copy.deepcopy(original);changed['tasks'][0]['features'][256]=7;variants.append(changed)
        changed=copy.deepcopy(original);changed['tasks'][0]['label']=3;variants.append(changed)
        changed=copy.deepcopy(original);changed['controls'][0]['coefficients_le_i16_hex']='0080'+changed['controls'][0]['coefficients_le_i16_hex'][4:];variants.append(changed)
        changed=copy.deepcopy(original);changed['sources'][1]['author']=changed['sources'][0]['author'];variants.append(changed)
        with tempfile.TemporaryDirectory(prefix='trnm-evidence-policy-negative-') as temporary:
            root=Path(temporary)
            for name in POLICIES:
                destination=root/name;destination.parent.mkdir(parents=True,exist_ok=True)
                destination.write_bytes((build.REPOSITORY/name).read_bytes())
            for changed in variants:
                (root/POLICIES[0]).write_text(json.dumps(changed))
                with self.assertRaises(ValueError):policy(root)
    def test_owned_inventory_cannot_hide_a_helper(self):
        captured=build.source_capture()
        with tempfile.TemporaryDirectory(prefix='trnm-evidence-source-negative-') as temporary:
            root=Path(temporary)
            shutil.copytree(build.REPOSITORY/build.OWNED,root/build.OWNED)
            with patch.object(build,'REPOSITORY',root):
                self.assertEqual(build.source_capture(),captured)
                (root/build.OWNED/'unbound-helper.py').write_text('unbound = True\n')
                with self.assertRaises(ValueError):build.source_capture()

    def test_checked_in_core_and_generated_code_cannot_drift(self):
        from hepta.hia_agent_assembly import assemble_program
        self.assertEqual(len(build.RUNTIME_SOURCES),5)
        for name,filename in build.RUNTIME_SOURCES.items():
            raw=(build.REPOSITORY/build.OWNED/filename).read_bytes()
            self.assertEqual(build.runtime_source(name,raw),raw)
            match=re.search(rb'("value"\s*:\s*)([0-9]+)',raw)
            self.assertIsNotNone(match)
            at=match.end(2)-1
            changed=raw[:at]+(b'0' if raw[at:at+1]==b'1' else b'1')+raw[at+1:]
            assemble_program(changed)
            with self.assertRaises(ValueError):build.runtime_source(name,changed)
        with self.assertRaises(ValueError):build.runtime_source('unknown',b'')
        with tempfile.TemporaryDirectory(prefix='trnm-evidence-core-negative-') as temporary:
            root=Path(temporary);shutil.copytree(build.REPOSITORY/build.OWNED,root/build.OWNED)
            source=root/build.OWNED/build.RUNTIME_SOURCES['kernel'];raw=source.read_bytes()
            match=re.search(rb'("value"\s*:\s*)([0-9]+)',raw);at=match.end(2)-1
            source.write_bytes(raw[:at]+(b'0' if raw[at:at+1]==b'1' else b'1')+raw[at+1:])
            with patch.object(build,'REPOSITORY',root):
                with self.assertRaises(ValueError):build.runtime_source('kernel',raw)
