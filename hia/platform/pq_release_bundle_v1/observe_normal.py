"""Normal signed in-memory observations; not an original Rust differential."""
from __future__ import annotations
import argparse
import ctypes as C
import hashlib
import json
from pathlib import Path
import struct
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "release_unsigned_full_v1"))
from fixtures import (Case, declaration, framed, artifact_row, package_row, input_row,
                      encode_artifact, encode_package, encode_required, encode_input, indices)
from observe import OwnedBuffer, GUARD

P, Q = C.c_void_p, C.c_uint64
PROFILE = b"TRNM/Release/PQ/ML-DSA-65/v1\0"
CHECKPOINT = b"TRNM/Release/PQ/Checkpoint/v1\0"
ZERO = bytes(32)

class Result(C.Structure):
    _fields_ = [("status", Q), ("value", P)]

class View(C.Structure):
    _fields_ = [("data", P), ("size", Q)]

class Signature(C.Structure):
    _fields_ = [("key_id", C.c_uint8 * 32), ("signature", P), ("size", Q)]

class Event(C.Structure):
    _fields_ = [("kind", Q), ("now", Q), ("candidate", P),
                ("first", P), ("first_count", Q), ("second", P), ("second_count", Q)]

def require(condition, message):
    if not condition:
        raise ValueError(message)

def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")

def buf(raw):
    return C.create_string_buffer(raw, max(1, len(raw)))

def be(value, width=8):
    return value.to_bytes(width, "big")

def le(value, width=8):
    return value.to_bytes(width, "little")

def checkpoint(prior, message, now):
    return hashlib.sha256(CHECKPOINT + prior + be(now) + be(len(message)) + message).digest()

class API:
    def __init__(self, library):
        self.lib = C.CDLL(str(library))
        self.owned = []
        for prefix in ("trnm_pq", "trnm_pq_release", "trnm_pq_transition", "trnm_pq_rotation"):
            self.bind(prefix + "_kind", [P], Q)
            self.bind(prefix + "_drop", [P], Q)
        for name, args in {
            "trnm_pq_seed_copy": [P,Q], "trnm_pq_public_spki_from_seed": [P],
            "trnm_pq_signing_from_owned_seed": [P,P], "trnm_pq_sign_exact_message": [P,P,Q],
            "trnm_pq_release_root_from_rlr1": [P,Q], "trnm_pq_release_root_signing_message": [P],
            "trnm_pq_rotation_bootstrap_pinned": [P,P,Q],
            "trnm_pq_transition_metadata_from_rlm1": [P,Q],
            "trnm_pq_transition_metadata_signing_message": [P],
            "trnm_pq_rotation_accept": [P,P,P,Q,Q],
            "trnm_pq_rotation_rotate_root": [P,P,P,Q,P,Q,Q],
            "trnm_pq_rotation_recover_pinned": [P,P,Q,P,Q,P],
        }.items(): self.bind(name, args, Result)
        for name in ("trnm_pq_identity_spki", "trnm_pq_identity_key_id", "trnm_pq_signature_bytes",
                     "trnm_pq_release_message_bytes", "trnm_pq_transition_bytes",
                     "trnm_pq_rotation_authority_checkpoint", "trnm_pq_rotation_authority_root_digest",
                     "trnm_pq_transition_verified_content", "trnm_pq_transition_verified_checkpoint"):
            self.bind(name, [P], View)
        self.bind("trnm_pq_rotation_authority_current_content", [P,Q], View)
        self.bind("trnm_pq_rotation_authority_root_generation", [P], Q)
        self.bind("trnm_pq_rotation_authority_role_version", [P,Q], Q)
        for name in ("role", "version"):
            self.bind("trnm_pq_transition_verified_" + name, [P], Q)
        self.bind("trnm_pq_bundle_accept_v1", [P,P,P,Q,Q,P,Q,P,Q], Q)

    def bind(self, name, args, result):
        function = getattr(self.lib, name)
        function.argtypes, function.restype = args, result

    def take(self, result, prefix, kind):
        require(result.status == 0 and result.value, "Native constructor refused")
        self.owned.append((prefix, result.value))
        actual = getattr(self.lib, prefix + "_kind")(result.value)
        require(actual == kind, "Native owned result kind differs: " + str(actual))
        return result.value

    def view(self, name, *args):
        view = getattr(self.lib, name)(*args)
        require(view.size == 0 or view.data, "Native view is absent")
        return C.string_at(view.data, view.size) if view.size else b""

    def key(self, fixture_index):
        # Public deterministic fixture seeds; never production material.
        raw = hashlib.sha256(b"M15 ordinary fixture seed/" + be(fixture_index)).digest()
        incoming = buf(raw)
        seed = self.take(self.lib.trnm_pq_seed_copy(incoming, len(raw)), "trnm_pq", 1)
        public = self.take(self.lib.trnm_pq_public_spki_from_seed(seed), "trnm_pq", 100)
        spki = self.view("trnm_pq_identity_spki", public)
        key_id = self.view("trnm_pq_identity_key_id", public)
        require(len(spki) == 1974 and len(key_id) == 32, "Actual fixture public key differs")
        pin = buf(key_id)
        self.owned.remove(("trnm_pq", seed))
        signing = self.take(self.lib.trnm_pq_signing_from_owned_seed(seed, pin), "trnm_pq", 2)
        return {"id": key_id, "spki": spki, "signing": signing, "fixture_index": fixture_index}

    def sign(self, keys, message):
        values, buffers = [], []
        incoming = buf(message)
        for key in keys:
            signed = self.take(self.lib.trnm_pq_sign_exact_message(key["signing"], incoming, len(message)), "trnm_pq", 101)
            signature = self.view("trnm_pq_signature_bytes", signed)
            require(len(signature) == 3309, "Actual fixture signature differs")
            values.append((key["id"], signature))
            buffers.append(buf(signature))
        array = (Signature * len(values))()
        for index, ((key_id, signature), storage) in enumerate(zip(values, buffers, strict=True)):
            array[index].key_id[:] = key_id
            array[index].signature = C.addressof(storage)
            array[index].size = len(signature)
        return {"values": values, "buffers": buffers, "array": array}

    def state(self, owner):
        return {"checkpoint": self.view("trnm_pq_rotation_authority_checkpoint", owner).hex(),
            "root_digest": self.view("trnm_pq_rotation_authority_root_digest", owner).hex(),
            "generation": self.lib.trnm_pq_rotation_authority_root_generation(owner),
            "versions": [self.lib.trnm_pq_rotation_authority_role_version(owner, r) for r in range(1,5)],
            "current": [self.view("trnm_pq_rotation_authority_current_content", owner, r).hex() or None for r in range(1,5)]}

    def close(self):
        for prefix, pointer in reversed(self.owned):
            require(getattr(self.lib, prefix + "_drop")(pointer) == 0, "Native owner retirement failed")
        self.owned.clear()

def root_material(network, generation, expires, previous, groups):
    def group(values, order):
        encode = le if order == "little" else be
        return encode(len(values), 2) + encode(len(values)) + b"".join(
            key["id"] + encode(len(key["spki"])) + key["spki"]
            for key in sorted(values, key=lambda key: key["id"]))
    wire = (b"RLPROOT1" + network + le(generation) + le(expires) + previous
            + group(groups[0], "little") + le(4)
            + b"".join(bytes([role]) + group(groups[role], "little") for role in range(1,5)))
    original = (PROFILE + b"\0" + network + be(generation) + be(expires) + previous
                + group(groups[0], "big")
                + b"".join(bytes([role]) + group(groups[role], "big") for role in range(1,5)))
    message = PROFILE + b"\0" + hashlib.sha512(original).digest()
    return wire, message, hashlib.sha256(message).digest()

def metadata_material(network, role, generation, version, expiry, prior_checkpoint,
                      previous_content, content, rollback=False):
    previous = ZERO if previous_content is None else previous_content
    present = int(previous_content is not None)
    wire = (b"RLPMETA1" + network + le(role) + le(generation) + le(version) + le(expiry)
            + prior_checkpoint + le(present) + previous + content + le(rollback))
    message = (PROFILE + bytes([role]) + network + be(generation) + be(version) + be(expiry)
               + prior_checkpoint + bytes([present]) + previous + content + bytes([rollback]))
    require(len(wire) == 184 and len(message) == 184, "Independent metadata framing differs")
    return wire, message

def bundle_material(case, signer):
    header, fixed, expected = declaration(case)
    header, fixed, expected = bytearray(header), bytearray(fixed), bytearray(expected)
    name_size, version_size = struct.unpack_from("<HH", header)
    bundle = framed(b"trnm.release.bundle.v0", (
        bytes(header[299:299+name_size]), bytes(header[811:811+version_size]),
        bytes(header[10:42]), bytes(expected[32:64]), bytes(expected[64:96]),
        bytes(expected[96:128]), bytes(expected[128:160]), bytes(fixed[256:288]), signer))
    header[42:74], fixed[288:320], expected[:32] = signer, bundle, bundle
    wire = header
    for index in indices(case.artifacts, case.reverse): wire.extend(encode_artifact(artifact_row(case, index)))
    for index in indices(case.packages, case.reverse): wire.extend(encode_package(package_row(case, index)))
    for index in range(case.required):
        key = package_row(case, (case.packages-1+17*index) % case.packages)[:2]
        wire.extend(encode_required(key))
    wire.extend(fixed)
    for index in indices(case.inputs, case.reverse): wire.extend(encode_input(input_row(case, index)))
    require(len(wire) == case.wire_bytes, "Independent normal bundle extent differs")
    return wire, bytes(expected)

def signature_locator(signatures):
    value = hashlib.sha256(b"TRNM/Release/PQ/SignatureSet/v1\0")
    for key_id, signature in sorted(signatures): value.update(key_id + signature)
    return value.digest()

def signature_json(signed):
    return [{"key_id":key.hex(),"signature":signature.hex()} for key,signature in signed["values"]]

def require_build(library):
    library = Path(library).resolve(strict=True)
    path = library.with_name("build.json")
    report = json.loads(path.read_text())
    require(report["status"] == "LINKED_NOT_EXECUTED" and report["linked_owner_built"] is True
            and report["source_unchanged"] is True and report["backend"] == "selfhost"
            and report["image"] == identity(library)
            and set(report["phases"]) == {"unsigned","identity","locator","message","quorum","state","guard"},
            "An actual unchanged Selfhost linked owner build is required")
    require(all(identity(name) == expected for name, expected in report["inputs"].items()),
            "Linked original/new source interval changed")
    require(all(identity(library.parent / name) == expected for name, expected in report["artifacts"].items()),
            "Linked build artifact changed")
    return {"path": str(library), "image": identity(library), "build": identity(path),
            "phase_sources": {name: row["source"] for name,row in report["phases"].items()}}

def observe(library, output):
    binding = require_build(library)
    output = Path(output).absolute()
    output.mkdir(parents=True, exist_ok=False)
    api = API(binding["path"])
    result = {"schema":"trnm.pq-release-bundle-normal-native.v1", "status":"FAIL", "library":binding,
        "actual_signed_fixture":True, "synthetic_declarations":True, "normal_inputs_only":True,
        "original_rust_differential":False, "complete_original_gate":False,
        "production_activation":False, "retirement_accepted":False, "rows":[]}
    retained, events = [], []
    started = time.monotonic()
    try:
        keys = [api.key(index) for index in range(1,9)]
        groups = {0:[keys[0]], 1:[keys[1],keys[2]], 2:[keys[3]], 3:[keys[4]], 4:[keys[5]]}
        network = hashlib.sha256(b"M15 ordinary in-memory release fixture network").digest()
        expires, initialized = 1000000, 1000
        wire, root_message, root_pin = root_material(network, 1, expires, ZERO, groups)
        root_input, pin_input = buf(wire), buf(root_pin)
        initial_root = api.take(api.lib.trnm_pq_release_root_from_rlr1(root_input,len(wire)), "trnm_pq_release",1)
        message_value = api.take(api.lib.trnm_pq_release_root_signing_message(initial_root),"trnm_pq_release",4)
        require(api.view("trnm_pq_release_message_bytes",message_value) == root_message,
                "Actual original native root transcript differs from independent original framing")
        owners = [api.take(api.lib.trnm_pq_rotation_bootstrap_pinned(initial_root,pin_input,initialized),
                           "trnm_pq_rotation",1) for _ in range(2)]
        expected_checkpoint = checkpoint(ZERO, root_message, initialized)
        require(all(api.state(owner)["checkpoint"] == expected_checkpoint.hex() for owner in owners),
                "Actual bootstrap checkpoint differs")
        result["initial"] = {"root_wire_hex":wire.hex(),"pin_hex":root_pin.hex(),"initialized_at":initialized,
                             "state":api.state(owners[0])}
        versions = {role:0 for role in range(1,5)}
        current = {role:None for role in range(1,5)}
        generation, root_digest = 1, root_pin
        stable_signer = hashlib.sha256(PROFILE+b"bundle-role\0"+network+b"\1").digest()
        bundles = {name:bundle_material(case,stable_signer) for name,case in (
            ("a",Case("signed-a")), ("b",Case("signed-b",2,2,2,2,prior=29)),
            ("c",Case("signed-c",257,257,257,257)))}

        def verify_public_state():
            first, second = [api.state(owner) for owner in owners]
            expected = {"checkpoint":expected_checkpoint.hex(), "root_digest":root_digest.hex(),
                "generation":generation, "versions":[versions[role] for role in range(1,5)],
                "current":[None if current[role] is None else current[role].hex() for role in range(1,5)]}
            require(first == second == expected, "Actual same-owner publication differs from independent state")
            return first

        def observe_release(name, role, now, bundle_name=None, rollback=False):
            nonlocal expected_checkpoint
            candidate = bundles[bundle_name] if bundle_name else None
            content = candidate[1][:32] if candidate else hashlib.sha256(name.encode()).digest()
            metadata, message = metadata_material(network,role,generation,versions[role]+1,
                900000,expected_checkpoint,current[role],content,rollback)
            meta_buffer = buf(metadata)
            meta = api.take(api.lib.trnm_pq_transition_metadata_from_rlm1(meta_buffer,len(metadata)),
                            "trnm_pq_transition",2)
            encoded = api.take(api.lib.trnm_pq_transition_metadata_signing_message(meta),"trnm_pq_transition",4)
            require(api.view("trnm_pq_transition_bytes",encoded) == message, "Actual metadata encoding differs")
            signed = api.sign(list(reversed(groups[role])),message)
            retained.append(signed)
            next_checkpoint = checkpoint(expected_checkpoint,message,now)
            release_projection = le(role)+le(versions[role]+1)+content+next_checkpoint
            row = {"id":name,"kind":"release","mode":"bundle" if candidate else "ordinary","now":now,
                   "metadata_wire_hex":metadata.hex(),"signatures":signature_json(signed)}
            for index, owner in enumerate(owners):
                if candidate and index == 0:
                    bundle = bytearray(candidate[0])
                    bundle[74:106] = signature_locator(signed["values"])
                    incoming, outgoing = OwnedBuffer(len(bundle)), OwnedBuffer(248+17,0xCC)
                    try:
                        incoming.mapping[GUARD:GUARD+len(bundle)] = bundle
                        before = incoming.digest()
                        code = api.lib.trnm_pq_bundle_accept_v1(owner,meta,signed["array"],len(signed["values"]),
                            now,incoming.pointer,incoming.size,outgoing.pointer,outgoing.size)
                        observed = outgoing.mapping[GUARD:GUARD+248]
                        expected = candidate[1]+release_projection
                        row.update(bundle_wire_hex=bundle.hex(),expected_projection_hex=expected.hex(),
                                   actual_projection_hex=observed.hex(),native_status=int(code))
                        require(code == 0 and observed == expected, "Actual signed same-call acceptance differs: "+name)
                        require(before == incoming.digest() and incoming.guards_unchanged()
                                and outgoing.guards_unchanged()
                                and outgoing.mapping[GUARD+248:GUARD+outgoing.size] == bytes([0xCC])*17,
                                "Normal acceptance changed input or guard bytes")
                        row.update(input_unchanged=True,guards_unchanged=True,output_tail_unchanged=True)
                    finally:
                        outgoing.close(); incoming.close()
                else:
                    accepted = api.take(api.lib.trnm_pq_rotation_accept(owner,meta,signed["array"],
                        len(signed["values"]),now),"trnm_pq_transition",3)
                    observed = (le(api.lib.trnm_pq_transition_verified_role(accepted))
                        + le(api.lib.trnm_pq_transition_verified_version(accepted))
                        + api.view("trnm_pq_transition_verified_content",accepted)
                        + api.view("trnm_pq_transition_verified_checkpoint",accepted))
                    require(observed == release_projection, "Existing native acceptance control differs")
                    if not candidate: row["expected_projection_hex"] = release_projection.hex()
            events.append(Event(2,now,meta,C.addressof(signed["array"]),len(signed["values"]),None,0))
            expected_checkpoint = next_checkpoint
            versions[role] += 1
            current[role] = content
            row.update(state=verify_public_state(),status="PASS")
            result["rows"].append(row)
            save(output/"result.json",result)
            print(json.dumps({"id":name,"status":"PASS"}),flush=True)

        observe_release("existing-protocol-history",2,1001)
        observe_release("bundle-a-first",1,1002,"a")
        observe_release("existing-manifest-history",3,1003)
        observe_release("bundle-b",1,1004,"b")
        observe_release("approved-return-to-a",1,1005,"a",True)
        observe_release("renew-current-a",1,1006,"a")
        next_groups = {**groups,1:[keys[6],keys[7]]}
        next_wire, next_message, next_pin = root_material(network,2,expires+1,root_digest,next_groups)
        next_input = buf(next_wire)
        next_root = api.take(api.lib.trnm_pq_release_root_from_rlr1(next_input,len(next_wire)),"trnm_pq_release",1)
        next_message_value = api.take(api.lib.trnm_pq_release_root_signing_message(next_root),"trnm_pq_release",4)
        require(api.view("trnm_pq_release_message_bytes",next_message_value) == next_message,
                "Actual next-root message differs")
        old_signatures, new_signatures = api.sign(groups[0],next_message), api.sign(next_groups[0],next_message)
        retained.extend((old_signatures,new_signatures))
        for owner in owners:
            api.take(api.lib.trnm_pq_rotation_rotate_root(owner,next_root,
                old_signatures["array"],len(old_signatures["values"]),
                new_signatures["array"],len(new_signatures["values"]),1007),"trnm_pq_rotation",2)
        events.append(Event(1,1007,next_root,C.addressof(old_signatures["array"]),len(old_signatures["values"]),
                            C.addressof(new_signatures["array"]),len(new_signatures["values"])))
        expected_checkpoint = checkpoint(expected_checkpoint,next_message,1007)
        generation, root_digest, groups = 2, next_pin, next_groups
        result["rows"].append({"id":"replace-node-role-keys","kind":"rotate","now":1007,
            "root_wire_hex":next_wire.hex(),"old_signatures":signature_json(old_signatures),
            "new_signatures":signature_json(new_signatures),"state":verify_public_state(),"status":"PASS"})
        observe_release("bundle-c-after-rotation",1,1008,"c")
        event_array = (Event*len(events))(*events)
        checkpoint_pin = buf(expected_checkpoint)
        recovered = api.take(api.lib.trnm_pq_rotation_recover_pinned(initial_root,pin_input,initialized,
            event_array,len(events),checkpoint_pin),"trnm_pq_rotation",1)
        require(api.state(recovered) == verify_public_state(), "Actual original recovery differs from live same-call owner")
        result["rows"].append({"id":"recover-complete-normal-history","kind":"recover",
            "event_ids":[row["id"] for row in result["rows"]],
            "expected_checkpoint_hex":expected_checkpoint.hex(),"state":api.state(recovered),"status":"PASS"})
        allowed = {"id","kind","mode","now","metadata_wire_hex","signatures","bundle_wire_hex",
                   "root_wire_hex","old_signatures","new_signatures","event_ids","expected_checkpoint_hex"}
        corpus = {"schema":"trnm.pq-release-bundle-normal-inputs.v1",
            "initial":{key:value for key,value in result["initial"].items() if key != "state"},
            "rows":[{key:value for key,value in row.items() if key in allowed} for row in result["rows"]]}
        save(output/"corpus.json",corpus)
        require(require_build(library) == binding, "Actual linked image/source changed during normal observation")
        result.update(status="PASS",same_call_accepted=5,ordinary_accepted=2,root_rotations=1,
            original_native_recoveries=1,same_live_owner_updated=True,public_state_matches_existing_native=True,
            independent_original_framing_matches=True,corpus=identity(output/"corpus.json"),
            final_state=verify_public_state(),signature_call_count_instrumented=False)
    except Exception as error:
        result.update(status="FAIL",failure=repr(error),traceback=traceback.format_exc())
        raise
    finally:
        try:
            api.close()
            result["live_native_handles_remaining"] = 0
        finally:
            result["seconds"] = time.monotonic()-started
            result["runner"] = identity(__file__)
            save(output/"result.json",result)
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    result=observe(args.library,args.output)
    print(json.dumps({key:result[key] for key in ("status","same_call_accepted","seconds")}))

if __name__ == "__main__":
    main()
