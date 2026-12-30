"""Finite split-frame HIA derivation from the exact retained directory program."""
from __future__ import annotations
import hashlib, re
ORIGINAL_SHA256="3018cf12a716702f43ae4188c26f77666af1d4bd8e33c2274700b77ea924f67a"
HEADER=64
WINDOW=1048576
MARKER=1413760817

def retained_split(original):
    if hashlib.sha256(original).hexdigest()!=ORIGINAL_SHA256:raise ValueError("fixed original HIA bytes required")
    text=original.decode();lines=text.splitlines(keepends=True)
    names=set(re.findall(r"\b(\w+):readbuf",text));changes=[];derived=[]
    for index,line in enumerate(lines[1:],1):
        new=line
        m=re.search(r"buffer\.len\((\w+)\)",new)
        if m and m[1] in names:
            new=new[:m.start()]+"call("+m[1]+'_h) {"function":"td_frame_len"}'+new[m.end():]
        m=re.search(r"buffer\.load\((\w+),(\w+)\)",new)
        if m and m[1] in names:
            new=new[:m.start()]+"call("+m[1]+"_h,"+m[1]+"_p,"+m[2]+') {"function":"td_frame_byte"}'+new[m.end():]
        def arguments(match):
            args=[]
            for value in match[2].split(","):
                if value.endswith(":readbuf") and value[:-8] in names:
                    name=value[:-8];args.extend((name+"_h:readbuf",name+"_p:readbuf"))
                elif value in names:args.extend((value+"_h",value+"_p"))
                elif value:args.append(value)
            return match[1]+"("+",".join(args)+")"
        new=re.sub(r"(\w+)\(([^()]*)\)",arguments,new)
        if new.startswith("fn f0("):new=new.replace("fn f0(","fn td_original(",1)
        derived.append(new)
        if new!=line:changes.append({"line":index+1,"before":line,"after":new})
    payload="".join(derived)
    check=payload.splitlines(keepends=True)
    for row in changes:
        at=row["line"]-2
        if check[at]!=row["after"]:raise ValueError("finite split inverse line differs")
        check[at]=row["before"]
    if lines[0]+"".join(check)!=text:raise ValueError("whole original HIA inverse differs")
    return payload,changes

def path_header():
    checks=[(0,4,827212878),(4,4,0),(8,8,18446744073709551615),
            (16,8,0),(24,8,0),(32,8,0),(40,8,0),(48,8,0),(56,8,0)]
    out=["fn td_path_header(h:readbuf) -> (bool) effects(read,trap) entry(entry)",
         "block entry(h:readbuf)"]
    for j,(at,width,value) in enumerate(checks):
        out += [f'  at{j}:usize = const() {{"value":{at}}}',
                f'  width{j}:usize = const() {{"value":{width}}}',
                f'  value{j}:u64 = call(h,at{j},width{j}) {{"function":"td_meta_word"}}',
                f'  want{j}:u64 = const() {{"value":{value}}}',
                f'  okay{j}:bool = compare.eq(value{j},want{j})']
        if j:out.append(f'  all{j}:bool = bool.and({("all"+str(j-1)) if j>1 else "okay0"},okay{j})')
    out+=["  ret(all8)","end"]
    return "\n".join(out)+"\n"

HELPERS=r"""
fn td_frame_len(h:readbuf) -> (usize) effects(read,trap) entry(entry)
block entry(h:readbuf)
  at:usize = const() {"value":64}
  width:usize = const() {"value":8}
  word:u64 = call(h,at,width) {"function":"td_meta_word"}
  length:usize = int.cast(word) {"mode":"wrap"}
  ret(length)
end

fn td_frame_byte(h:readbuf,p:readbuf,at:usize) -> (u8) effects(read,trap) entry(entry)
block entry(h:readbuf,p:readbuf,at:usize)
  bound:usize = const() {"value":64}
  header:bool = compare.lt(at,bound)
  branch header prefix(h,at) payload(p,at,bound)
block prefix(a:readbuf,at:usize)
  value:u8 = buffer.load(a,at)
  ret(value)
block payload(a:readbuf,at:usize,bound:usize)
  offset:usize = int.sub.wrap(at,bound)
  value:u8 = buffer.load(a,offset)
  ret(value)
end

fn td_request(o:mutbuf,stage:u64,offset:u64,length:u64,cursor:u64) -> (u32) effects(write,trap) entry(entry)
block entry(o:mutbuf,stage:u64,offset:u64,length:u64,cursor:u64)
  yes:bool = const() {"value":true}
  magic:u64 = const() {"value":1413760817}
  zero:u64 = const() {"value":0}
  result:u32 = call(o,yes,magic,stage,offset,length,cursor,zero,zero,zero,zero,zero) {"function":"nd_emit"}
  again:u32 = const() {"value":1}
  ret(again)
end

fn td_next(o:mutbuf,size:u64,cursor:u64) -> (u32) effects(write,trap) entry(entry)
block entry(o:mutbuf,size:u64,cursor:u64)
  prefix:u64 = const() {"value":65}
  total:u64 = int.sub.wrap(size,prefix)
  remaining:u64 = int.sub.wrap(total,cursor)
  maximum:u64 = const() {"value":1048576}
  large:bool = compare.gt(remaining,maximum)
  branch large request(o,cursor,maximum) request(o,cursor,remaining)
block request(o:mutbuf,cursor:u64,length:u64)
  header:u64 = const() {"value":64}
  offset:u64 = int.add.wrap(header,cursor)
  stage:u64 = const() {"value":2}
  result:u32 = call(o,stage,offset,length,cursor) {"function":"td_request"}
  ret(result)
end

fn td_open(o:mutbuf) -> (u32) effects(write,trap) entry(entry)
block entry(o:mutbuf)
  yes:bool = const() {"value":true}
  one:u64 = const() {"value":1}
  number:u64 = const() {"value":257}
  zero:u64 = const() {"value":0}
  none:u64 = const() {"value":18446744073709551615}
  flags:u64 = const() {"value":591872}
  cwd:u64 = const() {"value":18446744073709551516}
  result:u32 = call(o,yes,one,number,zero,one,none,zero,zero,zero,flags,cwd) {"function":"nd_emit"}
  ret(result)
end

fn td_scan(p:readbuf,o:mutbuf,size:u64,cursor:u64) -> (u32) effects(read,write,trap) entry(entry)
block entry(p:readbuf,o:mutbuf,size:u64,cursor:u64)
  length:usize = buffer.len(p)
  first:usize = const() {"value":0}
  jump loop(p,o,size,cursor,first,length)
block loop(p:readbuf,o:mutbuf,size:u64,cursor:u64,at:usize,length:usize)
  done:bool = compare.eq(at,length)
  branch done finish(o,size,cursor,length) byte(p,o,size,cursor,at,length)
block byte(p:readbuf,o:mutbuf,size:u64,cursor:u64,at:usize,length:usize)
  value:u8 = buffer.load(p,at)
  zero:u8 = const() {"value":0}
  nul:bool = compare.eq(value,zero)
  branch nul fail(o) next(p,o,size,cursor,at,length)
block fail(o:mutbuf)
  yes:bool = const() {"value":true}
  status:u64 = const() {"value":4294967298}
  result:u32 = call(o,yes,status) {"function":"nd_fail"}
  ret(result)
block next(p:readbuf,o:mutbuf,size:u64,cursor:u64,at:usize,length:usize)
  one:usize = const() {"value":1}
  after:usize = int.add.wrap(at,one)
  jump loop(p,o,size,cursor,after,length)
block finish(o:mutbuf,size:u64,cursor:u64,length:usize)
  used:u64 = int.cast(length) {"mode":"wrap"}
  after:u64 = int.add.wrap(cursor,used)
  prefix:u64 = const() {"value":65}
  total:u64 = int.sub.wrap(size,prefix)
  done:bool = compare.eq(after,total)
  branch done opened(o) more(o,size,after)
block opened(o:mutbuf)
  result:u32 = call(o) {"function":"td_open"}
  ret(result)
block more(o:mutbuf,size:u64,cursor:u64)
  result:u32 = call(o,size,cursor) {"function":"td_next"}
  ret(result)
end

fn f0(h:readbuf,p:readbuf,o:mutbuf,s:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(h:readbuf,p:readbuf,o:mutbuf,s:mutbuf)
  hlen:usize = buffer.len(h)
  exact:usize = const() {"value":96}
  good:bool = compare.eq(hlen,exact)
  branch good capacity(h,p,o,s) invalid()
block capacity(h:readbuf,p:readbuf,o:mutbuf,s:mutbuf)
  olen:usize = buffer.len(o)
  bound:usize = const() {"value":80}
  enough:bool = compare.ge(olen,bound)
  branch enough state(h,p,o,s) short()
block state(h:readbuf,p:readbuf,o:mutbuf,s:mutbuf)
  width:usize = const() {"value":8}
  size_at:usize = const() {"value":64}
  stage_at:usize = const() {"value":72}
  cursor_at:usize = const() {"value":80}
  offset_at:usize = const() {"value":88}
  size:u64 = call(h,size_at,width) {"function":"td_meta_word"}
  stage:u64 = call(h,stage_at,width) {"function":"td_meta_word"}
  cursor:u64 = call(h,cursor_at,width) {"function":"td_meta_word"}
  offset:u64 = call(h,offset_at,width) {"function":"td_meta_word"}
  zero:u64 = const() {"value":0}
  start:bool = compare.eq(stage,zero)
  branch start initial(h,p,o,s,size,cursor,offset) continuing(h,p,o,size,stage,cursor,offset)
block initial(h:readbuf,p:readbuf,o:mutbuf,s:mutbuf,size:u64,cursor:u64,offset:u64)
  zero:u64 = const() {"value":0}
  header:u64 = const() {"value":64}
  good_cursor:bool = compare.eq(cursor,zero)
  good_offset:bool = compare.eq(offset,header)
  good:bool = bool.and(good_cursor,good_offset)
  branch good initial_size(h,p,o,s,size) invalid()
block initial_size(h:readbuf,p:readbuf,o:mutbuf,s:mutbuf,size:u64)
  header:u64 = const() {"value":64}
  tiny:bool = compare.lt(size,header)
  branch tiny initial_span(h,p,o,s,size) payload_size(h,p,o,s,size,header)
block initial_span(h:readbuf,p:readbuf,o:mutbuf,s:mutbuf,size:u64)
  zero:u64 = const() {"value":0}
  jump initial_window(h,p,o,s,size,zero)
block payload_size(h:readbuf,p:readbuf,o:mutbuf,s:mutbuf,size:u64,header:u64)
  length:u64 = int.sub.wrap(size,header)
  maximum:u64 = const() {"value":1048576}
  large:bool = compare.gt(length,maximum)
  branch large initial_window(h,p,o,s,size,maximum) initial_window(h,p,o,s,size,length)
block initial_window(h:readbuf,p:readbuf,o:mutbuf,s:mutbuf,size:u64,want:u64)
  length:usize = buffer.len(p)
  actual:u64 = int.cast(length) {"mode":"wrap"}
  good:bool = compare.eq(actual,want)
  branch good select(h,p,o,s,size) invalid()
block select(h:readbuf,p:readbuf,o:mutbuf,s:mutbuf,size:u64)
  at:usize = const() {"value":4}
  width:usize = const() {"value":4}
  phase:u64 = call(h,at,width) {"function":"td_meta_word"}
  zero:u64 = const() {"value":0}
  path:bool = compare.eq(phase,zero)
  maximum:u64 = const() {"value":1048640}
  large:bool = compare.gt(size,maximum)
  stream:bool = bool.and(path,large)
  branch stream start_path(h,o,size) original(h,p,o,s)
block original(h:readbuf,p:readbuf,o:mutbuf,s:mutbuf)
  result:u32 = call(h,p,o,s) {"function":"td_original"}
  ret(result)
block start_path(h:readbuf,o:mutbuf,size:u64)
  good:bool = call(h) {"function":"td_path_header"}
  branch good last(o,size) invalid()
block last(o:mutbuf,size:u64)
  one:u64 = const() {"value":1}
  zero:u64 = const() {"value":0}
  offset:u64 = int.sub.wrap(size,one)
  result:u32 = call(o,one,offset,one,zero) {"function":"td_request"}
  ret(result)
block continuing(h:readbuf,p:readbuf,o:mutbuf,size:u64,stage:u64,cursor:u64,offset:u64)
  good_header:bool = call(h) {"function":"td_path_header"}
  maximum:u64 = const() {"value":1048640}
  long_path:bool = compare.gt(size,maximum)
  good:bool = bool.and(good_header,long_path)
  branch good continuing_stage(h,p,o,size,stage,cursor,offset) invalid()
block continuing_stage(h:readbuf,p:readbuf,o:mutbuf,size:u64,stage:u64,cursor:u64,offset:u64)
  one:u64 = const() {"value":1}
  last:bool = compare.eq(stage,one)
  branch last terminator(p,o,size,cursor,offset) scan_stage(p,o,size,stage,cursor,offset)
block terminator(p:readbuf,o:mutbuf,size:u64,cursor:u64,offset:u64)
  one:u64 = const() {"value":1}
  zero:u64 = const() {"value":0}
  last:u64 = int.sub.wrap(size,one)
  length:usize = buffer.len(p)
  actual:u64 = int.cast(length) {"mode":"wrap"}
  okay_len:bool = compare.eq(actual,one)
  okay_at:bool = compare.eq(offset,last)
  okay_cursor:bool = compare.eq(cursor,zero)
  both:bool = bool.and(okay_len,okay_at)
  all:bool = bool.and(both,okay_cursor)
  branch all last_byte(p,o,size) invalid()
block last_byte(p:readbuf,o:mutbuf,size:u64)
  at:usize = const() {"value":0}
  value:u8 = buffer.load(p,at)
  zero:u8 = const() {"value":0}
  terminated:bool = compare.eq(value,zero)
  branch terminated start_scan(o,size) invalid()
block start_scan(o:mutbuf,size:u64)
  cursor:u64 = const() {"value":0}
  result:u32 = call(o,size,cursor) {"function":"td_next"}
  ret(result)
block scan_stage(p:readbuf,o:mutbuf,size:u64,stage:u64,cursor:u64,offset:u64)
  two:u64 = const() {"value":2}
  okay_stage:bool = compare.eq(stage,two)
  prefix:u64 = const() {"value":65}
  total:u64 = int.sub.wrap(size,prefix)
  remaining:bool = compare.lt(cursor,total)
  okay:bool = bool.and(okay_stage,remaining)
  branch okay scan_position(p,o,size,cursor,offset,total) invalid()
block scan_position(p:readbuf,o:mutbuf,size:u64,cursor:u64,offset:u64,total:u64)
  header:u64 = const() {"value":64}
  want:u64 = int.add.wrap(header,cursor)
  okay:bool = compare.eq(offset,want)
  branch okay scan_length(p,o,size,cursor,total) invalid()
block scan_length(p:readbuf,o:mutbuf,size:u64,cursor:u64,total:u64)
  left:u64 = int.sub.wrap(total,cursor)
  maximum:u64 = const() {"value":1048576}
  large:bool = compare.gt(left,maximum)
  branch large scan_window(p,o,size,cursor,maximum) scan_window(p,o,size,cursor,left)
block scan_window(p:readbuf,o:mutbuf,size:u64,cursor:u64,want:u64)
  length:usize = buffer.len(p)
  actual:u64 = int.cast(length) {"mode":"wrap"}
  okay:bool = compare.eq(actual,want)
  branch okay scanning(p,o,size,cursor) invalid()
block scanning(p:readbuf,o:mutbuf,size:u64,cursor:u64)
  result:u32 = call(p,o,size,cursor) {"function":"td_scan"}
  ret(result)
block invalid()
  bad:u32 = const() {"value":4294967295}
  ret(bad)
block short()
  small:u32 = const() {"value":4294967294}
  ret(small)
end
"""


def unique_helper_ssa(source):
    """Rename only block-local values; function names, labels and operations stay fixed."""
    lines=source.splitlines(keepends=True);out=[];function_line=None;block_index=0;mapping={}
    def arguments(match):
        return "(" + ",".join(
            mapping.get(v.split(":",1)[0],v.split(":",1)[0]) + (":"+v.split(":",1)[1] if ":" in v else "")
            for v in match[1].split(",") if v) + ")"
    for index,line in enumerate(lines):
        if line.startswith("fn "):
            function_line=len(out);block_index=0;mapping={};out.append(line);continue
        if line.startswith("block "):
            end=index+1
            while end<len(lines) and not lines[end].startswith(("block ","end")):end+=1
            definitions=re.findall(r"\b(\w+):(?:readbuf|mutbuf|usize|u64|u32|u8|bool)",line)
            for body in lines[index+1:end]:
                found=re.match(r"  (\w+):\w+\s*=",body)
                if found:definitions.append(found[1])
            if len(definitions)!=len(set(definitions)):raise ValueError("helper value repeated in one block")
            mapping={name:f"tdb{block_index}_{name}" for name in definitions}
            transformed=re.sub(r"\(([^()]*)\)",arguments,line)
            if block_index==0:
                original_fn=out[function_line]
                at=original_fn.index("(");stop=original_fn.index(")",at)
                params=re.sub(r"\(([^()]*)\)",arguments,original_fn[at:stop+1])
                out[function_line]=original_fn[:at]+params+original_fn[stop+1:]
            out.append(transformed);block_index+=1;continue
        if line.startswith("  "):
            code,separator,attributes=line.partition(" {")
            code=re.sub(r"^  (\w+)(:)",lambda m:"  "+mapping.get(m[1],m[1])+m[2],code)
            code=re.sub(r"^  branch (\w+) ",lambda m:"  branch "+mapping.get(m[1],m[1])+" ",code)
            code=re.sub(r"\(([^()]*)\)",arguments,code)
            out.append(code+separator+attributes);continue
        out.append(line)
    return "".join(out)

def generate(original):
    split,changes=retained_split(original)
    text=original.decode()
    at=text.index("fn nd_read_word(");end=text.index("\nend",at)+4
    raw_reader=text[at:end].replace("fn nd_read_word(","fn td_meta_word(",1)
    result=("hia-asm.v1 hepta.hia.program.v8 trnm_worker_task_directory_segmented_aarch64_v1\n"
            +split+"\n"+raw_reader+"\n\n"+path_header()+"\n"+unique_helper_ssa(HELPERS))
    if result.count("fn f0(")!=1 or "buffer.len(i)" in split:raise ValueError("incomplete split derivation")
    return result.encode(),{"original_sha256":ORIGINAL_SHA256,"original_function_count":text.count("\nfn "),
          "changes":changes,"original_byte_inverse":True,"canonical_stat_bytes":144,
          "native_stat_bytes":128,"header_bytes":64,"payload_maximum":1048576,
          "header_metadata_bytes":96,"path_window_maximum":1048576,"path_total_bounded":False}
