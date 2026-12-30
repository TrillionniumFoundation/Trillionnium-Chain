"""Input-conditioned phase-type renewal HCSN shared-stem prototype.

A NEW specialization of the repository's Erlang cell: rates depend on layer
input, not this layer's previous boundary. Only this restriction makes its
exact frozen-rate token map affine/associative. Not Brownian QVI or live RK4.
All weights initially untrained. No learned norm, unused pad, or frozen body.
"""
from fractions import Fraction
import torch
from torch import Tensor,nn
try:
    from .config import HCSNConfig,parameter_manifest,resource_estimate
except ImportError:
    from config import HCSNConfig,parameter_manifest,resource_estimate

SOURCE=dict(repository='TrillionniumFoundation/hepta-private-ci',
    commit='12ef25af15e40b53b44b277e61d799f670127b4a',
    channels_path='tools/hcsn/erlang_flow_20261224/cell.py',
    channels_git_blob='9555bd0babd982f1d894c2437f3e5f63d753bcc0',
    flow_path='tools/hcsn/erlang_flow_20261224/continuous.py',
    flow_git_blob='fceee125d239b35616499cd8426c688385523828',
    profile='input_conditioned_frozen_erlang_v1',
    changes=['Removed previous-boundary feedback from same-layer channel rates.',
             'Added bounded input-dependent duration and gate.',
             'Added exact affine scan and parameter-free RMS pre-normalization.'])

def _constants():
    d1=Fraction(5,9); d2=(1+4*d1)/9; s=Fraction(2,3)
    r=(3*d2-s*d1)/(3-s); j=2*(d2-r); k=1+2*(1-d2)
    w=3*j/5; u=(j+6*w)/5; b=(k/2+u-w)/3; a=k/4-b-u
    return float(a/b),float(u/b),float(w/b)
CALL_A,CALL_U,CALL_W=_constants()
CHANNEL_BIAS=.825
BOUNDARY_RATE=.75

def _state_dtype(x):
    return torch.float64 if x.dtype==torch.float64 else torch.float32

def channels(x):
    """Pinned channels; probability-endpoint clipping only corrects roundoff."""
    x=x.to(_state_dtype(x)); y=x.clamp_min(0); z=torch.exp(-y); zz=z*z
    gap=-torch.expm1(-y)
    call=gap.square()*(CALL_A*(2+z)+CALL_U*(3+2*z+zz))
    call=call+CALL_W*(y*zz*zz-gap)
    put=(1+3*y)*torch.exp(-3*y)
    hit=torch.where(x>=0,(.625+.5*y)*zz,1-.375*torch.exp(2*x.clamp_max(0)))
    return call.clamp(0,1),put.clamp(0,1),hit.clamp(0,1)

def affine_coefficients(drive_pre,time_pre,dt_min,dt_max):
    """Exact triangular affine map b'=db*b+g*a+rb, a'=da*a+ra."""
    dtype=_state_dtype(drive_pre)
    drive_pre=drive_pre.to(dtype); time_pre=time_pre.to(dtype)
    dt=dt_min+(dt_max-dt_min)*torch.sigmoid(time_pre)
    call,put,hit=channels(CHANNEL_BIAS-drive_pre)
    lam=.5+hit; equilibrium=.5/lam
    steady=(3*call+9*put+4*equilibrium*hit)/16
    db=torch.exp(-BOUNDARY_RATE*dt); da=torch.exp(-lam*dt)
    gap=(lam-BOUNDARY_RATE)*dt
    near=gap.abs()<1e-4
    absolute_gap=gap.abs()
    safe_gap=torch.where(near,torch.ones_like(gap),absolute_gap)
    # Scale by the slower decay. A negative gap otherwise evaluates exp(+|gap|)
    # and can overflow before multiplication by the underflowed faster decay.
    decay=torch.where(gap>=0,db,da)
    tail=decay*(-torch.expm1(-absolute_gap)/safe_gap)
    series_gap=torch.where(near,gap,torch.zeros_like(gap))
    near_integral=db*(1+series_gap*(-.5+series_gap*(1/6-series_gap/24)))
    integral=dt*torch.where(near,near_integral,tail)
    g=BOUNDARY_RATE*.25*hit*integral
    rb=-torch.expm1(-BOUNDARY_RATE*dt)*steady-g*equilibrium
    ra=-torch.expm1(-lam*dt)*equilibrium
    return dict(db=db,g=g,rb=rb,da=da,ra=ra,dt=dt,call=call,put=put,hit=hit,
                equilibrium=equilibrium)

def _compose(after,before):
    db2,g2,rb2,da2,ra2=after; db1,g1,rb1,da1,ra1=before
    return (db2*db1,db2*g1+g2*da1,db2*rb1+g2*ra1+rb2,da2*da1,da2*ra1+ra2)

def renewal_scan(coefficients,initial,mode='sequential'):
    """Inclusive scan [B,T,D]; portable parallel O(T log T), not a fused kernel."""
    maps=tuple(coefficients[k] for k in ('db','g','rb','da','ra'))
    if maps[0].ndim!=3 or maps[0].shape[1]<1: raise ValueError('expect nonempty [B,T,D]')
    b0,a0=initial
    if b0.shape!=maps[0][:,0].shape or a0.shape!=b0.shape:
        raise ValueError('initial state must be [B,D]')
    if mode=='sequential':
        b,a=b0,a0; bs=[]; ready=[]
        db,g,rb,da,ra=maps
        for t in range(db.shape[1]):
            b,a=db[:,t]*b+g[:,t]*a+rb[:,t],da[:,t]*a+ra[:,t]
            bs.append(b); ready.append(a)
        return torch.stack(bs,dim=1),torch.stack(ready,dim=1)
    if mode!='parallel': raise ValueError('unknown scan mode')
    step=1
    while step<maps[0].shape[1]:
        suffix=_compose(tuple(v[:,step:] for v in maps),tuple(v[:,:-step] for v in maps))
        maps=tuple(torch.cat((v[:,:step],tail),dim=1) for v,tail in zip(maps,suffix))
        step*=2
    db,g,rb,da,ra=maps
    return db*b0[:,None]+g*a0[:,None]+rb,da*a0[:,None]+ra

class HCSNBlock(nn.Module):
    def __init__(self,config,*,device=None,dtype=None):
        super().__init__(); self.config=config
        kwargs=dict(device=device,dtype=dtype)
        for name in ('drive','time','gate','out'):
            setattr(self,name,nn.Linear(config.width,config.width,bias=config.bias,**kwargs))
        self.residual_scale=config.effective_residual_scale

    def normalize(self,x):
        work=x.to(_state_dtype(x))
        return (work*torch.rsqrt(work.square().mean(dim=-1,keepdim=True)+self.config.rms_eps)).to(x.dtype)

    def one_step_from_preact(self,drive_pre,time_pre,previous_b,previous_ready):
        """Local elementwise map; the supplied prestate remains fixed.

        Local finite differences of this method are NOT total sequence derivatives.
        """
        q=affine_coefficients(drive_pre,time_pre,self.config.dt_min,self.config.dt_max)
        b=q['db']*previous_b+q['g']*previous_ready+q['rb']
        ready=q['da']*previous_ready+q['ra']
        return dict(q,b=b,ready=ready,boundary=6*(b-.375))

    def flow_from_preact(self,drive_pre,time_pre,initial_state=None,scan_mode=None):
        q=affine_coefficients(drive_pre,time_pre,self.config.dt_min,self.config.dt_max)
        if initial_state is None:
            b0=torch.full_like(q['dt'][:,0],self.config.initial_boundary)
            a0=torch.full_like(b0,self.config.initial_ready)
        else:
            b0,a0=(v.to(device=drive_pre.device,dtype=q['dt'].dtype) for v in initial_state)
        b,ready=renewal_scan(q,(b0,a0),scan_mode or self.config.scan_mode)
        previous_b=torch.cat((b0[:,None],b[:,:-1]),dim=1)
        previous_ready=torch.cat((a0[:,None],ready[:,:-1]),dim=1)
        lam=.5+q['hit']
        events=q['hit']*(q['equilibrium']*q['dt']-
                (previous_ready-q['equilibrium'])*torch.expm1(-lam*q['dt'])/lam)
        return dict(q,b=b,ready=ready,previous_b=previous_b,previous_ready=previous_ready,
                    boundary=6*(b-.375),events=events,final_state=(b[:,-1],ready[:,-1]))

    def forward(self,x,initial_state=None,*,return_cache=False,scan_mode=None):
        normalized=self.normalize(x)
        drive_pre=self.drive(normalized); time_pre=self.time(normalized); gate_pre=self.gate(normalized)
        flow=self.flow_from_preact(drive_pre,time_pre,initial_state,scan_mode)
        gate=torch.sigmoid(gate_pre.to(_state_dtype(gate_pre)))
        mix=flow['boundary']*gate
        out_linear=self.out(mix.to(x.dtype))
        output=x+self.residual_scale*out_linear
        cache=None
        if return_cache:
            cache=dict(flow,input=x,normalized_input=normalized,drive_pre=drive_pre,
                       time_pre=time_pre,gate_pre=gate_pre,gate=gate,mix=mix,
                       out_linear=out_linear,output=output)
        return output,flow['final_state'],cache

class _Backbone(nn.Module):
    def _make_blocks(self,config,device,dtype):
        self.config=config
        self.blocks=nn.ModuleList([HCSNBlock(config,device=device,dtype=dtype)
                                   for _ in range(config.layers)])

    def _forward_blocks(self,embedded,state,return_edit_cache,cache_blocks,scan_mode):
        if embedded.ndim!=3 or embedded.shape[1]<1: raise ValueError('expect nonempty [B,T,D]')
        if state is not None and len(state)!=len(self.blocks):
            raise ValueError('one (b,ready) pair required per layer')
        requested=set(range(len(self.blocks))) if cache_blocks is None else set(cache_blocks)
        if any(not isinstance(i,int) or i<0 or i>=len(self.blocks) for i in requested):
            raise ValueError('invalid cache block index')
        hidden=embedded; states=[]; caches={}
        for i,block in enumerate(self.blocks):
            hidden,final_state,cache=block(hidden,None if state is None else state[i],
                return_cache=return_edit_cache and i in requested,scan_mode=scan_mode)
            states.append(final_state)
            if cache is not None: caches[i]=cache
        return hidden,states,caches

    def _block_editable_sites(self):
        return {f'blocks.{i}.{name}':getattr(block,name)
                for i,block in enumerate(self.blocks) for name in ('drive','time','gate','out')}


class HCSNStem(_Backbone):
    """Shared event/latent stem. Head semantics come from an external contract.

    All returned heads are raw values/logits. Quantized runtime export must use
    an explicit schema, projection, range checks and provenance. No silent truncation.
    No labels or action semantics are inferred from column numbers.
    """
    def __init__(self,config,*,device=None,dtype=None):
        super().__init__()
        self.input_projection=nn.Linear(config.input_dim,config.width,bias=config.bias,
                                        device=device,dtype=dtype)
        self._make_blocks(config,device,dtype)
        self.heads=nn.ModuleDict({name:nn.Linear(config.width,spec['dim'],bias=config.bias,
                                device=device,dtype=dtype) for name,spec in config.heads.items()})

    def editable_sites(self):
        return dict({'input_projection':self.input_projection},**self._block_editable_sites(),
                    **{'heads.'+name:head for name,head in self.heads.items()})

    def forward(self,inputs,state=None,*,return_edit_cache=False,cache_blocks=None,scan_mode=None):
        if inputs.ndim!=3 or inputs.shape[-1]!=self.config.input_dim:
            raise ValueError('inputs must have shape [B,T,input_dim]')
        embedded=self.input_projection(inputs)
        hidden,states,caches=self._forward_blocks(embedded,state,return_edit_cache,cache_blocks,scan_mode)
        return dict(hidden=hidden,state=states,heads={name:head(hidden) for name,head in self.heads.items()},
            cache=dict(inputs=inputs,embedding=embedded,blocks=caches,hidden=hidden)
                  if return_edit_cache else None)


class HCSNLanguageModel(_Backbone):
    """Optional language qualification wrapper; untied embedding/output weights."""
    def __init__(self,config,*,device=None,dtype=None):
        super().__init__()
        self.embedding=nn.Embedding(config.vocab_size,config.width,device=device,dtype=dtype)
        self._make_blocks(config,device,dtype)
        self.lm_head=nn.Linear(config.width,config.vocab_size,bias=config.bias,device=device,dtype=dtype)

    def editable_sites(self):
        return dict({'embedding':self.embedding},**self._block_editable_sites(),lm_head=self.lm_head)

    def forward(self,tokens,state=None,*,return_edit_cache=False,cache_blocks=None,scan_mode=None,
                return_logits=True):
        if tokens.ndim!=2 or tokens.shape[1]<1: raise ValueError('tokens must be nonempty [B,T]')
        embedded=self.embedding(tokens)
        hidden,states,caches=self._forward_blocks(embedded,state,return_edit_cache,cache_blocks,scan_mode)
        return dict(hidden=hidden,state=states,logits=self.lm_head(hidden) if return_logits else None,
            cache=dict(tokens=tokens,embedding=embedded,blocks=caches,hidden=hidden)
                  if return_edit_cache else None)

def audit_module_parameters(config,profile='event_stem'):
    """Cross-check formula manifest against an actual allocation-free meta module."""
    factory=HCSNStem if profile=='event_stem' else HCSNLanguageModel
    model=factory(config,device='meta')
    actual={name:dict(shape=list(p.shape),parameters=p.numel(),requires_grad=p.requires_grad)
            for name,p in model.named_parameters()}
    expected={item['name']:item for item in parameter_manifest(config,profile)}
    if actual.keys()!=expected.keys(): raise AssertionError('manifest/module names differ')
    for name,item in actual.items():
        if item['shape']!=expected[name]['shape'] or item['parameters']!=expected[name]['parameters']:
            raise AssertionError('parameter mismatch: '+name)
    total=sum(item['parameters'] for item in actual.values())
    return dict(active_trainable_parameters=total,tensor_count=len(actual),
                all_parameters_require_grad=all(x['requires_grad'] for x in actual.values()),
                unique_parameter_objects=len({id(p) for p in model.parameters()}),
                manifest_matches_module=True,
                tensors=[dict(expected[name],**item) for name,item in actual.items()])
