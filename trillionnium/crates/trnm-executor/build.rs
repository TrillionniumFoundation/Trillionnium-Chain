#[path = "build_profile_native.rs"]
mod profile;
#[path = "build_schedule_native.rs"]
mod schedule;

#[path = "build_schedule_aarch64_native.rs"]
mod schedule_aarch64;

#[path = "build_profile_aarch64_native.rs"]
mod profile_aarch64;

fn main() {
    schedule::run();
    schedule_aarch64::run();
    profile::run();
    profile_aarch64::run();
}
