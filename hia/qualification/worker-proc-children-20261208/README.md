# Worker per-file children parser: retained original/native evidence

The admitted source is commit
`45b33f2604d37c73fc5a78983a7aae5a3b2a31ea`. The actual desktop execution used
the frozen seven-file overlay on `613e59974cf694a6b3334784512227b72897e6b0`.
All **17 distinct execution inputs** were subsequently compared byte for byte
with the admitted commit. A separate clean checkout of that commit passed
migration and workflow/source guards. This is an explicit source-equivalence
binding; it does not describe the earlier execution checkout as that commit.

## Actual differential

The two qualification tests passed. The unchanged original token loop ran
**187 cases**; Direct and Selfhost native kernels matched all of them, giving
**374 original/native comparisons**. Three cases read genuine procfs rows
from an owned child while live, while exited but unreaped, and after reaping.
The complete differential took 67.693181150 seconds. Another **21 private
controls** checked input, capacity, precedence, and unchanged refusal buffers.

The corpus includes one-mebibyte inputs with 524,288 repeated small PIDs,
large repeated PIDs, a one-mebibyte leading-zero numeric token, and 165,669
distinct PIDs in ascending and descending order. The native implementation
validates complete UTF-8 and all numeric tokens before publishing output,
retains the original numeric error order, and returns the complete sorted
unique set without imposing an arbitrary PID-count cap.

The Direct image is 67,592 bytes, SHA256
`0af6ec0050e70742b35c54d06760b460560b78e61c7cfce8fdda8e7655a26e3b`.
The Selfhost image is 66,408 bytes, SHA256
`752eea2e134908399d40c0c7f6069d6b46a17e8503511d541efda8baf260e69f`.
The latter uses the pinned native compiler SHA256
`87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54`.

## Archive and failed observations

- [Complete evidence archive](worker-children-45b33f2-evidence.tar.xz):
  3,497,672 bytes; SHA256
  `cd3b3a793203a68a68abb601caf48c8b3052b5a203f7cfcfe68d0ebc82d36972`.
- [Member manifest](manifest.json): all 2,380 payload members, exact source
  identity, execution scope, and per-member size and SHA256.
- [Archive receipt](archive-receipt.json): independent complete readback of
  all 2,381 members, including the internal manifest, and Git source binding.

The archive retains both native images, the actual compiled original fixture,
all inputs and observations, build receipts, source copies, exact source
checks, and 92,821,308 uncompressed payload bytes. It also preserves the
failed cloud attempt where procfs exposed no per-thread `children` file,
the test allocator's Python integer-conversion failure on the valid long
zero token, and the detached-checkout preflight refusal. The allocator repair
strips already accepted leading zeros after original success; it changes no
native semantics, Python limit, or test budget. The later full qualification
ran on a host that exposes the actual procfs files.

Development prototypes remain labelled as partial observations. Three
packaging-script path/schema errors are recorded separately; their raw logs
remain in the identified durable desktop jobs. They changed no source or
qualification result.

This component covers one complete children file. Native directory
acquisition, the union across task files, deadlines, thread disappearance,
descendant supervision, Node integration, and old-package retirement remain
separate obligations. No whole-workspace CI, complete child-owner replacement,
or production activation is claimed by this archive.
