"""Derive the six actual producer wrappers without changing retained v1 sources."""
from __future__ import annotations
import argparse
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
PARENT = "0d688de9eac96a1a43cc4fa487612199d4ce5d45"
OLD = "hia/platform/worker_profiles_current_v1/"
MAPPING = {
    "clock_producer.py": "hia/platform/worker_clock/static_build.py",
    "decisions_producer.py": "hia/platform/worker_decisions/static_build.py",
    **{name: OLD+name for name in ("common.py","task_lock.py","ack_append.py","log_append.py",
                                   "ingress_flush_update.py","build.py")},
}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def exact_replace(text, old, new):
    require(text.count(old)==1, "retained producer transformation seam differs")
    return text.replace(old,new,1)

def retained(name):
    env = dict(os.environ,GIT_NO_LAZY_FETCH="1",GIT_OPTIONAL_LOCKS="0")
    raw = subprocess.check_output(["git","show",PARENT+":"+name], cwd=ROOT,env=env)
    require((ROOT/name).read_bytes()==raw,"retained old producer bytes changed: "+name)
    return raw.decode()

def derive(name):
    text = retained(MAPPING[name])
    if name=="clock_producer.py":
        text=exact_replace(text,"from . import build as owner","from hia.platform.worker_clock import build as owner")
        text=exact_replace(text,"from .preflight import read_source","from hia.platform.worker_clock.preflight import read_source\nfrom .closure import additional_sources")
        text=exact_replace(text,"    original.original_main_binding(ROOT)","    original.original_main_binding(ROOT)\n    from hia.tests import worker_audit_original as shell_reference\n    require(shell_reference.original_audit_binding(ROOT).get(\"shell_program_projection_applied\") is True,\n            \"Current successor shell consumer projection required\")")
        text=exact_replace(text,"    return dict(sorted(result.items()))","    for name, row in additional_sources(ROOT).items():\n        require(name not in result or result[name]==row, \"successor clock source disagrees\")\n        result[name]=row\n    return dict(sorted(result.items()))")
    elif name=="decisions_producer.py":
        text=exact_replace(text,"from hia.tools.toolchain import build_native, compose_source, pinned_toolchain","from hia.tools.toolchain import build_native, compose_source, pinned_toolchain\nfrom .closure import additional_sources")
        text=exact_replace(text,"    audit_reference.original_audit_binding(ROOT)","    require(audit_reference.original_audit_binding(ROOT).get(\"shell_program_projection_applied\") is True,\n            \"Current successor shell consumer projection required\")")
        segment_start=text.index("def source_map():")
        segment_end=text.index("\ndef command(",segment_start)
        segment=exact_replace(text[segment_start:segment_end],"    return result", "    for name, row in additional_sources(ROOT).items():\n        require(name not in result or result[name]==row, \"successor decision source disagrees\")\n        result[name]=row\n    retained_producer = ROOT / \"hia/platform/worker_decisions/static_build.py\"\n    result[retained_producer.relative_to(ROOT).as_posix()] = identity(retained_producer.read_bytes())\n    return dict(sorted(result.items()))")
        text=text[:segment_start]+segment+text[segment_end:]
    elif name=="common.py":
        text=exact_replace(text,"from hia.platform.worker_clock import preflight as named_audit","from hia.platform.worker_clock import preflight as named_audit\nfrom .closure import additional_sources")
        text=exact_replace(text,'NAMESPACE="trnm.worker-four-profiles-current.v1"','OLD_HERE=ROOT/"hia/platform/worker_profiles_current_v1"\nNAMESPACE="trnm.worker-six-profiles-current.v2"')
        text=exact_replace(text,'CURRENT_REL=BOUNDARY_REL+"/native/current_profiles_v1"','CURRENT_REL=BOUNDARY_REL+"/native/current_profiles_v2"')
        text=exact_replace(text,'read(HERE/"historical-publication.json")','read(OLD_HERE/"historical-publication.json")')
        text=exact_replace(text,'paths.update(path for path in HERE.rglob("*") if path.is_file() and "__pycache__" not in path.parts)','paths.update(path for path in OLD_HERE.rglob("*") if path.is_file() and "__pycache__" not in path.parts)')
        text=exact_replace(text," return dict(sorted(result.items()))"," for name,value in additional_sources(ROOT).items():\n  require(name not in result or result[name]==value,\"Current successor source disagrees: \"+name)\n  result[name]=value\n return dict(sorted(result.items()))")
        text=exact_replace(text,'"hia.platform.worker_profiles_current_v1."+profile','"hia.platform.worker_profiles_successor_v2."+profile')
    elif name in ("task_lock.py","ack_append.py","log_append.py","ingress_flush_update.py"):
        text=exact_replace(text,"from hia.platform.worker_profiles_current_v1 import common","from . import common")
        if name=="log_append.py":
            text=exact_replace(text,"from hia.platform.worker_profiles_current_v1 import ack_append as ack_static","from . import ack_append as ack_static")
    return text.encode()

def verify(create=False):
    for name in MAPPING:
        raw=derive(name)
        p=HERE/name
        if create:
            require(not p.exists(),"successor producer already exists")
            p.write_bytes(raw)
        require(p.read_bytes()==raw,"derived actual producer differs: "+name)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--create",action="store_true")
    verify(p.parse_args().create)
