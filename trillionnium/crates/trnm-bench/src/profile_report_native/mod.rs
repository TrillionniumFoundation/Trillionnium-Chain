//! Explicit diagnostic-only existing HIA profile -> report byte renderer.
//! The original owner supplies typed observations and displayed text, not filesystem capabilities.
use super::{Args, StrategyArg, Workload};
use std::io;
use trnm_executor::{AutoAdaptiveDecision, GroupingProfile};

const G: usize = 16;
const CANARY: u8 = 0xa5;
const MAX_DISPLAY: usize = 16_384;
const PROFILE_BYTES: usize = 416;
const PROFILE_WORK: usize = 2048;
const HEADER: usize = 848;

unsafe extern "C" {
    fn trnm_bench_profile_profile_native_v1(
        i: *const u8,
        n: usize,
        o: *mut u8,
        m: usize,
        s: *mut u8,
        k: usize,
    ) -> u32;
    fn trnm_bench_profile_report_native_v1(
        i: *const u8,
        n: usize,
        o: *mut u8,
        m: usize,
        s: *mut u8,
        k: usize,
    ) -> u32;
}
type Entry = unsafe extern "C" fn(*const u8, usize, *mut u8, usize, *mut u8, usize) -> u32;

fn rejected() -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, "profile report native contract")
}

pub(super) struct ReportInput<'a> {
    pub args: &'a Args,
    pub profile: &'a GroupingProfile,
    pub adaptive: Option<&'a AutoAdaptiveDecision>,
    pub epoch: u64,
    pub elapsed: u128,
    pub groups: usize,
    pub grouped: usize,
    pub replay: Option<bool>,
    pub input_hash: &'a str,
    pub groups_hash: &'a str,
}

fn word(out: &mut Vec<u8>, value: u64) {
    out.extend_from_slice(&value.to_le_bytes());
}
fn read_word(data: &[u8], at: usize) -> io::Result<u64> {
    Ok(u64::from_le_bytes(
        data.get(at..at + 8)
            .ok_or_else(rejected)?
            .try_into()
            .map_err(|_| rejected())?,
    ))
}
fn raw(p: &GroupingProfile) -> [u64; 17] {
    [
        p.tx_count as u64,
        p.group_count as u64,
        p.grouped_count as u64,
        p.max_group_size as u64,
        p.min_group_size as u64,
        p.avg_group_size.to_bits(),
        p.hot_object_share.to_bits(),
        p.conflict_checks as u64,
        p.conflict_hits as u64,
        p.candidate_groups_scanned as u64,
        p.retry_fallback_new_groups as u64,
        p.stage_ww_checks as u64,
        p.stage_ww_hits as u64,
        p.stage_wr_checks as u64,
        p.stage_wr_hits as u64,
        p.stage_rw_checks as u64,
        p.stage_rw_hits as u64,
    ]
}
fn adaptive(d: Option<&AutoAdaptiveDecision>) -> io::Result<[u64; 10]> {
    let Some(d) = d else {
        return Ok([0; 10]);
    };
    let reason = match d.reason {
        "small_batch" => 1,
        "insufficient_sample" => 2,
        "hotspot_detected" => 3,
        "low_hot_key_share" => 4,
        "low_expected_gain" => 5,
        "below_streak_budget" => 6,
        _ => return Err(rejected()),
    };
    Ok([
        u64::from(d.use_hot_bucket),
        reason,
        d.sample_len as u64,
        d.streak_ratio.to_bits(),
        d.streak_threshold.to_bits(),
        d.min_margin.to_bits(),
        d.hot_key_share.to_bits(),
        d.min_hot_key_share.to_bits(),
        d.expected_gain_score.to_bits(),
        d.min_expected_gain_score.to_bits(),
    ])
}
fn hash(out: &mut Vec<u8>, s: &str) -> io::Result<()> {
    fn nibble(v: u8) -> io::Result<u8> {
        match v {
            b'0'..=b'9' => Ok(v - b'0'),
            b'a'..=b'f' => Ok(v - b'a' + 10),
            _ => Err(rejected()),
        }
    }
    if s.len() != 64 {
        return Err(rejected());
    }
    for pair in s.as_bytes().chunks_exact(2) {
        out.push((nibble(pair[0])? << 4) | nibble(pair[1])?);
    }
    Ok(())
}
// Keep the validated owned allocation alive; expose only its exact advertised
// extent. Guard checks below still run before any caller can dereference it.
struct NativeOutput {
    guarded: Vec<u8>,
    output_size: usize,
}
impl std::ops::Deref for NativeOutput {
    type Target = [u8];
    fn deref(&self) -> &[u8] {
        &self.guarded[G..G + self.output_size]
    }
}

fn native(
    entry: Entry,
    input: &[u8],
    output_size: usize,
    scratch_size: usize,
) -> io::Result<NativeOutput> {
    let mut i = vec![CANARY; G + input.len() + G];
    i[G..G + input.len()].copy_from_slice(input);
    // One sentinel beyond each exact advertised extent plus external guards.
    let mut o = vec![CANARY; G + output_size + 1 + G];
    let mut s = vec![CANARY; G + scratch_size + 1 + G];
    // SAFETY: the selected build pins the exact two same-ABI HIA objects. All
    // buffers are live, synchronous, bounded and disjoint, and guards/read-only
    // input are rechecked after return. Scratch is private temporary storage.
    let status = unsafe {
        entry(
            i[G..].as_ptr(),
            input.len(),
            o[G..].as_mut_ptr(),
            output_size,
            s[G..].as_mut_ptr(),
            scratch_size,
        )
    };
    if status != 0
        || &i[G..G + input.len()] != input
        || i[..G]
            .iter()
            .chain(&i[G + input.len()..])
            .any(|&b| b != CANARY)
        || o[..G]
            .iter()
            .chain(&o[G + output_size..])
            .any(|&b| b != CANARY)
        || s[..G]
            .iter()
            .chain(&s[G + scratch_size..])
            .any(|&b| b != CANARY)
    {
        return Err(rejected());
    }
    Ok(NativeOutput {
        guarded: o,
        output_size,
    })
}

fn frame(context: &ReportInput<'_>, path: &str, name: &str) -> io::Result<Vec<u8>> {
    if path.len() + name.len() > MAX_DISPLAY
        || !context.args.profile
        || !context.args.persist_profile
        || context.replay == Some(false)
        || matches!(context.args.strategy, StrategyArg::AutoAdaptive) != context.adaptive.is_some()
    {
        return Err(rejected());
    }
    let args = context.args;
    let raw = raw(context.profile);
    let mut p = Vec::with_capacity(8 + 17 * 8);
    p.extend_from_slice(b"BPRO0001");
    for value in raw {
        word(&mut p, value);
    }
    let derived = native(
        trnm_bench_profile_profile_native_v1,
        &p,
        PROFILE_BYTES,
        PROFILE_WORK,
    )?;
    if derived.get(..8) != Some(b"BPROOUT1") {
        return Err(rejected());
    }

    let workload = match args.workload {
        Workload::Classic => 0,
        Workload::Mixed => 1,
        Workload::HotStreak => 2,
    };
    let strategy = match args.strategy {
        StrategyArg::Original => 0,
        StrategyArg::FootprintDesc => 1,
        StrategyArg::WriteFirst => 2,
        StrategyArg::WriteLast => 3,
        StrategyArg::HotBucketInterleave => 4,
        StrategyArg::AutoAdaptive => 5,
        StrategyArg::AggressiveGreedy => 6,
    };
    let mut result = Vec::with_capacity(HEADER + path.len() + name.len());
    result.extend_from_slice(b"BRPT0001");
    for value in [
        workload,
        strategy,
        args.txs.max(1) as u64,
        args.keys.max(1) as u64,
        args.read_fanout.max(1) as u64,
        args.write_every.max(1) as u64,
        1,
        1,
        args.determinism_repeats as u64,
        u64::from(context.replay == Some(true)),
        context.epoch,
        context.elapsed as u64,
        (context.elapsed >> 64) as u64,
        context.groups as u64,
        context.grouped as u64,
    ] {
        word(&mut result, value);
    }
    for value in raw {
        word(&mut result, value);
    }
    result.extend_from_slice(&derived[8..]);
    for value in adaptive(context.adaptive)? {
        word(&mut result, value);
    }
    hash(&mut result, context.input_hash)?;
    hash(&mut result, context.groups_hash)?;
    for value in [2, path.len() as u64, name.len() as u64, 0] {
        word(&mut result, value);
    }
    if result.len() != HEADER {
        return Err(rejected());
    }
    result.extend_from_slice(path.as_bytes());
    result.extend_from_slice(name.as_bytes());
    Ok(result)
}

fn canonical_count(text: &str) -> io::Result<usize> {
    if text.is_empty()
        || !text.as_bytes().iter().all(u8::is_ascii_digit)
        || (text.len() > 1 && text.starts_with('0'))
    {
        return Err(rejected());
    }
    text.parse().map_err(|_| rejected())
}

fn decode(output: &[u8], original: &str) -> io::Result<Vec<u8>> {
    if output.get(..8) != Some(b"BRPTOUT1")
        || read_word(output, 8)? != 0
        || read_word(output, 24)? != 0
    {
        return Err(rejected());
    }
    let n = usize::try_from(read_word(output, 16)?).map_err(|_| rejected())?;
    let f = usize::try_from(read_word(output, 32)?).map_err(|_| rejected())?;
    if n == 0 || f == 0 || n != original.len() {
        return Err(rejected());
    }
    let split = 40usize.checked_add(n).ok_or_else(rejected)?;
    let end = split.checked_add(f).ok_or_else(rejected)?;
    let stdout = output.get(40..split).ok_or_else(rejected)?;
    let file = output.get(split..end).ok_or_else(rejected)?;
    if stdout != original.as_bytes()
        || !file.starts_with(stdout)
        || output[end..].iter().any(|&b| b != CANARY)
    {
        return Err(rejected());
    }
    let content = std::str::from_utf8(file).map_err(|_| rejected())?;
    let tail = content.get(n..).ok_or_else(rejected)?;
    let mut lines = tail.strip_suffix('\n').ok_or_else(rejected)?.split('\n');
    let lc = canonical_count(
        lines
            .next()
            .and_then(|line| line.strip_prefix("profile.report.output_line_count="))
            .ok_or_else(rejected)?,
    )?;
    let bc = canonical_count(
        lines
            .next()
            .and_then(|line| line.strip_prefix("profile.report.output_bytes="))
            .ok_or_else(rejected)?,
    )?;
    if lines.next().is_some() || lc != content.lines().count() || bc != file.len() {
        return Err(rejected());
    }
    Ok(file.to_vec())
}

pub(super) fn render(
    context: &ReportInput<'_>,
    path: &str,
    name: &str,
    lines: &[String],
) -> io::Result<Vec<u8>> {
    let input = frame(context, path, name)?;
    let b = 32768 + input.len() - HEADER;
    let output = native(
        trnm_bench_profile_report_native_v1,
        &input,
        40 + 2 * b,
        8192 + input.len() + 2 * b,
    )?;
    // The exact original comparison is retained. Build its text once, without
    // allocating a joined string and then a second formatted string.
    let capacity = lines
        .iter()
        .try_fold(0usize, |size, line| {
            size.checked_add(line.len())?.checked_add(1)
        })
        .ok_or_else(rejected)?
        .max(1);
    let mut original = String::with_capacity(capacity);
    if lines.is_empty() {
        original.push('\n');
    } else {
        for line in lines {
            original.push_str(line);
            original.push('\n');
        }
    }
    decode(&output, &original)
}

#[cfg(test)]
mod tests {
    use super::*;
    fn response(original: &str, tail: &str) -> Vec<u8> {
        let mut out = b"BRPTOUT1".to_vec();
        for v in [
            0,
            original.len() as u64,
            0,
            (original.len() + tail.len()) as u64,
        ] {
            word(&mut out, v);
        }
        out.extend_from_slice(original.as_bytes());
        out.extend_from_slice(original.as_bytes());
        out.extend_from_slice(tail.as_bytes());
        out.extend_from_slice(&[CANARY; 17]);
        out
    }
    #[test]
    fn rejects_unvalidated_prefix_counts_tail_and_status() {
        let original = "a=輪郭\r\n";
        let prefix = "profile.report.output_line_count=3\nprofile.report.output_bytes=";
        let count = (original.len() + prefix.len() + 3).to_string();
        assert_eq!(count.len(), 2);
        let tail = format!("{prefix}{count}\n");
        let good = response(original, &tail);
        assert_eq!(
            decode(&good, original).unwrap(),
            format!("{original}{tail}").as_bytes()
        );
        assert!(decode(&good, "not original").is_err());
        for invalid in [
            "profile.report.output_line_count=03\nprofile.report.output_bytes=77\n",
            "bad\n",
        ] {
            assert!(decode(&response(original, invalid), original).is_err());
        }
        let mut status = good.clone();
        status[8] = 2;
        assert!(decode(&status, original).is_err());
        let mut tail = good;
        *tail.last_mut().unwrap() = 0;
        assert!(decode(&tail, original).is_err());
    }
}
