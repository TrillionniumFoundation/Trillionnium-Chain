//! Finite ordinary TCP/CTS1 fixture. Linux-only interfaces stay cfg-isolated.
#[cfg(target_os = "linux")]
#[path = "cell_two_host_snapshot_v1/driver.rs"]
mod linux;

#[cfg(target_os = "linux")]
fn main() -> std::process::ExitCode {
    linux::main()
}

#[cfg(not(target_os = "linux"))]
fn main() -> std::process::ExitCode {
    eprintln!("{{\"event\":\"unsupported_platform\",\"required\":\"Linux\",\"native_transport_pass\":false}}");
    std::process::ExitCode::FAILURE
}
