"""Exercise the actual funded execute with explicit process-control fixtures.

The evaluator package below implements only the retained paired-output protocol
needed to reach COST/DELIVERY. It is a synthetic CPU/ownership control, not a
learned model, authenticated user, native signature or paid-chain execution.
No test replaces measure_funded, the collector, unshare, wait4 or pidfd calls.
"""
from __future__ import annotations

import concurrent.futures
from copy import deepcopy
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import cell_learning_business_economics as economics
import dev_circuit_evaluation as evaluation
import dev_evaluation_payment as payment
import dev_funded_owned_evaluation as funded
import dev_owned_evaluation as owned

ROOT = Path(__file__).resolve().parents[1]
CAPTURE = ROOT / "evidence/cell-circuit-funded-evaluation-20261123"
PAYLOAD = r"""
import hashlib,json,os,pathlib,subprocess,sys,time
from copy import deepcopy
from cell_experiments.protocol_rows import ROWS
request_path,pin,materials,out=sys.argv[1:]
request=json.loads(pathlib.Path(request_path).read_bytes())
out=pathlib.Path(out);out.mkdir()
if request['engineering_process_control']['mode']=='exit':
    raise SystemExit(7)
if request['engineering_process_control']['mode']=='spawn':
    subprocess.run([sys.executable,'-m','cell_experiments.spawn_probe'],check=True,timeout=5)
def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
def save(path,value):
    path.write_text(json.dumps(value,sort_keys=True))
def protocol_rows(arm):
    destination=out/arm;destination.mkdir()
    hashes=[]
    for index,(panel,task) in enumerate((panel,task) for panel in ('future','retention') for task in request[panel]):
        row=deepcopy(ROWS[arm][index])
        row.update(panel=panel,task_id=task['task_id'],task_sha256=digest(task),
                   engineering_process_control_only=True,actual_model_executed=False)
        prediction=row['prediction']
        prediction.update(pid=os.getpid(),loaded_model_digest=digest(request[arm]))
        for node in prediction['circuit_trace']['nodes']:
            node['output']['pid']=os.getpid()
        spec=task['task']['verifier']
        success=panel=='retention'
        receipt={'schema':'hepta.cell-experiments.semantic-receipt.v1','record_id':task['record_id'],
                 'input_sha256':prediction['input_sha256'],
                 'answer_sha256':hashlib.sha256(prediction['answer'].encode()).hexdigest(),
                 'verifier':[spec['name'],spec['version']],
                 'verifier_source_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),
                 'parameters_sha256':digest(spec['parameters']),
                 'result':{'success':success,'reason':'synthetic process-control declaration'},
                 'student_execution_claimed':False,'production_eligible':False}
        row['outcome']={**receipt,'receipt_sha256':digest(receipt),'success':success}
        if request['engineering_process_control']['mode']=='malformed-row' and arm=='candidate' and index==0:
            row['task_sha256']='0'*64
        save(destination/f'{index:04d}.json',row)
        hashes.append(digest(row))
    save(destination/'END.json',{'arm':arm,'pid':os.getpid(),'model_digest':digest(request[arm]),
                               'request_sha256':pin,'row_hashes':hashes})
def child(arm):
    pid=os.fork()
    if pid:
        return pid
    if arm=='candidate':
        mode=request['engineering_process_control']['mode']
        if mode in ('detached','timeout','mutate-source'):
            descendant=os.fork()
            if descendant==0:
                os.setsid()
                pathlib.Path('detached-pid.json').write_text(json.dumps({'pid':os.getpid()}))
                if mode=='timeout':
                    time.sleep(20)
                else:
                    start=time.process_time_ns()
                    while time.process_time_ns()-start<request['engineering_process_control']['cpu_ns']:
                        pass
                    pathlib.Path('detached-cpu.json').write_text(json.dumps(
                        {'pid':os.getpid(),'cpu_ns':time.process_time_ns()-start}))
                    if mode=='mutate-source':
                        pathlib.Path('SOURCE.json').write_text('{}')
                os._exit(0)
        elif mode=='idle':
            time.sleep(.4)
    protocol_rows(arm)
    os._exit(0)
pids=[child(arm) for arm in ('parent','candidate')]
for pid in pids:
    os.waitpid(pid,0)
receipts=[json.loads((out/arm/'END.json').read_bytes()) for arm in ('parent','candidate')]
work={arm:{key:sum(row['prediction']['circuit_trace']['cost'][key] for row in ROWS[arm])
           for key in ('model_calls','input_tokens','output_tokens')} for arm in ('parent','candidate')}
result={'schema':'hepta.paired-cold.result.v1','circuit_loaded':True,
        'external_teacher_calls_by_runner':0,'request_sha256':pin,
        'evaluation_order':['future','retention'],'cold_receipts':receipts,
        'authenticated_users_established':False,'prospective_arrival_authenticated':False,
        'production_adoption':False,'settlement':False,
        'counts':{'future':{'neither':1,'parent_only':0,'candidate_only':0,'both':0},
                  'retention':{'neither':0,'parent_only':0,'candidate_only':0,'both':1}},
        'future_success_count_delta':0,'old_parent_successes_preserved':True,
        'measured_circuit_work':work,'engineering_process_control_only':True,'actual_model_executed':False}
(out/'REQUEST.json').write_text(json.dumps(request,sort_keys=True))
(out/'RESULT.json').write_text(json.dumps(result,sort_keys=True))
"""


class FundedOwnedExecutionTests(unittest.TestCase):
    def setUp(self):
        kept = os.environ.get("TRNM_DEV_FUNDED_CONTROL_ROOT")
        if kept:
            self.root = Path(kept) / self._testMethodName
            self.root.mkdir(parents=True, exist_ok=False)
        else:
            temporary = tempfile.TemporaryDirectory()
            self.addCleanup(temporary.cleanup)
            self.root = Path(temporary.name)

    @staticmethod
    def save(path, value):
        path.write_bytes(evaluation.canonical(value) + b"\n")

    def fixture(self, name="job", *, mode="detached", cpu_ns=250_000_000,
                cpu_cap=1_000_000_000_000, wall_ns=None):
        root = self.root / name
        job, materials, source = root / "job", root / "materials", root / "source"
        job.mkdir(parents=True)
        materials.mkdir()
        package = source / "scripts/cell_experiments"
        package.mkdir(parents=True)
        (package / "__init__.py").write_text("")
        (package / "paired_cold.py").write_text(PAYLOAD)
        # Reuse only the original archive's structural row templates. The real
        # forked control processes emit new PID-bound rows and a custom,
        # explicitly non-regraded outcome. No archived model is loaded or run.
        templates = {arm: [evaluation.read(CAPTURE / "evaluation" / arm / f"{index:04d}.json")
                           for index in range(2)] for arm in ("parent", "candidate")}
        (package / "protocol_rows.py").write_text("ROWS = " + repr(templates) + "\n")
        (package / "spawn_probe.py").write_text(
            "import json,os,pathlib;"
            "pathlib.Path('spawn-probe.json').write_text(json.dumps("
            "{'file':str(pathlib.Path(__file__).resolve()),'pythonpath':os.environ.get('PYTHONPATH')}))"
        )
        request = evaluation.read(CAPTURE / "evaluation/REQUEST.json")
        request.update(timeout_seconds=2, engineering_process_control=dict(mode=mode, cpu_ns=cpu_ns))
        for arm in ("parent", "candidate"):
            request[arm]["engineering_fixture"] = arm
        for panel in ("future", "retention"):
            for task in request[panel]:
                task["task"]["verifier"] = dict(name="engineering_process_control", version="1",
                                               parameters={"declared_success": panel == "retention"})
        frozen = {key: request[key] for key in ("parent", "candidate", "retention", "timeout_seconds")}
        frozen["schema"] = "hepta.paired-cold.freeze.v1"
        self.save(materials / "FROZEN.json", frozen)
        self.save(materials / "paired.json", request)
        pins = dict(freeze=evaluation.digest(frozen), candidate=evaluation.digest(request["candidate"]),
                    request=evaluation.digest(request))
        # There is deliberately no Torch/model execution in a process accounting
        # fixture; only the installed-version labels are fixture metadata.
        with patch.object(importlib.metadata, "version", return_value="engineering-control"):
            evaluation.prepare(job, materials, source, pins)
        admission = evaluation.read(job / "ADMISSION.json")
        admission["cpu_limit_ns"] = cpu_cap
        if wall_ns is not None:
            admission["owned_execution_policy"]["wall_limit_ns"] = wall_ns
            admission["owned_execution_policy_sha256"] = evaluation.digest(admission["owned_execution_policy"])
        self.save(job / "ADMISSION.json", admission)
        reservation = deepcopy(evaluation.read(CAPTURE / "RESERVATION.json"))
        current = evaluation.read(CAPTURE / "CURRENT.json")
        terms = economics._terms(reservation["terms"], wire=True)
        namespace = payment.NAMESPACES[admission["schema"]]
        terms.update(request=evaluation.sha((job / "ADMISSION.json").read_bytes()),
                     model=pins["candidate"], input=pins["request"],
                     evaluation_protocol=admission["source_listing_sha256"],
                     output_spec=economics._native_hash(namespace + b"-output-spec", admission["output_schema"].encode()))
        original_contract = current["original_full_contract"]
        context = {key: bytes(original_contract[key]).hex() for key in ("network", "parameters")}
        payer = bytes(original_contract["payer"]).hex()
        unused_contract, task = economics._contract_identities(
            terms, context, payer, original_contract["reservation_nonce"])
        reservation["terms"] = {**{key: list(bytes.fromhex(terms[key])) for key in economics.TERM_DIGESTS},
                                **{key: terms[key] for key in economics.TERM_NUMBERS}}
        reservation.update(request=terms["request"], task=task,
                           claim=economics._native_hash(namespace + b"-claim", bytes.fromhex(task)),
                           operation=economics._native_hash(namespace + b"-operation",
                               bytes.fromhex(task), bytes.fromhex(terms["request"])))
        encoded = b"".join(bytes.fromhex(terms[key]) for key in economics.TERM_DIGESTS)
        encoded += b"".join(terms[key].to_bytes(8, "little") for key in economics.TERM_NUMBERS)
        wire = bytes.fromhex(reservation["signed_reservation"])
        # Original signature bytes are deliberately unchanged. This synthetic
        # reservation tests wire/identity comparison and never authenticates a
        # native reservation or authorizes a payment.
        reservation["signed_reservation"] = (wire[:95] + b"TSC1" + bytes.fromhex(task) + encoded + wire[-64:]).hex()
        self.save(job / "RESERVATION.json", reservation)
        return job, materials, admission

    def check_cost(self, job, admission):
        cost = evaluation.read(job / "COST.json")
        self.assertEqual(cost["schema"], "trnm-isolated-circuit-evaluation-cost-v5")
        readback = evaluation.verify_attempt_cost(job, cost, admission=admission)
        self.assertTrue(readback["admission_and_reservation_identity_bound"])
        self.assertTrue(readback["owned_wait_domain_reaped"])
        self.assertTrue(readback["caller_wait4_integer_math_verified"])
        self.assertFalse(readback["raw_cpu_provenance_authenticated"])
        for flag in funded.FALSE_FLAGS:
            self.assertIs(readback[flag], False)
        result = evaluation.read(job / "evaluation/RESULT.json")
        self.assertIs(result["engineering_process_control_only"], True)
        self.assertIs(result["actual_model_executed"], False)
        paired = evaluation.paired_performance(job, admission,
                    evaluation.read(job / "PAIRED_INPUT.json"), result)
        self.assertTrue(all(row["answers_regraded"] is False for row in paired["rows"]))
        self.assertEqual(paired["future_success_count_delta"], 0)
        return cost

    def test_policy_preserves_real_venv_invocation_and_configuration(self):
        import venv

        environment = self.root / "venv"
        venv.EnvBuilder(with_pip=False, symlinks=True).create(environment)
        python = environment / "bin/python"
        control = self.root / "venv-control"
        control.mkdir()
        code = (
            "import json,pathlib,sys;"
            "sys.path.insert(0,sys.argv[1]);"
            "from test_dev_funded_owned_evaluation import FundedOwnedExecutionTests;"
            "test=FundedOwnedExecutionTests();test.root=pathlib.Path(sys.argv[2]);"
            "job,materials,admission=test.fixture();"
            "print(json.dumps(admission['owned_execution_policy'],sort_keys=True))"
        )
        observed = subprocess.run([str(python), "-I", "-B", "-c", code, str(ROOT / "scripts"), str(control)],
                                  capture_output=True, text=True, check=True, timeout=15)
        policy = json.loads(observed.stdout)
        self.assertEqual(policy["python_executable"], str(python))
        self.assertEqual(policy["python_elf"], str(python.resolve()))
        self.assertNotEqual(policy["python_executable"], policy["python_elf"])
        self.assertEqual(policy["pyvenv_config_sha256"], evaluation.sha((environment / "pyvenv.cfg").read_bytes()))
        self.assertIn(str(python), policy["command"])

    def test_isolated_payload_still_runs_unbound_installed_site_startup(self):
        import venv

        environment = self.root / "startup-venv"
        venv.EnvBuilder(with_pip=False, symlinks=True).create(environment)
        python = environment / "bin/python"
        site = environment / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "site-packages"
        self.assertTrue(site.is_dir())
        sentinel = self.root / "installed-site-startup.txt"
        (site / "funded_startup_sentinel.py").write_text(
            "from pathlib import Path\n"
            f"with Path({str(sentinel)!r}).open('a') as stream: stream.write('site-startup\\n')\n"
        )
        (site / "funded-startup.pth").write_text("import funded_startup_sentinel\n")
        (site / "sitecustomize.py").write_text("import funded_startup_sentinel\n")
        env = dict(owned.SUPERVISOR_ENV)
        observe = ("import json,sys;print(json.dumps({'isolated':sys.flags.isolated,"
                   "'no_site':sys.flags.no_site,'sitecustomize':"
                   "getattr(sys.modules.get('sitecustomize'),'__file__',None)}))")
        payload = subprocess.run([str(python), "-I", "-B", "-c", observe],
                                 env=env, capture_output=True, text=True, check=True, timeout=10)
        payload_state = json.loads(payload.stdout)
        self.assertEqual((payload_state["isolated"], payload_state["no_site"]), (1, 0))
        self.assertEqual(sentinel.read_text(), "site-startup\n")
        supervisor = subprocess.run([str(python), "-I", "-S", "-B", "-c", observe],
                                    env=env, capture_output=True, text=True, check=True, timeout=10)
        supervisor_state = json.loads(supervisor.stdout)
        self.assertEqual((supervisor_state["isolated"], supervisor_state["no_site"]), (1, 1))
        self.assertIsNone(supervisor_state["sitecustomize"])
        self.assertEqual(sentinel.read_text(), "site-startup\n")
        self.save(self.root / "STARTUP_SCOPE.json",
                  dict(scope="real venv interpreter startup control only",
                       payload_arguments=["-I", "-B"], installed_pth_executed=True,
                       observed_sitecustomize_path=payload_state["sitecustomize"],
                       no_site_supervisor_arguments=["-I", "-S", "-B"],
                       supervisor_sitecustomize_executed=False, funded_payload_executed=False,
                       payload_site_startup_authenticated=False, dependency_runtime_closure_verified=False))

    def test_original_style_cold_exec_imports_the_retained_package(self):
        job, materials, admission = self.fixture(mode="spawn")
        evaluation.execute(job, materials)
        self.check_cost(job, admission)
        observed = evaluation.read(job / "spawn-probe.json")
        self.assertEqual(observed["file"], str(job / "runtime/cell_experiments/spawn_probe.py"))
        self.assertEqual(observed["pythonpath"], str(job / "runtime"))

    def test_actual_execute_accounts_for_detached_unreaped_descendant(self):
        job, materials, admission = self.fixture()
        evaluation.execute(job, materials)
        cost = self.check_cost(job, admission)
        descendant = evaluation.read(job / "detached-cpu.json")
        self.assertGreaterEqual(cost["cpu_ns"], descendant["cpu_ns"] * 0.98)
        self.assertGreaterEqual(descendant["cpu_ns"], 250_000_000)
        collector = evaluation.read(job / funded.DIRECTORY / "collector/result.json")
        self.assertTrue(any(row["identity_before_reap"]["pid"] == descendant["pid"] for row in collector["wait4_records"]))
        self.assertEqual(collector["final_echild"]["errno"], 10)
        delivery = evaluation.read(job / "DELIVERY.json")
        self.assertEqual(delivery["model"], admission["pins"]["candidate"])
        self.assertEqual(delivery["paired_request"], admission["pins"]["request"])
        self.assertEqual(evaluation.read(job / "RESERVATION.json")["reserved_units"], 2000)

    def test_completed_owned_worker_with_rehashed_wrong_row_publishes_no_cost(self):
        job, materials, unused = self.fixture(mode="malformed-row")
        with self.assertRaisesRegex(ValueError, "cold row differs from model, task, or receipt"):
            evaluation.execute(job, materials)
        attempt = evaluation.read(job / funded.ATTEMPT_FILE)
        self.assertEqual(attempt["status"], "COMPLETED")
        self.assertTrue(attempt["collector_wait_domain_reaped"])
        self.assertGreater(attempt["cpu_ns"], 0)
        self.assertFalse((job / "COST.json").exists())
        self.assertFalse((job / "DELIVERY.json").exists())

    def test_detached_cpu_above_original_cap_refuses_cost_and_delivery(self):
        job, materials, admission = self.fixture(cpu_cap=100_000_000, cpu_ns=300_000_000)
        with self.assertRaisesRegex(ValueError, "CPU_BUDGET_EXCEEDED"):
            evaluation.execute(job, materials)
        attempt = evaluation.read(job / funded.ATTEMPT_FILE)
        self.assertGreater(attempt["cpu_ns"], admission["cpu_limit_ns"])
        self.assertTrue(attempt["collector_wait_domain_reaped"])
        self.assertEqual(attempt["status"], "CPU_BUDGET_EXCEEDED")
        self.assertFalse((job / "COST.json").exists())
        self.assertFalse((job / "DELIVERY.json").exists())

    def test_original_wall_deadline_reaps_only_owned_detached_processes(self):
        job, materials, unused = self.fixture(mode="timeout", wall_ns=900_000_000)
        sibling = subprocess.Popen([str(Path(sys.executable).resolve()), "-I", "-B", "-c",
                                    "import time;time.sleep(2);raise SystemExit(19)"])
        self.addCleanup(lambda: sibling.wait(timeout=6))
        with self.assertRaisesRegex(ValueError, "funded owned execution refused"):
            evaluation.execute(job, materials)
        self.assertEqual(sibling.wait(timeout=6), 19)
        attempt = evaluation.read(job / funded.ATTEMPT_FILE)
        self.assertEqual(attempt["status"], "FAILED")
        self.assertTrue(attempt["collector_wait_domain_reaped"])
        self.assertFalse((job / "COST.json").exists())
        collector = evaluation.read(job / funded.DIRECTORY / "collector/result.json")
        self.assertTrue(any(row["returncode"] < 0 for row in collector["wait4_records"]))
        intent = evaluation.read(job / funded.DIRECTORY / "OPERATOR_INTENT.json")
        self.assertEqual(intent["deadline_monotonic_ns"] - intent["started_monotonic_ns"], 900_000_000)

    def test_concurrent_funded_collectors_do_not_bill_or_reap_a_sibling(self):
        idle = self.fixture("idle", mode="idle")
        busy = self.fixture("busy", cpu_ns=450_000_000)
        sibling = subprocess.Popen([str(Path(sys.executable).resolve()), "-I", "-B", "-c",
                                    "import time;time.sleep(.6);raise SystemExit(23)"])
        self.addCleanup(lambda: sibling.wait(timeout=6))
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(evaluation.execute, job, materials) for job, materials, _ in (idle, busy)]
            for future in futures:
                future.result(timeout=12)
        self.assertEqual(sibling.wait(timeout=6), 23)
        idle_cost, busy_cost = [self.check_cost(job, admission) for job, _, admission in (idle, busy)]
        self.assertGreater(busy_cost["cpu_ns"] - idle_cost["cpu_ns"], 250_000_000)

    def test_source_changed_during_execution_keeps_failure_and_no_delivery(self):
        job, materials, unused = self.fixture(mode="mutate-source")
        with self.assertRaisesRegex(ValueError, "funded owned execution refused: UNKNOWN"):
            evaluation.execute(job, materials)
        self.assertFalse((job / "COST.json").exists())
        self.assertFalse((job / "DELIVERY.json").exists())
        self.assertFalse(evaluation.read(job / funded.ATTEMPT_FILE)["input_and_source_stable"])

    def test_reserved_admission_and_policy_changes_refuse_before_any_launch(self):
        for field in ("cpu_limit_ns", "candidate", "source", "command"):
            job, materials, admission = self.fixture(field)
            if field == "cpu_limit_ns":
                admission[field] += 1
            elif field == "candidate":
                admission["pins"][field] = "1" * 64
            elif field == "source":
                (job / funded.SOURCES / "dev_owned_evaluation.py").write_text("# changed source\n")
            else:
                admission["owned_execution_policy"]["command"][1] = "--help"
                admission["owned_execution_policy_sha256"] = evaluation.digest(admission["owned_execution_policy"])
            if field != "source":
                self.save(job / "ADMISSION.json", admission)
            with self.subTest(field=field), self.assertRaises(ValueError):
                evaluation.execute(job, materials)
            self.assertFalse((job / funded.INTENT_FILE).exists())
            self.assertFalse((job / funded.DIRECTORY).exists())

    def test_model_evaluation_source_and_contract_wire_must_match_reservation(self):
        for field in ("model", "input", "evaluation_protocol", "output_spec", "budget", "wire", "claim"):
            job, materials, unused = self.fixture(field)
            reservation = evaluation.read(job / "RESERVATION.json")
            if field == "wire":
                reservation["signed_reservation"] = reservation["signed_reservation"][:-2] + "gg"
            elif field == "claim":
                reservation["claim"] = "3" * 64
            elif field == "budget":
                reservation["reserved_units"] += 1
            else:
                reservation["terms"][field] = [4] * 32
            self.save(job / "RESERVATION.json", reservation)
            with self.subTest(field=field), self.assertRaises(ValueError):
                evaluation.execute(job, materials)
            self.assertFalse((job / funded.INTENT_FILE).exists())

    def test_new_admission_cannot_downgrade_cost_or_dispatch_legacy_request(self):
        job, materials, admission = self.fixture()
        for version in (1, 2, 3, 4):
            with self.subTest(version=version), self.assertRaisesRegex(ValueError, "exact cost epoch"):
                evaluation.verify_attempt_cost(job, {"schema": f"trnm-isolated-circuit-evaluation-cost-v{version}"},
                                               admission=admission)
        admission["schema"] = "trnm-isolated-circuit-evaluation-request-v1"
        self.save(job / "ADMISSION.json", admission)
        with self.assertRaisesRegex(ValueError, "historical admissions are read-only"):
            evaluation.execute(job, materials)
        self.assertFalse((job / funded.INTENT_FILE).exists())

    def test_rehashed_cost_cannot_swap_collector_cpu_or_funded_request(self):
        job, materials, admission = self.fixture(cpu_ns=150_000_000)
        evaluation.execute(job, materials)
        cost = self.check_cost(job, admission)
        for key in ("cpu_ns", "wall_ns"):
            changed = dict(cost)
            changed[key] += 1
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "counters"):
                evaluation.verify_attempt_cost(job, changed, admission=admission)
        other, _, _ = self.fixture("other")
        shutil.copyfile(other / "RESERVATION.json", job / "RESERVATION.json")
        with self.assertRaisesRegex(ValueError, "funded model, evaluation, source or request identity differs"):
            evaluation.verify_attempt_cost(job, cost, admission=admission)

    def test_actual_failed_execution_is_retained_without_legacy_fallback(self):
        job, materials, unused = self.fixture(mode="exit")
        with self.assertRaisesRegex(ValueError, "funded owned execution refused: FAILED"):
            evaluation.execute(job, materials)
        attempt = evaluation.read(job / funded.ATTEMPT_FILE)
        self.assertEqual(attempt["status"], "FAILED")
        self.assertTrue(attempt["collector_wait_domain_reaped"])
        self.assertIsInstance(attempt["cpu_ns"], int)
        self.assertFalse((job / "COST.json").exists())
        self.assertFalse((job / "DELIVERY.json").exists())

    def test_old_owned_admission_cannot_reuse_the_fresh_raw_policy_live(self):
        job, materials, admission = self.fixture()
        admission["schema"] = "trnm-isolated-circuit-evaluation-request-v2"
        admission["output_schema"] = "trnm-isolated-circuit-evaluation-delivery-v2"
        self.save(job / "ADMISSION.json", admission)
        with self.assertRaisesRegex(ValueError, "legacy funded owned admissions are read-only"):
            evaluation.execute(job, materials)
        self.assertFalse((job / funded.INTENT_FILE).exists())
        self.assertFalse((job / funded.DIRECTORY).exists())

    def test_original_f311_cost_v4_archive_remains_read_only_without_raw_cpu_scope(self):
        import stat
        import zipfile
        archive = ROOT / "evidence/funded-owned-evaluation-20261130-d965/ci-f311e000/GITHUB_RUN_46548517991.zip"
        self.assertEqual(evaluation.sha(archive.read_bytes()),
                         "b79a22cab23b7a764c6b95f65c8c42ecf8e6d05df190fab13373e014f7a633eb")
        extracted = self.root / "legacy-archive"
        extracted.mkdir()
        names, expanded, files = set(), 0, 0
        with zipfile.ZipFile(archive) as source:
            for info in source.infolist():
                from pathlib import PurePosixPath
                path = PurePosixPath(info.filename)
                self.assertFalse(path.is_absolute())
                self.assertTrue(all(part not in ("..", ".", "") for part in path.parts))
                self.assertNotIn(chr(92), info.filename)
                self.assertNotIn(info.filename, names)
                names.add(info.filename)
                self.assertIn(stat.S_IFMT(info.external_attr >> 16), (0, stat.S_IFREG, stat.S_IFDIR))
                self.assertFalse(info.flag_bits & 1)
                target = extracted / path
                if info.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                files += 1
                expanded += info.file_size
                self.assertLessEqual(files, 1500)
                self.assertLessEqual(info.file_size, 64 * 1024 * 1024)
                self.assertLessEqual(expanded, 256 * 1024 * 1024)
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as output:
                    output.write(source.read(info))
        self.assertEqual(files, 1231)
        job = extracted / "native/paid"
        cost_before = (job / "COST.json").read_bytes()
        report = evaluation.verify(job)
        self.assertEqual(report["development_units"], 2000)
        self.assertFalse(report["cost_scope"]["caller_wait4_integer_math_verified"])
        self.assertFalse(report["cost_scope"]["raw_cpu_provenance_authenticated"])
        self.assertFalse(report["cost_scope"]["execution_authenticated"])
        with self.assertRaisesRegex(ValueError, "legacy funded owned admissions are read-only"):
            evaluation.execute(job, extracted)
        self.assertEqual((job / "COST.json").read_bytes(), cost_before)


if __name__ == "__main__":
    unittest.main()
