"""Author the lossless-error variant of the retained complete native reaper."""
from pathlib import Path
import subprocess,tempfile
from hia.platform.worker_descendant_reap.authoring.generate_emitter import prefix
from hia.platform.worker_proc_identity.authoring.generate_emitter import MAIN,unique_values
HERE=Path(__file__).resolve().parent
def adapter():
    with tempfile.TemporaryDirectory(prefix="trnm-reap-error-copy-") as temporary:
        root=Path(temporary);obj=root/"adapter.o";text=root/"adapter.text"
        subprocess.run(["/usr/bin/as","--64",str(HERE/"reap_lossless_linux_x64.S"),"-o",str(obj)],check=True,capture_output=True,timeout=30)
        result=subprocess.run(["/usr/bin/readelf","-rW",str(obj)],check=True,capture_output=True,timeout=30)
        if b"There are no relocations" not in result.stdout or result.stderr:
            raise ValueError("Lossless reaper must retain complete position-independent code")
        subprocess.run(["/usr/bin/objcopy","--only-section=.text","-O","binary",str(obj),str(text)],check=True,capture_output=True,timeout=30)
        return text.read_bytes()
def generate(body=None):
    raw=prefix(adapter() if body is None else body)
    source=MAIN.replace("trnm_worker_proc_identity_emitter_v1","trnm_worker_descendant_reap_lossless_emitter_v1")
    if source.count("compare.le(mode,one)")!=1 or source.count('const() {"value":4096}')!=3:
        raise ValueError("Retained complete-image emitter template changed")
    source=source.replace("compare.le(mode,one)","compare.eq(mode,zero)")
    source=source.replace('const() {"value":4096}','const() {"value":16384}')
    for at in range(0,16384,8):
        value=int.from_bytes(raw[at:at+8],"little")
        if value:
            source+=(f'  at_{at}:u64 = const() {{"value":{at}}}\n'
                     f'  value_{at}:u64 = const() {{"value":{value}}}\n'
                     f'  ignored_{at}:u64 = call(out,at_{at},value_{at}) '
                     '{"function":"wpio_put64"}\n')
    return unique_values(source+'  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n').encode()
