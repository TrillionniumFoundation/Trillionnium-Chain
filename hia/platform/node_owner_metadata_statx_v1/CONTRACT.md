# Borrowed owner descriptor identity

This leaf observes the complete device and inode of the live borrowed File used by the ordinary Node namespace owner guard. It returns facts and imposes no file-type or link-count policy.

## Public ABI

`trnm_node_owner_metadata_statx_hia_v1(fd: i32, availability: *mut u8, fields: *mut u64) -> u64`

Success writes two complete u64 words: device, then inode. Errors 1 through 4095 preserve errno. Contract failures return 0x100000001. Failure leaves both output words unchanged. The leaf never opens, duplicates, closes, seeks, or locks a descriptor.

The Rust bridge exposes `observe(&File) -> io::Result<OwnerMetadata>` with `dev()` and `ino()`, both u64. It uses an independent atomic availability cache, checks its state and output guards, and wraps errno with io::Error::from_raw_os_error. No success narrowing cast exists.

## Observation semantics

The reviewed marker-fd transport retains statx on the borrowed descriptor and empty path with AT_EMPTY_PATH and mask 4095, followed by its original fstat fallback and availability probe. The HIA program preserves the original state transitions, original errno selection, and absence of EINTR retry. No pathname is reconstructed.

The fixed Rust 1.95.0 oracle std/src/sys/fs/unix.rs is 88655 bytes / 77c6419ee048c348d9ed4bef226ce6ceb735d6077d0eb9f6bcac0ef46fa7b86d. File::file_attr uses statx(AT_EMPTY_PATH | AT_STATX_SYNC_AS_STAT) and cvt(fstat64), without cvt_r.

The input remains 288 bytes (32-byte header plus kernel buffer); the action remains 64 bytes. Successful fact fields alone change.

| Kernel field | Input offset | Width |
| --- | ---: | ---: |
| fstat st_dev | 32 | 8 |
| fstat st_ino | 40 | 8 |
| statx stx_ino | 64 | 8 |
| statx stx_dev_major | 168 | 4 |
| statx stx_dev_minor | 172 | 4 |

Statx device conversion reuses the reviewed database leaf's full GNU dev_t conversion, preserving all 32 major/minor bits. No stx_mask check or other new policy is added.

## Exact retained sources

The marker-fd step is 15519 bytes / 980ede1b1410317fb7dfb040b5950d0b55db29cb42447786a8eff1c06a9a9efb; transport 2931 / e8642b275e06ab55bb91276e94cc47a25021b47e651c73eaff6ea89dc162cca6; bridge 3213 / 4183e831dc9001da80af23ad4f8df242d47aceda2a438e777bf0a80dd7db187f.
The reused device conversion is from the database step 21709 / b75903daed34d7085ef8e0ea6a694025d4791618ed47b2f611bf710e81d0c1cb. Original leaves remain unchanged.

Validation compares actual File::metadata with both statx and forced-fstat paths, including renamed/unlinked borrowed objects, separate named replacement, retained flock and offset, other descriptor kinds, EBADF, and unchanged failure output. Native step checks cover full-width identity fields, unused bytes, errno, and ABI bounds. This isolated leaf and its caller evidence do not constitute whole-Node or whole-chain qualification.
