// The test inserts the complete, hash-bound original check_current method.
// This adapter only reconstructs immutable typed state and maps its result.
use std::{
    collections::BTreeMap,
    io::{self, Read, Write},
};

struct SnapshotRoot {
    generation: u64,
    expires_at: u64,
}

struct Guard {
    root: SnapshotRoot,
    checkpoint: ReleaseDigestV1,
    time_floor: u64,
    current: BTreeMap<PqReleaseRoleV1, CurrentPqReleaseV1>,
}

impl Guard {
    // EXACT_ORIGINAL_CURRENT_METHOD

    fn observed_fields(&self) -> Vec<u8> {
        let mut bytes = Vec::new();
        bytes.extend(self.root.generation.to_le_bytes());
        bytes.extend(self.root.expires_at.to_le_bytes());
        bytes.extend(self.checkpoint);
        bytes.extend(self.time_floor.to_le_bytes());
        for (role, value) in &self.current {
            bytes.push(*role as u8);
            bytes.extend(value.content);
            bytes.extend(value.root_generation.to_le_bytes());
            bytes.extend(value.expires_at.to_le_bytes());
        }
        bytes
    }
}

fn number(bytes: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(bytes[at..at + 8].try_into().unwrap())
}

fn digest(bytes: &[u8], at: usize) -> ReleaseDigestV1 {
    bytes[at..at + 32].try_into().unwrap()
}

fn role(value: u64) -> PqReleaseRoleV1 {
    match value {
        1 => PqReleaseRoleV1::NodeSoftware,
        2 => PqReleaseRoleV1::ProtocolConfiguration,
        3 => PqReleaseRoleV1::CellManifest,
        4 => PqReleaseRoleV1::CellActivation,
        _ => panic!("untyped role in original fixture"),
    }
}

fn fixture(bytes: &[u8]) -> u8 {
    assert_eq!(bytes.len(), 368);
    assert_eq!(&bytes[..8], b"RLCUR001");
    let selected = role(number(bytes, 8));
    let mut current = BTreeMap::new();
    for index in 0..4 {
        let offset = 144 + index * 56;
        match number(bytes, offset) {
            0 => assert_eq!(&bytes[offset + 8..offset + 56], &[0; 48]),
            1 => {
                current.insert(
                    role((index + 1) as u64),
                    CurrentPqReleaseV1 {
                        content: digest(bytes, offset + 8),
                        root_generation: number(bytes, offset + 40),
                        expires_at: number(bytes, offset + 48),
                    },
                );
            }
            _ => panic!("untyped option in original fixture"),
        }
    }
    let owner = Guard {
        root: SnapshotRoot {
            generation: number(bytes, 32),
            expires_at: number(bytes, 40),
        },
        checkpoint: digest(bytes, 48),
        time_floor: number(bytes, 24),
        current,
    };
    let before = owner.observed_fields();
    let result = owner.check_current(
        selected,
        digest(bytes, 112),
        digest(bytes, 80),
        number(bytes, 16),
    );
    assert_eq!(owner.observed_fields(), before);
    match result {
        Ok(()) => 0,
        Err(PqReleaseErrorV1::ClockRollback) => 202,
        Err(PqReleaseErrorV1::Expired) => 203,
        Err(PqReleaseErrorV1::WrongAuthority) => 204,
        Err(PqReleaseErrorV1::CheckpointConflict) => 205,
        Err(PqReleaseErrorV1::NotCurrent) => 209,
        Err(PqReleaseErrorV1::UnpublishedActivation) => 210,
        unexpected => panic!("unexpected original result: {unexpected:?}"),
    }
}

fn main() {
    let mut bytes = Vec::new();
    io::stdin().read_to_end(&mut bytes).unwrap();
    assert_eq!(bytes.len() % 368, 0);
    let mut out = io::stdout().lock();
    for frame in bytes.chunks_exact(368) {
        out.write_all(&[fixture(frame)]).unwrap();
    }
}
