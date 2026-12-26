// Test-only observer in a disposable build. The parent requires both the
// marker and status. This module is never installed in a source checkout.
fn observe_cell_exit(stage: &'static str) {
    use std::io::Write;
    use std::sync::atomic::{AtomicUsize, Ordering};
    static TICK: AtomicUsize = AtomicUsize::new(0);
    let Some(cut) = std::env::args().nth(3) else {
        return;
    };
    if std::env::args().nth(1).as_deref() != Some("attempt") {
        return;
    }
    let index = TICK.fetch_add(1, Ordering::Relaxed) + 1;
    eprintln!("observed {index} {stage}");
    if cut.parse::<usize>().unwrap() == index {
        std::io::stderr().flush().unwrap();
        std::process::exit(91);
    }
}
