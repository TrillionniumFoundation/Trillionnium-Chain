"""Fresh funded policy/wire/cost reader tests; no native owner, funds, or old captures."""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

import cell_learning_business_economics as economics
import dev_evaluation_payment as payment
import dev_funded_owned_evaluation as reader
import dev_owned_evaluation as owned
from test_cell_learning_business_economics import wire_hash


RAW_ADMISSION = "trnm-isolated-circuit-evaluation-request-v3"
RAW_DELIVERY = "trnm-isolated-circuit-evaluation-delivery-v3"
LEGACY_ADMISSION = "trnm-isolated-circuit-evaluation-request-v2"
LEGACY_DELIVERY = "trnm-isolated-circuit-evaluation-delivery-v2"


def write(path, value):
    raw = owned.canonical(value) + b"\n"
    with path.open("xb") as stream:
        stream.write(raw)
    return owned.sha(raw)


def h(label):
    return hashlib.sha256(("fresh-funded-reader:" + label).encode()).hexdigest()


def envelope(tag, network, payer, payload):
    # Independent unsigned structural fixture, deliberately zero signature.
    return (b"PNX1" + bytes.fromhex(network + payer) +
            (1).to_bytes(8, "little") + (20).to_bytes(8, "little") +
            (1).to_bytes(8, "little") + bytes([tag]) +
            len(payload).to_bytes(2, "little") + payload + bytes(64)).hex()


class FreshFundedReaderTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="fresh-funded-reader-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.job = self.root / "job"
        self.job.mkdir(mode=0o700)

    def fixture(self, *, legacy=False):
        job = self.job
        materials = self.root / "materials"
        materials.mkdir(mode=0o700)
        runtime = job / "runtime/cell_experiments"
        runtime.mkdir(parents=True, mode=0o700)
        (runtime / "__init__.py").write_text("# fresh independent process fixture\n")
        (runtime / "paired_cold.py").write_text(
            "import os, sys, time\n"
            "assert len(sys.argv) == 5\n"
            "assert os.environ['HF_HUB_OFFLINE'] == '1'\n"
            "assert os.environ['TRANSFORMERS_OFFLINE'] == '1'\n"
            "# Real bounded CPU work, not model training or a payment.\n"
            "end = time.process_time_ns() + 20_000_000\n"
            "x=0\n"
            "while time.process_time_ns() < end: x=(x*33+1)%100019\n"
            "print('fresh synthetic process complete')\n"
        )
        source_listing = [{"path": p.relative_to(runtime).as_posix(), "sha256": owned.sha(p.read_bytes())}
                          for p in sorted(runtime.glob("*.py"))]
        listing_pin = write(job / "SOURCE.json", source_listing)
        request = dict(schema="hepta.paired-cold.request.v1", parent={"fresh": "parent"},
                       candidate={"fresh": "candidate"}, retention=[{"fresh": "retention"}],
                       future=[{"fresh": "future"}], timeout_seconds=2)
        frozen = {key: value for key, value in request.items() if key != "future"}
        frozen["schema"] = "hepta.paired-cold.freeze.v1"
        freeze_pin = write(job / "FROZEN.json", frozen)
        request_pin = write(job / "PAIRED_INPUT.json", request)
        pins = {"freeze": owned.digest(frozen), "request": owned.digest(request),
                "candidate": owned.digest(request["candidate"])}
        source_dir = job / reader.SOURCES
        source_dir.mkdir(mode=0o700)
        names = reader.LEGACY_SOURCE_NAMES if legacy else reader.SOURCE_NAMES
        source_pins = {}
        for name in names:
            source = Path(reader.__file__).with_name(name)
            raw = source.read_bytes()
            (source_dir / name).write_bytes(raw)
            source_pins[name] = owned.sha(raw)
        python = Path(sys.executable).absolute()
        elf = python.resolve(strict=True)
        launcher = Path(shutil.which("unshare")).resolve(strict=True)
        pyvenv = python.parent.parent / "pyvenv.cfg"
        pyvenv_pin = None
        if pyvenv.is_file():
            config_raw = owned.read_bytes(pyvenv, 1024 * 1024)
            (source_dir / "payload-pyvenv.cfg").write_bytes(config_raw)
            pyvenv_pin = owned.sha(config_raw)
        policy = dict(schema=reader.LEGACY_POLICY if legacy else reader.POLICY,
                      cwd=str(job), materials=str(materials),
                      request_path=str(job / "PAIRED_INPUT.json"), python_executable=str(python),
                      python_elf=str(elf), pyvenv_config_sha256=pyvenv_pin,
                      payload_interpreter_binding="invocation path and ELF revalidated; secondary exec is not descriptor-bound",
                      unshare_executable=str(launcher), wall_limit_ns=8_000_000_000,
                      cleanup_grace_ms=3000, max_processes=64, max_log_bytes=65536,
                      source_sha256=source_pins, executable_sha256=reader.executable_pin(launcher),
                      supervisor_executable_sha256=reader.executable_pin(elf),
                      original_per_arm_timeout_seconds=2)
        if not legacy:
            policy["caller_wait4_abi"] = owned.raw_wait4_module().runtime_abi()
        admission = dict(schema=LEGACY_ADMISSION if legacy else RAW_ADMISSION,
                         output_schema=LEGACY_DELIVERY if legacy else RAW_DELIVERY,
                         pins=pins, parent=owned.digest(request["parent"]),
                         source_listing_sha256=listing_pin, freeze_file_sha256=freeze_pin,
                         request_file_sha256=request_pin, cpu_limit_ns=3_000_000_000,
                         evaluated_examples=4)
        policy["command"] = reader.command_for(policy, admission)
        admission["owned_execution_policy"] = policy
        admission["owned_execution_policy_sha256"] = owned.digest(policy)
        admission_pin = write(job / "ADMISSION.json", admission)
        namespace = payment.NAMESPACES[admission["schema"]]
        terms = {key: h(key) for key in economics.TERM_DIGESTS}
        terms.update(request=admission_pin, model=pins["candidate"], input=pins["request"],
                     evaluation_protocol=listing_pin,
                     output_spec=wire_hash(namespace + b"-output-spec", admission["output_schema"].encode()),
                     budget=7, delivery_deadline=12, dispute_deadline=20)
        encoded = b"".join(bytes.fromhex(terms[name]) for name in economics.TERM_DIGESTS)
        encoded += b"".join(terms[name].to_bytes(8,"little") for name in economics.TERM_NUMBERS)
        network, parameters, payer = h("network"),h("parameters"),h("payer")
        context = [bytes.fromhex(value) for value in (network,parameters,payer)]
        contract = wire_hash(b"funded-service-contract-v1",*context,encoded)
        task = wire_hash(b"funded-service-task-instance-v1",*context,(1).to_bytes(8,"little"),bytes.fromhex(contract))
        claim = wire_hash(namespace+b"-claim", bytes.fromhex(task))
        operation=wire_hash(namespace+b"-operation",bytes.fromhex(task),bytes.fromhex(admission_pin))
        wire_terms={key: list(bytes.fromhex(value)) if key in economics.TERM_DIGESTS else value
                    for key,value in terms.items()}
        reservation=dict(request=admission_pin, task=task, claim=claim, operation=operation,
                         terms=wire_terms,reserved_units=terms["budget"],
                         signed_reservation=envelope(2,network,payer,b"TSC1"+bytes.fromhex(task)+encoded))
        write(job/"RESERVATION.json",reservation)
        return admission,reservation,policy

    def repin_policy(self, admission):
        admission["owned_execution_policy_sha256"]=owned.digest(admission["owned_execution_policy"])
        return admission

    def test_policy_contract_and_profile_are_local_identity_only(self):
        a,r,p=self.fixture()
        self.assertEqual(reader.validate_policy(self.job,a),p)
        self.assertEqual(reader.validate_policy(self.job,a,live=True),p)
        b=reader.contract_binding(self.job,a)
        self.assertEqual(b["reserved_units"],7)
        self.assertEqual(b["claim"],r["claim"])
        self.assertEqual(b["operation"],r["operation"])
        self.assertEqual(b["cpu_limit_ns"],a["cpu_limit_ns"])
        self.assertEqual(b["evaluated_examples"],4)
        self.assertEqual(b["admission_sha256"],owned.sha((self.job/"ADMISSION.json").read_bytes()))
        profile=reader.measurement_profile(p,b)
        self.assertEqual(profile["schema"],owned.RAW_PROFILE)
        self.assertEqual(profile["caller_wait4_source_sha256"],owned.RAW_WAIT4_SHA256)
        self.assertEqual(profile["collector_source_sha256"],owned.COLLECTOR_SHA256)
        self.assertEqual(profile["caller_wait4_abi"],p["caller_wait4_abi"])
        self.assertEqual(profile["command_sha256"],owned.digest(p["command"]))
        self.assertFalse((self.job/reader.DIRECTORY).exists())
        self.assertFalse((self.job/reader.ATTEMPT_FILE).exists())

    def test_legacy_readonly_keeps_separate_profile(self):
        a,r,p=self.fixture(legacy=True)
        self.assertEqual(reader.validate_policy(self.job,a),p)
        b=reader.contract_binding(self.job,a)
        profile=reader.measurement_profile(p,b)
        self.assertEqual(profile["schema"],owned.PROFILE)
        self.assertNotIn("caller_wait4_abi",profile)
        with self.assertRaisesRegex(ValueError,"legacy funded owned admissions are read-only"):
            reader.validate_policy(self.job,a,live=True)
        self.assertFalse((self.job/reader.DIRECTORY).exists())

    def test_rehashed_policy_mutations_refuse(self):
        a,r,p=self.fixture()
        for key,value in (("wall_limit_ns",True),("max_processes",3),("max_log_bytes",0),
                          ("cleanup_grace_ms",99),("cwd","relative/path"),
                          ("command",["/bin/true"]),("original_per_arm_timeout_seconds",3),
                          ("payload_interpreter_binding","authenticated"),("extra",False)):
            with self.subTest(key=key):
                changed=copy.deepcopy(a)
                changed["owned_execution_policy"][key]=value
                with self.assertRaises(ValueError):
                    reader.validate_policy(self.job,self.repin_policy(changed))
        for key,value in (("cpu_limit_ns",True),("evaluated_examples",False),("cpu_limit_ns",0)):
            changed=dict(a,**{key:value})
            with self.subTest(key=key,value=value),self.assertRaises(ValueError):
                reader.validate_policy(self.job,changed)

    def test_source_and_original_input_byte_changes_refuse(self):
        a,r,p=self.fixture()
        for path in (self.job/"SOURCE.json",self.job/"FROZEN.json",self.job/"PAIRED_INPUT.json",
                     self.job/reader.SOURCES/"dev_owned_evaluation.py"):
            with self.subTest(path=path.name):
                before=path.read_bytes()
                path.write_bytes(before+b" ")
                try:
                    with self.assertRaises(ValueError):
                        reader.validate_policy(self.job,a)
                finally:
                    path.write_bytes(before)
        self.assertEqual(reader.validate_policy(self.job,a),p)

    def test_forged_reservation_terms_owner_and_wire_refuse(self):
        a,r,p=self.fixture()
        path=self.job/"RESERVATION.json"
        original=path.read_bytes()
        def mutated(change):
            value=copy.deepcopy(r)
            change(value)
            path.write_bytes(owned.canonical(value)+b"\n")
            try:
                with self.assertRaises(ValueError):
                    reader.contract_binding(self.job,a)
            finally:
                path.write_bytes(original)
        for key in ("claim","operation","request"):
            with self.subTest(key=key):
                mutated(lambda v,key=key:v.__setitem__(key,h("changed-"+key)))
        for key in ("model","input","evaluation_protocol","output_spec"):
            with self.subTest(term=key):
                mutated(lambda v,key=key:v["terms"].__setitem__(key,list(bytes.fromhex(h("changed-"+key)))))
        mutated(lambda v:v.__setitem__("reserved_units",True))
        mutated(lambda v:v.__setitem__("reserved_units",8))
        mutated(lambda v:v.__setitem__("signed_reservation","00"*160))
        # Modify only a signed payload byte, not the intentionally unverified signature.
        def wrong_payload(v):
            wire=bytearray.fromhex(v["signed_reservation"]);wire[100]^=1;v["signed_reservation"]=wire.hex()
        mutated(wrong_payload)
        self.assertEqual(reader.contract_binding(self.job,a)["claim"],r["claim"])

    def test_actual_owned_cost_reader_and_rehashed_controls(self):
        a,r,p=self.fixture()
        b=reader.contract_binding(self.job,a)
        profile=reader.measurement_profile(p,b)
        profile_pin=owned.digest(profile)
        intent=dict(schema=reader.INTENT,contract=b,policy_sha256=a["owned_execution_policy_sha256"],
                    measurement_profile=profile,measurement_profile_sha256=profile_pin,**reader.FALSE_FLAGS)
        intent_pin=write(self.job/reader.INTENT_FILE,intent)
        # Actual production-owned primitive, fresh synthetic process only.
        # This is a new measurement, not a reconstructed historical receipt.
        measured=owned.measure_owned(self.job/reader.DIRECTORY,p["command"],self.job,profile,profile_pin)
        self.assertEqual(measured["status"],"COMPLETED")
        self.assertTrue(measured["command_success"])
        self.assertTrue(measured["collector_wait_domain_reaped"])
        self.assertTrue(measured["caller_handoff_within_wall_cap"])
        self.assertGreater(measured["cpu_ns"],0)
        self.assertLessEqual(measured["cpu_ns"],a["cpu_limit_ns"])
        self.assertLess(measured["wall_ns"],p["wall_limit_ns"])
        # Check the original policy and wire again after the actual process exits.
        self.assertEqual(reader.validate_policy(self.job,a,live=True),p)
        self.assertEqual(reader.contract_binding(self.job,a),b)
        result_path=self.job/reader.DIRECTORY/"MEASUREMENT_RESULT.json"
        result_pin=owned.sha(result_path.read_bytes())
        attempt=dict(schema=reader.ATTEMPT,intent_sha256=intent_pin,contract=b,
                     measurement_profile_sha256=profile_pin,measurement_result_sha256=result_pin,
                     status="COMPLETED",error_type=None,cpu_ns=measured["cpu_ns"],wall_ns=measured["wall_ns"],
                     cpu_scope=owned.CPU_SCOPE,live_handoff_observed=True,collector_wait_domain_reaped=True,
                     original_cpu_cap_satisfied=True,input_and_source_stable=True,**reader.FALSE_FLAGS)
        attempt_path=self.job/reader.ATTEMPT_FILE
        write(attempt_path,attempt)
        cost=dict(cpu_ns=measured["cpu_ns"],wall_ns=measured["wall_ns"],**reader.cost_fields(self.job))
        checked=reader.verify_cost(self.job,cost,a)
        self.assertTrue(checked["caller_wait4_integer_math_verified"])
        self.assertTrue(checked["owned_wait_domain_reaped"])
        for key in reader.FALSE_FLAGS:
            self.assertIs(checked[key],False)
        for key in ("raw_cpu_provenance_authenticated","payload_site_startup_authenticated","dependency_runtime_closure_verified"):
            self.assertIs(checked[key],False)
        for key,value in (("cpu_ns",cost["cpu_ns"]+1),("wall_ns",True),("cpu_scope","wrong"),
                          ("cost_completeness_verified",True)):
            with self.subTest(cost=key),self.assertRaises(ValueError):
                reader.verify_cost(self.job,dict(cost,**{key:value}),a)
        original=attempt_path.read_bytes()
        for key,value in (("settlement_authorized",True),("production_activation",True),("may_dispatch_again",True),
                          ("cpu_ns",cost["cpu_ns"]+1),("collector_wait_domain_reaped",False),
                          ("measurement_result_sha256",h("tampered"))):
            changed=dict(attempt,**{key:value})
            attempt_path.write_bytes(owned.canonical(changed)+b"\n")
            try:
                repinned=dict(cost,evaluation_attempt_sha256=owned.sha(attempt_path.read_bytes()))
                with self.subTest(attempt=key),self.assertRaises(ValueError):
                    reader.verify_cost(self.job,repinned,a)
            finally:
                attempt_path.write_bytes(original)
        late=self.job/reader.DIRECTORY/"LATE_HANDOFF.json"
        write(late,{"fresh":"negative control"})
        with self.assertRaisesRegex(ValueError,"late funded handoff"):
            reader.verify_cost(self.job,cost,a)
        late.unlink()
        self.assertEqual(reader.verify_cost(self.job,cost,a),checked)
        print("actual fresh raw wait4", measured["cpu_ns"], "ns CPU /", measured["wall_ns"],
              "ns wall; no execution/payment authority")


if __name__=="__main__":
    unittest.main()
