"""Parameter-complete HCSN sizing; no torch dependency."""
from dataclasses import asdict, dataclass, field
import math

@dataclass(frozen=True)
class HCSNConfig:
    width: int = 1024
    layers: int = 24
    input_dim: int = 32
    heads: dict = field(default_factory=dict)
    vocab_size: int = 8192
    dt_min: float = .05
    dt_max: float = 1.
    rms_eps: float = 1e-6
    initial_boundary: float = .5
    initial_ready: float = .5
    scan_mode: str = 'sequential'
    residual_scale: float | None = None
    bias: bool = True

    def __post_init__(self):
        for key in ('width','layers','input_dim','vocab_size'):
            value = getattr(self,key)
            if not isinstance(value,int) or isinstance(value,bool) or value < 1:
                raise ValueError(key+' must be a positive integer')
        if not 0 < self.dt_min <= self.dt_max < math.inf:
            raise ValueError('require finite 0 < dt_min <= dt_max')
        if not 0 < self.rms_eps < math.inf:
            raise ValueError('rms_eps must be positive and finite')
        if not (0 <= self.initial_boundary <= 1 and 0 <= self.initial_ready <= 1):
            raise ValueError('initial states must be in [0,1]')
        if self.scan_mode not in ('sequential','parallel'):
            raise ValueError('unknown scan mode')
        if self.residual_scale is not None and not 0 < self.residual_scale < math.inf:
            raise ValueError('residual_scale must be positive and finite')
        for name,spec in self.heads.items():
            if not name or '.' in name or spec['kind'] not in ('ce','mse') or spec['dim'] < 1:
                raise ValueError('invalid head specification: '+name)

    @property
    def effective_residual_scale(self):
        return self.residual_scale if self.residual_scale is not None else self.layers ** -.5

CORE_PRESETS = {'0.1B':(24,1024),'0.5B':(30,2048),'1B':(38,2560)}
LANGUAGE_PRESETS = {'0.1B':(20,1024),'0.5B':(28,2048),'1B':(37,2560)}

def parameter_manifest(config,profile='event_stem'):
    d=config.width
    result=[]
    def add(name,shape,role):
        result.append(dict(name=name,shape=list(shape),role=role,parameters=math.prod(shape)))
    if profile=='event_stem':
        add('input_projection.weight',(d,config.input_dim),'event/latent input adapter')
        if config.bias: add('input_projection.bias',(d,),'input adapter bias')
    elif profile=='language':
        add('embedding.weight',(config.vocab_size,d),'token input embedding')
    else: raise ValueError('unknown profile')
    roles={'drive':'input-conditioned call/put/hit drive','time':'bounded elapsed time',
           'gate':'boundary output gate','out':'dense residual state communication'}
    for layer in range(config.layers):
        for site,role in roles.items():
            add(f'blocks.{layer}.{site}.weight',(d,d),role)
            if config.bias: add(f'blocks.{layer}.{site}.bias',(d,),role+' bias')
    heads=config.heads if profile=='event_stem' else {'lm_head':dict(dim=config.vocab_size,kind='ce')}
    for name,spec in heads.items():
        prefix='heads.'+name if profile=='event_stem' else name
        add(prefix+'.weight',(spec['dim'],d),name+' '+spec['kind']+' output')
        if config.bias: add(prefix+'.bias',(spec['dim'],),name+' output bias')
    return result

def resource_estimate(config,profile='event_stem',batch=1,tokens=2048,edit_rows=256):
    d=config.width
    manifest=parameter_manifest(config,profile)
    total=sum(x['parameters'] for x in manifest)
    matrices=sum(x['parameters'] for x in manifest if len(x['shape'])==2)
    if profile=='language': matrices-=config.vocab_size*d
    return dict(config=asdict(config),profile=profile,active_trainable_parameters=total,
        core_block_parameters=config.layers*4*(d*d+int(config.bias)*d),
        checkpoint_tensor_bytes_fp16_or_bf16=2*total,checkpoint_tensor_bytes_fp32=4*total,
        dense_flops_per_item_forward_only=2*matrices,
        dense_flops_requested_batch_forward_only=2*matrices*batch*tokens,
        recurrent_state_bytes_fp32=2*batch*config.layers*d*4,
        one_fp32_sequence_tensor_bytes=batch*tokens*d*4,
        one_block_cache_bytes_fp32_conservative=26*batch*tokens*d*4,
        one_square_weight_fp32_bytes=d*d*4,dual_ridge_gram_fp32_bytes=edit_rows*edit_rows*4,
        dual_ridge_keys_fp32_bytes=edit_rows*(d+int(config.bias))*4,
        batch=batch,sequence_length=tokens,edit_rows=edit_rows,
        caveats=['Untrained architecture sizing, not training results.',
        'Tensor storage only: excludes checkpoint headers and measured device peak.',
        'FLOPs exclude phase exponentials, norms, scan, local solves, retries and replay.',
        'Portable parallel scan: O(T log T) work, O(log T) depth; not a fused kernel.',
        'Event head names, labels and masks require a real RSI task contract.'])
