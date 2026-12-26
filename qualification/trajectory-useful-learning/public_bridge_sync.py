"""Apply causal ordering ONLY to the two isolated Rust test fixtures."""
import argparse
import subprocess
from pathlib import Path

from public_bridge_candidate import once
import public_bridge_chain as chain
from public_bridge_trace import inside, instrument


def synchronize(folder):
    peer = folder / chain.CELL / "bep52_storage" / "peer"
    path = peer / "tests.rs"
    text = path.read_text()
    start = text.index("fn start_seed(")
    signature = text[start:text.index(" {\n",start)+2]
    extension = signature.replace("fn start_seed(", "fn start_seed_after(").replace(
        "    limits: CellBep52PeerLimitsV1,",
        "    limits: CellBep52PeerLimitsV1,\n    release: Option<mpsc::Receiver<()>>,")
    text = once(text, signature, signature + """
    start_seed_after(path, binding, limits, None)
}

""" + extension)
    marker = "let mut session = CellBep52PeerSessionV1::new([91; 32], limits)?;"
    text = inside(text, "start_seed_after", marker, """if let Some(release) = release {
            require(
                release.recv_timeout(limits.deadline.saturating_duration_since(Instant::now())).is_ok(),
                "missing partial-frame prerequisite",
            )?;
        }
        """ + marker)
    path.write_text(text)

    path = peer / "tests/window/parallel_controls.rs"
    text = path.read_text()
    partial = "parallel_partial_body_peer_times_out_without_losing_other_verified_chunks"
    cancel = "parallel_midflight_cancellation_stays_latched_after_the_flag_is_cleared"
    marker = "let (bad, bad_worker) = scripted_peer(&f, reservation, |"
    text = inside(text, partial, marker, """let (partial_tx, partial_rx) = mpsc::channel();
    let (bad, bad_worker) = scripted_peer(&f, reservation, move |""")
    marker = "session.write_all(stream, &reply[..10], deadline)?;"
    text = inside(text, partial, marker, marker + """
        require(partial_tx.send(()).is_ok(), "seed dropped before partial frame")?;""")
    text = inside(text, partial, "start_seed(&f.cache, &f.binding, reservation)",
                  "start_seed_after(&f.cache, &f.binding, reservation, Some(partial_rx))")
    text = inside(text, cancel, "for _ in 0..2 {", """let (left_tx, left_rx) = mpsc::channel();
    let (right_tx, right_rx) = mpsc::channel();
    for (arrived, other) in [(left_tx, right_rx), (right_tx, left_rx)] {""")
    marker = "if request(stream, server).is_ok() {"
    text = inside(text, cancel, marker, marker + """
                require(arrived.send(()).is_ok(), "other script dropped")?;
                require(
                    other.recv_timeout(server.deadline().saturating_duration_since(Instant::now())).is_ok(),
                    "both requests must arrive before cancellation",
                )?;""")
    marker = "assert!(triggered.load(Ordering::SeqCst) > 0);"
    text = inside(text, cancel, marker, marker + "\n    assert_eq!(triggered.load(Ordering::SeqCst), 2);")
    path.write_text(text)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("main","bridge","hepta","output"):
        parser.add_argument(arg,type=lambda s:Path(s).resolve())
    parser.add_argument("--trace", action="store_true")
    args = parser.parse_args()
    source,info = chain.build(args.main,args.bridge,args.hepta)
    chain.materialize(args.output,{"qualified":source["qualified"]})
    if args.trace:
        instrument(args.output/"qualified")
    synchronize(args.output/"qualified")
    if not args.trace:
        directory = args.output / "qualified" / chain.CELL / "bep52_storage" / "peer"
        subprocess.run(["rustfmt","--edition","2021","--config","skip_children=true",
                        directory/"tests.rs",directory/"tests/window/parallel_controls.rs"],check=True)
    print(info["candidate_source"])
