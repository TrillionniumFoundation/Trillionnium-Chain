#[path = "build_profile_native.rs"]
mod profile;
#[path = "build_schedule_native.rs"]
mod schedule;

fn main() {
    schedule::run();
    profile::run();
}
