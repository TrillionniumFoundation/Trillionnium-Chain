"""Separate experimental LLVM lowering, not a HIA/Core compiler."""
import re
from reference import verify

TARGETS={"x64":"x86_64-unknown-linux-gnu","aarch64":"aarch64-unknown-linux-gnu"}
SYMBOL=re.compile(r"[a-z][a-z0-9_]{0,31}\Z")
STATUS={"OK":0,"READ_BOUNDS":1,"WRITE_BOUNDS":2,"ALIAS":3}

def emit_function(symbol,document):
    """Reverify the closed experimental document before any emission.

    Private caller obligations: live distinct source/destination byte arrays with
    their actual extents, and a distinct aligned result scalar; logical ID tokens
    represent the already distinct immutable reference views.
    """
    if type(symbol) is not str or not SYMBOL.fullmatch(symbol):
        raise ValueError("EXPERIMENTAL_SYMBOL")
    verified,returned=verify(document)
    operations=[dict(op) for op in verified]
    vals={"scalar":"%scalar","delta":"%delta"}
    def offset(op):
        v=op["offset"]
        return str(v) if type(v) is int else "%"+v
    n=0
    def temp():
        nonlocal n
        name="%t"+str(n);n+=1
        return name
    lines=[
      "define i32 @"+symbol+"(ptr %source, i64 %source_len, ptr %destination, i64 %destination_len, i64 %source_id, i64 %destination_id, i64 %read_offset, i64 %write_offset, i64 %scalar, i64 %delta, ptr %result) {",
      "entry:",
      "  %same = icmp eq i64 %source_id, %destination_id",
    ]
    accesses=[op for op in operations if op["op"] in ("load_le64","store_le64")]
    lines.append("  br i1 %same, label %alias_refusal, label %"+("check_0" if accesses else "evaluate"))
    lines.extend(("alias_refusal:","  ret i32 3"))
    for idx,op in enumerate(accesses):
        read=op["op"]=="load_le64";ln="%source_len" if read else "%destination_len"
        off=offset(op);within,remaining,enough,ok=(temp() for _ in range(4))
        lines.extend((f"check_{idx}:",f"  {within} = icmp ule i64 {off}, {ln}",
          f"  {remaining} = sub i64 {ln}, {off}",
          f"  {enough} = icmp uge i64 {remaining}, 8",
          f"  {ok} = and i1 {within}, {enough}",
          f"  br i1 {ok}, label %"+(f"check_{idx+1}" if idx+1<len(accesses) else "evaluate")+f", label %refusal_{idx}",
          f"refusal_{idx}:",f"  ret i32 {1 if read else 2}"))
    # Every range check dominates evaluate; no pointer formation above.
    lines.append("evaluate:")
    for op in operations:
        kind=op["op"]
        if kind=="load_le64":
            ptr,value=temp(),temp()
            lines.append(f"  {ptr} = getelementptr i8, ptr %source, i64 {offset(op)}")
            lines.append(f"  {value} = load i64, ptr {ptr}, align 1")
            vals[op["out"]]=value
        elif kind=="store_le64":
            ptr=temp()
            lines.append(f"  {ptr} = getelementptr i8, ptr %destination, i64 {offset(op)}")
            lines.append(f"  store i64 {vals[op['value']]}, ptr {ptr}, align 1")
        elif kind=="add_wrap_u64":
            value=temp()
            lines.append(f"  {value} = add i64 {vals[op['left']]}, {vals[op['right']]}")
            vals[op["out"]]=value
        else:
            raise AssertionError("verified operation absent from experimental lowering")
    lines.extend((f"  store i64 {vals[returned]}, ptr %result, align 8","  ret i32 0","}"))
    return "\n".join(lines)+"\n"

def emit_module(target,programs):
    if target not in TARGETS:
        raise ValueError("EXPERIMENTAL_TARGET")
    if type(programs) is not dict or not programs:
        raise ValueError("EXPERIMENTAL_PROGRAMS")
    # Only explicitly declared little-endian targets, not guessed host dispatch.
    return 'target triple = "'+TARGETS[target]+'"\n\n'+"\n".join(emit_function(k,v) for k,v in programs.items())
