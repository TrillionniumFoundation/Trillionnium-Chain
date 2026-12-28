//! Reuse only a successful metadata admission of this exact immutable plan.
//! Neither payload readback nor any live operation-owner check is cached.

use crate::cell::{
    CellLoaderContextV1, CellResultV1, CellVersionLoaderContextV1, CellVersionManifestV1,
};

/// The version is borrowed immutably for the entire session. Its metadata and
/// nested manifests have private fields and no interior mutability. Together
/// with exact owner inputs, that makes the successful metadata result stable.
/// This private value is not an authorization, freshness, or availability token.
pub(super) struct ValidatedLoaderInputs<'a> {
    version: &'a CellVersionManifestV1,
    commitment: [u8; 64],
    model: CellLoaderContextV1,
    environment: CellLoaderContextV1,
}

impl<'a> ValidatedLoaderInputs<'a> {
    pub(super) fn new(
        version: &'a CellVersionManifestV1,
        expected: &CellVersionLoaderContextV1<'_>,
    ) -> CellResultV1<Self> {
        version.verify_for_loader(expected)?;
        let CellVersionLoaderContextV1 {
            commitment,
            model,
            environment,
        } = expected;
        Ok(Self {
            version,
            commitment: *commitment,
            model: (*model).clone(),
            environment: (*environment).clone(),
        })
    }

    pub(super) fn verify_current(
        &self,
        expected: &CellVersionLoaderContextV1<'_>,
    ) -> CellResultV1<()> {
        let CellVersionLoaderContextV1 {
            commitment,
            model,
            environment,
        } = expected;
        if *commitment == self.commitment
            && same_owner_inputs(&self.model, model)
            && same_owner_inputs(&self.environment, environment)
        {
            Ok(())
        } else {
            // Changed inputs retain the original acceptance rules, error
            // ordering and budget checks, including valid policy changes.
            self.version.verify_for_loader(expected)
        }
    }
}

fn same_owner_inputs(accepted: &CellLoaderContextV1, current: &CellLoaderContextV1) -> bool {
    // Exhaustive patterns make a new owner field a compile-time review point.
    let CellLoaderContextV1 {
        closure_id,
        context,
        selected_generation,
        loader_profile,
        required_roles,
        max_payload_bytes,
        max_chunks,
    } = current;
    accepted.closure_id == *closure_id
        && accepted.context == *context
        && accepted.selected_generation == *selected_generation
        && accepted.loader_profile == *loader_profile
        && accepted.required_roles == *required_roles
        && accepted.max_payload_bytes == *max_payload_bytes
        && accepted.max_chunks == *max_chunks
}
