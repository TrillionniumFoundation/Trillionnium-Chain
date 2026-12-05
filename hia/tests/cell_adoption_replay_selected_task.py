"""Private join of consumed original audit results to real selected callbacks."""
from hashlib import sha256

from hia.tests import test_da_cell_resident_task_usage as selected

CASE = "cell::residency::version::selected_tests::two_nodes_consume_different_actual_bytes_after_adopt_and_defer"
BEGIN = b"fn two_nodes_consume_different_actual_bytes_after_adopt_and_defer() {"
END = b"\n#[test]"
BEGIN_TASK = b"        let byte = ready\n"
BEGIN_WRONG = b"    let calls = Cell::new(0);\n"
RETURN_BYTE = b"                    view.model().files()[0].chunks().next().unwrap()[0]\n"
END_TASK = b"        assert_eq!(byte, expected_first_byte);\n"
END_WRONG = b"    assert_eq!(calls.get(), 0);\n"
ACTUAL_CONSUMER = b"        let value = consume()?;\n"


def exact_replacements(raw, edits):
    changed = raw
    for before, after in edits:
        if changed.count(before) != 1:
            raise ValueError("Missing unique private selected-task anchor")
        changed = changed.replace(before, after)
    restored = changed
    for before, after in reversed(edits):
        if restored.count(after) != 1:
            raise ValueError("Selected-task anchor cannot be reversed")
        restored = restored.replace(after, before)
    if restored != raw:
        raise ValueError("Could not restore exact original selected-task source")
    return changed


def overlay_task(root, audit_overlay):
    from hia.tests.test_da_cell_adoption_transition import OWNER
    actual = root/selected.SELECTED
    raw = actual.read_bytes()
    if raw != (selected.ROOT/selected.SELECTED).read_bytes() or (
            selected.digest(raw) != selected.PINS[selected.SELECTED]):
        raise ValueError("Expected exact frozen original selected-task fixture")
    begin = raw.index(BEGIN)
    end = raw.index(END,begin)
    focus = raw[begin:end]
    append = lambda original,suffix: (original,original+suffix)
    prepend = lambda original,prefix: (original,prefix+original)
    focus = exact_replacements(focus,(
        prepend(selected.COLD, selected.REOPEN+b'''    println!("HIA_RAE_TASK_REOPEN {} {}",
        hex::encode(first_choice.encode()), hex::encode(second_choice.encode()));
'''),
        prepend(BEGIN_TASK,b'''        println!("HIA_RAE_TASK_BEGIN 91 {} {}",
            hex::encode(choice.encode()), hex::encode(current.commitment));
'''),
        (RETURN_BYTE,b'''                    let read_back = view.model().files()[0].chunks().next().unwrap()[0];
                    println!("HIA_RAE_TASK_CALLBACK {} {}", hex::encode(view.commitment()), read_back);
                    read_back
'''),
        append(END_TASK,b'''        println!("HIA_RAE_TASK_OK {}", byte);
'''),
        prepend(BEGIN_WRONG,b'''    println!("HIA_RAE_TASK_BEGIN 92 {} {}",
        hex::encode(second_choice.encode()), hex::encode(current.commitment));
'''),
        append(END_WRONG,b'''    println!("HIA_RAE_TASK_REFUSED {}", calls.get());
'''),
    ))
    owner = root/OWNER
    if owner.read_bytes() != audit_overlay:
        raise ValueError("Expected exact earlier native-consume overlay")
    guarded = exact_replacements(audit_overlay, (prepend(ACTUAL_CONSUMER,b'''        #[cfg(test)]
        println!("HIA_RAE_TASK_OWNER {} {}",
            hex::encode(audit.snapshot.encode()), hex::encode(commitment));
'''),))
    installed = {actual:raw[:begin]+focus+raw[end:],owner:guarded}
    for path,data in installed.items():
        path.write_bytes(data)
    return installed


def observation(result):
    active=None
    reopened=None
    scopes=[]
    for raw in result.stdout.splitlines():
        args=raw.split()
        if not args:
            continue
        tag,*fields=args
        if tag==b"HIA_RAE_TASK_REOPEN":
            if reopened is not None or len(fields)!=2 or fields[0]==fields[1]:
                raise ValueError("Expected distinct original recovered snapshot identities")
            reopened=tuple(fields)
        if tag==b"HIA_RAE_TASK_BEGIN":
            if active is not None or reopened is None or len(fields)!=3:
                raise ValueError("Missing unique exact selected task begin")
            active={"input":fields,"checks":0,"owner":False,"callback":None}
        if active is None:
            continue
        task,snapshot,wanted=active["input"]
        if tag==b"HIA_ADOPTION_REPLAY_CONSUMED":
            if (active["owner"] or len(fields)!=3 or fields[:2]!=[b"1",b"0"]):
                raise ValueError("Missing pre-transition successful native audit result")
            active["checks"]+=1
        if tag==b"HIA_RAE_TASK_OWNER":
            if active["owner"] or task!=b"91" or fields!=[snapshot,wanted] or active["checks"]<1:
                raise ValueError("Actual SQLite selection did not match recovered inputs")
            active["owner"]=True
        if tag==b"HIA_RAE_TASK_CALLBACK":
            if (not active["owner"] or active["callback"] is not None or len(fields)!=2
                    or fields[0]!=wanted):
                raise ValueError("Actual held consumer did not follow matching owner")
            active["callback"]=int(fields[1])
        if tag==b"HIA_RAE_TASK_OK":
            if (active["callback"] is None or fields!=[str(active["callback"]).encode()]
                    or active["checks"]!=2 or snapshot not in reopened):
                raise ValueError("Exact selected callback/replayed-row count changed")
            scopes.append((task,snapshot,wanted,active["checks"],active["callback"]))
            active=None
        if tag==b"HIA_RAE_TASK_REFUSED":
            if task!=b"92" or active["owner"] or active["callback"] is not None or fields!=[b"0"] or active["checks"]!=2:
                raise ValueError("Wrong-version task was not refused before consumption")
            scopes.append((task,snapshot,wanted,active["checks"],None))
            active=None
    if (active is not None or reopened is None or len(scopes)!=3
            or [(task,n,byte) for task,_,_,n,byte in scopes]!=[(b"91",2,81),(b"91",2,21),(b"92",2,None)]
            or [x[1] for x in scopes]!=[reopened[0],reopened[1],reopened[1]]
            or scopes[0][2]!=scopes[2][2] or scopes[0][2]==scopes[1][2]):
        raise ValueError("Cold Adopt/Defer/negative phase binding differs")
    return {"selected_native_audit_counts":[row[3] for row in scopes],
            "actual_frozen_callback_first_bytes":[81,21],"wrong_version_callback_calls":0,
            "native_selected_scope_stdout_sha256":sha256(result.stdout).hexdigest()}
