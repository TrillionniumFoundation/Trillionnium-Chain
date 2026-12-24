"""Current pure owner-facing Value source role; selected owner and CLI stay HOLD."""
from hashlib import sha256
import json
from pathlib import Path
import stat
import subprocess

ROOT=Path(__file__).resolve().parents[3]
SCOPE="hia/platform/worker_journal_owner_value_admission_current_v1/scope.json"
SCOPE_SHA="795356712df923702aff5ebf48ace65f5cf5206bdc9168d69b792c5da01e3d54"
PARENT="605edca08ec044b02a11209eec2d1ab120616be0"
TREE="7dc14c85a0134b9341931ede13c7e34bca5d5920"
LOCK="trillionnium/Cargo.lock"
OLD_VALUE="hia/src/worker_agent/journal_value_validate.hepta"
CURRENT_VALUE="hia/src/worker_agent/journal_value_validate_current_v2.hepta"
OLD_CLI="hia/platform/worker_decisions/audit_journal_framing_current_v5_sources.json"
ABI="hia/platform/worker_journal_append/abi.json"
HOLD="HOLD_SELECTED_OWNER_AND_CLI"
ROLE_NAMES={"proposed_line_value","history_line_value"}

def identity(raw):
    return {"bytes":len(raw),"sha256":sha256(raw).hexdigest()}

def require(ok,message):
    if not ok:raise ValueError(message)

def regular(root,name):
    path=Path(name)
    require(not path.is_absolute() and path.as_posix()==name and ".." not in path.parts,
            "Noncanonical current pure Value source")
    p=root/path;before=p.lstat()
    require(p.resolve(strict=True)==p and stat.S_ISREG(before.st_mode) and before.st_nlink==1,
            "Aliased current pure Value source")
    raw=p.read_bytes();after=p.lstat()
    require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
            (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),
            "Current pure Value source interval changed")
    return raw

def git(root,*args):
    return subprocess.check_output(["git","--no-replace-objects","-C",str(root),*args],timeout=30).decode().strip()

def classify_cli_delta(old_sources,current_sources,expected):
    require(set(old_sources)==set(current_sources) and len(old_sources)==1197,
            "Historical ordinary CLI exact source roster differs")
    changed={n:{"historical":old_sources[n],"current":current_sources[n]} for n in old_sources if old_sources[n]!=current_sources[n]}
    require(changed=={LOCK:{"historical":expected["historical"],"current":expected["current"]}},
            "Unreviewed historical selected CLI current source drift")
    require(expected["historical"]!=expected["current"],"Old selected CLI must not be relabelled current")
    return changed

def verify(root=ROOT):
    root=Path(root).absolute();raw=regular(root,SCOPE)
    require(identity(raw)["sha256"]==SCOPE_SHA,"Current pure owner-facing source authority differs")
    d=json.loads(raw)
    require(d["schema"]=="trnm.worker-owner-value-current-source-scope.v1" and
            d["immutable_current_source_parent"]=={"commit":PARENT,"tree":TREE},
            "Current pure owner-facing immutable source parent differs")
    require(git(root,"rev-parse",PARENT+"^{tree}")==TREE,
            "Actual immutable parent tree differs")
    require(d["authority"]==HOLD and all(d[k] is False for k in
            ("selected_owner_qualified","ordinary_cli_current_qualified","transaction_or_ownership_semantics_changed","production_activation","retirement_accepted")),
            "Current pure owner-facing source role overclaims qualification")
    require(set(d["current_value_roles"])==ROLE_NAMES and len(d["source_pins"])==28,
            "Current pure owner-facing source roster differs")
    captured={}
    for name,pin in d["source_pins"].items():
        raw=regular(root,name)
        require(identity(raw)=={k:pin[k] for k in ("bytes","sha256")} and
                git(root,"rev-parse",PARENT+":"+name)==pin["git_blob"],
                "Current pure owner-facing exact source identity differs: "+name)
        captured[name]=identity(raw)
    abi=json.loads(regular(root,ABI))
    require(abi["hia_value"]==OLD_VALUE and abi["original_serde_json"]=="1.0.149 default std, no arbitrary_precision or float_roundtrip",
            "Historical owner Value contract changed")
    require(abi["status"]["json_phase"]=={"1":"proposed line","2":"history"},
            "Historical pure admission phase names differ")
    require(d["current_value_roles"]=={
        "proposed_line_value":{"historical_abi_json_phase":1,"current_pure_validator":CURRENT_VALUE},
        "history_line_value":{"historical_abi_json_phase":2,"current_pure_validator":CURRENT_VALUE}},
        "Current pure phase source mapping differs")
    for name,role in d["historical_selected_owner_roles"].items():
        old=json.loads(regular(root,role["receipt"]["path"]))
        require(OLD_VALUE in old["sources"] and CURRENT_VALUE not in old["sources"],
                "Historical selected owner parser source role was silently changed")
        encoded=regular(root,role["path"])
        require(identity(encoded)==role["encoded"] and identity(bytes.fromhex(encoded.decode().strip()))==role["archive"],
                "Historical selected owner machine archive bytes changed")
        require(identity(regular(root,role["binding"]["path"]))==role["binding"]["identity"],
                "Historical selected owner binding changed")
    cli=json.loads(regular(root,OLD_CLI));old_sources=cli["sources"]
    current={name:identity(regular(root,name)) for name in old_sources}
    drift=classify_cli_delta(old_sources,current,d["historical_cli_lock"]["current_source_lock_drift"])
    return {"status":"PASS_CURRENT_PURE_VALUE_SOURCE_SCOPE_ONLY","authority":HOLD,
            "exact_source_pins":captured,"historical_cli_source_count":len(old_sources),"historical_cli_current_drift":drift,
            "selected_owner_qualified":False,"ordinary_cli_current_qualified":False}

def require_current_selected_owner():
    raise ValueError("HOLD: new current selected ACK/Log owner machine/source and ordinary CLI qualification are absent")
