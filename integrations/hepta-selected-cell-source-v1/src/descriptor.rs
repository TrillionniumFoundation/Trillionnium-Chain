use codex_hepta_types::Digest32;
use trnm_data_availability::cell::CellBep52ReleaseContentPlanV3;

use crate::{SelectedCellSourceErrorV1 as Error, SourceResultV1};

pub const SELECTED_CELL_SOURCE_PROFILE_V1: &str = "trnm-hepta-selected-cell-source-v1";
const MAGIC: &[u8] = b"TRNM/HeptaSelectedCellSource/v1\0";
const DIGEST_PROFILE: &[u8] = b"hepta-raw-payload-sha256+trnm-tcv2-sha512-v1";
pub const DESCRIPTOR_BYTES_V1: usize = MAGIC.len() + 32 + 4 * 64 + 5 * 32 + 2 * 8 + 2;

/// The compatibility tag is inside the existing signed artifact manifest.
/// The old Hepta content_digest continues to hash this entire raw payload.
pub fn selected_cell_source_compatibility_v1() -> Digest32 {
    Digest32::of_bytes(SELECTED_CELL_SOURCE_PROFILE_V1.as_bytes())
}

/// A data descriptor, not a proof. Only an actual selected, loaded artifact can
/// be admitted by SelectedCellSourceOwnerV1. Fields have one fixed ordering and
/// exact length; there are no optional or extension fields in this version.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HeptaSelectedCellSourceDescriptorV1 {
    plan: [u8; 64],
    content: [u8; 64],
    transport: [u8; 64],
    version: [u8; 64],
    model_root: [u8; 32],
    model_closure: [u8; 32],
    environment_closure: [u8; 32],
    model_profile: [u8; 32],
    environment_profile: [u8; 32],
    model_generation: u64,
    environment_generation: u64,
    members: u16,
}

impl HeptaSelectedCellSourceDescriptorV1 {
    pub fn from_plan(plan: &CellBep52ReleaseContentPlanV3) -> SourceResultV1<Self> {
        plan.content().validate().map_err(Error::transport)?;
        let version = plan.content().version();
        let model = version.model().closure();
        let environment = version.environment();
        let result = Self {
            plan: plan.commitment(),
            content: plan.content().commitment(),
            transport: plan.transport().commitment(),
            version: version.commitment(),
            model_root: version.model().id(),
            model_closure: model.id(),
            environment_closure: environment.id(),
            model_profile: model.loader_profile(),
            environment_profile: environment.loader_profile(),
            model_generation: model.selected_generation(),
            environment_generation: environment.selected_generation(),
            members: u16::try_from(version.manifests().len())
                .map_err(|_| Error::Descriptor("member count"))?,
        };
        result.validate()?;
        Ok(result)
    }

    pub fn plan_commitment(&self) -> [u8; 64] {
        self.plan
    }
    pub fn content_commitment(&self) -> [u8; 64] {
        self.content
    }

    fn validate(&self) -> SourceResultV1<()> {
        if [self.plan, self.content, self.transport, self.version].contains(&[0; 64])
            || [
                self.model_root,
                self.model_closure,
                self.environment_closure,
                self.model_profile,
                self.environment_profile,
            ]
            .contains(&[0; 32])
            || self.model_generation == 0
            || self.environment_generation == 0
            || !(1..=512).contains(&self.members)
        {
            return Err(Error::Descriptor("zero root or invalid bounded field"));
        }
        Ok(())
    }

    pub fn encode(&self) -> Vec<u8> {
        let mut bytes = Vec::with_capacity(DESCRIPTOR_BYTES_V1);
        bytes.extend_from_slice(MAGIC);
        bytes.extend_from_slice(Digest32::of_bytes(DIGEST_PROFILE).as_array());
        for root in [self.plan, self.content, self.transport, self.version] {
            bytes.extend_from_slice(&root);
        }
        for root in [
            self.model_root,
            self.model_closure,
            self.environment_closure,
            self.model_profile,
            self.environment_profile,
        ] {
            bytes.extend_from_slice(&root);
        }
        bytes.extend_from_slice(&self.model_generation.to_be_bytes());
        bytes.extend_from_slice(&self.environment_generation.to_be_bytes());
        bytes.extend_from_slice(&self.members.to_be_bytes());
        bytes
    }

    pub fn decode(bytes: &[u8]) -> SourceResultV1<Self> {
        if bytes.len() != DESCRIPTOR_BYTES_V1 || !bytes.starts_with(MAGIC) {
            return Err(Error::Descriptor("exact length and namespace"));
        }
        let mut input = Input {
            bytes,
            offset: MAGIC.len(),
        };
        if input.take::<32>()? != Digest32::of_bytes(DIGEST_PROFILE).into_array() {
            return Err(Error::Descriptor("digest mapping profile"));
        }
        let result = Self {
            plan: input.take()?,
            content: input.take()?,
            transport: input.take()?,
            version: input.take()?,
            model_root: input.take()?,
            model_closure: input.take()?,
            environment_closure: input.take()?,
            model_profile: input.take()?,
            environment_profile: input.take()?,
            model_generation: u64::from_be_bytes(input.take()?),
            environment_generation: u64::from_be_bytes(input.take()?),
            members: u16::from_be_bytes(input.take()?),
        };
        result.validate()?;
        Ok(result)
    }

    pub(crate) fn check_plan(&self, plan: &CellBep52ReleaseContentPlanV3) -> SourceResultV1<()> {
        if self != &Self::from_plan(plan)? {
            return Err(Error::Descriptor(
                "selected full model/environment plan mismatch",
            ));
        }
        Ok(())
    }
}

struct Input<'a> {
    bytes: &'a [u8],
    offset: usize,
}
impl Input<'_> {
    fn take<const N: usize>(&mut self) -> SourceResultV1<[u8; N]> {
        let end = self
            .offset
            .checked_add(N)
            .ok_or(Error::Descriptor("length overflow"))?;
        let value = self
            .bytes
            .get(self.offset..end)
            .ok_or(Error::Descriptor("truncated field"))?
            .try_into()
            .map_err(|_| Error::Descriptor("field width"))?;
        self.offset = end;
        Ok(value)
    }
}
