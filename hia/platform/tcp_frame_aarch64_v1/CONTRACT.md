# Explicit direct AArch64 TCP frame archive

This component adds the `aarch64-direct` profile for `hia-tcp-frame-native`. The existing `selfhost` profile retains its native Linux x86-64 compiler and archive contract. Selection is explicit; an absent, unknown or mismatched profile fails before linking the native component.

## Source and ABI ownership

The original TCP frame HIA state machine and Rust borrowed-socket adapter retain their business behavior. The original 813-byte AArch64 syscall transport supplies only setsockopt, recvfrom and sendto. Its three exported names are expanded to the crate namespace with an exact inverse check. There is no retry, framing, deadline or socket ownership policy in assembly.

The producer uses the separate pinned direct-target API and Core v8. It preserves the original object, verifies the single f0 export rename against every ELF section and symbol, retains relocation payloads, and admits only GNU objcopy's standard SHF_INFO_LINK normalization. The native archive contains exactly the renamed HIA step and syscall transport objects. A compiled C header check confirms the actual Linux AArch64 LP64 syscall and timeval layouts.

## Build and metadata

Run `static_build.py emit` with the source root, a fresh external output directory and the pinned Hepta checkout. Run `static_build.py finish` on native Linux AArch64 with the immutable emission result SHA-256 and `--install`. The second operation assembles the transport and creates the two-member archive; neither operation executes the component.

The installed manifest, archive encoding and Rust binding identify the complete source roster. Receipt output coordinates are explicitly projected to emission-relative paths. Original receipt identities and a verified single-field inverse are retained; code, Core and other producer claims are unchanged. The original raw receipts remain in the private emission directory.

## Qualification scope

The archive is a development component. Actual Rust crate tests, original TCP protocol tests, Clippy, formatting and complete linked-code checks must qualify each final source revision. Source checks and object production alone do not qualify complete Node execution, compiler self hosting, consensus authority or a deployment. All migration and retirement gates retain their independent requirements.
