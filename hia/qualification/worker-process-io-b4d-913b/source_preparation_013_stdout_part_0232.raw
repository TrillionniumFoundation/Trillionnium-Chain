//! Selected read-only M05 QoS snapshot; no queue, seen, fairness or authority ownership.
#![deny(unsafe_op_in_unsafe_fn)]
use super::LaneQosSnapshot;

const GUARD: usize = 16;
const MARK: u8 = 0xa5;

unsafe extern "C" {
    fn trnm_mempool_qos_step_hia_v1(
        i: *const u8,
        il: usize,
        o: *mut u8,
        ol: usize,
        s: *mut u8,
        sl: usize,
    ) -> u64;
}
fn frame(values: [u64; 6]) -> [u8; 56] {
    let mut frame = [0u8; 56];
    frame[..4].copy_from_slice(b"LQV1");
    frame[4] = 25;
    for (chunk, value) in frame[8..].chunks_exact_mut(8).zip(values) {
        chunk.copy_from_slice(&value.to_le_bytes());
    }
    frame
}
fn invoke(frame: [u8; 56], input_len: usize, output_len: usize) -> (u64, [u8; 112]) {
    assert!(
        input_len <= 56 && output_len <= 80,
        "M05_QOS_NATIVE_GEOMETRY"
    );
    let mut i = [MARK; 56 + 2 * GUARD];
    i[GUARD..GUARD + 56].copy_from_slice(&frame);
    let original = i;
    let mut o = [MARK; 80 + 2 * GUARD];
    let mut s = [MARK; 13 + 2 * GUARD];
    // Exact synchronous borrowed entry and disjoint live buffers; HIA owns
    // only the scalar projection and never sees a queue or mutable owner.
    let status = unsafe {
        trnm_mempool_qos_step_hia_v1(
            i[GUARD..].as_ptr(),
            input_len,
            o[GUARD..].as_mut_ptr(),
            output_len,
            s[GUARD..].as_mut_ptr(),
            13,
        )
    };
    assert_eq!(i, original, "M05_QOS_NATIVE_INPUT_CHANGED");
    assert_eq!(s, [MARK; 13 + 2 * GUARD], "M05_QOS_NATIVE_SCRATCH_CHANGED");
    assert_eq!(o[..GUARD], [MARK; GUARD], "M05_QOS_NATIVE_OUTPUT_PREFIX");
    assert_eq!(o[GUARD + 64..], [MARK; 32], "M05_QOS_NATIVE_OUTPUT_SUFFIX");
    if status != 0 {
        assert_eq!(o, [MARK; 112], "M05_QOS_NATIVE_REFUSAL_PUBLISHED");
    }
    (status, o)
}
pub(super) fn snapshot(
    total: usize,
    reserve: usize,
    normal: usize,
    critical: usize,
    streak: usize,
    burst: usize,
) -> LaneQosSnapshot {
    let inputs = [total, reserve, normal, critical, streak, burst]
        .map(|x| u64::try_from(x).expect("M05 QoS requires the qualified x86-64 scalar width"));
    let (status, output) = invoke(frame(inputs), 56, 64);
    assert_eq!(status, 0, "M05_QOS_NATIVE_CONTRACT");
    let mut values = [0u64; 8];
    for (value, chunk) in values
        .iter_mut()
        .zip(output[GUARD..GUARD + 64].chunks_exact(8))
    {
        *value = u64::from_le_bytes(chunk.try_into().expect("M05 QoS native output word"));
    }
    let [
        normal_count,
        critical_count,
        total_count,
        normal_headroom,
        critical_headroom,
        total_headroom,
        allow_normal,
        allow_critical,
    ] = values;
    assert_eq!(normal_count, inputs[2], "M05_QOS_NATIVE_NORMAL_IDENTITY");
    assert_eq!(
        critical_count, inputs[3],
        "M05_QOS_NATIVE_CRITICAL_IDENTITY"
    );
    assert!(
        allow_normal <= 1 && allow_critical <= 1,
        "M05_QOS_NATIVE_BOOLEAN"
    );
    let width = |x| usize::try_from(x).expect("M05 QoS native output scalar width");
    LaneQosSnapshot {
        normal_queued: width(normal_count),
        critical_queued: width(critical_count),
        total_queued: width(total_count),
        normal_headroom: width(normal_headroom),
        critical_headroom: width(critical_headroom),
        total_headroom: width(total_headroom),
        fresh_normal_admissible: allow_normal == 1,
        fresh_critical_admissible: allow_critical == 1,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn actual_static_qos_full_width_saturates_and_preserves_field_order() {
        let max = usize::MAX;
        assert_eq!(
            snapshot(max, 1, max, 1, max, max),
            LaneQosSnapshot {
                normal_queued: max,
                critical_queued: 1,
                total_queued: max,
                normal_headroom: 0,
                critical_headroom: 0,
                total_headroom: 0,
                fresh_normal_admissible: false,
                fresh_critical_admissible: false,
            }
        );
        assert_eq!(
            snapshot(3, 1, 1, 1, max, 0),
            LaneQosSnapshot {
                normal_queued: 1,
                critical_queued: 1,
                total_queued: 2,
                normal_headroom: 1,
                critical_headroom: 0,
                total_headroom: 1,
                fresh_normal_admissible: true,
                fresh_critical_admissible: true,
            }
        );
    }
    #[test]
    fn actual_static_qos_wire_geometry_and_atomic_refusal() {
        let valid = frame([3, 1, 1, 1, 0, 2]);
        assert_eq!(invoke(valid, 55, 64).0, 1);
        assert_eq!(invoke(valid, 56, 63).0, 2);
        let mut bad = valid;
        bad[0] = 0;
        assert_eq!(invoke(bad, 56, 64).0, 3);
        bad = valid;
        bad[5] = 1;
        assert_eq!(invoke(bad, 56, 64).0, 3);
        bad = valid;
        bad[4] = 26;
        assert_eq!(invoke(bad, 56, 64).0, 4);
        let (status, output) = invoke(valid, 56, 72);
        assert_eq!(status, 0);
        assert_eq!(&output[80..], &[MARK; 32]);
    }
}
