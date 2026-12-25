# Ordinary Worker File protocol on Linux AArch64

This platform extends the previously published callable File image with the original ordinary stdin/stdout protocol. It preserves the complete seven-entry File instruction region, the separate statx cache page, all File ownership rules, and the existing private AAPCS64 signatures.

The HIA constructor accepts the eight-byte request `WJFSTD01` and emits a 12,288-byte ELF64 image. Its executable entry is 4096. Bytes 0–8191 are RX and the final 4096-byte page is RW. The new ordinary code occupies only the earlier zero interval [4096, 5660). The image inspector restores exactly that interval and the entry field, then requires the complete previously qualified callable image.

The ordinary entry initializes missing standard descriptors and ignores SIGPIPE before opening any journal. It implements the original 32-byte request and 160-byte response protocol, 8192-byte buffered stdin, read-exact EINTR behavior, and stdout writes split after the last LF. File errors, invalid requests, incomplete input, output failures, path extent checks, EOF cleanup, and descriptor destruction retain their original ordering. The standard-I/O helpers are private to this ordinary process image; the seven callable File methods do not change process-wide signals.

## Required qualification

The qualification must execute the actual HIA constructor, bind its complete machine-code text and relocations, and compare its output with the reviewed image. Original C11/C++17 callers and all 63 original callable File scenarios must run against the resulting image. The original 0.5-second lock deadline and all refusal and ownership assertions remain intact.

The ordinary protocol uses all 35 original Rust/native cases, including the eight closed-standard-descriptor cases and six real syscall notification cases. `protocol_validation.py` reads fixed complete original functions into a private qualification namespace. Its explicit ARM view changes only syscall numbers, the audit architecture number, and the private filter dependency. It neither changes original module globals nor fabricates successful I/O. The notification controller injects only the selected real errno; every other notification continues the actual kernel operation.

Qualification reports distinguish emitted objects, actual execution, and retained failures. This source definition does not by itself assert qualification. Literal ISA in this platform constructor is not rewritten business HIA. Full Ingress composition, Cargo selection, whole Worker/Node/chain completion, compiler self hosting, activation, and Rust retirement require separate work.

The earlier callable platform remains available in [worker_journal_file_aarch64_v1](../worker_journal_file_aarch64_v1/README.md).
