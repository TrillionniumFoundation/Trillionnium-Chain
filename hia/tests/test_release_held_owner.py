"""Real initial root, held File, V0 quorum and private state versus full Rust."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from hia.platform.release_held_owner.build import build
from hia.platform.release_held_owner.client import InitialOwnerInput, NativeHeldOwner
from hia.platform.release_held_owner.transport import run_fd, run_path
from hia.tests.release_held_callback import run as consume_at_existing_caller
from hia.tests.release_held_owner_original import build as build_original
from hia.tests.test_release_unsigned_candidate import ARTIFACT, case


def integer(raw, at, value):
    out=bytearray(raw);struct.pack_into("<Q",out,at,value);return bytes(out)


def flip(raw, at):
    out=bytearray(raw);out[at]^=1;return bytes(out)


def root_parts(raw):
    n,=struct.unpack_from("<Q",raw,8)
    root=raw[450:450+n];roles,=struct.unpack_from("<Q",root,80)
    p=88;groups=[]
    for g in range(roles+1):
        role=0
        if g:
            role,=struct.unpack_from("<Q",root,p);p+=8
        threshold,count=struct.unpack_from("<QQ",root,p);p+=16
        keys=[]
        for _ in range(count):
            key_id=root[p:p+32];width,=struct.unpack_from("<Q",root,p+32);p+=40
            keys.append((key_id,root[p:p+width]));p+=width
        groups.append((role,threshold,keys))
    assert p==len(root)
    return root[:80],groups


def replace_root(raw, header, groups):
    out=bytearray(header+struct.pack("<Q",len(groups)-1))
    for index,(role,threshold,keys) in enumerate(groups):
        if index: out.extend(struct.pack("<Q",role))
        out.extend(struct.pack("<QQ",threshold,len(keys)))
        for key_id,spki in sorted(keys): out.extend(key_id+struct.pack("<Q",len(spki))+spki)
    old,=struct.unpack_from("<Q",raw,8)
    frame=raw[:450]+out+raw[450+old:]
    return integer(frame,8,len(out))


class ReleaseHeldOwner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        configured=os.environ.get("TRNM_HIA_RELEASE_HELD_EVIDENCE")
        if configured:
            cls.out=Path(configured).resolve();cls.out.mkdir(parents=True,exist_ok=False)
        else:
            temporary=tempfile.TemporaryDirectory(prefix="trnm-release-held-owner-")
            cls.addClassCleanup(temporary.cleanup);cls.out=Path(temporary.name)
        cls.native,cls.build_receipt=build(cls.out / "native")
        cls.original,cls.original_receipt=build_original(cls.out / "original")
        cls.data=(b"new complete native held release fixture\n"*320)+bytes(range(1,33))
        cls.artifact=cls.out / "artifact-public.bin";cls.artifact.write_bytes(cls.data)
        cls.wrong=cls.out / "artifact-wrong.bin";cls.wrong.write_bytes(bytes([cls.data[0]^1])+cls.data[1:])
        cls.short=cls.out / "artifact-short.bin";cls.short.write_bytes(cls.data[:-1])
        name,media,_,_,exe,platform,path=ARTIFACT
        cls.template=case(artifacts=((name,media,len(cls.data),hashlib.sha256(cls.data).digest(),exe,platform,path),))[0]
        cls.fixtures={};cls.rows=[];cls.valid=cls.issue()

    @classmethod
    def issue(cls, variant=0, count=2):
        key=(variant,count)
        if key not in cls.fixtures:
            result=subprocess.run([cls.original,"--issue",cls.artifact,str(variant),str(count)],
                input=cls.template,capture_output=True,check=False,timeout=120)
            if result.returncode or result.stderr:
                (cls.out / f"issue-{variant}-{count}.stderr").write_bytes(result.stderr)
                raise ValueError("Genuine original fixture issuance failed")
            cls.fixtures[key]=result.stdout
            (cls.out / f"public-frame-{variant}-{count}.bin").write_bytes(result.stdout)
        return cls.fixtures[key]

    def compare(self,label,raw,*,path=None,offset=0,flags=os.O_RDONLY,missing=False,semantic=None):
        if missing:
            expected=(*run_fd(self.original,raw,None),None);actual=(*run_fd(self.native,raw,None),None)
        else:
            path=self.artifact if path is None else path
            expected=run_path(self.original,raw,path,offset=offset,flags=flags)
            actual=run_path(self.native,raw,path,offset=offset,flags=flags)
        record={"label":label,"input_hex":raw.hex(),"native_output_hex":actual[1].hex(),
            "original_output_hex":expected[1].hex(),"native_exit":actual[0],"original_exit":expected[0],
            "native_stderr_hex":actual[2].hex(),"original_stderr_hex":expected[2].hex(),
            "native_shared_offset":actual[3],"original_shared_offset":expected[3],"matched":actual==expected}
        self.rows.append(record)
        # Every row has its own small raw record. The index remains bounded.
        (self.out / f"row-{len(self.rows):04d}.json").write_text(json.dumps(record,sort_keys=True)+"\n")
        self.assertEqual(actual,expected,label)
        if semantic is not None:
            self.assertEqual(expected[0],0,label)
            self.assertEqual(len(expected[1]),512,label)
            self.assertEqual(struct.unpack_from("<QQ",expected[1],8),semantic,label)

    def test_actual_signed_callback_order_and_all_supplied_signatures(self):
        for variant in range(18):
            self.compare(f"original_signed_variant_{variant}",self.issue(variant))
        for count in (1,4,8,16):
            self.compare(f"all_supplied_signatures_{count}",self.issue(0,count),semantic=(0,0))

    def test_complete_root_including_every_unused_role_and_compound_order(self):
        header,groups=root_parts(self.valid)
        for index in range(5):
            changed=list(groups);role,threshold,keys=groups[index]
            changed[index]=(role,0,list(keys))
            self.compare(f"role_{role}_invalid_threshold",replace_root(self.valid,header,changed),semantic=(1,2))
            changed[index]=(role,threshold,[])
            self.compare(f"role_{role}_empty_keys",replace_root(self.valid,header,changed),semantic=(1,2))
            for key_index,(key_id,spki) in enumerate(keys):
                bad=list(keys);bad[key_index]=(key_id,flip(spki,0))
                changed[index]=(role,threshold,bad)
                self.compare(f"role_{role}_key_{key_index}_malformed_spki",replace_root(self.valid,header,changed),semantic=(1,3))
                bad=list(keys);bad[key_index]=(flip(key_id,31),spki)
                changed[index]=(role,threshold,bad)
                self.compare(f"role_{role}_key_{key_index}_wrong_id",replace_root(self.valid,header,changed),semantic=(1,3))
        for index in range(1,5):
            changed=list(groups);role,threshold,keys=groups[index]
            bad=list(keys);bad[0]=groups[0][2][0]
            changed[index]=(role,threshold,bad)
            self.compare(f"role_{role}_cross_offline_key",replace_root(self.valid,header,changed),semantic=(1,5))
        # A group's complete key validation precedes its cross-role duplicate check.
        changed=list(groups);role,threshold,keys=groups[1]
        changed[1]=(role,threshold,[groups[0][2][0],(keys[1][0],flip(keys[1][1],0))])
        self.compare("current_role_bad_key_before_cross_role",replace_root(self.valid,header,changed),semantic=(1,3))
        missing=list(groups[:-1])
        self.compare("missing_role_before_later_pin",replace_root(self.valid,header,missing),semantic=(1,4))
        role,threshold,keys=missing[0];missing[0]=(role,threshold,[(keys[0][0],flip(keys[0][1],0))])
        self.compare("offline_key_before_missing_role",replace_root(self.valid,header,missing),semantic=(1,3))
        self.compare("header_before_offline_key",replace_root(self.valid,bytes(32)+header[32:],missing),semantic=(1,1))
        for at,value,expected in ((482,0,1),(482,2,6),(490,9,1),(498,1,6)):
            raw=integer(self.valid,at,value)
            self.compare(f"root_integer_{at}_{value}",raw,semantic=(1,expected))
            self.compare(f"root_before_invalid_fd_{at}_{value}",raw,missing=True,semantic=(1,expected))
        self.compare("independent_pin_mismatch",flip(self.valid,64),semantic=(1,6))

    def test_real_file_identity_content_and_shared_offset(self):
        self.compare("missing_startup_descriptor",self.valid,missing=True,semantic=(2,4))
        self.compare("nonzero_shared_offset",self.valid,offset=1,semantic=(2,101))
        self.compare("read_write_mode_local_contract",self.valid,flags=os.O_RDWR,semantic=(2,101))
        self.compare("same_size_wrong_actual_bytes",self.valid,path=self.wrong,semantic=(2,6))
        self.compare("short_actual_file_metadata",self.valid,path=self.short,semantic=(2,101))

    def test_original_budget_and_full_independent_context_claim(self):
        for at in (48,56): self.compare(f"invalid_budget_{at}",integer(self.valid,at,0),semantic=(2,2))
        encoded,=struct.unpack_from(">Q",self.valid,378)
        for limit in (1,encoded,encoded+1,encoded+2):
            self.compare(f"read_budget_{limit}",integer(self.valid,56,limit),semantic=(2,2) if limit<=encoded else (0,0))
        for base in (96,237):
            for at in (4,67,69,132,133,140):
                self.compare(f"independent_context_or_claim_{base+at}",flip(self.valid,base+at),semantic=(3,112))
        for at in (141,148,149,212):
            self.compare(f"claim_length_or_digest_{at}",flip(self.valid,237+at),semantic=(3,112))

    def test_transport_refusal_has_no_partial_output(self):
        for label,raw in (("truncated",self.valid[:-1]),("trailing",self.valid+b"x"),("zero_header",bytes(450)),
                          ("zero_context_profile",self.valid[:100]+bytes(64)+self.valid[164:])):
            self.compare(label,raw)
            self.assertEqual(self.rows[-1]["native_exit"],64)
            self.assertEqual(self.rows[-1]["native_output_hex"],"")

    def test_existing_callback_consumes_sealed_native_owner_without_offered_state_or_pins(self):
        with NativeHeldOwner(self.native,self.build_receipt) as native:
            for variant,path,claim_flip in ((0,self.artifact,False),(0,self.wrong,False),
                                           (0,self.artifact,True),(3,self.artifact,False)):
                raw=self.issue(variant);rn,bn,sn=struct.unpack_from("<QQQ",raw,8)
                bp=450+rn;mp=bp+bn;sp=mp+155
                owner=InitialOwnerInput(raw[450:bp],raw[64:96],struct.unpack_from("<Q",raw,32)[0],raw[96:237])
                signatures=[]
                for p in range(sp+2,len(raw),4130):
                    n,=struct.unpack_from("<H",raw,p+32);signatures.append((raw[p:p+32],raw[p+34:p+34+n]))
                self.assertEqual(sn,len(signatures))
                # These bytes used to carry unauthenticated current-state/roster
                # authority into the joined hosted bridge. The new ABI omits them.
                signed=(raw[bp:mp],raw[mp:sp]+b"not an owner snapshot",b"not a pinned roster",tuple(signatures))
                claim=flip(raw[237:450],212) if claim_flip else raw[237:450]
                fd=os.open(path,os.O_RDONLY|os.O_CLOEXEC)
                try:
                    phase,code,observed,published=consume_at_existing_caller(native,fd,signed,owner,claim,9)
                finally: os.close(fd)
                original_frame=raw[:237]+claim+raw[450:]
                expected=run_path(self.original,original_frame,path)
                self.assertEqual((expected[0],expected[2]),(0,b""))
                self.assertEqual(observed.raw,expected[1])
                self.assertEqual(published is not None,phase=="complete")
                if published is not None:
                    self.assertEqual(code,0);self.assertEqual(published.claim,claim)
            (self.out / "existing-caller-consumption.json").write_text(json.dumps({
                "schema":"trnm.release-held-owner.existing-caller-test.v1","actual_calls":native.calls,
                "rows":native.observations,"v0_signatures_bind_cch1":False,"production_activation":False
            },sort_keys=True,indent=2)+"\n")

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls,"rows"):
            proof={"schema":"trnm.release-held-owner.differential.v1",
                "actual_native_calls":len(cls.rows),"actual_original_calls":len(cls.rows),
                "all_recorded_comparisons_equal":all(row["matched"] for row in cls.rows),
                "native_sha256":hashlib.sha256(cls.native.read_bytes()).hexdigest(),
                "original_sha256":hashlib.sha256(cls.original.read_bytes()).hexdigest(),
                "row_files":[f"row-{i:04d}.json" for i in range(1,len(cls.rows)+1)],
                "source_inputs":cls.build_receipt["source_inputs"],
                "historical_results_reused":False,"production_activation":False}
            (cls.out / "comparison-index.json").write_text(json.dumps(proof,sort_keys=True,indent=2)+"\n")


if __name__=="__main__": unittest.main()
