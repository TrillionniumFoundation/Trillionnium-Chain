//! Actual original complete checked receipt and private incremental publisher oracle.
use std::path::Path;
use trnm_mvcc_fee::continuity_v1;
use trnm_pon_node::research_work_schedule::{
    Anchor, FullWorkCheck, IncrementalWorkSchedule, NativeWire, Policy, Profile,
};
use trnm_pon_node::{development_public, GrowthPacket, Node, Packet, Result, Settings};
use trnm_protocol::pon_wire::{Hash, Header};
const GENESIS: u64 = 1_750_000_000;
fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|v| format!("{v:02x}")).collect()
}
fn word(out: &mut Vec<u8>, x: u64) {
    out.extend(x.to_le_bytes());
}
fn anchor(out: &mut Vec<u8>, value: Option<Anchor>) {
    if let Some(a) = value {
        out.extend(a.key().profile);
        out.extend(a.key().block);
        word(out, a.height());
        out.extend(a.target());
        word(out, a.parent_time());
    } else {
        out.extend([0u8; 112]);
    }
}
enum NativePacket {
    P(Packet),
    G(GrowthPacket),
}
impl NativePacket {
    fn header(&self) -> &Header {
        match self {
            Self::P(p) => &p.header,
            Self::G(p) => &p.header.ledger,
        }
    }
    fn id(&self) -> Hash {
        match self {
            Self::P(p) => p.id().unwrap(),
            Self::G(p) => p.id().unwrap(),
        }
    }
    fn check(
        &self,
        prefix: &IncrementalWorkSchedule,
        progress: &mut impl FnMut() -> Result<()>,
    ) -> Result<FullWorkCheck> {
        let ctx = prefix.next_context()?;
        match self {
            Self::P(p) => ctx.check_pnh1_packet(p, progress),
            Self::G(p) => ctx.check_pgh2_packet(p, progress),
        }
    }
    fn append(
        &self,
        prefix: &mut IncrementalWorkSchedule,
        progress: &mut impl FnMut() -> Result<()>,
    ) -> Result<FullWorkCheck> {
        match self {
            Self::P(p) => prefix.append_pnh1_packet(p, progress),
            Self::G(p) => prefix.append_pgh2_packet(p, progress),
        }
    }
    fn admit(&self, node: &mut Node) -> Hash {
        match self {
            Self::P(p) => node.admit(p, GENESIS + 10000).unwrap(),
            Self::G(p) => node.admit_growth(p, GENESIS + 10000).unwrap(),
        }
    }
}
fn make(node: &Node, growth: bool, parent: Hash, timestamp: u64, miner: u64) -> NativePacket {
    let miner = development_public(miner).unwrap();
    if growth {
        NativePacket::G(
            node.make_growth_consensus_maintenance(parent, vec![], miner, timestamp, 4096)
                .unwrap(),
        )
    } else {
        NativePacket::P(node.make(parent, vec![], miner, timestamp, 4096).unwrap())
    }
}
fn receipt_frame(
    profile: &Profile,
    old: &IncrementalWorkSchedule,
    parent_time: u64,
    packet: &NativePacket,
    checked: &FullWorkCheck,
) -> Vec<u8> {
    let (policy, activation) = match profile.inputs().policy {
        Policy::FixedTarget => (0, 0),
        Policy::AnchoredAsert {
            activation_height, ..
        } => (1, activation_height),
    };
    let header = packet.header();
    let h = checked.historical();
    let wire = match checked.wire() {
        NativeWire::Pnh1 => 1,
        NativeWire::Pgh2 => 2,
    };
    assert_eq!(checked.block(), packet.id());
    assert_eq!(h.profile_id(), old.profile_id());
    assert_eq!(h.required_target(), header.target);
    let mut out = b"NWSA0001".to_vec();
    for x in [policy, activation, u64::from(old.anchor().is_some()), wire] {
        word(&mut out, x);
    }
    out.extend(old.profile_id());
    out.extend(h.profile_id());
    out.extend(checked.block());
    word(&mut out, header.height);
    word(&mut out, header.timestamp);
    out.extend(header.target);
    out.extend(h.required_target());
    word(&mut out, parent_time);
    anchor(&mut out, old.anchor());
    out.extend(h.cumulative_work().bytes());
    out.extend(h.block_work().bytes());
    out.extend(h.statement());
    assert_eq!(out.len(), 496);
    out
}
fn actual_projection(
    after: &IncrementalWorkSchedule,
    packet: &NativePacket,
    checked: &FullWorkCheck,
) -> Vec<u8> {
    let h = packet.header();
    let c = checked.historical();
    assert_eq!(after.tip(), checked.block());
    assert_eq!(after.height(), h.height);
    assert_eq!(after.cumulative_work(), c.cumulative_work());
    let mut out = Vec::new();
    word(&mut out, u64::from(after.anchor().is_some()));
    anchor(&mut out, after.anchor());
    out.extend(after.tip());
    word(&mut out, after.height());
    word(&mut out, h.timestamp);
    out.extend(h.target);
    out.extend(after.cumulative_work().bytes());
    word(
        &mut out,
        match checked.wire() {
            NativeWire::Pnh1 => 1,
            NativeWire::Pgh2 => 2,
        },
    );
    out.extend(c.profile_id());
    out.extend(c.block_work().bytes());
    out.extend(c.statement());
    assert_eq!(out.len(), 400);
    out
}
fn observe(
    profile: &Profile,
    old: &IncrementalWorkSchedule,
    parent_time: u64,
    packet: &NativePacket,
    cancel_at_commit: bool,
) -> (IncrementalWorkSchedule, Vec<u8>, Vec<u8>) {
    let mut direct_calls = 0;
    let checked = packet
        .check(old, &mut || {
            direct_calls += 1;
            Ok(())
        })
        .unwrap();
    if cancel_at_commit {
        let mut cancelled = old.clone();
        let mut calls = 0;
        let err = packet
            .append(&mut cancelled, &mut || {
                calls += 1;
                if calls == direct_calls + 1 {
                    Err("ANCHOR_APPEND_FINAL_CANCEL".into())
                } else {
                    Ok(())
                }
            })
            .unwrap_err();
        assert_eq!(err.to_string(), "ANCHOR_APPEND_FINAL_CANCEL");
        assert_eq!(calls, direct_calls + 1);
        assert_eq!(cancelled, *old);
    }
    let frame = receipt_frame(profile, old, parent_time, packet, &checked);
    let mut after = old.clone();
    let actual = packet.append(&mut after, &mut || Ok(())).unwrap();
    assert_eq!(actual, checked);
    let expected = actual_projection(&after, packet, &actual);
    (after, frame, expected)
}
fn fixture(root: &Path, growth: bool, activation: u64) {
    let settings = if growth {
        Settings::development_with_profiles(
            Some(GENESIS),
            "native-public-evaluation-dev-v1",
            continuity_v1::PROFILE,
        )
        .unwrap()
        .with_permanent_account_growth_v2("work-schedule-anchor-append-research-tests")
        .unwrap()
    } else {
        Settings::development(Some(GENESIS)).unwrap()
    };
    let policy = if activation == 0 {
        Policy::FixedTarget
    } else {
        Policy::AnchoredAsert {
            activation_height: activation,
            half_life_seconds: u64::MAX,
        }
    };
    let profile = Profile::for_node(&settings, policy).unwrap();
    let mut prefix = IncrementalWorkSchedule::new(&profile);
    let path = root.join(format!(
        "{}-{activation}",
        if growth { "pgh2" } else { "pnh1" }
    ));
    std::fs::create_dir(&path).unwrap();
    let mut node = if growth {
        Node::open_with_permanent_account_growth_v2(&path, settings).unwrap()
    } else {
        Node::open_with_authenticated_state(&path, settings, 1).unwrap()
    };
    let mut parent_time = GENESIS;
    for height in 1..=13 {
        let timestamp = GENESIS + height * 10;
        let packet = make(&node, growth, prefix.tip(), timestamp, height);
        let cancel = height == activation || (activation == 0 && height == 1);
        let (after, frame, expected) = observe(&profile, &prefix, parent_time, &packet, cancel);
        println!(
            "{} {} {}",
            if growth { "G" } else { "P" },
            hex(&frame),
            hex(&expected)
        );
        if activation != 0 && height == activation {
            let alternate = make(&node, growth, prefix.tip(), timestamp + 1, height + 100);
            let (fork, alt_frame, alt_expected) =
                observe(&profile, &prefix, parent_time, &alternate, true);
            assert_ne!(after.anchor().unwrap().key(), fork.anchor().unwrap().key());
            assert_eq!(
                after.anchor().unwrap().parent_time(),
                fork.anchor().unwrap().parent_time()
            );
            println!(
                "{} {} {}",
                if growth { "g" } else { "p" },
                hex(&alt_frame),
                hex(&alt_expected)
            );
        }
        assert_eq!(packet.admit(&mut node), after.tip());
        prefix = after;
        parent_time = timestamp;
    }
}
fn main() {
    let root = std::env::args_os().nth(1).expect("private fixture root");
    let root = Path::new(&root);
    for growth in [false, true] {
        for activation in [0, 1, 7] {
            fixture(root, growth, activation);
        }
    }
}
