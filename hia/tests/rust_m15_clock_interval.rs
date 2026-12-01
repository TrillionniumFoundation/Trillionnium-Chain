// Test-only typed inputs to immutable original Sample arithmetic.
use std::io::{ErrorKind, Write};

#[cfg(not(test))]
fn report_case(
    mode: u8,
    rate: u32,
    floor: u64,
    minimum: u64,
    expiry: u64,
    start: u128,
    current: u128,
    identity_variant: u8,
) -> std::io::Result<()> {
    let boot = [137; 32];
    let namespace = (u64::MAX - 9, (1 << 63) + 9);
    let mut next = Stamp { boot, namespace, nanos: current };
    match identity_variant {
        0 => (),
        1 => next.boot[0] ^= 1,
        2 => next.boot[31] ^= 8,
        3 => next.namespace.0 ^= 64,
        4 => next.namespace.1 ^= 1 << 63,
        _ => panic!("unexpected fixture"),
    }
    let sample = Ticket {
        contract: Contract {
            profile: "trnm-m15-boottime-bounded-clock-v1".into(),
            integer_seconds_are_floor: true,
            forward_steps_forbidden: true,
            monotonic_nondecreasing: true,
            maximum_rate_ppm: rate,
        },
        start: Stamp { boot, namespace, nanos: start },
    }
    .authenticated(floor);
    assert_eq!(sample.floor_seconds(), floor);
    let answer = match mode {
        0 => sample.checked_upper(&next).map(|_| ()),
        1 => sample.check_at(Validity { not_before: minimum, expires_at: expiry }, &next),
        _ => unreachable!(),
    };
    let verdict: u8 = match answer {
        Ok(()) => 0,
        Err(e) => match (e.kind(), e.to_string().as_str()) {
            (ErrorKind::PermissionDenied, "M15 decision outside its exact validity window") => 1,
            (ErrorKind::InvalidData, "M15 boot/time namespace changed") => 2,
            (ErrorKind::InvalidData, "M15 BOOTTIME moved backwards") => 3,
            (ErrorKind::InvalidData, "M15 clock interval scaling overflow") => 4,
            (ErrorKind::TimedOut, _) => 5,
            (ErrorKind::PermissionDenied,
             "M15 conservative trusted time interval is outside the exact window") => 6,
            _ => panic!("unbound original status {e:?}"),
        },
    };
    let mut wire = Vec::new();
    wire.extend(b"MTI1");
    wire.push(mode);
    wire.extend(rate.to_le_bytes());
    for value in [floor, minimum, expiry] {
        wire.extend(value.to_le_bytes());
    }
    wire.extend(start.to_le_bytes());
    wire.extend(current.to_le_bytes());
    wire.extend(boot);
    wire.extend(next.boot);
    for value in [namespace.0, namespace.1, next.namespace.0, next.namespace.1] {
        wire.extend(value.to_le_bytes());
    }
    assert_eq!(wire.len(), 161);
    wire.push(verdict);
    std::io::stdout().write_all(&wire)
}

#[cfg(not(test))]
fn main() -> std::io::Result<()> {
    for mode in 0..=1 {
        for rate in [1_000_000, 1_000_001, 1_500_000, 1_999_999, 2_000_000] {
            for (floor, minimum, expiry) in [
                (10, 10, 11), (10, 9, 12), (10, 0, 13), (10, 0, 14), (10, 0, 15),
                (10, 11, 20), (10, 0, 10), (5, 6, 6),
                (u64::MAX - 1, u64::MAX - 1, u64::MAX), (u64::MAX, 0, u64::MAX),
            ] {
                let start = u128::from(u64::MAX) - 2;
                for (now, variant) in [
                    (start - 1, 0), (start, 0), (start + 1, 0),
                    (start + 3, 0), (start + NS, 0), (start + 2 * NS - 1, 0),
                    (start + 2 * NS, 0), (start + 2 * NS + 1, 0), (u128::MAX, 0),
                    (start - 1, 1), (start, 2), (start, 3), (start, 4),
                ] {
                    report_case(mode, rate, floor, minimum, expiry, start, now, variant)?;
                }
            }
            let cutoff = (u128::MAX - (PPM - 1)) / u128::from(rate);
            for elapsed in [cutoff - 1, cutoff, cutoff + 1, u128::MAX] {
                report_case(mode, rate, 0, 0, 5, 0, elapsed, 0)?;
            }
        }
    }
    // Broad deterministic paired values at the exact u128 carry boundary
    // across the valid provisioned ppm range, not simulated HIA transcripts.
    let mut salt = 0x7d94e2d1u32;
    for _ in 0..80 {
        salt = salt.wrapping_mul(1664525).wrapping_add(1013904223);
        let rate = 1_000_000 + salt % 1_000_001;
        let cutoff = (u128::MAX - (PPM - 1)) / u128::from(rate);
        let start = u128::from(u64::MAX) - u128::from(salt);
        for elapsed in [cutoff, cutoff + 1] {
            report_case(0, rate, 0, 0, 0, start, start + elapsed, 0)?;
        }
    }
    Ok(())
}
