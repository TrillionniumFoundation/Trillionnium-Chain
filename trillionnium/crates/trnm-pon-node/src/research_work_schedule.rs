//! Bounded, opt-in work-schedule research. No admission or activation owner.
//!
//! A checked schedule is an arithmetic statement about one complete parent
//! path. It is not proof of application execution, storage authenticity, a
//! cheapest-work bound, or permission to install these rules in a Node.
//! Existing PNH1/PGH2 header domains and all Node policies stay unchanged.
use crate::{
    consensus, ensure, sequence_root, Error, GrowthPacket, Node, Packet, Result, Settings,
};
use consensus::Work;
use std::collections::BTreeSet;
use trnm_crypto_primitives::pon_work::{self, VerificationError};
use trnm_protocol::pon_wire::{hash, Hash, Header, HEADER_BYTES};

pub const SCHEMA: &str = "pon-branch-work-schedule-research-v1";
pub const MAX_RESEARCH_HEIGHT: u64 = 4096;

#[cfg(feature = "hia-research-schedule-precheck-native")]
#[path = "research_work_schedule_native.rs"]
mod history_precheck_native;
#[cfg(feature = "hia-research-schedule-precheck-native")]
#[path = "research_work_schedule_native_composed.rs"]
mod schedule_composed_native;

/// Local research execution choice. Not part of Profile inputs, identity,
/// consensus data, Node settings, or a peer-provided claim.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum HistoryPrecheckProfile {
    Rust,
    #[cfg(feature = "hia-research-schedule-precheck-native")]
    HiaSelfhostChecked,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum NativeWire {
    Pnh1,
    Pgh2,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Policy {
    /// Fixed from this research genesis through the entire bounded window.
    /// This is not merely the legacy interval between two retargets.
    FixedTarget,
    /// The activation block is still checked under the old target/time rules.
    /// Its own target and its parent's time anchor every subsequent target.
    AnchoredAsert {
        activation_height: u64,
        half_life_seconds: u64,
    },
}

/// Independently chosen inputs, not fields to infer from a peer's claim.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ProfileInputs {
    pub network: Hash,
    pub parameters: Hash,
    pub genesis: Hash,
    pub genesis_time: u64,
    pub initial_target: Hash,
    pub pow_limit: Hash,
    pub legacy_interval: u64,
    pub spacing_seconds: u64,
    pub future_skew_seconds: u64,
    pub wire: NativeWire,
    pub policy: Policy,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Profile {
    inputs: ProfileInputs,
    id: Hash,
}

impl Profile {
    pub fn new(inputs: ProfileInputs) -> Result<Self> {
        ensure(
            inputs.initial_target != [0; 32]
                && inputs.initial_target <= inputs.pow_limit
                && (16..=MAX_RESEARCH_HEIGHT).contains(&inputs.legacy_interval)
                && inputs.spacing_seconds > 0,
            "SCHEDULE_PARAMETERS",
        )?;
        (inputs.legacy_interval - 1)
            .checked_mul(inputs.spacing_seconds)
            .and_then(|value| value.checked_mul(4))
            .ok_or("SCHEDULE_PARAMETERS")?;
        if let Policy::AnchoredAsert {
            activation_height,
            half_life_seconds,
        } = inputs.policy
        {
            ensure(
                (1..MAX_RESEARCH_HEIGHT).contains(&activation_height) && half_life_seconds > 0,
                "SCHEDULE_PARAMETERS",
            )?;
        }
        let mut encoding = Vec::new();
        for value in [
            inputs.network,
            inputs.parameters,
            inputs.genesis,
            inputs.initial_target,
            inputs.pow_limit,
        ] {
            encoding.extend(value);
        }
        for value in [
            inputs.genesis_time,
            inputs.legacy_interval,
            inputs.spacing_seconds,
            inputs.future_skew_seconds,
            MAX_RESEARCH_HEIGHT,
        ] {
            encoding.extend(value.to_le_bytes());
        }
        encoding.push(match inputs.wire {
            NativeWire::Pnh1 => 1,
            NativeWire::Pgh2 => 2,
        });
        match inputs.policy {
            Policy::FixedTarget => encoding.push(0),
            Policy::AnchoredAsert {
                activation_height,
                half_life_seconds,
            } => {
                encoding.push(1);
                encoding.extend(activation_height.to_le_bytes());
                encoding.extend(half_life_seconds.to_le_bytes());
            }
        }
        let id = hash(SCHEMA.as_bytes(), &[&encoding]);
        Ok(Self { inputs, id })
    }

    /// Bind a research proposal to an existing Node's actual source settings.
    /// This does not modify the settings or make the new policy an on-wire rule.
    pub fn for_node(settings: &Settings, policy: Policy) -> Result<Self> {
        let wire = if settings.is_permanent_account_growth_v2() {
            NativeWire::Pgh2
        } else {
            ensure(
                settings.packet_header_length() == HEADER_BYTES,
                "SCHEDULE_UNSUPPORTED_WIRE",
            )?;
            NativeWire::Pnh1
        };
        Self::new(ProfileInputs {
            network: settings.network(),
            parameters: settings.parameters(),
            genesis: settings.genesis(),
            genesis_time: settings.genesis_time(),
            initial_target: settings.target("initial_target_hex")?,
            pow_limit: settings.target("pow_limit_hex")?,
            legacy_interval: settings.limit("retarget_interval")?,
            spacing_seconds: settings.limit("target_spacing_seconds")?,
            future_skew_seconds: settings.limit("future_skew_seconds")?,
            wire,
            policy,
        })
    }

    pub fn id(&self) -> Hash {
        self.id
    }

    pub fn inputs(&self) -> &ProfileInputs {
        &self.inputs
    }
}

/// Public arithmetic input. Supplying this struct asserts no native validity.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct HistoryHeader {
    pub block: Hash,
    pub header: Header,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct AnchorKey {
    pub profile: Hash,
    pub block: Hash,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Anchor {
    key: AnchorKey,
    height: u64,
    target: Hash,
    parent_time: u64,
}

impl Anchor {
    pub fn key(&self) -> AnchorKey {
        self.key
    }
    pub fn height(&self) -> u64 {
        self.height
    }
    pub fn target(&self) -> Hash {
        self.target
    }
    pub fn parent_time(&self) -> u64 {
        self.parent_time
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct Point {
    block: Hash,
    height: u64,
    timestamp: u64,
    target: Hash,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct AcceptedAppendProjection {
    anchor: Option<Anchor>,
    point: Point,
    work: Work,
}

/// Private construction prevents skipping this component's schedule checks.
/// It does not turn caller-provided arithmetic history into authenticated data.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct CheckedBranchSchedule {
    profile: Profile,
    parent: Hash,
    parent_height: u64,
    parent_time: u64,
    median: u64,
    max_ancestor_time: u64,
    required_target: Hash,
    cumulative_work: Work,
    anchor: Option<Anchor>,
}

impl CheckedBranchSchedule {
    /// Reconstruct a whole genesis-to-parent schedule from parent-first input.
    /// There is no supplied anchor, cumulative-work claim, or checkpoint reset.
    pub fn from_parent_first(
        profile: &Profile,
        expected_parent: Hash,
        parent_first: &[HistoryHeader],
    ) -> Result<Self> {
        Self::from_parent_first_with_precheck_profile(
            profile,
            expected_parent,
            parent_first,
            HistoryPrecheckProfile::Rust,
        )
    }

    /// Reconstruct through the original checked authority first; an explicitly
    /// selected native projection may only reproduce its final checked context.
    pub fn from_parent_first_with_precheck_profile(
        profile: &Profile,
        expected_parent: Hash,
        parent_first: &[HistoryHeader],
        precheck: HistoryPrecheckProfile,
    ) -> Result<Self> {
        ensure(
            parent_first.len() < MAX_RESEARCH_HEIGHT as usize,
            "SCHEDULE_HORIZON",
        )?;
        let config = &profile.inputs;
        let mut points = vec![Point {
            block: config.genesis,
            height: 0,
            timestamp: config.genesis_time,
            target: config.initial_target,
        }];
        let mut seen = BTreeSet::from([config.genesis]);
        let mut cumulative_work = Work::default();
        for row in parent_first.iter().rev() {
            let parent = *points.last().ok_or("SCHEDULE_HISTORY")?;
            check_link(config, &row.header, parent)?;
            ensure(seen.insert(row.block), "SCHEDULE_DUPLICATE_BLOCK")?;
            let expected = required(profile, &points)?;
            ensure(row.header.target == expected, "SCHEDULE_TARGET")?;
            check_historical_time(config, &row.header, parent, median(&points))?;
            cumulative_work = cumulative_work.checked_add(consensus::required_work(expected)?)?;
            points.push(Point {
                block: row.block,
                height: row.header.height,
                timestamp: row.header.timestamp,
                target: row.header.target,
            });
        }
        let parent = *points.last().ok_or("SCHEDULE_HISTORY")?;
        ensure(parent.block == expected_parent, "SCHEDULE_EXPECTED_PARENT")?;
        let original = Self {
            profile: profile.clone(),
            parent: parent.block,
            parent_height: parent.height,
            parent_time: parent.timestamp,
            median: median(&points),
            max_ancestor_time: points
                .iter()
                .map(|point| point.timestamp)
                .max()
                .ok_or("SCHEDULE_HISTORY")?,
            required_target: required(profile, &points)?,
            cumulative_work,
            anchor: branch_anchor(profile, &points)?,
        };
        original.select_context_projection(&points, precheck)
    }

    fn select_context_projection(
        self,
        points: &[Point],
        precheck: HistoryPrecheckProfile,
    ) -> Result<Self> {
        #[cfg(not(feature = "hia-research-schedule-precheck-native"))]
        let _ = points;
        match precheck {
            HistoryPrecheckProfile::Rust => Ok(self),
            #[cfg(feature = "hia-research-schedule-precheck-native")]
            HistoryPrecheckProfile::HiaSelfhostChecked => {
                let (target, anchor) = native_target_and_anchor(
                    &self.profile,
                    points,
                    self.required_target,
                    self.anchor,
                )?;
                let (median, maximum) = if let Some((last, prior)) = points.split_last() {
                    if prior.is_empty() {
                        // Genesis only: there is no accepted timestamp append.
                        (self.median, self.max_ancestor_time)
                    } else {
                        let old_maximum = prior
                            .iter()
                            .map(|p| p.timestamp)
                            .max()
                            .ok_or("SCHEDULE_HISTORY")?;
                        native_window_projection(prior, old_maximum, last.timestamp)?
                    }
                } else {
                    return Err(Error::from("SCHEDULE_HISTORY"));
                };
                ensure(
                    median == self.median && maximum == self.max_ancestor_time,
                    "SCHEDULE_HIA_COMPOSED_CONTEXT_MISMATCH",
                )?;
                Ok(Self {
                    required_target: target,
                    anchor,
                    median,
                    max_ancestor_time: maximum,
                    ..self
                })
            }
        }
    }

    /// Pure historical result: no candidate timestamp, peer work, or wall clock.
    pub fn required_target(&self) -> Hash {
        self.required_target
    }
    pub fn profile_id(&self) -> Hash {
        self.profile.id
    }
    pub fn parent(&self) -> Hash {
        self.parent
    }
    pub fn cumulative_work(&self) -> Work {
        self.cumulative_work
    }
    pub fn anchor(&self) -> Option<Anchor> {
        self.anchor
    }

    /// Maximum timestamp of this complete parent path, including genesis.
    /// Legacy prefixes can be nonmonotone, so the tip alone is insufficient.
    pub fn max_ancestor_time(&self) -> u64 {
        self.max_ancestor_time
    }

    pub fn branch_clock_eligibility(&self, now: u64) -> ClockEligibility {
        clock_eligibility_at(
            self.max_ancestor_time
                .saturating_sub(self.profile.inputs.future_skew_seconds),
            now,
        )
    }

    /// A retained anchor hint is never allowed to replace this branch's anchor.
    pub fn check_anchor_hint(&self, hint: Anchor) -> Result<()> {
        ensure(self.anchor == Some(hint), "SCHEDULE_ANCHOR_MISMATCH")
    }

    fn rust_historical_precheck(&self, header: &Header) -> Result<(u64, u64)> {
        let parent = Point {
            block: self.parent,
            height: self.parent_height,
            timestamp: self.parent_time,
            target: self.required_target,
        };
        check_link(&self.profile.inputs, header, parent)?;
        ensure(header.target == self.required_target, "SCHEDULE_TARGET")?;
        check_historical_time(&self.profile.inputs, header, parent, self.median)?;
        Ok((
            header
                .timestamp
                .saturating_sub(self.profile.inputs.future_skew_seconds),
            self.max_ancestor_time
                .max(header.timestamp)
                .saturating_sub(self.profile.inputs.future_skew_seconds),
        ))
    }

    #[cfg(feature = "hia-research-schedule-precheck-native")]
    fn history_precheck_frame(
        &self,
        header: &Header,
    ) -> [u8; history_precheck_native::INPUT_BYTES] {
        let inputs = &self.profile.inputs;
        let mut frame = [0; history_precheck_native::INPUT_BYTES];
        frame[..8].copy_from_slice(b"NWSH0001");
        for (index, value) in [
            inputs.network,
            inputs.parameters,
            self.parent,
            self.required_target,
        ]
        .iter()
        .enumerate()
        {
            let offset = 8 + 32 * index;
            frame[offset..offset + 32].copy_from_slice(value);
        }
        let (policy, activation): (u64, u64) = match inputs.policy {
            Policy::FixedTarget => (0, 0),
            Policy::AnchoredAsert {
                activation_height, ..
            } => (1, activation_height),
        };
        for (index, value) in [
            self.parent_height,
            self.parent_time,
            self.median,
            self.max_ancestor_time,
            inputs.future_skew_seconds,
            policy,
            activation,
        ]
        .iter()
        .enumerate()
        {
            let offset = 136 + 8 * index;
            frame[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
        }
        for (index, value) in [
            header.network,
            header.parameters,
            header.parent,
            header.target,
        ]
        .iter()
        .enumerate()
        {
            let offset = 192 + 32 * index;
            frame[offset..offset + 32].copy_from_slice(value);
        }
        frame[320..328].copy_from_slice(&header.height.to_le_bytes());
        frame[328..336].copy_from_slice(&header.timestamp.to_le_bytes());
        frame
    }

    pub fn check_historical_header(&self, header: &Header) -> Result<HistoricalCheck> {
        self.check_historical_header_with_precheck_profile(header, HistoryPrecheckProfile::Rust)
    }

    /// Explicit research profile; defaults never select the executable. Rust
    /// owns the checked parent and semantic refusal order even when the native
    /// observation is selected. Accepted native thresholds must agree exactly.
    pub fn check_historical_header_with_precheck_profile(
        &self,
        header: &Header,
        precheck: HistoryPrecheckProfile,
    ) -> Result<HistoricalCheck> {
        let original = self.rust_historical_precheck(header);
        let (eligible_at, branch_eligible_at) = match precheck {
            HistoryPrecheckProfile::Rust => original?,
            #[cfg(feature = "hia-research-schedule-precheck-native")]
            HistoryPrecheckProfile::HiaSelfhostChecked => {
                let observed = history_precheck_native::run(&self.history_precheck_frame(header));
                reconcile_native_history_precheck(original, observed)?
            }
        };
        let block_work = consensus::required_work(self.required_target)?;
        Ok(HistoricalCheck {
            profile: self.profile.id,
            statement: hash(
                b"pon-research-schedule-statement-v1",
                &[&self.profile.id, &header.encode()],
            ),
            required_target: self.required_target,
            block_work,
            cumulative_work: self.cumulative_work.checked_add(block_work)?,
            eligible_at,
            branch_eligible_at,
        })
    }

    /// Check the actual PNH1 challenge and complete PNW1 relation after schedule
    /// preflight. State, receipts, task authorization and native admission are
    /// deliberately not claimed by this research result.
    pub fn check_pnh1_packet(
        &self,
        packet: &Packet,
        progress: &mut impl FnMut() -> Result<()>,
    ) -> Result<FullWorkCheck> {
        self.check_pnh1_packet_with_precheck_profile(packet, HistoryPrecheckProfile::Rust, progress)
    }

    pub fn check_pnh1_packet_with_precheck_profile(
        &self,
        packet: &Packet,
        precheck: HistoryPrecheckProfile,
        progress: &mut impl FnMut() -> Result<()>,
    ) -> Result<FullWorkCheck> {
        ensure(
            self.profile.inputs.wire == NativeWire::Pnh1,
            "SCHEDULE_WIRE",
        )?;
        let historical =
            self.check_historical_header_with_precheck_profile(&packet.header, precheck)?;
        packet.encode()?;
        ensure(
            packet.header.transactions == sequence_root("transactions", &packet.transactions),
            "SCHEDULE_TRANSACTIONS",
        )?;
        replay(
            packet.header.challenge(),
            &packet.header,
            &packet.proof,
            progress,
        )?;
        Ok(FullWorkCheck {
            historical,
            block: packet.id()?,
            wire: NativeWire::Pnh1,
        })
    }

    /// Uses the PGH2 challenge, including its account-witness commitment; it
    /// never substitutes the PNH1 challenge of the nested ledger header.
    pub fn check_pgh2_packet(
        &self,
        packet: &GrowthPacket,
        progress: &mut impl FnMut() -> Result<()>,
    ) -> Result<FullWorkCheck> {
        self.check_pgh2_packet_with_precheck_profile(packet, HistoryPrecheckProfile::Rust, progress)
    }

    pub fn check_pgh2_packet_with_precheck_profile(
        &self,
        packet: &GrowthPacket,
        precheck: HistoryPrecheckProfile,
        progress: &mut impl FnMut() -> Result<()>,
    ) -> Result<FullWorkCheck> {
        ensure(
            self.profile.inputs.wire == NativeWire::Pgh2,
            "SCHEDULE_WIRE",
        )?;
        let historical =
            self.check_historical_header_with_precheck_profile(&packet.header.ledger, precheck)?;
        packet.encode()?;
        ensure(
            packet.header.ledger.transactions
                == sequence_root("transactions", &packet.transactions),
            "SCHEDULE_TRANSACTIONS",
        )?;
        replay(
            packet.header.challenge(),
            &packet.header.ledger,
            &packet.proof,
            progress,
        )?;
        Ok(FullWorkCheck {
            historical,
            block: packet.id()?,
            wire: NativeWire::Pgh2,
        })
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct HistoricalCheck {
    profile: Hash,
    statement: Hash,
    required_target: Hash,
    block_work: Work,
    cumulative_work: Work,
    eligible_at: u64,
    branch_eligible_at: u64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ClockEligibility {
    Eligible,
    DeferredUntil(u64),
}

impl HistoricalCheck {
    pub fn profile_id(&self) -> Hash {
        self.profile
    }
    pub fn statement(&self) -> Hash {
        self.statement
    }
    pub fn required_target(&self) -> Hash {
        self.required_target
    }
    pub fn block_work(&self) -> Work {
        self.block_work
    }
    pub fn cumulative_work(&self) -> Work {
        self.cumulative_work
    }
    /// Candidate-only current eligibility, not eligibility of its ancestors.
    /// The local clock cannot alter target, statement or historical credit.
    pub fn clock_eligibility(&self, now: u64) -> ClockEligibility {
        clock_eligibility_at(self.eligible_at, now)
    }

    /// Current eligibility of the complete prefix including this candidate.
    /// A legacy ancestor may be later than the candidate or its parent.
    pub fn branch_clock_eligibility(&self, now: u64) -> ClockEligibility {
        clock_eligibility_at(self.branch_eligible_at, now)
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct FullWorkCheck {
    historical: HistoricalCheck,
    block: Hash,
    wire: NativeWire,
}

impl FullWorkCheck {
    pub fn historical(&self) -> &HistoricalCheck {
        &self.historical
    }
    pub fn block(&self) -> Hash {
        self.block
    }
    pub fn wire(&self) -> NativeWire {
        self.wire
    }
}

fn clock_eligibility_at(eligible_at: u64, now: u64) -> ClockEligibility {
    if now >= eligible_at {
        ClockEligibility::Eligible
    } else {
        ClockEligibility::DeferredUntil(eligible_at)
    }
}

/// Ephemeral research prefix constructed only by complete W1 packet checks.
///
/// Unlike caller-supplied arithmetic history, this private state starts at
/// genesis and advances through full PNH1 or PGH2 verification. Each append
/// replays only its candidate proof. It does not authenticate application State,
/// task authorization, native storage, or production consensus. No checkpoint,
/// peer work claim, deserialization or CheckedBranchSchedule import exists.
///
/// Cloning explicitly branches an already checked research prefix. Its memory
/// remains bounded by MAX_RESEARCH_HEIGHT; cold reconstruction must replay
/// complete packets again. This is not a native Node/storage-epoch cache.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct IncrementalWorkSchedule {
    profile: Profile,
    points: Vec<Point>,
    seen: BTreeSet<Hash>,
    cumulative_work: Work,
    anchor: Option<Anchor>,
    max_ancestor_time: u64,
}

impl IncrementalWorkSchedule {
    pub fn new(profile: &Profile) -> Self {
        let config = profile.inputs();
        Self {
            profile: profile.clone(),
            points: vec![Point {
                block: config.genesis,
                height: 0,
                timestamp: config.genesis_time,
                target: config.initial_target,
            }],
            seen: BTreeSet::from([config.genesis]),
            cumulative_work: Work::default(),
            anchor: None,
            max_ancestor_time: config.genesis_time,
        }
    }

    pub fn profile_id(&self) -> Hash {
        self.profile.id()
    }

    pub fn tip(&self) -> Hash {
        self.points.last().expect("genesis point is retained").block
    }

    pub fn height(&self) -> u64 {
        self.points
            .last()
            .expect("genesis point is retained")
            .height
    }

    pub fn cumulative_work(&self) -> Work {
        self.cumulative_work
    }

    pub fn anchor(&self) -> Option<Anchor> {
        self.anchor
    }

    pub fn max_ancestor_time(&self) -> u64 {
        self.max_ancestor_time
    }

    pub fn branch_clock_eligibility(&self, now: u64) -> ClockEligibility {
        clock_eligibility_at(
            self.max_ancestor_time
                .saturating_sub(self.profile.inputs.future_skew_seconds),
            now,
        )
    }

    /// Export arithmetic about the next candidate without replaying ancestors.
    /// A terminal prefix at height 4096 is valid, but has no successor context.
    pub fn next_context(&self) -> Result<CheckedBranchSchedule> {
        self.next_context_with_precheck_profile(HistoryPrecheckProfile::Rust)
    }

    pub fn next_context_with_precheck_profile(
        &self,
        precheck: HistoryPrecheckProfile,
    ) -> Result<CheckedBranchSchedule> {
        let parent = self.points.last().ok_or("SCHEDULE_HISTORY")?;
        let original = CheckedBranchSchedule {
            profile: self.profile.clone(),
            parent: parent.block,
            parent_height: parent.height,
            parent_time: parent.timestamp,
            median: median(&self.points),
            max_ancestor_time: self.max_ancestor_time,
            required_target: required(&self.profile, &self.points)?,
            cumulative_work: self.cumulative_work,
            anchor: self.anchor,
        };
        original.select_context_projection(&self.points, precheck)
    }

    // If the optional context worker cannot reproduce a valid Rust context,
    // run the original packet checks to retain an authoritative refusal.
    // A successful original packet still does not permit native disagreement.
    fn check_packet_with_context<T>(
        &self,
        precheck: HistoryPrecheckProfile,
        check: impl FnOnce(&CheckedBranchSchedule, HistoryPrecheckProfile) -> Result<T>,
    ) -> Result<T> {
        let original = self.next_context()?;
        #[cfg(feature = "hia-research-schedule-precheck-native")]
        if precheck == HistoryPrecheckProfile::HiaSelfhostChecked {
            return match original
                .clone()
                .select_context_projection(&self.points, precheck)
            {
                Ok(selected) => check(&selected, precheck),
                Err(error) => {
                    check(&original, HistoryPrecheckProfile::Rust)?;
                    Err(error)
                }
            };
        }
        check(&original, precheck)
    }

    /// Every ordinary refusal, including a final cancellation, leaves self
    /// unchanged. The returned receipt is published with the prefix once.
    pub fn append_pnh1_packet(
        &mut self,
        packet: &Packet,
        progress: &mut impl FnMut() -> Result<()>,
    ) -> Result<FullWorkCheck> {
        self.append_pnh1_packet_with_precheck_profile(
            packet,
            HistoryPrecheckProfile::Rust,
            progress,
        )
    }

    pub fn append_pnh1_packet_with_precheck_profile(
        &mut self,
        packet: &Packet,
        precheck: HistoryPrecheckProfile,
        progress: &mut impl FnMut() -> Result<()>,
    ) -> Result<FullWorkCheck> {
        ensure(
            self.profile.inputs.wire == NativeWire::Pnh1,
            "SCHEDULE_WIRE",
        )?;
        let block = packet.id()?;
        ensure(!self.seen.contains(&block), "SCHEDULE_DUPLICATE_BLOCK")?;
        let checked = self.check_packet_with_context(precheck, |context, selected| {
            context.check_pnh1_packet_with_precheck_profile(packet, selected, progress)
        })?;
        self.finish_append(&packet.header, checked, precheck, progress)
    }

    /// Uses the actual PGH2 challenge, never the nested PNH1 ledger challenge.
    pub fn append_pgh2_packet(
        &mut self,
        packet: &GrowthPacket,
        progress: &mut impl FnMut() -> Result<()>,
    ) -> Result<FullWorkCheck> {
        self.append_pgh2_packet_with_precheck_profile(
            packet,
            HistoryPrecheckProfile::Rust,
            progress,
        )
    }

    pub fn append_pgh2_packet_with_precheck_profile(
        &mut self,
        packet: &GrowthPacket,
        precheck: HistoryPrecheckProfile,
        progress: &mut impl FnMut() -> Result<()>,
    ) -> Result<FullWorkCheck> {
        ensure(
            self.profile.inputs.wire == NativeWire::Pgh2,
            "SCHEDULE_WIRE",
        )?;
        let block = packet.id()?;
        ensure(!self.seen.contains(&block), "SCHEDULE_DUPLICATE_BLOCK")?;
        let checked = self.check_packet_with_context(precheck, |context, selected| {
            context.check_pgh2_packet_with_precheck_profile(packet, selected, progress)
        })?;
        self.finish_append(&packet.header.ledger, checked, precheck, progress)
    }

    // Only the two full-verification methods above may reach this publisher.
    // Derive every fallible value and take the final cancellation checkpoint
    // before modifying any prefix field. No successor target is needed here:
    // accepting the terminal height must not accidentally request height 4097.
    fn finish_append(
        &mut self,
        header: &Header,
        checked: FullWorkCheck,
        precheck: HistoryPrecheckProfile,
        progress: &mut impl FnMut() -> Result<()>,
    ) -> Result<FullWorkCheck> {
        let parent = self.points.last().ok_or("SCHEDULE_HISTORY")?;
        let next_anchor = match self.profile.inputs.policy {
            Policy::AnchoredAsert {
                activation_height, ..
            } if header.height == activation_height => Some(Anchor {
                key: AnchorKey {
                    profile: self.profile.id,
                    block: checked.block,
                },
                height: header.height,
                target: header.target,
                parent_time: parent.timestamp,
            }),
            _ => self.anchor,
        };
        let point = Point {
            block: checked.block,
            height: header.height,
            timestamp: header.timestamp,
            target: header.target,
        };
        let next_work = checked.historical.cumulative_work;
        let original_maximum = self.max_ancestor_time.max(header.timestamp);
        let next_maximum: Result<u64> = match precheck {
            HistoryPrecheckProfile::Rust => Ok(original_maximum),
            #[cfg(feature = "hia-research-schedule-precheck-native")]
            HistoryPrecheckProfile::HiaSelfhostChecked => {
                native_window_projection(&self.points, self.max_ancestor_time, header.timestamp)
                    .and_then(|(_, maximum)| {
                        ensure(
                            maximum == original_maximum,
                            "SCHEDULE_HIA_COMPOSED_MAXIMUM_MISMATCH",
                        )?;
                        Ok(maximum)
                    })
            }
        };
        let original_projection = AcceptedAppendProjection {
            anchor: next_anchor,
            point,
            work: next_work,
        };
        let next_projection: Result<AcceptedAppendProjection> = match precheck {
            HistoryPrecheckProfile::Rust => Ok(original_projection),
            #[cfg(feature = "hia-research-schedule-precheck-native")]
            HistoryPrecheckProfile::HiaSelfhostChecked => native_anchor_append_projection(
                &self.profile,
                self.anchor,
                parent,
                header,
                &checked,
                original_projection,
            ),
        };
        // Keep original final cancellation authority even if either optional
        // process failed. No original or selected field has changed yet.
        // Preserve the existing selected-window error before the new projection.
        progress()?;
        let next_maximum = next_maximum?;
        let publication = next_projection?;

        self.points.push(publication.point);
        self.seen.insert(checked.block);
        self.cumulative_work = publication.work;
        self.anchor = publication.anchor;
        self.max_ancestor_time = next_maximum;
        Ok(checked)
    }
}

#[cfg(feature = "hia-research-schedule-precheck-native")]
fn native_word(raw: &[u8], offset: usize) -> u64 {
    u64::from_le_bytes(
        raw[offset..offset + 8]
            .try_into()
            .expect("bounded private native route"),
    )
}
#[cfg(feature = "hia-research-schedule-precheck-native")]
fn native_hash(raw: &[u8], offset: usize) -> Hash {
    raw[offset..offset + 32]
        .try_into()
        .expect("bounded private native route")
}
#[cfg(feature = "hia-research-schedule-precheck-native")]
fn put_native_word(raw: &mut [u8], offset: usize, value: u64) {
    raw[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}
#[cfg(feature = "hia-research-schedule-precheck-native")]
fn put_native_hash(raw: &mut [u8], offset: usize, value: Hash) {
    raw[offset..offset + 32].copy_from_slice(&value);
}
#[cfg(feature = "hia-research-schedule-precheck-native")]
fn native_anchor_fields(raw: &mut [u8], anchor: Anchor, tag: u64) {
    put_native_word(raw, 0, tag);
    put_native_hash(raw, 8, anchor.target);
    put_native_hash(raw, 72, anchor.key.profile);
    put_native_hash(raw, 104, anchor.key.block);
    put_native_word(raw, 136, anchor.height);
    put_native_word(raw, 144, anchor.parent_time);
}
#[cfg(feature = "hia-research-schedule-precheck-native")]
fn native_target_args(
    raw: &mut [u8],
    config: &ProfileInputs,
    first: u64,
    parent: u64,
    intervals: u64,
) {
    put_native_hash(raw, 40, config.pow_limit);
    put_native_word(raw, 144, first);
    put_native_word(raw, 152, parent);
    put_native_word(raw, 160, intervals);
    put_native_word(raw, 168, config.spacing_seconds);
}
#[cfg(feature = "hia-research-schedule-precheck-native")]
fn native_target_and_anchor(
    profile: &Profile,
    points: &[Point],
    original_target: Hash,
    original_anchor: Option<Anchor>,
) -> Result<(Hash, Option<Anchor>)> {
    let config = &profile.inputs;
    let parent = points.last().ok_or("SCHEDULE_HISTORY")?;
    let (policy, activation, half_life): (u64, u64, u64) = match config.policy {
        Policy::FixedTarget => (0, 0, 0),
        Policy::AnchoredAsert {
            activation_height,
            half_life_seconds,
        } => (1, activation_height, half_life_seconds),
    };
    ensure(
        points.len() <= MAX_RESEARCH_HEIGHT as usize,
        "SCHEDULE_HORIZON",
    )?;
    let mut frame = Vec::with_capacity(160 + points.len() * 80);
    frame.extend_from_slice(b"NWTG0001");
    for word in [
        0,
        policy,
        activation,
        config.legacy_interval,
        points.len() as u64,
        config.spacing_seconds,
        half_life,
    ] {
        frame.extend_from_slice(&word.to_le_bytes());
    }
    for hash in [profile.id, config.initial_target, config.pow_limit] {
        frame.extend_from_slice(&hash);
    }
    for point in points {
        frame.extend_from_slice(&point.block);
        frame.extend_from_slice(&point.height.to_le_bytes());
        frame.extend_from_slice(&point.timestamp.to_le_bytes());
        frame.extend_from_slice(&point.target);
    }
    let observed_anchor = schedule_composed_native::route(&frame)?;
    let mut expected_anchor = [0; schedule_composed_native::ROUTE_BYTES];
    if let Some(anchor) = original_anchor {
        native_anchor_fields(&mut expected_anchor, anchor, 1);
    }
    ensure(
        observed_anchor == expected_anchor,
        "SCHEDULE_HIA_COMPOSED_ANCHOR_MISMATCH",
    )?;
    let anchor = match native_word(&observed_anchor, 0) {
        0 => None,
        1 => Some(Anchor {
            key: AnchorKey {
                profile: native_hash(&observed_anchor, 72),
                block: native_hash(&observed_anchor, 104),
            },
            height: native_word(&observed_anchor, 136),
            target: native_hash(&observed_anchor, 8),
            parent_time: native_word(&observed_anchor, 144),
        }),
        _ => return Err(Error::from("SCHEDULE_HIA_COMPOSED_ANCHOR_MISMATCH")),
    };
    ensure(
        anchor == original_anchor,
        "SCHEDULE_HIA_COMPOSED_ANCHOR_MISMATCH",
    )?;
    put_native_word(&mut frame, 8, 1);
    let observed = schedule_composed_native::route(&frame)?;
    let mut expected = [0; schedule_composed_native::ROUTE_BYTES];
    let height = parent.height.checked_add(1).ok_or("SCHEDULE_HEIGHT")?;
    match config.policy {
        Policy::FixedTarget => {
            put_native_word(&mut expected, 0, 2);
            put_native_hash(&mut expected, 8, config.initial_target);
        }
        Policy::AnchoredAsert {
            activation_height, ..
        } if height <= activation_height && height % config.legacy_interval != 0 => {
            put_native_word(&mut expected, 0, 3);
            put_native_hash(&mut expected, 8, parent.target);
        }
        Policy::AnchoredAsert {
            activation_height, ..
        } if height <= activation_height => {
            let index = height
                .checked_sub(config.legacy_interval)
                .ok_or("SCHEDULE_HISTORY")?;
            let first = points
                .get(usize::try_from(index).map_err(|_| "SCHEDULE_HISTORY")?)
                .ok_or("SCHEDULE_HISTORY")?;
            put_native_word(&mut expected, 0, 4);
            put_native_hash(&mut expected, 8, parent.target);
            native_target_args(
                &mut expected,
                config,
                first.timestamp,
                parent.timestamp,
                config.legacy_interval,
            );
            put_native_word(&mut expected, 184, index);
        }
        Policy::AnchoredAsert {
            half_life_seconds, ..
        } => {
            let anchor = original_anchor.ok_or("SCHEDULE_ANCHOR")?;
            let intervals = height.checked_sub(anchor.height).ok_or("SCHEDULE_HEIGHT")?;
            native_anchor_fields(&mut expected, anchor, 5);
            native_target_args(
                &mut expected,
                config,
                anchor.parent_time,
                parent.timestamp,
                intervals,
            );
            put_native_word(&mut expected, 176, half_life_seconds);
        }
    }
    ensure(observed == expected, "SCHEDULE_HIA_COMPOSED_ROUTE_MISMATCH")?;
    let projected_target = native_hash(&observed, 8);
    // The actual original math owner consumes the exact native route arguments.
    // Neither native transport supplies target arithmetic or work authority.
    let target = match native_word(&observed, 0) {
        2 | 3 => projected_target,
        4 => consensus::retarget(
            projected_target,
            native_word(&observed, 144),
            native_word(&observed, 152),
            native_word(&observed, 160),
            native_word(&observed, 168),
            native_hash(&observed, 40),
        )?,
        5 => asert_target(AsertInputs {
            anchor_target: projected_target,
            time_delta: i128::from(native_word(&observed, 152))
                - i128::from(native_word(&observed, 144)),
            intervals: native_word(&observed, 160),
            spacing_seconds: native_word(&observed, 168),
            half_life_seconds: native_word(&observed, 176),
            pow_limit: native_hash(&observed, 40),
        })?,
        _ => return Err(Error::from("SCHEDULE_HIA_COMPOSED_ROUTE_MISMATCH")),
    };
    ensure(
        target == original_target,
        "SCHEDULE_HIA_COMPOSED_TARGET_MISMATCH",
    )?;
    Ok((target, anchor))
}

#[cfg(feature = "hia-research-schedule-precheck-native")]
fn native_append_anchor_fields(raw: &mut [u8], offset: usize, anchor: Option<Anchor>) {
    if let Some(anchor) = anchor {
        put_native_hash(raw, offset, anchor.key.profile);
        put_native_hash(raw, offset + 32, anchor.key.block);
        put_native_word(raw, offset + 64, anchor.height);
        put_native_hash(raw, offset + 72, anchor.target);
        put_native_word(raw, offset + 104, anchor.parent_time);
    }
}

#[cfg(feature = "hia-research-schedule-precheck-native")]
fn native_anchor_append_projection(
    profile: &Profile,
    old_anchor: Option<Anchor>,
    parent: &Point,
    header: &Header,
    checked: &FullWorkCheck,
    original: AcceptedAppendProjection,
) -> Result<AcceptedAppendProjection> {
    let (policy, activation) = match profile.inputs.policy {
        Policy::FixedTarget => (0, 0),
        Policy::AnchoredAsert {
            activation_height, ..
        } => (1, activation_height),
    };
    let wire = match checked.wire {
        NativeWire::Pnh1 => 1,
        NativeWire::Pgh2 => 2,
    };
    let receipt = &checked.historical;
    let mut frame = [0; 496];
    frame[..8].copy_from_slice(b"NWSA0001");
    put_native_word(&mut frame, 8, policy);
    put_native_word(&mut frame, 16, activation);
    put_native_word(&mut frame, 24, u64::from(old_anchor.is_some()));
    put_native_word(&mut frame, 32, wire);
    put_native_hash(&mut frame, 40, profile.id);
    put_native_hash(&mut frame, 72, receipt.profile);
    put_native_hash(&mut frame, 104, checked.block);
    put_native_word(&mut frame, 136, header.height);
    put_native_word(&mut frame, 144, header.timestamp);
    put_native_hash(&mut frame, 152, header.target);
    put_native_hash(&mut frame, 184, receipt.required_target);
    put_native_word(&mut frame, 216, parent.timestamp);
    native_append_anchor_fields(&mut frame, 224, old_anchor);
    frame[336..400].copy_from_slice(&receipt.cumulative_work.bytes());
    frame[400..464].copy_from_slice(&receipt.block_work.bytes());
    put_native_hash(&mut frame, 464, receipt.statement);
    let observed = schedule_composed_native::anchor_append(&frame)?;
    let mut expected = [0; schedule_composed_native::ANCHOR_BYTES];
    put_native_word(&mut expected, 0, u64::from(original.anchor.is_some()));
    native_append_anchor_fields(&mut expected, 8, original.anchor);
    put_native_hash(&mut expected, 120, original.point.block);
    put_native_word(&mut expected, 152, original.point.height);
    put_native_word(&mut expected, 160, original.point.timestamp);
    put_native_hash(&mut expected, 168, original.point.target);
    expected[200..264].copy_from_slice(&original.work.bytes());
    put_native_word(&mut expected, 264, wire);
    put_native_hash(&mut expected, 272, receipt.profile);
    expected[304..368].copy_from_slice(&receipt.block_work.bytes());
    put_native_hash(&mut expected, 368, receipt.statement);
    ensure(
        observed == expected,
        "SCHEDULE_HIA_COMPOSED_APPEND_MISMATCH",
    )?;
    let anchor = match native_word(&observed, 0) {
        0 => None,
        1 => Some(Anchor {
            key: AnchorKey {
                profile: native_hash(&observed, 8),
                block: native_hash(&observed, 40),
            },
            height: native_word(&observed, 72),
            target: native_hash(&observed, 80),
            parent_time: native_word(&observed, 112),
        }),
        _ => return Err(Error::from("SCHEDULE_HIA_COMPOSED_APPEND_MISMATCH")),
    };
    let publication = AcceptedAppendProjection {
        anchor,
        point: Point {
            block: native_hash(&observed, 120),
            height: native_word(&observed, 152),
            timestamp: native_word(&observed, 160),
            target: native_hash(&observed, 168),
        },
        work: Work::from_bytes(
            observed[200..264]
                .try_into()
                .expect("bounded private checked work"),
        ),
    };
    ensure(
        publication == original,
        "SCHEDULE_HIA_COMPOSED_APPEND_MISMATCH",
    )?;
    Ok(publication)
}

#[cfg(feature = "hia-research-schedule-precheck-native")]
fn native_window_projection(
    prior: &[Point],
    prior_maximum: u64,
    accepted: u64,
) -> Result<(u64, u64)> {
    ensure(!prior.is_empty(), "SCHEDULE_HISTORY")?;
    let prior = &prior[prior.len().saturating_sub(11)..];
    let mut frame = [0; 120];
    frame[..8].copy_from_slice(b"NWSW0001");
    put_native_word(&mut frame, 8, prior.len() as u64);
    put_native_word(&mut frame, 16, prior_maximum);
    put_native_word(&mut frame, 24, accepted);
    let mut chronological: Vec<u64> = prior.iter().map(|p| p.timestamp).collect();
    for (i, time) in chronological.iter().enumerate() {
        put_native_word(&mut frame, 32 + 8 * i, *time);
    }
    let observed = schedule_composed_native::window(&frame)?;
    chronological.push(accepted);
    if chronological.len() > 11 {
        chronological.remove(0);
    }
    let mut sorted = chronological.clone();
    sorted.sort_unstable();
    let mut expected = [0; schedule_composed_native::WINDOW_BYTES];
    put_native_word(&mut expected, 0, chronological.len() as u64);
    put_native_word(&mut expected, 8, sorted[sorted.len() / 2]);
    put_native_word(&mut expected, 16, prior_maximum.max(accepted));
    for (i, time) in chronological.iter().enumerate() {
        put_native_word(&mut expected, 24 + 8 * i, *time);
    }
    ensure(
        observed == expected,
        "SCHEDULE_HIA_COMPOSED_WINDOW_MISMATCH",
    )?;
    Ok((native_word(&observed, 8), native_word(&observed, 16)))
}

#[cfg(feature = "hia-research-schedule-precheck-native")]
fn reconcile_native_history_precheck(
    original: Result<(u64, u64)>,
    observed: Result<history_precheck_native::Observation>,
) -> Result<(u64, u64)> {
    // Run the observation before this function. An authoritative refusal must
    // keep its exact first error, including when the optional executable
    // disagrees or fails. Only an original acceptance needs native acceptance.
    let expected = original?;
    match observed? {
        history_precheck_native::Observation::Accepted(candidate, branch)
            if (candidate, branch) == expected =>
        {
            Ok((candidate, branch))
        }
        _ => Err(Error::from("SCHEDULE_HIA_PRECHECK_MISMATCH")),
    }
}

fn check_link(config: &ProfileInputs, header: &Header, parent: Point) -> Result<()> {
    ensure(
        header.network == config.network && header.parameters == config.parameters,
        "SCHEDULE_NAMESPACE",
    )?;
    ensure(header.parent == parent.block, "SCHEDULE_PARENT")?;
    ensure(
        parent.height.checked_add(1) == Some(header.height) && header.height <= MAX_RESEARCH_HEIGHT,
        "SCHEDULE_HEIGHT",
    )
}

fn median(points: &[Point]) -> u64 {
    let mut times: Vec<_> = points.iter().rev().take(11).map(|p| p.timestamp).collect();
    times.sort_unstable();
    times[times.len() / 2]
}

fn check_historical_time(
    config: &ProfileInputs,
    header: &Header,
    parent: Point,
    median: u64,
) -> Result<()> {
    let new_rule = match config.policy {
        Policy::FixedTarget => true,
        Policy::AnchoredAsert {
            activation_height, ..
        } => header.height > activation_height,
    };
    if new_rule {
        ensure(
            header.timestamp >= parent.timestamp,
            "SCHEDULE_TIME_NONDECREASING",
        )?;
    }
    ensure(header.timestamp > median, "SCHEDULE_TIME_MTP")
}

fn branch_anchor(profile: &Profile, points: &[Point]) -> Result<Option<Anchor>> {
    let Policy::AnchoredAsert {
        activation_height, ..
    } = profile.inputs.policy
    else {
        return Ok(None);
    };
    let height = usize::try_from(activation_height).map_err(|_| "SCHEDULE_PARAMETERS")?;
    let Some(anchor) = points.get(height) else {
        return Ok(None);
    };
    let parent = points.get(height - 1).ok_or("SCHEDULE_ANCHOR_PARENT")?;
    Ok(Some(Anchor {
        key: AnchorKey {
            profile: profile.id,
            block: anchor.block,
        },
        height: anchor.height,
        target: anchor.target,
        parent_time: parent.timestamp,
    }))
}

fn required(profile: &Profile, points: &[Point]) -> Result<Hash> {
    let parent = points.last().ok_or("SCHEDULE_HISTORY")?;
    let height = parent.height.checked_add(1).ok_or("SCHEDULE_HEIGHT")?;
    ensure(height <= MAX_RESEARCH_HEIGHT, "SCHEDULE_HORIZON")?;
    let config = &profile.inputs;
    match config.policy {
        Policy::FixedTarget => Ok(config.initial_target),
        Policy::AnchoredAsert {
            activation_height,
            half_life_seconds,
        } => {
            if height <= activation_height {
                if height % config.legacy_interval != 0 {
                    return Ok(parent.target);
                }
                let index = usize::try_from(height - config.legacy_interval)
                    .map_err(|_| "SCHEDULE_HISTORY")?;
                return consensus::retarget(
                    parent.target,
                    points.get(index).ok_or("SCHEDULE_HISTORY")?.timestamp,
                    parent.timestamp,
                    config.legacy_interval,
                    config.spacing_seconds,
                    config.pow_limit,
                );
            }
            let anchor = branch_anchor(profile, points)?.ok_or("SCHEDULE_ANCHOR")?;
            asert_target(AsertInputs {
                anchor_target: anchor.target,
                time_delta: i128::from(parent.timestamp) - i128::from(anchor.parent_time),
                intervals: height - anchor.height,
                spacing_seconds: config.spacing_seconds,
                half_life_seconds,
                pow_limit: config.pow_limit,
            })
        }
    }
}

/// Integer-only inputs for a full 256-bit target, without BCH nBits rounding.
#[derive(Clone, Copy, Debug)]
pub struct AsertInputs {
    pub anchor_target: Hash,
    pub time_delta: i128,
    pub intervals: u64,
    pub spacing_seconds: u64,
    pub half_life_seconds: u64,
    pub pow_limit: Hash,
}

pub fn asert_target(input: AsertInputs) -> Result<Hash> {
    ensure(
        input.anchor_target != [0; 32]
            && input.anchor_target <= input.pow_limit
            && input.intervals > 0
            && input.spacing_seconds > 0
            && input.half_life_seconds > 0
            && (-i128::from(u64::MAX)..=i128::from(u64::MAX)).contains(&input.time_delta),
        "SCHEDULE_ASERT_PARAMETERS",
    )?;
    let ideal = i128::from(input.spacing_seconds)
        .checked_mul(i128::from(input.intervals))
        .ok_or("SCHEDULE_ASERT_I128_RANGE")?;
    let scaled = input
        .time_delta
        .checked_sub(ideal)
        .and_then(|value| value.checked_mul(65536))
        .ok_or("SCHEDULE_ASERT_I128_RANGE")?;
    // Rust signed division truncates toward zero; decomposition then floors.
    let exponent = scaled / i128::from(input.half_life_seconds);
    let shifts = exponent.div_euclid(65536) - 16;
    let fraction = exponent.rem_euclid(65536) as u128;
    let factor = 65536
        + ((195766423245049 * fraction
            + 971821376 * fraction * fraction
            + 5127 * fraction * fraction * fraction
            + (1_u128 << 47))
            >> 48);
    let one = Work::from_target({
        let mut bytes = [0; 32];
        bytes[31] = 1;
        bytes
    });
    if shifts <= -512 {
        return one.target();
    }
    if shifts >= 256 {
        return Ok(input.pow_limit);
    }
    let value = Work::from_target(input.anchor_target).mul_small(factor as u64)?;
    let Some(adjusted) = shift_work(value, shifts) else {
        return Ok(input.pow_limit);
    };
    adjusted
        .max(one)
        .min(Work::from_target(input.pow_limit))
        .target()
}

// A bounded 512-bit shift, independent of CPU/language oversized-shift rules.
// None means positive overflow, which has the unambiguous pow-limit outcome.
fn shift_work(value: Work, shift: i128) -> Option<Work> {
    let bytes = value.bytes();
    let mut out = [0_u8; 64];
    for bit in 0..512 {
        if bytes[63 - bit / 8] & (1 << (bit % 8)) == 0 {
            continue;
        }
        let destination = bit as i128 + shift;
        if destination >= 512 {
            return None;
        }
        if destination >= 0 {
            let destination = destination as usize;
            out[63 - destination / 8] |= 1 << (destination % 8);
        }
    }
    Some(Work::from_bytes(out))
}

fn replay(
    challenge: Hash,
    header: &Header,
    proof: &[u8],
    progress: &mut impl FnMut() -> Result<()>,
) -> Result<()> {
    match pon_work::verify_with_progress(
        challenge,
        header.work_task,
        header.target,
        proof,
        &mut |_| progress(),
    ) {
        Ok(_) => Ok(()),
        Err(VerificationError::Cancelled(error)) => Err(error),
        Err(VerificationError::Relation(error)) => Err(Error::from(format!("WORK:{error:?}"))),
    }
}

/// Read-only bridge from one original native parent path. Every retrieved W1
/// proof is replayed in its actual PNH1/PGH2 domain before schedule reconstruction.
/// This rechecks no State transition and grants no snapshot/transaction authority.
/// A current native history that violates the proposal is an ordinary refusal;
/// its existence must never be hidden by changing the expected profile.
pub fn inspect_retained_branch(
    node: &Node,
    profile: &Profile,
    parent: Hash,
    progress: &mut impl FnMut() -> Result<()>,
) -> Result<CheckedBranchSchedule> {
    ensure(
        Profile::for_node(node.settings(), profile.inputs.policy)? == *profile,
        "SCHEDULE_NODE_CONTEXT",
    )?;
    let mut id = parent;
    let mut rows = Vec::new();
    while id != profile.inputs.genesis {
        progress()?;
        ensure(
            rows.len() < MAX_RESEARCH_HEIGHT as usize - 1,
            "SCHEDULE_HORIZON",
        )?;
        let header = match profile.inputs.wire {
            NativeWire::Pnh1 => {
                let packet = node.packet(id)?;
                replay(
                    packet.header.challenge(),
                    &packet.header,
                    &packet.proof,
                    progress,
                )?;
                packet.header
            }
            NativeWire::Pgh2 => {
                let packet = node.growth_packet(id)?;
                replay(
                    packet.header.challenge(),
                    &packet.header.ledger,
                    &packet.proof,
                    progress,
                )?;
                packet.header.ledger
            }
        };
        ensure(
            node.parent_height(id)? == header.height,
            "SCHEDULE_STORED_HEIGHT",
        )?;
        rows.push(HistoryHeader { block: id, header });
        id = rows.last().ok_or("SCHEDULE_HISTORY")?.header.parent;
    }
    progress()?;
    CheckedBranchSchedule::from_parent_first(profile, parent, &rows)
}

#[cfg(test)]
mod incremental_boundary_tests {
    use super::*;

    #[test]
    fn terminal_arithmetic_fixture_accepts_one_complete_w1_then_refuses_successor() {
        let profile = Profile::new(ProfileInputs {
            network: [1; 32],
            parameters: [2; 32],
            genesis: [3; 32],
            genesis_time: 1000,
            initial_target: [255; 32],
            pow_limit: [255; 32],
            legacy_interval: 16,
            spacing_seconds: 10,
            future_skew_seconds: 120,
            wire: NativeWire::Pnh1,
            policy: Policy::FixedTarget,
        })
        .unwrap();
        let mut prefix = IncrementalWorkSchedule::new(&profile);

        // Private arithmetic boundary fixture only. These 4095 prefix IDs are
        // synthetic; this test does NOT claim 4096 complete proof executions.
        // There is deliberately no production API for importing this state.
        let work = consensus::required_work([255; 32]).unwrap();
        for height in 1..MAX_RESEARCH_HEIGHT {
            let block = hash(b"incremental-boundary-fixture", &[&height.to_le_bytes()]);
            prefix.points.push(Point {
                block,
                height,
                timestamp: 1000 + height,
                target: [255; 32],
            });
            prefix.seen.insert(block);
            prefix.cumulative_work = prefix.cumulative_work.checked_add(work).unwrap();
            prefix.max_ancestor_time = 1000 + height;
        }
        let before = prefix.cumulative_work();
        let (a, b) = crate::maintenance();
        let header = Header {
            network: profile.inputs.network,
            parameters: profile.inputs.parameters,
            parent: prefix.tip(),
            height: MAX_RESEARCH_HEIGHT,
            timestamp: 1000 + MAX_RESEARCH_HEIGHT,
            target: prefix.next_context().unwrap().required_target(),
            miner: [4; 32],
            transactions: sequence_root("transactions", &[]),
            state: [6; 32],
            receipts: [7; 32],
            work_task: pon_work::task_id(&a, &b).unwrap(),
            nonce: 0,
        };
        let proof = pon_work::prove(header.challenge(), &a, &b).unwrap();
        let packet = Packet {
            header,
            transactions: vec![],
            proof,
        };
        let accepted = prefix.append_pnh1_packet(&packet, &mut || Ok(())).unwrap();
        assert_eq!(prefix.height(), MAX_RESEARCH_HEIGHT);
        assert_eq!(prefix.tip(), accepted.block());
        assert_eq!(prefix.cumulative_work(), before.checked_add(work).unwrap());
        assert_eq!(
            prefix.next_context().unwrap_err().to_string(),
            "SCHEDULE_HORIZON"
        );

        let terminal = prefix.clone();
        let mut successor = packet.clone();
        successor.header.parent = prefix.tip();
        successor.header.height += 1;
        successor.header.timestamp += 1;
        let mut callbacks = 0;
        assert_eq!(
            prefix
                .append_pnh1_packet(&successor, &mut || {
                    callbacks += 1;
                    Ok(())
                })
                .unwrap_err()
                .to_string(),
            "SCHEDULE_HORIZON"
        );
        assert_eq!(callbacks, 0);
        assert_eq!(prefix, terminal);
        assert_eq!(
            prefix
                .append_pnh1_packet(&packet, &mut || Ok(()))
                .unwrap_err()
                .to_string(),
            "SCHEDULE_DUPLICATE_BLOCK"
        );
        assert_eq!(prefix, terminal);
    }
}

#[cfg(all(test, feature = "hia-research-schedule-precheck-native"))]
mod hia_history_precheck_tests {
    use super::*;
    use history_precheck_native::Observation;

    #[test]
    fn authoritative_refusals_and_native_disagreement_fail_closed() {
        assert_eq!(
            reconcile_native_history_precheck(
                Ok((0, u64::MAX)),
                Ok(Observation::Accepted(0, u64::MAX))
            )
            .unwrap(),
            (0, u64::MAX)
        );
        assert!(
            reconcile_native_history_precheck(Ok((1, 2)), Ok(Observation::Accepted(1, 3))).is_err()
        );
        assert!(
            reconcile_native_history_precheck(Ok((1, 2)), Ok(Observation::Refused(32))).is_err()
        );
        assert!(
            reconcile_native_history_precheck(Ok((1, 2)), Err(Error::from("NATIVE_FAILED")))
                .is_err()
        );
        for observed in [
            Ok(Observation::Accepted(0, 0)),
            Ok(Observation::Refused(37)),
            Err(Error::from("NATIVE_FAILED")),
        ] {
            assert_eq!(
                reconcile_native_history_precheck(Err(Error::from("SCHEDULE_NAMESPACE")), observed)
                    .unwrap_err()
                    .to_string(),
                Error::from("SCHEDULE_NAMESPACE").to_string()
            );
        }
    }

    #[test]
    fn selected_real_child_observes_exact_order_and_default_never_launches() {
        let profile = Profile::new(ProfileInputs {
            network: [1; 32],
            parameters: [2; 32],
            genesis: [3; 32],
            genesis_time: u64::MAX - 10,
            initial_target: [0x7f; 32],
            pow_limit: [0x7f; 32],
            legacy_interval: 16,
            spacing_seconds: 10,
            future_skew_seconds: u64::MAX,
            wire: NativeWire::Pnh1,
            policy: Policy::FixedTarget,
        })
        .unwrap();
        let context = CheckedBranchSchedule::from_parent_first(&profile, [3; 32], &[]).unwrap();
        let selected = HistoryPrecheckProfile::HiaSelfhostChecked;
        let header = Header {
            network: [1; 32],
            parameters: [2; 32],
            parent: [3; 32],
            height: 1,
            timestamp: u64::MAX,
            target: [0x7f; 32],
            miner: [4; 32],
            transactions: [5; 32],
            state: [6; 32],
            receipts: [7; 32],
            work_task: [8; 32],
            nonce: 0,
        };
        let (initial, _) = history_precheck_native::test_observation();
        let original = context.check_historical_header(&header).unwrap();
        assert_eq!(history_precheck_native::test_observation().0, initial);
        assert_eq!(
            context
                .check_historical_header_with_precheck_profile(&header, selected)
                .unwrap(),
            original
        );
        assert_eq!(
            history_precheck_native::test_observation(),
            (initial + 1, Some(Observation::Accepted(0, 0)))
        );
        for code in 32..=37 {
            let mut bad = header.clone();
            // Keep all applicable later faults to verify first-error priority.
            if code <= 32 {
                bad.network = [0; 32];
            }
            if code <= 33 {
                bad.parent = [0; 32];
            }
            if code <= 34 {
                bad.height = u64::MAX;
            }
            if code <= 35 {
                bad.target = [0; 32];
            }
            bad.timestamp = if code <= 36 {
                u64::MAX - 11
            } else {
                u64::MAX - 10
            };
            let before = history_precheck_native::test_observation().0;
            let error = context
                .check_historical_header(&bad)
                .unwrap_err()
                .to_string();
            assert_eq!(history_precheck_native::test_observation().0, before);
            assert_eq!(
                context
                    .check_historical_header_with_precheck_profile(&bad, selected)
                    .unwrap_err()
                    .to_string(),
                error
            );
            assert_eq!(
                history_precheck_native::test_observation(),
                (before + 1, Some(Observation::Refused(code)))
            );
        }
    }

    #[test]
    fn selected_context_observes_native_route_and_window_without_default_launch() {
        let profile = Profile::new(ProfileInputs {
            network: [1; 32],
            parameters: [2; 32],
            genesis: [3; 32],
            genesis_time: 1000,
            initial_target: [0x7f; 32],
            pow_limit: [0x7f; 32],
            legacy_interval: 16,
            spacing_seconds: 10,
            future_skew_seconds: 120,
            wire: NativeWire::Pnh1,
            policy: Policy::FixedTarget,
        })
        .unwrap();
        let selected = HistoryPrecheckProfile::HiaSelfhostChecked;
        let initial = schedule_composed_native::test_calls();
        let original = CheckedBranchSchedule::from_parent_first(&profile, [3; 32], &[]).unwrap();
        assert_eq!(schedule_composed_native::test_calls(), initial);
        assert_eq!(
            CheckedBranchSchedule::from_parent_first_with_precheck_profile(
                &profile,
                [3; 32],
                &[],
                selected
            )
            .unwrap(),
            original
        );
        assert_eq!(
            schedule_composed_native::test_calls(),
            (initial.0 + 2, initial.1)
        );
        let header = Header {
            network: [1; 32],
            parameters: [2; 32],
            parent: [3; 32],
            height: 1,
            timestamp: 1001,
            target: [0x7f; 32],
            miner: [4; 32],
            transactions: [5; 32],
            state: [6; 32],
            receipts: [7; 32],
            work_task: [8; 32],
            nonce: 0,
        };
        original.check_historical_header(&header).unwrap();
        let rows = [HistoryHeader {
            block: [9; 32],
            header,
        }];
        let next = CheckedBranchSchedule::from_parent_first(&profile, [9; 32], &rows).unwrap();
        assert_eq!(
            schedule_composed_native::test_calls(),
            (initial.0 + 2, initial.1)
        );
        assert_eq!(
            CheckedBranchSchedule::from_parent_first_with_precheck_profile(
                &profile, [9; 32], &rows, selected
            )
            .unwrap(),
            next
        );
        assert_eq!(
            schedule_composed_native::test_calls(),
            (initial.0 + 4, initial.1 + 1)
        );
    }
}
