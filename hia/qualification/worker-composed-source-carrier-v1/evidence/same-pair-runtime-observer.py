"""Observe the existing complete Worker gate on the exact delivered carrier pair."""
from pathlib import Path
import json,sys,traceback
from hia.platform.worker_ingress_consumer_v1 import contract as q
from hia.platform.worker_ingress_consumer_v1.qualify import native_inputs
from hia.platform.worker_private_main_split_v2.commands import Commands
from hia.platform.worker_composed_consumer_source_pack_v1 import contract as c, pack

root=Path("/tmp/trnm-chain-hia-b95d52bd/composed-carrier-v1-source")
validation=Path("/tmp/trnm-chain-hia-b95d52bd/composed-carrier-v1-validation-attempt2")
output=Path("/tmp/trnm-chain-hia-b95d52bd/composed-carrier-v1-same-pair-runtime")
expected_reference="8b2c34bae7b4bfc48b3d06f1904e851a117a9098"
expected_candidate="4742c44acb5f466c82d504404983d2a3c97a2fa2"
candidate_root=validation/"prepared/candidate-checkout"
native=validation/"prepared/package/native"
carrier=validation/"created/round-trip"
c.require(Path.cwd().resolve()==root==c.ROOT==q.ROOT,"Use the exact committed producer")
c.require(not output.exists(),"Use a fresh same-pair observation directory")
output.mkdir()
target=output/"target"
target.mkdir()
before=candidate=native_before=commands=verified=None
result={"schema":"trnm.worker-composed-carrier-same-pair-runtime-observation.v1",
        "status":"FAIL","full_worker_accepted":False,"source_pack_same_pair_runtime_accepted":False,
        "reference_head":expected_reference,"candidate_head":expected_candidate,
        "production_activation":False,"whole_worker_native":False,"whole_chain_native":False,
        "old_failures_relabelled":False,"other_source_pairs_used_as_current_evidence":False,
        "observer_program":c.identity(Path(__file__).read_bytes())}
try:
    built_path=validation/"result.json"
    c.require(c.identity(built_path.read_bytes())=={"bytes":10049,"sha256":"af0e277e0b84cbd52df30d6650dcb2414aa5c3f50b94a87daef4d5d095c4c128"},
              "Exact completed delivered-build observation differs")
    built=c.common.unique_json(built_path.read_bytes())
    c.require(built["status"]=="PASS" and built["selected_source_pack_build_accepted"]
              and built["reference_head"]==expected_reference and built["candidate_head"]==expected_candidate,
              "The exact source carrier must complete its independent delivered-build gate first")
    result["delivered_build_observation"]={"path":str(built_path),**c.identity(built_path.read_bytes())}
    construction=c.common.unique_json((validation/"created/result.json").read_bytes())
    parameters=construction["parameters"]
    c.require(parameters["reference_head"]==expected_reference and parameters["candidate_head"]==expected_candidate,
              "The delivered carrier belongs to another source pair")
    verified=pack.verify_directory(carrier,**parameters)
    result["carrier_parameters"]=parameters
    before,candidate=q.capture(root,"reference"),q.capture(candidate_root,"candidate")
    c.require(before["context"]["head"]==expected_reference
              and candidate["context"]["head"]==expected_candidate,
              "Actual execution source commits differ from the exact delivered pair")
    result["source_contract"]=c.bind_domains(before,candidate,root,candidate_root)
    c.save(output/"reference-before.json",before)
    c.save(output/"candidate-before.json",candidate)
    result["actual_reference"]=before["context"]
    result["actual_candidate"]=candidate["context"]
    result["qualifier_sources"]=before["qualifier_sources"]
    result["original_worker_binding"]=q.original.bind_original_worker(root)
    result["frozen_private_source_admission"]=q.original.reference_admission(root)
    result["candidate_admission"]=q.effective_admission(candidate_root,"candidate")
    native_before=native_inputs(native)
    c.save(output/"native-before.json",native_before)
    additions=q.additions(root)

    class PairCommands(Commands):
        def fence(self):
            c.common.require_map(candidate_root,candidate["sources"],"Actual selected runtime source")
            c.require(native_inputs(native)==native_before,"Actual composed native artifacts changed")
            return super().fence()

    commands=PairCommands(output/"commands",root,before["sources"])
    commands.run("same-pair-preflight",["bash","scripts/project-preflight.sh"],timeout=60)
    phases={}
    for role,source,domain in (("reference",root,before),("candidate",candidate_root,candidate)):
        phase_output=output/(role+"-worker")
        process=commands.run(role+"-complete-worker-phase",
            [sys.executable,"-B","-m","hia.platform.worker_ingress_consumer_v1.worker",
             "--output",phase_output,"--target-dir",target,"--role",role,"--native",native],
            cwd=source,env=q.original.qualification_environment(),timeout=3600,
            succeeds=False,keep_timeout=True)
        receipt=phase_output/"result.json"
        if receipt.is_file():
            phase=c.common.unique_json(receipt.read_bytes())
            c.require(phase.get("schema")==q.SCHEMA and phase.get("role")==role
                      and phase.get("actual_context")==domain["context"]
                      and phase.get("qualifier_sources")==before["qualifier_sources"],
                      "Worker phase belongs to another source or qualifier domain")
        else:
            phase={"status":"FAIL","failure":"No complete Worker phase receipt"}
        observed=commands.records[-1]
        if observed["timed_out"] or process.returncode not in (0,1):
            phase.update(status="FAIL",phase_process_failure={
                "exit_code":process.returncode,"timed_out":observed["timed_out"]})
        if process.returncode==1 and phase.get("status")=="PASS":
            phase.update(status="FAIL",phase_process_failure="Nonzero phase with PASS receipt")
        phases[role]=phase
        c.save(output/"worker-phases.json",phases)
        print(json.dumps({"role":role,"status":phase["status"],"head":domain["context"]["head"],
                          "failure":phase.get("failure")},sort_keys=True),flush=True)
    result["actual_worker_phases"]=phases
    if all(set(phase.get("suites",{}))==set(q.SUITES) for phase in phases.values()):
        result["comparison"]=q.compare(phases["reference"],phases["candidate"],additions)
        result["full_worker_accepted"]=result["comparison"]["full_worker_accepted"]
    c.require(c.identity(built_path.read_bytes())==
              {key:result["delivered_build_observation"][key] for key in ("bytes","sha256")},
              "Prior delivered-build observation changed")
    c.require(pack.verify_directory(carrier,**parameters)==verified,
              "Delivered carrier changed during same-pair runtime observation")
    result["status"]="PASS" if result["full_worker_accepted"] else "FAIL"
    result["source_pack_same_pair_runtime_accepted"]=result["full_worker_accepted"]
    if result["status"]!="PASS":
        result["failure"]="An unchanged complete suite or ordinary build gate failed; failure retained."
except Exception as error:
    result.update(status="FAIL",full_worker_accepted=False,
                  source_pack_same_pair_runtime_accepted=False,failure=repr(error))
    (output/"failure.txt").write_text(traceback.format_exc())
finally:
    try:
        c.require(c.identity(Path(__file__).read_bytes())==result["observer_program"],"Runtime observer program changed")
        for role,source,prior in (("reference",root,before),("candidate",candidate_root,candidate)):
            if prior is not None:
                after=q.capture(source,role)
                c.save(output/(role+"-after.json"),after)
                c.require(after==prior,"Actual complete source interval changed: "+role)
        if native_before is not None:
            after=native_inputs(native)
            c.save(output/"native-after.json",after)
            c.require(after==native_before,"Actual native owner artifacts changed")
        result["all_actual_source_domains_unchanged"]=all(
            value is not None for value in (before,candidate,native_before,verified))
        if not result["all_actual_source_domains_unchanged"]:
            result.update(status="FAIL",full_worker_accepted=False,source_pack_same_pair_runtime_accepted=False)
    except Exception as error:
        result.update(status="FAIL",full_worker_accepted=False,
                      source_pack_same_pair_runtime_accepted=False,
                      all_actual_source_domains_unchanged=False,source_failure=repr(error))
    if commands is not None:
        result["commands"]=commands.records
    c.save(output/"result.json",result)
    print(json.dumps({name:result[name] for name in ("schema","status","reference_head","candidate_head",
        "full_worker_accepted","source_pack_same_pair_runtime_accepted","all_actual_source_domains_unchanged")},sort_keys=True),flush=True)
raise SystemExit(0 if result["status"]=="PASS" else 1)
