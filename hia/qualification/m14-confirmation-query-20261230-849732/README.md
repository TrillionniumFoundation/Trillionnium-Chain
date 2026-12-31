# M14 confirmation-query admission

This evidence covers bounded confirmation-query admission: count 1 through 256, limit rejection before duplicate rejection, and complete 64-byte transaction/block pair equality before either original Node owner invokes a callback or SQL. The explicit native feature and profile select the typed HIA adapter; the original Rust implementation remains the ordinary reference.

## Actual execution scopes

| Evidence | Actual source and result |
| --- | --- |
| Full qualification | Private actual 79669aee846ed3e0255c452ae5d5a122795d2697 checkout plus exact R4 source18 |
| Native source interval | 16,141 materialized files, complete interval unchanged |
| Rust methods | 71 actual methods: 35 ordinary and 36 selected |
| Native ABI | 1,924 actual calls |
| Tool and rejection controls | 4 strict Clippy, 13 profile, 2 cfg compile-error, 9 actual publication/rollback |
| Registration | Original full 84 tests and 11 registration rejection controls |
| Raw execution | 112 commands and 224 complete stdout/stderr streams |
| Retained executables | 10 complete Cargo ELF and 8 complete build-script ELF |
| Merged production | Original publisher on integration HEAD 76b1501f93ad219d105696b381bd338289f99e38 with separately installed Oracle51 + M14 combined source |
| Merged source interval | 21 publisher inputs unchanged; 16,187 to 16,189 physical files, adding only two declared outputs |
| Merged reader | Complete original existing-publication reader passed |

The full native execution belongs to the private R4 source in source-manifest18.json. The merged-source publication is separately recorded and does not relabel that native execution as a new full runtime qualification. Whole-node qualification and production activation remain false.

The archive remains exactly 7,798 bytes, SHA-256 2f085e7ed36c983034f1430c61b92f81e9bf3a4617e39c5ce39fd487df479c06. The new manifest binds all 21 current inputs. merged-source-reader.json records those inputs and both actual output identities.

## Complete external evidence

The full retained archive is at /home/qian-qi/trnm-m14-confirmation-query-rog-849732-20261230-r4/complete-native-seal-r1/m14-current-r4-rog-native-evidence-r1.tar.gz.

- Size: 171,493,825 bytes.
- SHA-256: 47ac02c598ca467e51ee7a4d444fa8a4934fbfa8d2c09fb8834a0ccd88b8d944.
- Members: 1,451 independently checked records, raw streams, source proofs and complete retained ELF files.

complete-native-inventory.json.gz decompresses to the original 317,981-byte inventory, SHA-256 b48046aaf0f3eaa71fe41d0f64c043fb366dfa2014cd4e05104b06e400653ff2. qualification.json.gz decompresses to the original 203,370-byte result, SHA-256 6fd173d2abe69386b3a4aa4ce284b6b4ecb70d992eeffb801b0a0edbfacef15e. Both gzip members use zero timestamp and an empty filename; Python gzip.decompress returns the exact original bytes. evidence-index.json records original and compact identities.

Earlier timeout, rollback-ownership, resource and selected-Clippy failures remain in their original external evidence directories. This compact package does not replace or edit those attempts.
