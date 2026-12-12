"""Two additional normal compatibility controls; no efficacy or campaign claims."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import llm_base_material as base
import llm_runtime_pilot as runtime
from test_llm_base_material_torch import tiny_material


class ModelDependencyCompatibility(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import torch
        cls.torch = torch
        torch.set_num_threads(1)
        if importlib.metadata.version('filelock') != '4.4.2':
            raise AssertionError('unexpected filelock distribution')
        if importlib.metadata.version('torch') != '2.9.1+cpu':
            raise AssertionError('unexpected Torch CPU distribution')
        if torch.version.cuda is not None or torch.version.hip is not None:
            raise AssertionError('non-CPU runtime')

    def test_actual_peft_lora_gradient_frozen_backbone_and_safetensors_roundtrip(self):
        from peft import LoraConfig, PeftModel, get_peft_model
        torch=self.torch
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); source=root/'source';source.mkdir()
            pins,_,config=tiny_material(source)
            material=base.capture(source,pins,runtime.MODEL,runtime.REVISION,pins['model.safetensors'][1])
            shapes=runtime.contract_module().architecture_shapes(runtime.architecture(config))
            make_base=lambda: base.model_from_material(material,shapes,torch)[0]
            model=get_peft_model(make_base(),LoraConfig(r=4,lora_alpha=8,lora_dropout=0.0,
                target_modules=['q_proj','v_proj'],bias='none',use_rslora=False,use_dora=False))
            trainable={k:v for k,v in model.named_parameters() if v.requires_grad}
            self.assertEqual(sum(v.numel() for v in trainable.values()),112)
            self.assertTrue(all('lora_' in k for k in trainable))
            backbone={k:v.detach().clone() for k,v in model.named_parameters() if not v.requires_grad}
            before={k:v.detach().clone() for k,v in trainable.items()}
            ids=torch.tensor([[3,4,5,3,4,2]],dtype=torch.int64)
            model.train()
            optimizer=torch.optim.AdamW(list(trainable.values()),lr=0.002,weight_decay=0)
            optimizer.zero_grad(set_to_none=True)
            loss=model(input_ids=ids,attention_mask=torch.ones_like(ids),labels=ids,use_cache=False).loss
            self.assertTrue(bool(torch.isfinite(loss)))
            loss.backward()
            self.assertTrue(all(v.grad is not None and bool(torch.isfinite(v.grad).all()) for v in trainable.values()))
            optimizer.step()
            self.assertTrue(any(not torch.equal(before[k],v) for k,v in trainable.items()))
            for k,v in model.named_parameters():
                if k in backbone:self.assertTrue(torch.equal(v,backbone[k]),k)
            model.eval()
            with torch.inference_mode():
                expected=model(input_ids=ids,attention_mask=torch.ones_like(ids),use_cache=False).logits
            adapter=root/'adapter'
            model.save_pretrained(adapter,safe_serialization=True,save_embedding_layers=False)
            self.assertTrue((adapter/'adapter_model.safetensors').is_file())
            self.assertFalse((adapter/'adapter_model.bin').exists())
            restored=PeftModel.from_pretrained(make_base(),adapter,is_trainable=False,local_files_only=True)
            restored.eval()
            with torch.inference_mode():
                actual=restored(input_ids=ids,attention_mask=torch.ones_like(ids),use_cache=False).logits
            self.assertTrue(torch.equal(expected,actual))

    def test_actual_hub_weakfilelock_excludes_second_process_and_releases(self):
        from huggingface_hub.utils._fixes import WeakFileLock
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'cache.lock'; artifact=Path(tmp)/'normal-cache-entry'
            child=('import sys\nfrom huggingface_hub.utils._fixes import WeakFileLock\n'
                   'from filelock import Timeout\n'
                   'try:\n with WeakFileLock(sys.argv[1],timeout=0.1): pass\n'
                   'except Timeout:\n print("EXPECTED_TIMEOUT");sys.exit(0)\n'
                   'raise SystemExit("lock exclusion failed")\n')
            with WeakFileLock(path,timeout=2):
                artifact.write_bytes(b'normal-hub-cache-control')
                completed=subprocess.run([sys.executable,'-c',child,str(path)],
                    capture_output=True,text=True,timeout=10,check=False)
                self.assertEqual(completed.returncode,0,completed.stdout+completed.stderr)
                self.assertIn('EXPECTED_TIMEOUT',completed.stdout)
            with WeakFileLock(path,timeout=2):
                self.assertEqual(artifact.read_bytes(),b'normal-hub-cache-control')
                artifact.write_bytes(b'normal-hub-cache-control-reopened')
            self.assertEqual(artifact.read_bytes(),b'normal-hub-cache-control-reopened')


if __name__=='__main__':
    unittest.main()
