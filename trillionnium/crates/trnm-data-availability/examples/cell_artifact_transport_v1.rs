#[cfg(target_os = "linux")]
#[path = "cell_artifact_transport_v1/driver.rs"]
mod driver;

#[cfg(target_os = "linux")]
fn main() -> std::process::ExitCode {
    driver::main()
}

#[cfg(not(target_os = "linux"))]
fn main() -> std::process::ExitCode {
    eprintln!("cell_artifact_transport_v1: this controlled example requires Linux");
    std::process::ExitCode::FAILURE
}
