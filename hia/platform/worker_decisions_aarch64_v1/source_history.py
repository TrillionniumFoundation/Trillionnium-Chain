"""Exact published clock layer before the retained x64 audit-source reader.

Only the scoped historical readers see their exact retained main or journal.
The producer source map and current checks consume physical bytes. The existing
v6, v5 and v4 journal inverses remain unchanged and run their original gates.
"""
from pathlib import Path
import hashlib,stat
from hia.tests import worker_audit_shell_projection as shell
from hia.tests import worker_journal_original_v3 as journal
from hia.tests import worker_journal_original_v4 as capacity
from hia.tests import worker_journal_original_v5 as extent
from hia.tests import worker_journal_original_v6 as joint
MAIN="trillionnium/crates/trnm-worker-agent/src/main.rs"
READER="hia/tests/worker_audit_shell_projection.py"
CURRENT={"bytes":79213,"sha256":"1c891a143c2fc6c03adce2a8e43e7a15b9e7c46684fc9c4709e1886aa0f4cc3a"}
PARENT={"bytes":79113,"sha256":"367f9330ab8e2459a712ef98f978bcb132fe12c4098d2f2768ffa4824b679ee3"}
READER_PIN={"bytes":8972,"sha256":"65012729b73964f706fb77b1d815d6f01822b81cea429885c9817e933279967a"}
SPANS=(
 (b"#[cfg(any(not(any(worker_decisions_hia, worker_clock_hia)), test))]\nuse std::time::{SystemTime, UNIX_EPOCH};",
  b"#[cfg(any(not(worker_decisions_hia), test))]\nuse std::time::{SystemTime, UNIX_EPOCH};"),
 (b"pub(crate) fn now_ms() -> u128 {\n    #[cfg(any(worker_decisions_hia, worker_clock_hia))]\n    {\n        trnm_worker_task_state_boundary::clock::now_ms()\n    }\n    #[cfg(not(any(worker_decisions_hia, worker_clock_hia)))]\n    {\n        now_ms_original()\n    }\n}",
  b"pub(crate) fn now_ms() -> u128 {\n    #[cfg(worker_decisions_hia)]\n    {\n        trnm_worker_task_state_boundary::clock::now_ms()\n    }\n    #[cfg(not(worker_decisions_hia))]\n    {\n        now_ms_original()\n    }\n}"),
 (b"#[cfg(any(not(any(worker_decisions_hia, worker_clock_hia)), test))]\npub(crate) fn now_ms_original() -> u128 {",
  b"#[cfg(any(not(worker_decisions_hia), test))]\npub(crate) fn now_ms_original() -> u128 {"),
 (b"    let forbidden =\n        trnm_worker_task_state_boundary::shell_program::is_forbidden(program.as_bytes())?;",
  b"    let forbidden = trnm_worker_task_state_boundary::shell_program::is_forbidden(program.as_bytes())?;"),
)
def need(value,message):
 if not value:raise ValueError(message)
def identity(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def blob(raw):return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def frame(s):return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def current_file(path):
 p=Path(path);s=p.lstat();need(p.resolve()==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1,"independent source for exact historical reader")
 raw=p.read_bytes();need(frame(p.lstat())==frame(s),"source changed while read");return raw,stat.S_IMODE(s.st_mode)
def recover_main(raw):
 need(identity(raw)==CURRENT and blob(raw)=="4767f38791b02ebb2ae677e77880a65321a2f976","exact published current clock main required")
 recovered=raw
 for current,parent in SPANS:
  need(recovered.count(current)==1,"unique fixed clock-source inverse span")
  recovered=recovered.replace(current,parent,1)
 need(identity(recovered)==PARENT and blob(recovered)=="29e4f88f6f7ed56058ce8b4d1d802886e537620c","exact complete 425d main inverse")
 restored=recovered
 for current,parent in reversed(SPANS):
  need(restored.count(parent)==1,"unique fixed clock-source forward span")
  restored=restored.replace(parent,current,1)
 need(restored==raw,"complete published clock-source roundtrip")
 return recovered

JOURNAL_CURRENT={"bytes":55846,"sha256":"70d4d00f92f3fed579a5a98a0d1ca9042eae0649088a98415c07c75f77366cc1"}
JOURNAL_PARENT={"bytes":42158,"sha256":"d21b7835b49726447edbe40295663e40a314fb52ad967ad3f90b1fdf52814c15"}
JOURNAL_READERS=(
 (journal.retained,{"bytes":5548,"sha256":"ad1c489432e54c57377ec08892dc1952bda929bc211122512e3d01c3af84d24f"}),
 (journal,{"bytes":18231,"sha256":"08c06b056e3ac6072818b597641ba23356535a1b250c1c9abdad0a4cd2c95719"}),
 (capacity,{"bytes":4049,"sha256":"8fab3f5c879146258fe812d244ba51f7f9fd305c6b5b910042aec62010c10901"}),
 (extent,{"bytes":4461,"sha256":"7975483389771302965b2be89c08e34e7b2ae13b7ff80166aa4e0fcbaeb21782"}),
 (joint,{"bytes":5604,"sha256":"4fe416395e84a66b86f405bcb24fbcbcbc652a11de18d5957f0a66cd7148c815"}),
)
def journal_roundtrip(name,before,after,marker,seams):
 need(before.count(marker)==1,"unique complete retained journal test tail")
 at=before.index(marker);current=before[:at];operations=[(at,before[at:])]
 for seam,count in seams:
  need(current.count(seam)==count,"original journal inverse seam multiplicity")
  for unused in range(count):
   at=current.index(seam);operations.append((at,seam));current=current[:at]+current[at+len(seam):]
 need(current==after,"complete original journal inverse differs")
 restored=after
 for at,removed in reversed(operations):
  need(0<=at<=len(restored),"journal forward insertion extent");restored=restored[:at]+removed+restored[at:]
 need(restored==before,"complete original journal forward roundtrip")
 return {"layer":name,"current":identity(before),"retained":identity(after),"inverse":[{"offset":at,"removed_hex":removed.hex()} for at,removed in operations],"complete_inverse_and_forward_equal":True}
def recover_journal(raw):
 need(identity(raw)==JOURNAL_CURRENT==joint.CANDIDATE,"exact published current journal required")
 blank=joint._recover(raw,joint.BLANK);line=joint._recover(blank,joint.LINE_BREAK)
 need(line==joint.recover_previous_worker_journal(raw),"complete original v6 inverse")
 byte_extent=extent.recover_previous_worker_journal(line);parent=capacity.recover_previous_worker_journal(byte_extent)
 need(identity(parent)==JOURNAL_PARENT==journal.CANDIDATE,"complete original v3 journal required")
 layers=[
  journal_roundtrip("blank-record",raw,blank,joint.BLANK["test_marker"],joint.BLANK["seams"]),
  journal_roundtrip("append-line-break",blank,line,joint.LINE_BREAK["test_marker"],joint.LINE_BREAK["seams"]),
  journal_roundtrip("byte-extent",line,byte_extent,extent.TEST_MARKER,extent.SEAMS),
  journal_roundtrip("record-capacity",byte_extent,parent,capacity.TEST_MARKER,((capacity.CFG,1),(capacity.SELECTED,1))),
 ]
 return parent,layers

def current_sources(root,original):
 root=Path(root);need(root.is_absolute() and root.resolve()==root,"canonical producer source root")
 raw,mode=current_file(root/MAIN);parent=recover_main(raw)
 need(mode==0o644 and Path(shell.__file__).resolve()==root/READER,"original source reader location")
 reader,reader_mode=current_file(root/READER);need(identity(reader)==READER_PIN and reader_mode==0o644,"unchanged retained source reader")
 need(shell.ROWS[MAIN][0]==(PARENT["bytes"],PARENT["sha256"]),"retained reader original main authority")
 observed={}
 for module,pin in JOURNAL_READERS:
  name=module.READER_PATH;need(Path(module.__file__).resolve()==root/name,"original journal reader location")
  body,reader_mode=current_file(root/name);need(identity(body)==pin and reader_mode==0o644,"unchanged original journal reader")
  observed[name]={**identity(body),"mode":reader_mode}
 journal_raw,journal_mode=current_file(root/journal.JOURNAL_PATH);need(journal_mode==0o644,"published journal mode")
 journal_parent,journal_layers=recover_journal(journal_raw)
 current_journal_binding=joint.original_journal_binding(root)
 need(current_journal_binding["input"]=={"path":journal.JOURNAL_PATH,**JOURNAL_CURRENT} and current_journal_binding["complete_new_to_previous_to_original_source_inverses"] is True,"actual original current journal binding")
 base_read=shell.read_regular;base_journal=journal.read_exact_source;main_reads=[];journal_reads=[]
 def historical_read(path):
  path=Path(path);before=path.lstat();body=base_read(path);need(frame(before)==frame(path.lstat()),"original reader source interval changed")
  if path.is_relative_to(root):
   name=path.relative_to(root).as_posix();pin={**identity(body),"mode":stat.S_IMODE(before.st_mode)}
   need(name not in observed or observed[name]==pin,"historical reader current input changed");observed[name]=pin
  if path==root/MAIN:
   need(body==raw,"published current main changed");recovered=recover_main(body);need(recovered==parent,"exact historical main differs");main_reads.append(identity(body));return recovered
  return body
 def historical_journal_read(path):
  path=Path(path);before=path.lstat();body=base_journal(path);need(frame(before)==frame(path.lstat()),"original journal reader source interval changed")
  if path.is_relative_to(root):
   name=path.relative_to(root).as_posix();pin={**identity(body),"mode":stat.S_IMODE(before.st_mode)}
   need(name not in observed or observed[name]==pin,"journal reader current input changed");observed[name]=pin
  if path==root/journal.JOURNAL_PATH:
   need(body==journal_raw,"published current journal changed");previous,layers=recover_journal(body);need(previous==journal_parent and layers==journal_layers,"exact historical journal differs");journal_reads.append(identity(body));return previous
  return body
 shell.read_regular=historical_read;journal.read_exact_source=historical_journal_read
 try:retained=original.source_map()
 finally:shell.read_regular=base_read;journal.read_exact_source=base_journal
 need(len(main_reads)>=2 and retained[MAIN]==CURRENT,"current map must bind physical main, not its historical inverse")
 need(len(journal_reads)>=2 and retained[journal.JOURNAL_PATH]==JOURNAL_CURRENT,"current map must bind physical journal, not its historical inverse")
 for name,pin in observed.items():
  body,physical_mode=current_file(root/name);need({**identity(body),"mode":physical_mode}==pin,"original reader physical input changed")
  physical={k:pin[k] for k in ("bytes","sha256")}
  need(name not in retained or retained[name]==physical,"current and historical reader source domains disagree")
  retained[name]=physical
 need(current_file(root/MAIN)==(raw,mode),"current main interval changed")
 proof={"schema":"trnm.worker-current-source-history-reader.v2","published_current_commit":"57c29b66ab14d73fd86d348751b66be158fc6e8b","retained_parent_commit":"425d08281c21271f076ff2086a20b7f7161bc0b5","current_main":CURRENT,"retained_main":PARENT,"current_blob":"4767f38791b02ebb2ae677e77880a65321a2f976","retained_blob":"29e4f88f6f7ed56058ce8b4d1d802886e537620c","fixed_reader":{"path":READER,**READER_PIN},"inverse_spans":[{"current_hex":a.hex(),"retained_hex":b.hex()} for a,b in SPANS],"clock_cfg_sites":4,"cfg_spans":3,"format_spans":1,"complete_inverse_and_forward_equal":True,"historical_reader_invocations":len(main_reads),"physical_source_inputs":observed,"current_source_map_uses_physical_main":True,"global_Path_methods_changed":False,"original_reader_assertions_changed":False,"historical_result_is_current_qualification":False}
 proof["journal_history"]={"current":JOURNAL_CURRENT,"retained":JOURNAL_PARENT,"original_current_binding":current_journal_binding,"original_reader_layers":journal_layers,"historical_reader_invocations":len(journal_reads),"current_source_map_uses_physical_journal":True,"original_v2_through_v6_readers_unchanged":True}
 return dict(sorted(retained.items())),proof
