"""Run unchanged ordinary arithmetic using exact packets from emitted CCT reports."""
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests import test_cell_source_train as cct
from hia.tests.native_support import NativeModule
from hia.tests.test_cell_cct_trained_model_held_forward import (
    exact_decode, ordinary_packet, packed_i64, reference,
)
from hia.tests.test_cell_train_held_paired_score import held_sets, invoke
from hia.tests.test_routed_int257_ordinary import (
    DIM, ORIGINAL, PIN, SOURCE, features, locked_ordinary, records,
)

READER = Path(__file__).parents[1]/"src/model/cct_ordinary_input_reader.hepta"
ROW = struct.Struct(f"<{DIM}i")
CCT_AT = 24


def wire(cct_input, report, held):
    return struct.pack("<8sQQ",b"CHOR0001",len(cct_input),len(held))+cct_input+report+b"".join(
        ROW.pack(*r) for r in held)


def digest(data):
    return sha256(data).hexdigest()


def replace(data, at, raw):
    assert 0 <= at <= len(data)-len(raw)
    return data[:at]+raw+data[at+len(raw):]


def word(data, at, raw):
    return replace(data,at,struct.pack("<Q",raw))


class CctOrdinaryInputReaderTests(unittest.TestCase):
    def test_true_stock_cct_emitted_parameters_to_locked_original_ordinary(self):
        cases = dict(cct.fixtures())
        names = ("two-active","inactive-tail","dry")
        named = [(name,cases[name]) for name in names]
        expected, train = reference(named)
        held = held_sets()[0][2]
        self.assertEqual(len(held),64)
        originals = [ordinary_packet(actual_model,packed_i64(exact_decode(actual_model)),held)
                     for _,_,_,_,actual_model in expected]
        self.assertEqual(len(set(originals)),3)
        request = b"".join(struct.pack("<I",len(x))+x for x in originals)
        self.assertEqual(digest(ORIGINAL.read_bytes()),PIN)
        with tempfile.TemporaryDirectory(prefix="trnm-cct-reader-original-") as directory:
            stdout = locked_ordinary(Path(directory),request)
        original_forward = list(records(stdout,len(named)))
        self.assertEqual([status for status,_ in original_forward],[0,0,0])
        self.assertEqual(len({forward for _,forward in original_forward}),3)
        seen = {}
        images = {}
        for mode in ("direct","selfhost"):
            with (NativeModule(cct.MODULE,backend=mode,byte_exports=("f0",)) as training,
                  NativeModule(READER,backend=mode,byte_exports=("f0",)) as reader,
                  NativeModule(SOURCE,backend=mode,byte_exports=("f0",)) as ordinary):
                images[mode] = {"cct":training.artifact_sha256,"reader":reader.artifact_sha256,
                                "ordinary":ordinary.artifact_sha256}
                seen[mode] = {}
                for (name,source),(_,wanted_report,active_rows,_,_),packet,(status,answer) in zip(
                        named,expected,originals,original_forward,strict=True):
                    submitted = struct.unpack_from("<Q",source,8)[0]
                    remaining = struct.unpack_from("<Q",source,74096)[0]
                    active = min(submitted,remaining)
                    report_len = 154280+104*active
                    self.assertEqual((len(wanted_report),len(active_rows)),(report_len,2096*active))
                    region = b"\xd3"*(report_len+11)
                    work = b"\xb8"*(cct.ARENA+5)
                    ret = training.call("f0",[source,region,work]).require_returned()
                    raw, full_report, scratch = ret.arguments
                    self.assertEqual((ret.value,raw,full_report,scratch[cct.ARENA:]),
                                    (0,source,wanted_report+region[report_len:],work[cct.ARENA:]))
                    self.assertEqual(scratch[262144:262144+len(active_rows)],active_rows)
                    # Only extent extraction and full-buffer concatenation;
                    # no native coefficients are decoded/repacked by Python.
                    full_wire = wire(raw,full_report[:report_len],held)
                    prepared = invoke(self,reader,full_wire,len(packet))
                    self.assertEqual(prepared,packet)
                    forward = invoke(self,ordinary,prepared,len(answer))
                    self.assertEqual((status,forward),(0,answer))
                    seen[mode][name] = dict(
                        active=active, source=digest(raw), genuine_report=digest(full_report[:report_len]),
                        complete_native_reader_input=digest(full_wire),
                        actual_ordinary_packet=digest(prepared), actual_forward=digest(forward))
        self.assertEqual(seen["direct"],seen["selfhost"])
        proof = dict(original_train=train,original_rust_ordinary_source=PIN,
                     original_ordinary_request=digest(request),orig_output=digest(stdout),
                     images=images,forward=seen["direct"],synthetic_only=True)
        print(json.dumps(proof,sort_keys=True),flush=True)
        if dest := os.getenv("HIA_CCT_ORDINARY_READER_PROOF"):
            Path(dest).write_text(json.dumps(proof,indent=2,sort_keys=True)+"\n")

    def test_rejects_bad_frame_cross_span_reads_and_out_of_domain_before_publish(self):
        # Shape-only controls: a known inert zero-coefficient format, not a
        # claim that the host-generated control report came from training.
        cct_input = cct.packet(2,(b"hi",b"hello"))
        active = 2
        report = bytearray(154280+104*active)
        trailer = 154240+80*active
        struct.pack_into("<2Q",report,trailer,active,0)
        held = [features((100,-8)),features((1,8))]
        wire_ok = wire(cct_input,report,held)
        original_out = struct.pack("<I",len(held))+bytes(15420)+b"".join(ROW.pack(*row) for row in held)
        output, scratch = b"\xcc"*(len(original_out)+5),b"\xea"*17
        report_at = CCT_AT+len(cct_input)
        coeff_begin = report_at+30880+80*active
        held_at = report_at+len(report)
        shapes = [
            b"",wire_ok[:-1],wire_ok+b"x",replace(wire_ok,0,b"BAD "),
            word(wire_ok,8,len(cct_input)-1),word(wire_ok,8,len(cct_input)+1),
            word(wire_ok,8,606385),word(wire_ok,16,0),word(wire_ok,16,65),
            word(wire_ok,CCT_AT+8,0),word(wire_ok,CCT_AT+8,65),
            word(wire_ok,CCT_AT+16,1),word(wire_ok,CCT_AT+80560,8193),
            word(wire_ok,CCT_AT+80560,8192),word(wire_ok,CCT_AT+80560,3),
            word(wire_ok,CCT_AT+80560+8,0),word(wire_ok,CCT_AT+80560+16,3),
            word(wire_ok,report_at+trailer,active-1),
            word(wire_ok,report_at+trailer+8,1),
        ]
        controls = [(x,output,100) for x in shapes]+[
            (wire_ok,output[:len(original_out)-1],102),
            (word(wire_ok,coeff_begin,32768),output,103),
            (word(wire_ok,coeff_begin+3083*40,(1<<64)-32768),output,103),
            (word(wire_ok,CCT_AT+74128+770*8,1<<32),output,103),
            (replace(wire_ok,held_at,struct.pack("<i",-9)),output,104),
            (replace(wire_ok,len(wire_ok)-4,struct.pack("<i",7)),output,104),
        ]
        for mode in ("direct","selfhost"):
            with NativeModule(READER,backend=mode,byte_exports=("f0",)) as reader:
                self.assertEqual(invoke(self,reader,wire_ok,len(original_out),tail=0),original_out)
                req = [("f0",[raw,out,scratch]) for raw,out,_ in controls]
                for (raw,out,code),actual in zip(controls,reader.call_many(req),strict=True):
                    checked = actual.require_returned()
                    self.assertEqual((checked.value,checked.arguments),(code,[raw,out,scratch]))
