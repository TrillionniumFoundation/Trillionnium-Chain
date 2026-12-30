//! Calls all public metrics on the complete retained executor or actual crate.
use std::io::{self, BufRead};
#[cfg(not(profile_actual))]
#[allow(dead_code)]
mod owner {
    include!(env!("TRNM_EXECUTOR_SOURCE"));
}
#[cfg(profile_actual)]
extern crate trnm_executor as owner;
fn profile(words: &[u64]) -> owner::GroupingProfile {
    assert_eq!(words.len(), 17);
    owner::GroupingProfile {
        tx_count: words[0] as usize,
        group_count: words[1] as usize,
        grouped_count: words[2] as usize,
        max_group_size: words[3] as usize,
        min_group_size: words[4] as usize,
        avg_group_size: f64::from_bits(words[5]),
        hot_object_share: f64::from_bits(words[6]),
        conflict_checks: words[7] as usize,
        conflict_hits: words[8] as usize,
        candidate_groups_scanned: words[9] as usize,
        retry_fallback_new_groups: words[10] as usize,
        stage_ww_checks: words[11] as usize,
        stage_ww_hits: words[12] as usize,
        stage_wr_checks: words[13] as usize,
        stage_wr_hits: words[14] as usize,
        stage_rw_checks: words[15] as usize,
        stage_rw_hits: words[16] as usize,
    }
}
fn metric(p: &owner::GroupingProfile, code: u64) -> u64 {
    match code {
        0 => p.conflict_checks_per_tx().to_bits(),
        1 => p.conflict_hits_per_tx().to_bits(),
        2 => p.candidate_groups_per_tx().to_bits(),
        3 => p.retry_fallback_new_group_share().to_bits(),
        4 => p.retry_fallback_share_of_new_groups().to_bits(),
        5 => p.retry_fallback_share_of_retry_hits().to_bits(),
        6 => p.retry_fallback_scan_share().to_bits(),
        7 => p.retry_pressure().to_bits(),
        8 => p.reused_group_placements() as u64,
        9 => p.reused_group_share().to_bits(),
        10 => p.new_group_share().to_bits(),
        11 => p.candidate_groups_per_retry_hit().to_bits(),
        12 => p.candidate_groups_per_reused_placement().to_bits(),
        13 => p.retry_scan_reuse_rate().to_bits(),
        14 => p.retry_reuse_salvage_rate().to_bits(),
        15 => p.retry_scan_hit_rate().to_bits(),
        16 => p.retry_scan_misses() as u64,
        17 => p.retry_scan_miss_rate().to_bits(),
        18 => p.retry_scan_misses_per_tx().to_bits(),
        19 => p.retry_scan_misses_per_group().to_bits(),
        20 => p.retry_scan_overhang_per_hit().to_bits(),
        21 => p.retry_scan_overhang_per_reused_placement().to_bits(),
        22 => p.retry_fallback_share_of_retry_misses().to_bits(),
        23 => p.ww_retry_hit_rate().to_bits(),
        24 => p.wr_retry_hit_rate().to_bits(),
        25 => p.rw_retry_hit_rate().to_bits(),
        26 => p.ww_retry_hits_per_tx().to_bits(),
        27 => p.wr_retry_hits_per_tx().to_bits(),
        28 => p.rw_retry_hits_per_tx().to_bits(),
        29 => p.ww_retry_share().to_bits(),
        30 => p.wr_retry_share().to_bits(),
        31 => p.rw_retry_share().to_bits(),
        32 => match p.dominant_retry_stage() {
            "none" => 0,
            "ww" => 1,
            "wr" => 2,
            "rw" => 3,
            "mixed" => 4,
            _ => panic!("unknown original stage"),
        },
        33 => p.dominant_retry_share().to_bits(),
        34 => p.dominant_attributed_retry_share().to_bits(),
        35 => p.dominant_retry_lead_hits() as u64,
        36 => p.dominant_retry_lead_share().to_bits(),
        37 => p.dominant_attributed_retry_lead_share().to_bits(),
        38 => p.attributed_retry_hits() as u64,
        39 => p.unattributed_retry_hits() as u64,
        40 => p.unattributed_retry_share().to_bits(),
        41 => p.retry_attribution_coverage().to_bits(),
        42 => p.retry_stage_overlap_hits() as u64,
        43 => p.retry_stage_overlap_share().to_bits(),
        44 => p.retry_stage_overlap_share_of_attributed().to_bits(),
        45 => p.singly_attributed_retry_hits() as u64,
        46 => p.singly_attributed_retry_share().to_bits(),
        47 => p.singly_attributed_retry_share_of_attributed().to_bits(),
        48 => p.retry_stage_concentration().to_bits(),
        49 => p.retry_stage_mix_entropy().to_bits(),
        _ => panic!("metric outside original public API"),
    }
}
fn main() {
    assert_eq!(usize::BITS, 64);
    std::panic::set_hook(Box::new(|_| {}));
    for line in io::stdin().lock().lines() {
        let line = line.expect("qualification line");
        let words: Vec<u64> = line
            .split_whitespace()
            .map(|word| u64::from_str_radix(word, 16).expect("qualification word"))
            .collect();
        assert_eq!(words.len(), 18);
        let answer = std::panic::catch_unwind(|| metric(&profile(&words[1..]), words[0]));
        match answer {
            Ok(bits) => println!("ok {bits:016x}"),
            Err(payload) => {
                let message = payload
                    .downcast_ref::<&str>()
                    .copied()
                    .or_else(|| payload.downcast_ref::<String>().map(String::as_str))
                    .expect("original string panic payload");
                print!("panic ");
                for byte in message.bytes() {
                    print!("{byte:02x}");
                }
                println!();
            }
        }
    }
}
