"""Actual CCT-trained native bytes through ordinary inference to a held paired score."""
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from hia.tests import test_cell_source_train as cct
from hia.tests import test_paired_evaluation_score as assess
from hia.tests.native_support import NativeModule
from hia.tests.test_cell_cct_trained_model_held_forward import (
    candidate_words, exact_decode, ordinary_packet, original_planes, packed_i64, reference,
)
from hia.tests.test_cell_trained_ctrx_model_held_forward import MATRIX, SERIALIZER
from hia.tests.test_routed_int257_ordinary import (
    DIM, ORIGINAL as RUST_ORDINARY, PIN as ORDINARY_PIN, SOURCE as ORDINARY,
    features, locked_ordinary, records,
)

ROOT = Path(__file__).resolve().parents[2]
BRIDGE = ROOT / "hia/src/model/held_prediction_score_frame.hepta"
PACK = struct.Struct("<QQQQQqQQQQQ")


def digest(raw):
    return sha256(raw).hexdigest()


def training():
    texts = (b"oak! cedar.", b"cedar? maple oak.")
    update = tuple((513+i*MATRIX, 1) for i in range(4))
    settings = dict(rows=((7,1),(7,1)), weights=((256,1),), update=update,
                    policy=(1,1,0,1,3))
    return [(name, cct.packet(count,texts,**settings))
            for name,count in (("trained",2),("dry",0))]


def held_sets():
    # Predeclared label and group policies, without observing any prediction.
    # The feature probes are inert, separately generated, non-text rows.
    raw = [features((10+k,(-2,1,3,-1)[k%4]),(129+k,1)) for k in range(64)]
    assert len({tuple(r) for r in raw}) == 64
    cohorts = []
    for name in ("positive","negative","fractional","below-minimum"):
        count = 19 if name == "below-minimum" else 64
        labels = {"positive": (1,)*64, "negative": (0,)*64,
                  "fractional": (1,1,0,2,1,1,1,0)*8, "below-minimum": (1,)*64}[name]
        rows = []
        for index in range(count):
            group = index if name != "fractional" else index if index < 23 else index % 23
            field = {"source_group": f"{name}/{group}"}
            if index % 3 == 1:
                field = {"file": f"{name}/{group}"}
            if index % 3 == 2:
                field["file"] = field["source_group"]
            rows.append(dict(id=f"{name}/row/{index}",label=labels[index],**field))
        cohorts.append((name,rows,raw[:count],4,20,name=="positive"))
    return cohorts


def placeholder(rows, comparisons, minimum, future):
    """Only construct metadata; the bridge's private wire contains no class slots."""
    zeroes = [0]*len(rows)
    tmp = assess.frame(rows,zeroes,zeroes,comparisons,minimum,future)
    side = b"".join(tmp[i:i+97]+tmp[i+99:i+104] for i in range(9,len(tmp),104))
    assert len(side) == 102*len(rows)
    return b"HPE1"+tmp[4:9]+side


def forwarded_classes(raw):
    # Rust expected-side and explicit structural controls only, never the
    # native scorer's input. That is constructed by the stock HIA bridge.
    assert len(raw)%26 == 0
    return [entry[4] for entry in struct.iter_unpack("<qqqBB",raw)]


def pack_oracle(cases):
    raw = json.dumps(cases,separators=(",",":")).encode()
    if assess.pins()!=assess.PINS:
        raise ValueError("retained original evaluation differs")
    run = subprocess.run([sys.executable,"-IB","-c",assess.ORIGINAL,str(ROOT)],
                         input=raw,capture_output=True,timeout=30,check=True)
    if run.stderr or assess.pins()!=assess.PINS:
        raise ValueError("retained original evaluation differs after run")
    answers = [json.loads(line) for line in run.stdout.splitlines()]
    assert len(answers)==len(cases)
    for answer in answers:
        assert answer["reason"]==assess.REASON
        assert answer["future_window_observed"] is False
        assert answer["public_reward_eligible"] is False
    return answers, dict(request=digest(raw), stdout=digest(run.stdout),
                         sources=assess.PINS)


def invoke(test, module, raw, count, *, scratch=b"sentinel work", tail=11):
    marker = b"\xad"*(count+tail)
    ret = module.call("f0",[raw,marker,scratch]).require_returned()
    got_in, got, work = ret.arguments
    test.assertEqual((ret.value,got_in,got[count:],work),(0,raw,marker[count:],scratch))
    return got[:count]


class CellTrainHeldPairedScore(unittest.TestCase):
    def test_independently_assessed_stock_predictions_from_genuine_trained_model(self):
        cohorts = held_sets()
        named = training()
        original, train_pins = reference(named)
        canonical = [original[0][3],original[0][4],original[1][4]]
        self.assertEqual(original[1][3],canonical[0])
        self.assertNotEqual(canonical[1],canonical[0])
        self.assertEqual(canonical[2],canonical[0])
        self.assertTrue(any(any(n!=0 for (n,) in struct.iter_unpack("<q",products[16:]))
                            for _,products in original[0][0]))
        original_words = [packed_i64(exact_decode(view)) for view in canonical]
        packets = [ordinary_packet(view,words,featureset) for _,_,featureset,*_ in cohorts
                   for view,words in zip(canonical,original_words,strict=True)]
        request = b"".join(struct.pack("<I",len(packet))+packet for packet in packets)
        self.assertEqual(digest(RUST_ORDINARY.read_bytes()),ORDINARY_PIN)
        with tempfile.TemporaryDirectory(prefix="trnm-cell-held-score-") as tmp:
            original_stdout = locked_ordinary(Path(tmp),request)
        observed = list(records(original_stdout,len(packets)))
        self.assertEqual([status for status,_ in observed],[0]*len(packets))
        original_forwards = [raw for _,raw in observed]
        arguments = []
        for index,(_,rows,_,comparisons,minimum,future) in enumerate(cohorts):
            baseline, trained, dry = original_forwards[index*3:(index+1)*3]
            self.assertEqual(baseline,dry)
            self.assertNotEqual(baseline,trained)
            for item in (trained,dry):
                arguments.append((rows,forwarded_classes(item),forwarded_classes(baseline),
                                  comparisons,minimum,future))
        answers, assessment_pins = pack_oracle(arguments)
        for index in (1,3,5,7):
            self.assertEqual(tuple(answers[index][f] for f in
                             ("wins","losses","mean_gain_numerator","exploratory_score")),(0,0,0,0))
        self.assertEqual((answers[0]["wins"],answers[0]["losses"]), (64,0))
        self.assertGreater(answers[0]["exploratory_score"],0)
        self.assertEqual((answers[2]["wins"],answers[2]["losses"]), (0,64))
        self.assertLess(answers[2]["mean_gain_numerator"],0)
        self.assertGreater(answers[4]["mean_gain_denominator"],1)
        self.assertFalse(answers[6]["cluster_gate"])
        capsules = {}
        computed = {}
        for backend in ("direct","selfhost"):
            with (NativeModule(cct.MODULE,backend=backend,byte_exports=("f0",)) as train,
                  NativeModule(SERIALIZER,backend=backend,byte_exports=("f0",)) as serialize,
                  NativeModule(ORDINARY,backend=backend,byte_exports=("f0",)) as forward,
                  NativeModule(BRIDGE,backend=backend,byte_exports=("f0",)) as stitch,
                  NativeModule(assess.SOURCE,backend=backend,byte_exports=("f0",)) as score):
                native_models = [original_planes(named[0][1])]
                for active,(_,raw),(_,expected,active_raw,_,_) in zip((2,0),named,original,strict=True):
                    out=b"\xa3"*(len(expected)+9)
                    arena=b"\xd9"*(cct.ARENA+11)
                    ret=train.call("f0",[raw,out,arena]).require_returned()
                    native_in, native_report, work = ret.arguments
                    self.assertEqual((ret.value,native_in,native_report,work[cct.ARENA:]),
                                     (0,raw,expected+out[len(expected):],arena[cct.ARENA:]))
                    self.assertEqual(work[262144:262144+len(active_raw)],active_raw)
                    native_models.append(candidate_words(native_report,active)+raw[74128:74128+8*MATRIX])
                self.assertEqual(native_models,original_words)
                actual_canons = []
                for words,want in zip(native_models,canonical,strict=True):
                    raw = b"CMCV0001"+words
                    out = b"\xc1"*(len(want)+7)
                    ret = serialize.call("f0",[raw,out,b""]).require_returned()
                    self.assertEqual((ret.value,ret.arguments),(len(want),[raw,want+out[len(want):],b""]))
                    actual_canons.append(ret.arguments[1][:ret.value])
                all_scores = []
                current = 0
                for index,(_,rows,held,*policy) in enumerate(cohorts):
                    native_packets = [ordinary_packet(view,words,held) for view,words in
                                      zip(actual_canons,native_models,strict=True)]
                    self.assertEqual(native_packets,packets[index*3:(index+1)*3])
                    native_predictions = [invoke(self,forward,packet,26*len(rows))
                                          for packet in native_packets]
                    self.assertEqual(native_predictions,original_forwards[index*3:(index+1)*3])
                    base,trained,dry = native_predictions
                    for candidate in (trained,dry):
                        bridge_input = placeholder(rows,*policy)+candidate+base
                        prepared = invoke(self,stitch,bridge_input,9+104*len(rows))
                        self.assertEqual(prepared,assess.frame(*arguments[current]))
                        evaluated = invoke(self,score,prepared,88)
                        self.assertEqual(evaluated,PACK.pack(*(answers[current][k] for k in assess.FIELDS)))
                        all_scores.append(evaluated)
                        current += 1
                computed[backend] = all_scores
                capsules[backend] = {name: module.artifact_sha256 for name,module in
                                     (("cct",train),("canon",serialize),("ordinary",forward),
                                      ("bridge",stitch),("paired",score))}
        self.assertEqual(computed["direct"],computed["selfhost"])
        proof = dict(original_train=train_pins, original_ordinary_source=ORDINARY_PIN,
                     original_ordinary_request=digest(request),original_ordinary_stdout=digest(original_stdout),
                     original_assessment=assessment_pins, native_artifacts=capsules,
                     scores=[(x[0], answers[2*i], answers[2*i+1]) for i,x in enumerate(cohorts)],
                     synthetic_only=True)
        print(json.dumps(proof,sort_keys=True),flush=True)
        if saved := os.environ.get("HIA_CELL_TRAIN_HELD_PAIRED_PROOF"):
            Path(saved).write_text(json.dumps(proof,indent=2,sort_keys=True)+"\n")

    def test_handoff_refuses_wrong_prediction_or_shape_without_writing(self):
        rows = [{"id":"held example","label":1,"source_group":"held group"}]
        head = placeholder(rows,4,20,False)
        cand = struct.pack("<qqqBB",-134737904,1,1,2,1)  # tied max: lowest index
        base = struct.pack("<qqqBB",134737904,0,-1,0,0)
        raw = head+cand+base
        output, scratch = b"\xc0"*118,b"\xad"*4
        malformed = [(raw[1:],output,100),(raw+b"x",output,100),(raw[:4]+b"A"+raw[5:],output,100),
                     (raw,output[:112],102),(head+cand[:-1]+b"\x02"+base,output,103),
                     (head+cand+base[:-2]+b"\x03\x00",output,103),
                     (head+struct.pack("<qqqBB",-134737905,1,1,0,1)+base,output,103)]
        for backend in ("direct","selfhost"):
            with NativeModule(BRIDGE,backend=backend,byte_exports=("f0",)) as bridge:
                expected = assess.frame(rows,[1],[0],4,20,False)
                self.assertEqual(invoke(self,bridge,raw,len(expected),tail=0),expected)
                for bad,out,code in malformed:
                    ret = bridge.call("f0",[bad,out,scratch]).require_returned()
                    self.assertEqual((ret.value,ret.arguments),(code,[bad,out,scratch]))
