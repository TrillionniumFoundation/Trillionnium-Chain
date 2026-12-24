"""Exact original V4 historical fixture; never an active source substitution."""
import gzip,hashlib,io,json
from pathlib import Path
from pq_source_reader import read_regular
MANIFEST = "config/pon/pq128-v4-historical-event-source-fixture/manifest.json"
EXPECTED_MANIFEST_SHA256 = "130f71dc3dd3fc043ee14e25b5f5301baaaf939abbf5454d7486128a207af522"
EXPECTED_ROSTER = ('trillionnium/crates/trnm-data-availability/src/cell/pq.rs',)
def ident(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
            "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
def historical_if_exact(root,path,expected):
    if path not in EXPECTED_ROSTER:return None
    raw=read_regular(root,MANIFEST,32768)
    if hashlib.sha256(raw).hexdigest()!=EXPECTED_MANIFEST_SHA256:raise AssertionError("historical V4 exact fixture manifest differs")
    j=json.loads(raw)
    if j["schema"]!="trnm-pq128-v4-historical-event-source-fixture.v1" or j["historical_only"] is not True or set(j["sources"])!=set(EXPECTED_ROSTER):
        raise AssertionError("historical V4 exact fixture roster differs")
    row=j["sources"][path];original=row["decoded_original"]
    # Older V2/V3 can have a distinct Store historical identity; retain their
    # already existing dedicated fixture routing when expected differs.
    if original["sha256"]!=expected:return None
    compressed=read_regular(root,row["archive_path"],2*1024*1024)
    if ident(compressed)!=row["archive"] or not (0<original["bytes"]<=2*1024*1024):raise AssertionError("historical V4 archive identity differs")
    with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as stream:b=stream.read(original["bytes"]+1)
    if ident(b)!=original:raise AssertionError("historical V4 decoded original differs")
    return b
