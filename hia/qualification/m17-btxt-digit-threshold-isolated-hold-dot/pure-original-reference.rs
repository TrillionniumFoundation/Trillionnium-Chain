use std::io::{self, BufRead};
use std::time::{SystemTime, UNIX_EPOCH};
fn chrono_like_iso(ts: SystemTime) -> String {
    let total_seconds = ts.duration_since(UNIX_EPOCH).unwrap_or_default().as_secs() as i64;
    let days = total_seconds.div_euclid(86_400);
    let seconds_of_day = total_seconds.rem_euclid(86_400);
    let (year, month, day) = civil_from_days(days);
    let hour = seconds_of_day / 3_600;
    let minute = (seconds_of_day % 3_600) / 60;
    let second = seconds_of_day % 60;
    format!("{year:04}-{month:02}-{day:02}T{hour:02}:{minute:02}:{second:02}Z")
}
fn civil_from_days(days_since_unix_epoch: i64) -> (i64, i64, i64) {
    let z = days_since_unix_epoch + 719_468;
    let era = if z >= 0 { z } else { z - 146_096 }.div_euclid(146_097);
    let doe = z - era * 146_097;
    let yoe = (doe - doe.div_euclid(1_460) + doe.div_euclid(36_524) - doe.div_euclid(146_096))
        .div_euclid(365);
    let mut year = yoe + era * 400;
    let doy = doe - (365 * yoe + yoe.div_euclid(4) - yoe.div_euclid(100));
    let mp = (5 * doy + 2).div_euclid(153);
    let day = doy - (153 * mp + 2).div_euclid(5) + 1;
    let month = mp + if mp < 10 { 3 } else { -9 };
    year += if month <= 2 { 1 } else { 0 };
    (year, month, day)
}
    pub fn text(words: &[u64]) -> String {
        assert_eq!(words.len(), 4);
        let width = words[3] as usize;
        match words[0] {
            0 => format!("{:0width$}", words[1]),
            1 => format!("{:0width$}", words[1] as i64),
            2 => format!(
                "{:0width$}",
                (u128::from(words[2]) << 64) | u128::from(words[1])
            ),
            3 => chrono_like_iso(
                UNIX_EPOCH
                    .checked_add(std::time::Duration::from_secs(words[1]))
                    .expect("test timestamp must fit the real SystemTime domain"),
            ),
            _ => panic!("unknown text observation"),
        }
    }
fn main(){for line in io::stdin().lock().lines(){let words=line.unwrap().split_whitespace().map(|w|w.parse::<u64>().unwrap()).collect::<Vec<_>>();println!("{}",text(&words));}}
