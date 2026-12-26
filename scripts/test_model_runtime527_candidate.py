"""Opt-in actual tiny controls for the NEW 5.27 dependency candidate.

These are migration probes, not a replacement for the original seven snapshot
obligations, a production loader, a pilot campaign or model qualification.
No model is downloaded. Invoke explicitly with TRNM_TRANSFORMERS527_TENSOR_TESTS=1,
USE_HUB_KERNELS=0, HF_HUB_OFFLINE=1 and TRANSFORMERS_OFFLINE=1 in the new lock.
"""
import importlib.metadata
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

RAW_CONFIG = dict(model_type='llama', architectures=['LlamaForCausalLM'],
    num_hidden_layers=1, hidden_size=8, intermediate_size=16, num_attention_heads=2,
    num_key_value_heads=1, vocab_size=32, max_position_embeddings=128,
    hidden_act='silu', attention_bias=False, attention_dropout=0.0, mlp_bias=False,
    rms_norm_eps=1e-5, rope_theta=100000, rope_scaling=None, rope_interleaved=False,
    pretraining_tp=1, tie_word_embeddings=True, bos_token_id=1,eos_token_id=2,pad_token_id=2,
    initializer_range=0.02, torch_dtype='bfloat16', use_cache=True)


def kernel_policy():
    if os.environ.get('USE_HUB_KERNELS') != '0':
        raise ValueError('CANDIDATE_KERNEL_POLICY')
    if os.environ.get('HF_HUB_OFFLINE') != '1' or os.environ.get('TRANSFORMERS_OFFLINE') != '1':
        raise ValueError('CANDIDATE_OFFLINE_POLICY')


def normalized_rope(config):
    """Closed default-RoPE mapping only; no new protocol meaning is inferred."""
    value=config['rope_parameters']
    if type(value) is not dict or set(value) != {'rope_type','rope_theta'} or value['rope_type'] != 'default':
        raise ValueError('CANDIDATE_ROPE_PROFILE')
    if config['head_dim'] != config['hidden_size']//config['num_attention_heads']:
        raise ValueError('CANDIDATE_HEAD_DIM')
    return dict(rope_theta=value['rope_theta'],rope_scaling=None)


def tokenizer_binding(tokenizer):
    """V5 explicitly excludes extra tokens from special_tokens_map."""
    return json.dumps(dict(backend=json.loads(tokenizer.backend_tokenizer.to_str()),
        special_tokens=tokenizer.special_tokens_map,
        extra_special_tokens=[str(x) for x in tokenizer.extra_special_tokens],
        extra_special_tokens_ids=list(tokenizer.extra_special_tokens_ids),
        all_special_ids=list(tokenizer.all_special_ids),
        add_bos_token=tokenizer.add_bos_token,add_eos_token=tokenizer.add_eos_token,
        add_prefix_space=tokenizer.add_prefix_space,chat_template=tokenizer.chat_template,
        padding_side=tokenizer.padding_side,truncation_side=tokenizer.truncation_side,
        model_max_length=tokenizer.model_max_length,
        clean_up_tokenization_spaces=tokenizer.clean_up_tokenization_spaces),sort_keys=True)


@unittest.skipUnless(os.environ.get('TRNM_TRANSFORMERS527_TENSOR_TESTS')=='1',
                     'new 5.27 actual-tensor candidate NOT_RUN')
class Runtime527CandidateControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        expected={'torch':'2.9.1+cpu','transformers':'5.27.0','peft':'0.22.0',
            'tokenizers':'0.23.3','safetensors':'0.8.0','huggingface-hub':'2.6.0',
            'filelock':'4.4.2','kernels':'0.19.1'}
        actual={name:importlib.metadata.version(name) for name in expected}
        if actual != expected:raise AssertionError((expected,actual))
        kernel_policy()
        import torch
        from transformers import LlamaConfig,LlamaForCausalLM
        cls.torch=torch;cls.config_class=LlamaConfig;cls.model_class=LlamaForCausalLM
        torch.set_num_threads(1)
        if torch.version.cuda is not None or torch.version.hip is not None:
            raise AssertionError('new candidate requires CPU Torch wheel')

    def snapshot(self):
        from safetensors.torch import save,load
        with self.torch.random.fork_rng(devices=[]):
            self.torch.manual_seed(17)
            model=self.model_class(self.config_class.from_dict(RAW_CONFIG))
        raw=save({n:p.detach().to(self.torch.bfloat16).contiguous() for n,p in model.named_parameters()})
        return load(raw)

    def loaded(self,tensors=None):
        kernel_policy()
        from transformers import GenerationConfig
        tensors=self.snapshot() if tensors is None else tensors
        config=self.config_class.from_dict(RAW_CONFIG)
        self.assertEqual(normalized_rope(config.to_dict()),dict(rope_theta=100000,rope_scaling=None))
        model,info=self.model_class.from_pretrained(None,config=config,
            generation_config=GenerationConfig(bos_token_id=1,eos_token_id=2,pad_token_id=2),
            state_dict=tensors,local_files_only=True,trust_remote_code=False,use_safetensors=True,
            dtype=self.torch.float32,attn_implementation='eager',use_kernels=False,
            kernel_config=None,output_loading_info=True)
        self.assertEqual(set(info),{'missing_keys','unexpected_keys','mismatched_keys','error_msgs'})
        self.assertTrue(all(not x for x in info.values()),info)
        self.assertIs(type(model),self.model_class)
        self.assertFalse(model.use_kernels)
        self.assertEqual(model.config._attn_implementation,'eager')
        self.assertEqual(set(dict(model.named_parameters())),set(tensors))
        for name,tensor in tensors.items():
            actual=model.get_parameter(name)
            self.assertEqual(actual.dtype,self.torch.float32)
            self.assertEqual(actual.device.type,'cpu')
            self.assertTrue(self.torch.equal(actual,tensor.float()),name)
        return model

    def tokenizer(self):
        from tokenizers import Tokenizer,models,pre_tokenizers
        from transformers import GPT2Tokenizer
        vocab={'<unk>':0,'<bos>':1,'<eos>':2,'alpha':3,'beta':4,'gamma':5}
        vocab.update({f'token-{i}':i for i in range(6,32)})
        backend=Tokenizer(models.WordLevel(vocab,unk_token='<unk>'))
        backend.pre_tokenizer=pre_tokenizers.WhitespaceSplit()
        return GPT2Tokenizer(tokenizer_object=backend,unk_token='<unk>',bos_token='<bos>',
            eos_token='<eos>',pad_token='<eos>',additional_special_tokens=['<bos>','<eos>'],
            add_prefix_space=False,clean_up_tokenization_spaces=False,model_max_length=128,
            chat_template='{{ messages[0]["content"] }}')

    def test_gpt2_fast_alias_retains_exact_wordlevel_backend_and_ids(self):
        from transformers import GPT2Tokenizer,GPT2TokenizerFast
        self.assertIs(GPT2TokenizerFast,GPT2Tokenizer)
        tokenizer=self.tokenizer()
        self.assertEqual(json.loads(tokenizer.backend_tokenizer.to_str())['model']['type'],'WordLevel')
        self.assertEqual(tokenizer.encode('alpha beta gamma',add_special_tokens=False),[3,4,5])
        self.assertFalse(tokenizer.add_bos_token)

    def test_legacy_theta_maps_to_explicit_default_rope(self):
        config=self.config_class.from_dict(RAW_CONFIG).to_dict()
        self.assertEqual(normalized_rope(config),dict(rope_theta=100000,rope_scaling=None))

    def test_unsupported_rope_forms_and_head_dimensions_are_refused(self):
        for rope in [dict(rope_type='linear',rope_theta=100000,factor=2),
                     dict(rope_type='default',rope_theta=100000,partial_rotary_factor=0.5)]:
            config=self.config_class.from_dict(RAW_CONFIG).to_dict();config['rope_parameters']=rope
            with self.assertRaisesRegex(ValueError,'CANDIDATE_ROPE_PROFILE'):normalized_rope(config)
        config=self.config_class.from_dict(RAW_CONFIG).to_dict();config['head_dim']=8
        with self.assertRaisesRegex(ValueError,'CANDIDATE_HEAD_DIM'):normalized_rope(config)

    def test_actual_in_memory_bf16_to_fp32_load_and_tied_weights(self):
        model=self.loaded()
        self.assertEqual(model.lm_head.weight.data_ptr(),model.model.embed_tokens.weight.data_ptr())
        ids=self.torch.tensor([[3,4,5]],dtype=self.torch.int64)
        with self.torch.inference_mode():out=model(input_ids=ids,use_cache=False).logits
        self.assertEqual(list(out.shape),[1,3,32]);self.assertTrue(bool(self.torch.isfinite(out).all()))

    def test_positive_load_never_calls_kernelize_or_socket_connect(self):
        tensors=self.snapshot()
        with patch('transformers.modeling_utils.kernelize',side_effect=AssertionError('external kernels invoked')), \
             patch('socket.socket.connect',side_effect=AssertionError('network invoked')):
            self.loaded(tensors)

    def test_kernel_environment_change_refuses_before_constructor(self):
        with patch.dict(os.environ,{'USE_HUB_KERNELS':'1'}), \
             patch.object(self.model_class,'from_pretrained',side_effect=AssertionError('constructor reached')):
            with self.assertRaisesRegex(ValueError,'CANDIDATE_KERNEL_POLICY'):self.loaded({})

    def test_extra_special_tokens_have_explicit_new_binding(self):
        tokenizer=self.tokenizer();before=tokenizer_binding(tokenizer)
        self.assertNotIn('additional_special_tokens',tokenizer.special_tokens_map)
        tokenizer.extra_special_tokens=['<bos>','<eos>','alpha']
        self.assertNotEqual(tokenizer_binding(tokenizer),before)

    def test_lora_finite_gradient_frozen_backbone_and_local_adapter_roundtrip(self):
        from peft import LoraConfig,PeftModel,get_peft_model
        torch=self.torch;tensors=self.snapshot()
        model=get_peft_model(self.loaded(tensors),LoraConfig(r=4,lora_alpha=8,lora_dropout=0,
            target_modules=['q_proj','v_proj'],bias='none',use_rslora=False,use_dora=False))
        trainable={k:v for k,v in model.named_parameters() if v.requires_grad}
        self.assertEqual(sum(p.numel() for p in trainable.values()),112)
        self.assertTrue(all('lora_' in k for k in trainable))
        frozen={k:v.detach().clone() for k,v in model.named_parameters() if not v.requires_grad}
        ids=torch.tensor([[3,4,5,3,2]],dtype=torch.int64)
        model.train();optimizer=torch.optim.AdamW(list(trainable.values()),lr=.002,weight_decay=0)
        optimizer.zero_grad(set_to_none=True)
        loss=model(input_ids=ids,attention_mask=torch.ones_like(ids),labels=ids,use_cache=False).loss
        self.assertTrue(bool(torch.isfinite(loss)));loss.backward()
        self.assertTrue(all(p.grad is not None and bool(torch.isfinite(p.grad).all()) for p in trainable.values()))
        optimizer.step()
        for k,v in model.named_parameters():
            if k in frozen:self.assertTrue(torch.equal(v,frozen[k]),k)
        model.eval()
        with torch.inference_mode():expected=model(input_ids=ids,use_cache=False).logits
        with tempfile.TemporaryDirectory() as tmp:
            model.save_pretrained(tmp,safe_serialization=True,save_embedding_layers=False)
            self.assertTrue((Path(tmp)/'adapter_model.safetensors').is_file())
            restored=PeftModel.from_pretrained(self.loaded(tensors),tmp,is_trainable=False,local_files_only=True)
            restored.eval()
            with torch.inference_mode():actual=restored(input_ids=ids,use_cache=False).logits
            self.assertTrue(torch.equal(expected,actual))


if __name__=='__main__':unittest.main()
