//! Original std-only basename formatting expression, not a filesystem owner.
use std::io::{self, BufRead};
fn main() {
    for line in io::stdin().lock().lines() {
        let capture_started_at_epoch: u64 = line.unwrap().parse().unwrap();
        println!("executor-profile-summary-{capture_started_at_epoch}.txt");
    }
}
