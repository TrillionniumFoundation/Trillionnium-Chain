//! Strict bounded decoding of the existing native PFT observation bytes.
//! Decoding is content checking only; the Node separately audits original owners.
use super::*;
use serde::{de::DeserializeOwned, Deserialize, Serialize};

pub(super) struct Decoded {
    pub binding: NativeTaskOperationBindingV2,
    pub contract: FundedServiceContractV1,
    pub source_row: Value,
    pub begin: Anchor,
    pub checkpoint: NativeTaskOperationCheckpointV2,
    pub request: NativePftTaskRequestV1,
    pub selection_revision: u64,
    pub model_generation: u64,
    pub shape: [u32; 2],
    pub output: Vec<u8>,
    pub preimage: Vec<u8>,
}

struct Reader<'a> {
    raw: &'a [u8],
    position: usize,
}
impl<'a> Reader<'a> {
    fn take(&mut self, length: usize) -> Result<&'a [u8]> {
        let end = self
            .position
            .checked_add(length)
            .ok_or("PFT_RESULT_LENGTH")?;
        let bytes = self
            .raw
            .get(self.position..end)
            .ok_or("PFT_RESULT_LENGTH")?;
        self.position = end;
        Ok(bytes)
    }
    fn array<const N: usize>(&mut self) -> Result<[u8; N]> {
        self.take(N)?
            .try_into()
            .map_err(|_| "PFT_RESULT_LENGTH".into())
    }
    fn u32(&mut self) -> Result<u32> {
        Ok(u32::from_le_bytes(self.array()?))
    }
    fn u64(&mut self) -> Result<u64> {
        Ok(u64::from_le_bytes(self.array()?))
    }
    fn field(&mut self, maximum: usize) -> Result<&'a [u8]> {
        let length = self.u32()? as usize;
        ensure(length <= maximum, "PFT_RESULT_FIELD_CAPACITY")?;
        self.take(length)
    }
    fn finish(&self) -> Result<()> {
        ensure(self.position == self.raw.len(), "PFT_RESULT_TRAILING_BYTES")
    }
}
fn typed_json<T: DeserializeOwned + Serialize>(raw: &[u8]) -> Result<T> {
    let value: T = serde_json::from_slice(raw)?;
    ensure(
        canonical(&serde_json::to_value(&value)?)? == raw,
        "PFT_RESULT_CANONICAL_JSON",
    )?;
    Ok(value)
}
fn request(raw: &[u8]) -> Result<NativePftTaskRequestV1> {
    use crate::pft_native_loader_v1::PftNativeExpectationsV1;
    use crate::pft_readout_f64_v1 as core;
    use trnm_data_availability::cell::CellExecutionBoundaryV1;
    ensure(
        raw.len() <= MAX_REQUEST_PREIMAGE_BYTES,
        "PFT_RESULT_REQUEST_CAPACITY",
    )?;
    let mut reader = Reader { raw, position: 0 };
    let domain = b"trnm.pft.native-task-invocation.v1\0";
    ensure(
        reader.take(domain.len())? == domain,
        "PFT_RESULT_REQUEST_DOMAIN",
    )?;
    for label in [
        PROFILE,
        loader::PROFILE,
        core::MODEL_SCHEMA,
        core::INPUT_SCHEMA,
        core::FAMILY,
        core::PROFILE,
    ] {
        ensure(
            reader.field(256)? == label.as_bytes(),
            "PFT_RESULT_REQUEST_PROFILE",
        )?;
    }
    let version = reader.array::<64>()?;
    let pins: Vec<[u8; 32]> = (0..26).map(|_| reader.array()).collect::<Result<_>>()?;
    let dimension = reader.u32()?;
    let outputs = reader.u32()?;
    let rows = reader.u32()?;
    let input_dimension = reader.u32()?;
    reader.finish()?;
    let value = NativePftTaskRequestV1::new(
        version,
        CellExecutionBoundaryV1 {
            network: pins[0],
            consensus: pins[1],
            fees: pins[2],
            root_authority: pins[3],
            node_software: pins[4],
            protocol_configuration: pins[5],
        },
        PftNativeExpectationsV1 {
            profile: loader::PROFILE.into(),
            model: core::PftModelDescriptorV1 {
                schema: core::MODEL_SCHEMA.into(),
                family: core::FAMILY.into(),
                numeric_profile: core::PROFILE.into(),
                candidate_sha256: pins[6],
                contract_sha256: pins[7],
                head: pins[8],
                weight_sha256: pins[9],
                feature_program_sha256: pins[10],
                normalization_sha256: pins[11],
                time_semantics_sha256: pins[12],
                dimension,
                outputs,
            },
            input: core::PftInputDescriptorV1 {
                schema: core::INPUT_SCHEMA.into(),
                candidate_sha256: pins[13],
                weight_sha256: pins[14],
                contract_sha256: pins[15],
                feature_program_sha256: pins[16],
                normalization_sha256: pins[17],
                time_semantics_sha256: pins[18],
                request_id: pins[19],
                source_sha256: pins[20],
                row_ids_sha256: pins[21],
                feature_packet_sha256: pins[22],
                rows,
                dimension: input_dimension,
            },
            parent_model_sha256: pins[23],
            objective_sha256: pins[24],
            feature_binary_sha256: pins[25],
        },
    )?;
    ensure(value.preimage() == raw, "PFT_RESULT_REQUEST_CANONICAL")?;
    Ok(value)
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Configuration {
    network: Hash,
    parameters: Hash,
    genesis: Hash,
    max_records: u32,
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Checkpoint {
    configuration: Configuration,
    sequence: u64,
    root: Hash,
}

pub(super) fn decode(raw: &[u8]) -> Result<Decoded> {
    use trnm_service_settlement::native_budget::NativeBudgetConfigV1;
    ensure(
        !raw.is_empty() && raw.len() <= MAX_OBSERVATION_PREIMAGE_BYTES,
        "PFT_RESULT_CAPACITY",
    )?;
    let mut reader = Reader { raw, position: 0 };
    let domain = b"trnm.pft.native-task-observation.v1\0";
    ensure(reader.take(domain.len())? == domain, "PFT_RESULT_DOMAIN")?;
    let request = request(reader.field(MAX_REQUEST_PREIMAGE_BYTES)?)?;
    let binding = NativeTaskOperationBindingV2::decode(reader.field(512)?).map_err(budget_error)?;
    let contract: FundedServiceContractV1 = typed_json(reader.field(8192)?)?;
    contract
        .validate()
        .map_err(|error| Error::from(format!("PFT_RESULT_CONTRACT:{error:?}")))?;
    let source_row: Value = typed_json(reader.field(16 * 1024)?)?;
    ensure(source_row.is_object(), "PFT_RESULT_SOURCE_ROW")?;
    let begin: Anchor = typed_json(reader.field(4096)?)?;
    let checkpoint: Checkpoint = typed_json(reader.field(2048)?)?;
    ensure(
        (1..=65_536).contains(&checkpoint.configuration.max_records)
            && checkpoint.sequence >= 2
            && checkpoint.sequence <= u64::from(checkpoint.configuration.max_records) * 6
            && checkpoint.configuration.network == begin.network
            && checkpoint.configuration.parameters == begin.parameters
            && checkpoint.configuration.genesis == begin.genesis,
        "PFT_RESULT_CHECKPOINT_CONTEXT",
    )?;
    let checkpoint = NativeTaskOperationCheckpointV2 {
        configuration: NativeBudgetConfigV1 {
            network: checkpoint.configuration.network,
            parameters: checkpoint.configuration.parameters,
            genesis: checkpoint.configuration.genesis,
            max_records: checkpoint.configuration.max_records,
        },
        sequence: checkpoint.sequence,
        root: checkpoint.root,
    };
    ensure(
        reader.array::<64>()? == request.version(),
        "PFT_RESULT_VERSION",
    )?;
    let selection_revision = reader.u64()?;
    let model_generation = reader.u64()?;
    let shape = [reader.u32()?, reader.u32()?];
    ensure(
        shape
            == [
                request.expectations().input.rows,
                request.expectations().model.outputs,
            ],
        "PFT_RESULT_OUTPUT_SHAPE",
    )?;
    let output = reader.field(256 * 32 * 8)?.to_vec();
    ensure(
        output.len() == shape[0] as usize * shape[1] as usize * 8,
        "PFT_RESULT_OUTPUT_LENGTH",
    )?;
    ensure(
        output.chunks_exact(8).all(|chunk| {
            let mut bytes = [0_u8; 8];
            bytes.copy_from_slice(chunk);
            f64::from_le_bytes(bytes).is_finite()
        }),
        "PFT_RESULT_OUTPUT_NUMERIC",
    )?;
    reader.finish()?;
    let frozen = request.commitments();
    ensure(
        contract.request == frozen.request()
            && contract.model == frozen.model()
            && contract.input == frozen.input()
            && contract.output_spec == frozen.output_spec()
            && contract.qualified_work == frozen.qualified_work()
            && contract.evaluation_protocol == frozen.evaluation_protocol()
            && contract.provider == binding.beneficiary
            && binding.target_scope == frozen.request(),
        "PFT_RESULT_FROZEN_INVOCATION",
    )?;
    ensure(
        matches!(&binding.resource_cap, NativeBudgetResourcesV1::Evaluation {
            evaluation_cpu_ns, evaluated_examples,
        } if *evaluation_cpu_ns > 0 && *evaluated_examples >= u64::from(shape[0])),
        "PFT_RESULT_EVALUATION_CAP",
    )?;
    Ok(Decoded {
        binding,
        contract,
        source_row,
        begin,
        checkpoint,
        request,
        selection_revision,
        model_generation,
        shape,
        output,
        preimage: raw.to_vec(),
    })
}
