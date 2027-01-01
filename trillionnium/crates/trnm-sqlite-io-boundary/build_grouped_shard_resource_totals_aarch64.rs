//! Explicit Linux AArch64 direct profile for the unchanged grouped HIA kernel.
//! The independently fixed object permits exactly one runtime import: abort.
use super::{decode, digest, read};
use std::{collections::BTreeSet, env, fs, path::PathBuf};

const MANIFEST: &str =
    "trillionnium/crates/trnm-sqlite-io-boundary/native/grouped_shard_resource_totals_aarch64.manifest";
const ARCHIVE: &str =
    "trillionnium/crates/trnm-sqlite-io-boundary/native/grouped_shard_resource_totals_aarch64.hex";
const OBJECT_SHA: &str = "00c375812a19448f40d18d0d0f9ee55f2b823f2ca5a692da763a9a2bf57e11cc";
const ARCHIVE_SHA: &str = "c5a06597d565d33b9b7856b1b765ed1efc9bce440de891981ae5276695aa385f";
const SYMBOL: &str = "trnm_node_grouped_shard_resource_totals_hia_v1";
const SOURCES: &[&str] = &[
    "hia/components.json",
    "hia/platform/node_grouped_shard_resource_totals_aarch64_v1/CONTRACT.md",
    "hia/platform/node_grouped_shard_resource_totals_aarch64_v1/build_static.py",
    "hia/platform/node_grouped_shard_resource_totals_v1/CONTRACT.md",
    "hia/platform/node_grouped_shard_resource_totals_v1/arithmetic_cases.rs.in",
    "hia/platform/node_grouped_shard_resource_totals_v1/build_static.py",
    "hia/platform/node_grouped_shard_resource_totals_v1/step.hepta",
    "hia/toolchain-targets.lock.json",
    "hia/toolchain.lock.json",
    "hia/tools/direct_target.py",
    "hia/tools/toolchain.py",
    "trillionnium/Cargo.lock",
    "trillionnium/Cargo.toml",
    "trillionnium/crates/trnm-data-availability/src/cell/erasure/custody.rs",
    "trillionnium/crates/trnm-pon-node/Cargo.toml",
    "trillionnium/crates/trnm-pon-node/src/lib.rs",
    "trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan.rs",
    "trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/engine.rs",
    "trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/mod.rs",
    "trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/resource_totals_hia.rs",
    "trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/types.rs",
    "trillionnium/crates/trnm-pon-node/src/store/storage_service/version_grouped_shard_v3_tests.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/Cargo.toml",
    "trillionnium/crates/trnm-sqlite-io-boundary/build.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build_grouped_shard_resource_totals.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build_grouped_shard_resource_totals_aarch64.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/grouped_shard_resource_totals.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs",
];

fn span(data: &[u8], start: usize, count: usize) -> &[u8] {
    let end = start
        .checked_add(count)
        .expect("bounded native object extent");
    data.get(start..end).expect("complete native object extent")
}
fn u16_at(data: &[u8], at: usize) -> u16 {
    u16::from_le_bytes(span(data, at, 2).try_into().expect("u16 extent"))
}
fn u32_at(data: &[u8], at: usize) -> u32 {
    u32::from_le_bytes(span(data, at, 4).try_into().expect("u32 extent"))
}
fn size_at(data: &[u8], at: usize) -> usize {
    usize::try_from(u64::from_le_bytes(
        span(data, at, 8).try_into().expect("u64 extent"),
    ))
    .expect("native object size fits usize")
}
fn string(data: &[u8], at: usize) -> &str {
    let rest = data.get(at..).expect("native string offset");
    let end = rest
        .iter()
        .position(|b| *b == 0)
        .expect("terminated native string");
    std::str::from_utf8(&rest[..end]).expect("native symbol UTF-8")
}

fn archive_object(archive: &[u8]) -> &[u8] {
    assert_eq!(span(archive, 0, 8), b"!<arch>\n", "ordinary GNU archive");
    let mut cursor = 8;
    let mut names = None;
    let mut object = None;
    let mut members = 0;
    while cursor < archive.len() {
        let header = span(archive, cursor, 60);
        assert_eq!(&header[58..60], b"`\n");
        let name = std::str::from_utf8(&header[..16])
            .expect("archive member name")
            .trim();
        let length: usize = std::str::from_utf8(&header[48..58])
            .expect("archive size")
            .trim()
            .parse()
            .expect("decimal archive size");
        let data = span(archive, cursor + 60, length);
        match name {
            "/" => assert_eq!(members, 0, "one leading archive symbol table"),
            "//" => {
                assert_eq!(members, 1, "one exact GNU long-name table");
                assert!(names.replace(data).is_none());
            }
            "/0" => {
                assert_eq!(members, 2, "one reviewed native object member");
                assert_eq!(
                    names,
                    Some(b"grouped_shard_resource_totals_aarch64.o/\n\n".as_slice())
                );
                assert!(object.replace(data).is_none());
            }
            _ => panic!("unexpected archive member"),
        }
        cursor = cursor
            .checked_add(60 + length)
            .expect("bounded archive extent");
        if !cursor.is_multiple_of(2) {
            assert_eq!(span(archive, cursor, 1), b"\n");
            cursor += 1;
        }
        members += 1;
    }
    assert_eq!(members, 3);
    assert_eq!(cursor, archive.len());
    object.expect("the unique AArch64 object")
}

fn verify_entry(row: &[u8], text_len: usize) {
    let offset = size_at(row, 8);
    let length = size_at(row, 16);
    assert_eq!(offset, 5908, "independently fixed native entry offset");
    assert_eq!(length, 736, "independently fixed native entry length");
    assert!(
        offset.checked_add(length).expect("bounded entry extent") <= text_len,
        "complete native entry lies within text"
    );
}

fn verify_machine(archive: &[u8]) {
    let object = archive_object(archive);
    assert_eq!(object.len(), 7976);
    assert_eq!(
        digest(object),
        OBJECT_SHA,
        "independent AArch64 object identity"
    );
    assert_eq!(span(object, 0, 7), b"\x7fELF\x02\x01\x01");
    assert_eq!(u16_at(object, 16), 1, "relocatable native object");
    assert_eq!(u16_at(object, 18), 183, "AArch64 machine type");
    assert_eq!(u32_at(object, 20), 1);
    assert_eq!(u16_at(object, 52), 64);
    assert_eq!(u16_at(object, 56), 0, "no program header in the object");
    assert_eq!(u16_at(object, 58), 64);
    let table = size_at(object, 40);
    let count = usize::from(u16_at(object, 60));
    assert_eq!(count, 7, "complete reviewed ELF section roster");
    let sections: Vec<&[u8]> = (0..count)
        .map(|i| span(object, table + 64 * i, 64))
        .collect();
    let strings = sections
        .get(usize::from(u16_at(object, 62)))
        .expect("section-name table");
    let section_names = span(object, size_at(strings, 24), size_at(strings, 32));
    let names: Vec<&str> = sections
        .iter()
        .map(|s| string(section_names, u32_at(s, 0) as usize))
        .collect();
    assert_eq!(
        names,
        [
            "",
            ".text",
            ".rela.text",
            ".symtab",
            ".strtab",
            ".shstrtab",
            ".note.GNU-stack"
        ]
    );
    let text = span(object, size_at(sections[1], 24), size_at(sections[1], 32));
    assert_eq!(text.len(), 6644);
    assert_eq!(
        digest(text),
        "856a3f3c072669c26759d6993e7c59b79d1b66350b15410e73752ee84d6be114"
    );
    let sym = sections[3];
    assert_eq!(u32_at(sym, 4), 2);
    assert_eq!(size_at(sym, 56), 24);
    assert_eq!(u32_at(sym, 40), 4);
    let symbols = span(object, size_at(sym, 24), size_at(sym, 32));
    assert!(symbols.len().is_multiple_of(24));
    let strings = span(object, size_at(sections[4], 24), size_at(sections[4], 32));
    let mut exports = BTreeSet::new();
    let mut imports = BTreeSet::new();
    for row in symbols.chunks_exact(24) {
        let binding = row[4] >> 4;
        if binding == 0 {
            continue;
        }
        assert_eq!(binding, 1, "only reviewed strong global symbols");
        assert_eq!(row[5], 0, "default native symbol visibility");
        let name = string(strings, u32_at(row, 0) as usize);
        if u16_at(row, 6) == 0 {
            assert!(imports.insert(name), "duplicate runtime import");
        } else {
            assert_eq!(row[4] & 15, 2, "exported function");
            assert_eq!(u16_at(row, 6), 1, "exported native text symbol");
            verify_entry(row, text.len());
            assert!(exports.insert(name), "duplicate native export");
        }
    }
    assert_eq!(
        exports,
        BTreeSet::from([SYMBOL]),
        "unique native entry point"
    );
    assert_eq!(
        imports,
        BTreeSet::from(["abort"]),
        "exact closed AArch64 runtime import"
    );
}

pub(super) fn configure() {
    assert_eq!(env::var("HOST").as_deref(), Ok("aarch64-unknown-linux-gnu"));
    assert_eq!(
        env::var("TARGET").as_deref(),
        Ok("aarch64-unknown-linux-gnu")
    );
    assert_eq!(env::var("CARGO_CFG_TARGET_ARCH").as_deref(), Ok("aarch64"));
    assert_eq!(env::var("CARGO_CFG_TARGET_OS").as_deref(), Ok("linux"));
    assert_eq!(env::var("CARGO_CFG_TARGET_ENDIAN").as_deref(), Ok("little"));
    assert_eq!(
        env::var("CARGO_CFG_TARGET_POINTER_WIDTH").as_deref(),
        Ok("64")
    );
    let root = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("manifest dir"))
        .join("../../..")
        .canonicalize()
        .expect("root");
    let manifest = read(&root, MANIFEST);
    let text = std::str::from_utf8(&manifest).expect("manifest UTF-8");
    let mut rows = text.lines();
    assert_eq!(
        rows.next(),
        Some("trnm-node-grouped-shard-resource-totals-aarch64-direct-v1")
    );
    assert_eq!(rows.next(), Some("compiler 62649f3b05e84ef1309837de52958ca6df8fb923 189b18b3532ac745743e4deed2d560ec10250f27"));
    assert_eq!(
        rows.next(),
        Some("target aarch64-unknown-linux-gnu ELF64-little 183")
    );
    assert_eq!(
        rows.next(),
        Some("abi borrowed-buffer-packed64-v1 80 40 1048576")
    );
    assert_eq!(
        rows.next(),
        Some(format!("object 7976 {OBJECT_SHA}").as_str())
    );
    assert_eq!(
        rows.next(),
        Some(format!("archive 8262 {ARCHIVE_SHA}").as_str())
    );
    assert_eq!(rows.next(), Some("entry 5908 736"));
    assert_eq!(rows.next(), Some(format!("exports {SYMBOL}").as_str()));
    assert_eq!(rows.next(), Some("imports abort"));
    let archive = decode(&read(&root, ARCHIVE));
    assert_eq!(archive.len(), 8262);
    assert_eq!(
        digest(&archive),
        ARCHIVE_SHA,
        "independent AArch64 archive identity"
    );
    verify_machine(&archive);
    assert_eq!(SOURCES.len(), 28);
    assert!(SOURCES.windows(2).all(|pair| pair[0] < pair[1]));
    for rel in SOURCES {
        let data = read(&root, rel);
        assert_eq!(
            rows.next(),
            Some(format!("source {} {} {}", data.len(), digest(&data), rel).as_str()),
            "source binding changed: {rel}"
        );
    }
    assert!(
        rows.next().is_none() && text.ends_with('\n'),
        "exact AArch64 source roster"
    );
    let out = PathBuf::from(env::var_os("OUT_DIR").expect("out dir"));
    fs::write(
        out.join("libtrnm_node_grouped_shard_resource_totals_aarch64.a"),
        archive,
    )
    .expect("write verified AArch64 archive");
    println!("cargo:rustc-link-search=native={}", out.display());
    println!("cargo:rustc-link-lib=static=trnm_node_grouped_shard_resource_totals_aarch64");
    println!("cargo:rustc-cfg=node_grouped_shard_resource_totals_hia");
}
