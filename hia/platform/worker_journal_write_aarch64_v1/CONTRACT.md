# ARM atomic journal writer foundation

This isolated source revision ports the original four-argument atomic writer
and its ordinary stdin/stdout transport to AArch64 Linux. It preserves the
reviewed file and stdio images byte for byte. The object constructor takes an
eight-byte WJWARM01 tag followed by both complete 12,288-byte images and emits
the fixed 32,544-byte relocatable owner object. The HIA constructor performs
literal emission and explicit input copying; it does not delegate journal
business operations to Python, C, or Rust at runtime.

The constructor uses the existing explicitly pinned direct AArch64 target API.
Its borrowed input/output domain is the original fixed constructor domain,
not a claim of arbitrary-size constructor inputs. Machine execution and the
complete original writer semantic matrix are separate qualification steps.
The original native prototype, its failures, and its ARM Rust reference remain
retained as distinct evidence. CAS/replace and complete Worker selection are
outside this foundation revision.
