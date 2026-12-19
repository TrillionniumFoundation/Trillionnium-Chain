#!/usr/bin/env python3
"""Exact synthetic algebra; no network, node execution, or empirical parameters."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,itertools
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"reviews/resource_delivery_calculus_exact_checks.json"
def require(value,label):
    if not value:raise ValueError(label)
def plus(x):return max(F(0),x)
def rat(x):return {"numerator":x.numerator,"denominator":x.denominator}
def conv(r1,l1,r2,l2,t):
    clip=lambda x:min(t,max(F(0),x))
    corners=sorted({F(0),t,clip(l1),clip(t-l2)})
    values=[r1*plus(u-l1)+r2*plus(t-u-l2) for u in corners]
    return min(values),list(zip(corners,values))
rate_pairs=[(F(1),F(2)),(F(3,2),F(7,3)),(F(11),F(5)),(F(1,7),F(2,9))]
latency_pairs=[(F(0),F(0)),(F(0),F(1,4)),(F(2),F(3)),(F(1,3),F(2,7))]
convolution_rows=[];bounds=[];overload=[]
for (r1,r2),(l1,l2) in itertools.product(rate_pairs,latency_pairs):
    r=min(r1,r2);l=l1+l2
    times=sorted({F(0),l1,l2,l/2,l,l+F(1,7),l+3,l+100})
    for t in times:
        actual,corners=conv(r1,l1,r2,l2,t);predicted=r*plus(t-l)
        require(actual==predicted,"piecewise linear convolution at all candidate corners")
        convolution_rows.append({"rates":[rat(r1),rat(r2)],"latencies":[rat(l1),rat(l2)],
            "time":rat(t),"exact_convolution":rat(actual),
            "corners":[{"u":rat(u),"value":rat(v)} for u,v in corners]})
    for sigma,rho in itertools.product((F(0),F(1,3),F(10)),(F(0),r/2,r)):
        b=sigma+rho*l;delay=l+sigma/r
        points=sorted({F(0),F(1,1000),l/2,l,l+1,l+100})
        for u in points:
            alpha=F(0) if u==0 else sigma+rho*u
            beta=r*plus(u-l)
            require(alpha-beta<=b,"backlog bound at both linear pieces")
            require(alpha<=r*plus(u+delay-l),"horizontal delay dominance")
        require(rho-r<=0,"post-latency slope nonpositive")
        bounds.append({"R":rat(r),"L":rat(l),"sigma":rat(sigma),"rho":rat(rho),
            "backlog_bound":rat(b),"virtual_delay_bound":rat(delay),
            "strict_engineering_headroom":rho<r})
    rho=3*r/2;sigma=F(1,3)
    times=[l+1,l+2,l+100]
    differences=[sigma+rho*t-r*plus(t-l) for t in times]
    require(differences[0]<differences[1]<differences[2],"overload increasing")
    require((differences[2]-differences[0])/(times[2]-times[0])==rho-r,"overload exact slope")
    overload.append({"R":rat(r),"L":rat(l),"rho":rat(rho),"times":[rat(t) for t in times],
        "arrival_minus_service":[rat(d) for d in differences]})
doc=ROOT/"deliverables/PoN_Resource_Delivery_Interface_20261219_ZH.md"
out={"schema":"trnm-resource-delivery-calculus-exact-check-v1","complete":True,
    "derivation_sha256":hashlib.sha256(doc.read_bytes()).hexdigest(),
    "parameter_origin":"explicit synthetic rational examples; never native observations",
    "convolution_case_count":len(convolution_rows),"bound_case_count":len(bounds),
    "overload_case_count":len(overload),"convolution":convolution_rows,
    "bounds":bounds,"overload":overload,
    "continuous_general_proof":"separate derivation, not established by finite examples",
    "fifo_or_bounded_reordering_required_for_individual_delay":True,
    "initial_unaccounted_work_allowed":False,"actual_service_parameters_established":False,
    "joint_consensus_parameters_filled":0,"network_requests":0,
    "native_execution":False,"production_qualified":False}
OUT.write_text(json.dumps(out,indent=2,sort_keys=True)+"\n")
print(json.dumps({"output":str(OUT),"sha256":hashlib.sha256(OUT.read_bytes()).hexdigest(),
    "bytes":OUT.stat().st_size,"convolution":len(convolution_rows),"bounds":len(bounds),
    "overload":len(overload)},sort_keys=True))
