"""Observe local test-only socket transitions without modifying requests or deadlines."""
import argparse
from pathlib import Path

from public_bridge_candidate import HERE, once
import public_bridge_chain as chain


def hook(address, role, state="session"):
    args = "0, 0" if state is None else f"{state}.usage().received_bytes, {state}.usage().sent_bytes"
    return f'#[cfg(test)] crate::cell::bridge_trace::note({address}, "{role}", {args});\n'


def inside(text, name, left, right):
    first = text.index("fn " + name + "(")
    last = text.index("\n}",first)
    return text[:first]+once(text[first:last],left,right)+text[last:]


def instrument(folder):
    base = folder / chain.CELL
    root = base.with_suffix(".rs")
    root.write_text(root.read_text()+'\n#[cfg(test)]\npub(crate) mod bridge_trace;\n')
    (base/"bridge_trace.rs").write_bytes((HERE/"public_bridge_trace.rs").read_bytes())
    peer = base/"bep52_storage"/"peer"
    p = peer/"parallel/setup.rs"
    s = p.read_text()
    for line, address, event in (
        ("match PendingPeer::start(binding,", "*address", "connect"),
        ("active.push(pending.remove(position)", "peer.address", "ready"),
        ("session.record_peer_refusal(peer.address,", "peer.address", "setup_failure")):
        s = once(s,line,hook(address,event)+line)
    p.write_text(s)
    p = peer/"parallel.rs"
    s = p.read_text()
    for line, address, event in (
        ("self.chunk.as_mut().unwrap().mark_issued", "self.address", "issued"),
        ("let was_choked = self.state.choked;", "self.address", "full_frame"),
        ("let staged = already_staged +", "peer.address", "assign"),
        ("store.put_chunk_with_deadline(", "peer.address", "store_start"),
        ("missing.remove(&chunk.digest);", "peer.address", "stored"),
        ("session.record_peer_refusal(peer.address,", "peer.address", "active_failure")):
        s = once(s,line,hook(address,event)+line)
    p.write_text(s)
    p = peer/"tests/window.rs"
    s = p.read_text()
    line = "let worker = thread::spawn(move || {"
    s = inside(s,"scripted_peer_with_admission<F>",line,
               "let slot = crate::cell::bridge_trace::register(address);\n"+line)
    line = "stream.set_nodelay(true)?;"
    s = inside(s,"scripted_peer_with_admission<F>",line,
               hook("address","accepted",None)+"crate::cell::bridge_trace::perturb(slot);\n"+line)
    for line,event in (("receive_handshake(","before_handshake"),
                       ("let count = binding.manifest()", "metadata"),
                       ("script(&mut stream,","serving")):
        s=inside(s,"scripted_peer_with_admission<F>",line,hook("address",event)+line)
    p.write_text(s)
    p=peer/"tests/window/parallel_controls.rs"
    s=p.read_text()
    partial="parallel_partial_body_peer_times_out_without_losing_other_verified_chunks"
    cancel="parallel_midflight_cancellation_stays_latched_after_the_flag_is_cleared"
    for name in (partial,cancel):
        line="let f = fixture("
        s=inside(s,name,line,"let _record = crate::cell::bridge_trace::Recorder;\n"+line)
    for line,event in (("let reply = piece(", "first_request"),
                       ("thread::sleep(Duration::from_millis(250));","partial_sent")):
        s=inside(s,partial,line,hook("stream.local_addr()?","server_"+event)+line)
    line="bad_worker.join().unwrap().unwrap();"
    s=inside(s,partial,line,hook("bad","client_return")+line)
    line="triggered.fetch_add(1, Ordering::SeqCst);"
    s=inside(s,cancel,line,hook("stream.local_addr()?","server_cancels","server")+line)
    line="for worker in workers {"
    s=inside(s,cancel,line,hook("peers[0]","client_return")+line)
    p.write_text(s)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("main","bridge","hepta","output"):
        parser.add_argument(arg,type=lambda s:Path(s).resolve())
    args=parser.parse_args()
    source,info=chain.build(args.main,args.bridge,args.hepta)
    chain.materialize(args.output,{"qualified":source["qualified"]})
    instrument(args.output/"qualified")
    print(info["candidate_source"])
