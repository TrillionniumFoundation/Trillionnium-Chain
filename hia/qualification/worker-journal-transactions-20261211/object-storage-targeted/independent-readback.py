"""Independently verify every archive content and hardlink in one sequential pass."""
from pathlib import Path
import hashlib, json, os, stat, tarfile, time
ROOT=Path("/home/qq/trnm-chain-c70609a5")
OUT=ROOT/"journal-object-storage-evidence-package-v1"
HERE=ROOT/"second-batch-object-storage-independent-readback-v1"
assert not HERE.exists()
HERE.mkdir()
SOURCE=ROOT/"journal-object-storage-source"
PATCH=ROOT/"journal-object-storage-patch-v1"
ARCHIVE=OUT/"object-storage-targeted-source-and-evidence-v1.tar.xz"
def load(p): return json.loads(Path(p).read_text())
def file_id(path):
    h=hashlib.sha256();n=0
    with Path(path).open("rb") as stream:
        for block in iter(lambda:stream.read(1<<20),b""): h.update(block);n+=len(block)
    return {"bytes":n,"sha256":h.hexdigest()}
def save(path,value):
    with Path(path).open("x") as stream: stream.write(json.dumps(value,sort_keys=True,indent=2)+"\n")
def expected(actual,wanted):
    if isinstance(wanted,str): assert actual["sha256"]==wanted
    else:
        assert actual["sha256"]==wanted["sha256"]
        if "bytes" in wanted: assert actual["bytes"]==wanted["bytes"]
started=time.monotonic()
request=b"python3\0-B\0/home/qq/trnm-chain-c70609a5/journal-object-storage-patch-v1/seal_packet.py\0"
for entry in Path("/proc").iterdir():
    if entry.name.isdigit():
        try: assert (entry/"cmdline").read_bytes()!=request
        except (FileNotFoundError,PermissionError): pass
sealed=load(OUT/"sealed.json")
assert sealed["status"]=="PASS" and sealed["sha256"]=="1d334b1b87ffa7d3878587599f0ba423244f78d6866508a4138d85be21070ee5"
interruption=load(OUT/"readback-performance-interruption.json")
assert interruption["native_owner_executed"] is False
members=load(OUT/"archive-members.json")
required=load(OUT/"required-retained-files.json")
omissions=load(OUT/"nonrequired-fixture-omissions.json")
before=file_id(ARCHIVE)
hashes={};seen=set();regular_bytes=0;hardlinks=0
with tarfile.open(ARCHIVE,"r|xz") as archive:
    for member in archive:
        assert member.name in members and member.name not in seen,member.name
        assert not Path(member.name).is_absolute() and ".." not in Path(member.name).parts
        seen.add(member.name);row=members[member.name]
        if member.isfile():
            assert row["type"]=="file"
            h=hashlib.sha256();size=0
            stream=archive.extractfile(member)
            for block in iter(lambda:stream.read(1<<20),b""): h.update(block);size+=len(block)
            actual={"bytes":size,"sha256":h.hexdigest()}
            assert actual=={k:row[k] for k in ("bytes","sha256")}
            assert member.size==size
            hashes[member.name]=actual;regular_bytes+=size
        elif member.islnk():
            assert row["type"]=="hardlink" and member.linkname==row["linkname"] and member.mode==(row["mode"] & 0o7777)
            assert member.linkname in hashes,"Hardlink target not independently read earlier: "+member.linkname
            hashes[member.name]=dict(hashes[member.linkname]);hardlinks+=1
        else:
            kind="directory" if member.isdir() else "symlink" if member.issym() else "special"
            assert row["type"]==kind and row["linkname"]==member.linkname and (row["mode"] & 0o7777)==member.mode
        if member.name in required:
            assert member.name in hashes,"Required retained byte file is not regular/hardlinked"
            expected(hashes[member.name],required[member.name])
assert seen==set(members) and set(required)<=set(hashes)
assert file_id(ARCHIVE)==before
roster=load(PATCH/"roster.json")
for name,row in roster.items():
    assert file_id(SOURCE/name)==row["after"]==file_id(PATCH/"files"/name)
    assert hashes["patch/files/"+name]==row["after"]
    if row["before"] is not None: assert hashes["patch/base/"+name]==row["before"]
for row in omissions: assert row["required_retained_file"] is False and row["member"] not in required
report={"schema":"trnm.object-storage.archive-stream-readback.v3","status":"PASS",
    "archive":before,"members":len(seen),"regular_files":sum(x["type"]=="file" for x in members.values()),
    "regular_bytes_independently_read":regular_bytes,"hardlinks_checked":hardlinks,
    "every_hardlink_target_previously_content_verified":True,"required_retained_files":len(required),
    "every_required_retained_file_present":True,"archive_unchanged_during_readback":True,
    "source_files":len(roster),"candidate_sources_unchanged":True,
    "omissions":omissions,"seconds":time.monotonic()-started,
    "previous_static_readback_interrupted":True,
    "previous_stream_readback_mode_assertion_preserved":True,
    "tar_mode_encoding":"permission bits in mode, file type in separate header field","interruption":file_id(OUT/"readback-performance-interruption.json"),
    "native_owner_executed":False,"historical_held_gates_changed":False}

assert before=={k:sealed[k] for k in ("bytes","sha256")}
for name,row in roster.items():
    assert file_id(ROOT/"source"/name)==row["after"]
joined=hashlib.sha256();total=0
for row in sealed["parts"]:
    part=OUT/row["name"]
    assert file_id(part)=={k:row[k] for k in ("bytes","sha256")} and row["bytes"]<100*1024*1024
    with part.open("rb") as stream:
        for block in iter(lambda:stream.read(1<<20),b""):joined.update(block);total+=len(block)
assert {"bytes":total,"sha256":joined.hexdigest()}==before
report.update(schema="trnm.second-batch.object-storage.independent-readback.v1",sealed_sha256=file_id(OUT/"sealed.json")["sha256"],all_ordered_parts_reread=True,integrated_root_10_source_bytes_match=True,verifier_sha256=file_id(Path(__file__))["sha256"])
save(HERE/"report.json",report)
print(json.dumps(report,sort_keys=True),flush=True)
