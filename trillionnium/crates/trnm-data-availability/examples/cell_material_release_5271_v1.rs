//! Fixed current CPU base/LoRA material profile over the ordinary Cell APIs.
#[cfg(target_os = "linux")]
#[path = "cell_material_release_5271_v1/driver.rs"]
mod driver;

#[cfg(target_os = "linux")]
fn main() -> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    driver::main()
}

#[cfg(not(target_os = "linux"))]
fn main() -> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    Err("this bounded material profile requires Linux".into())
}
