#[path = "build_profile_native.rs"]
mod profile;
#[path = "build_schedule_native.rs"]
mod schedule;

#[path = "build_profile_aarch64_native.rs"]
mod profile_aarch64;

fn main() {
    schedule::run();
    profile::run();
    profile_aarch64::run();
}
