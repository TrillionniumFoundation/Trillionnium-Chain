#[cfg(target_os = "linux")]
#[path = "real_model_release/driver.rs"]
mod driver;

#[cfg(target_os = "linux")]
fn main() -> Result<(), Box<dyn std::error::Error>> {
    driver::main()
}

#[cfg(not(target_os = "linux"))]
fn main() -> Result<(), Box<dyn std::error::Error>> {
    Err("real_model_release: this controlled research example requires Linux".into())
}
