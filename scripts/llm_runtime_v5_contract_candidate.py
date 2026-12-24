"""Explicit development v5 loaded-config projection; original runtime source stays frozen."""
import llm_runtime_pilot as original

require = original.require
architecture = original.architecture

def loaded_architecture(config):
    """Read only the exact unscaled Llama RoPE representation used by v5.

    This is a projection of the already loaded object for comparison to the
    original pinned model's legacy config, not a conversion of material input.
    The legacy path is unchanged. Ambiguous, scaled, partial or per-layer RoPE
    declarations are not within the frozen public family.
    """
    require(type(config) is dict, 'RUNTIME_CONFIG_PROFILE')
    if 'rope_parameters' not in config:
        return architecture(config)
    rope = config['rope_parameters']
    require('rope_theta' not in config and 'rope_scaling' not in config and
            type(rope) is dict and set(rope) == {'rope_theta', 'rope_type'} and
            rope['rope_type'] == 'default', 'RUNTIME_V5_ROPE_PROFILE')
    hidden = config.get('hidden_size')
    heads = config.get('num_attention_heads')
    head_dim = config.get('head_dim')
    require(type(hidden) is int and type(heads) is int and type(head_dim) is int and
            hidden > 0 and heads > 0 and hidden % heads == 0 and
            head_dim == hidden // heads, 'RUNTIME_V5_HEAD_DIM')
    projected = dict(config)
    del projected['rope_parameters']
    projected['rope_theta'] = rope['rope_theta']
    projected['rope_scaling'] = None
    return architecture(projected)

def make_contract(model, tokenizer, shapes, materials, manifest, plan):
    """Original make_contract sequence, with only the strict v5 loaded-object readback."""
    from llm_base_material import loaded_config
    config = loaded_config(model, tokenizer, manifest)
    require(loaded_architecture(model.config.to_dict()) == original.architecture(config),
            'RUNTIME_BASE_CONFIG_BINDING')
    index = {name: original.tensor_descriptor(tensor)
             for name, tensor in original.backbone_tensors(model, shapes).items()}
    return original.contract_from_inventory(index, tokenizer.chat_template, config, manifest, plan)
