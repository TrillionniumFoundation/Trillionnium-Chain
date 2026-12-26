"""Test-only substage observations for an existing bounded local discovery test."""
from pathlib import Path
import argparse

from public_bridge_candidate import once
import public_bridge_chain as chain


def instrument(directory):
    path = directory / chain.CELL / "discovery/directory.rs"
    original = path.read_text()
    start = original.index("pub(super) fn records(")
    end = original.index("            Ok(records)",start)
    body = original[start:end]
    head = body.index('"directory_clock_cas"')
    rows = body.index('"directory_readback_rows"')
    section = body[head:rows]
    for label, expression in (
        ("check_schema","validate_schema(&tx)"),
        ("check_metadata","metadata(&tx, self.context)"),
        ("check_identity","self.identity()"),
        ("check_sql_limit","wait.before_sql(&tx)"),
        ("pre_read_limit","wait.before_sql(db)"),
        ("read_limit","wait.before_sql(&readback)"),
        ("read_schema","validate_schema(&readback)"),
        ("read_metadata","metadata(&readback, self.context)"),
    ):
        if label == "check_identity":
            if section.count(expression) != 2:
                raise ValueError("identity sites changed")
            section = section.replace(expression,
                'cell_discovery_timing!("lookup_check_identity", deadline, self.identity())',1)
            marker = "            self.identity()?;"
            section = once(section,marker,
                '            cell_discovery_timing!("lookup_pre_read_identity", deadline, self.identity())?;')
        else:
            section = once(section,expression,
                f'cell_discovery_timing!("lookup_{label}", deadline, {expression})')
    path.write_text(original[:start]+body[:head]+section+body[rows:]+original[end:])


def controlled(directory):
    discovery = directory / chain.CELL / "discovery"
    path = discovery / "timing_probe.rs"
    path.write_text(path.read_text() + """
// Test-only scheduling intervention. Only the first lookup of the third server.
pub(super) fn lookup_pause(deadline: Instant) {
    let selected = ACTIVE.with(|slot| {
        slot.borrow().as_ref().is_some_and(|r| {
            r.role == "server" && r.service == Some(2) && r.ordinal == 2 && r.kind == Some(1)
        })
    });
    if selected {
        let millis = match std::env::var("TRNM_TEST_LOOKUP_HOLD").as_deref() {
            Ok("150") => 150,
            Ok("225") => 225,
            _ => 0,
        };
        mark("pause_start", Some(deadline), millis);
        std::thread::sleep(std::time::Duration::from_millis(millis));
        mark("pause_end", Some(deadline), millis);
    }
}
""")
    path = discovery / "directory.rs"
    marker = 'cell_discovery_timing!("lookup_check_schema"'
    path.write_text(once(path.read_text(), marker, """#[cfg(all(test, unix))]
            super::timing_probe::lookup_pause(deadline);
            """ + marker))

    path = discovery / "equivocation_history_tests.rs"
    text = once(path.read_text(), "struct SilentTrap {", """struct SilentTrap {
    label: &'static str,""")
    text = once(text, """let trap = Self {
            address,
            shutdown,
            accepted,""", """let trap = Self {
            label: "unused",
            address,
            shutdown,
            accepted,""")
    marker = """impl Drop for SilentTrap {
    fn drop(&mut self) {
        self.shutdown.store(true, Ordering::Relaxed);
        if let Some(handle) = self.handle.take() {
            let _ = handle.join();
        }"""
    text = once(text, marker, marker + """
        eprintln!("test_dials label={} count={}", self.label, self.accepted.load(Ordering::Relaxed));""")
    head = text.index("fn tcp_higher_sequence_cannot_hide_observed_earlier_sequence_equivocation(")
    tail = text.index("let endpoints =", head)
    first = text[head:tail]
    for name in ("a", "c", "b"):
        first = once(first, f"let {name} = SilentTrap::start(setup_deadline);",
                     f'let mut {name} = SilentTrap::start(setup_deadline);\n    {name}.label = "{name}";')
    path.write_text(text[:head] + first + text[tail:])

    # Preserve the same read return path and accounting, with observation only.
    path = discovery / "pq/auth.rs"
    text = path.read_text()
    head = text.index("fn exchange(")
    tail = text.index("struct ReceivedResponse", head)
    first = text[head:tail]
    marker = "    let deadline = transport.overall.min(Instant::now() + transport.timeout);"
    first = once(first, marker, marker + """
    #[cfg(test)]
    let started = Instant::now();""")
    marker = """    read_response(
        &mut stream,
        &mut header,
        deadline,
        transport.responses,
        observation,
    )?;"""
    first = once(first, marker, """    #[cfg(test)]
    let after_write = Instant::now();
    let head_result = """ + marker.strip()[:-2] + """;
    #[cfg(test)]
    {
        let finished = Instant::now();
        eprintln!("test_budget ordinal={} overall_left_ns={} request_ns={} sent_ns={} finished_ns={} received={}",
            observation.connection_attempts,
            transport.overall.saturating_duration_since(started).as_nanos(),
            deadline.saturating_duration_since(started).as_nanos(),
            after_write.saturating_duration_since(started).as_nanos(),
            finished.saturating_duration_since(started).as_nanos(),
            observation.received_response_bytes);
    }
    head_result?;""")
    path.write_text(text[:head] + first + text[tail:])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("main","bridge","hepta","output"):
        parser.add_argument(arg,type=lambda p:Path(p).resolve())
    parser.add_argument("--controlled",action="store_true")
    args = parser.parse_args()
    source, info = chain.build(args.main,args.bridge,args.hepta)
    chain.materialize(args.output,{"qualified":source["qualified"]})
    instrument(args.output/"qualified")
    if args.controlled:
        controlled(args.output/"qualified")
    print(info["candidate_source"])
