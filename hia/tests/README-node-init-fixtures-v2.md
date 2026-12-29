# Current Node initialization fixture transition

The current fixture entry preserves the complete original 14/15 provider as
an exact source prefix and adds an explicit version17 route. Its old functions
continue to handle every 14/15 call. The version17 helpers and inert artifact
tests come from node_init_qualification_fixtures_v2.py.

All four original Marker, Path, Guard and Schema qualification test files
retain their exact historical bytes. This matters because later qualification
modules pin those test files. The transition does not replace their imports,
test bodies, expected results, or real-ELF requirements.

The original Marker test requested version17 from a provider that admitted
only 14/15. The Path provider required a different 57,002-byte prepared helper
instead of the actual retained 47,535-byte source. These errors prevented
discovery before component partitioning. Failed imports remain fatal.

The explicit transition changes only the parent-source pin in each current
18/19/20 fixture provider. The transition JSON retains the old provider and
parent identities, the actual new parent identity, and the normalized AST hash
of every unchanged part. No private helper module, artifact test function, or
native qualification guard is changed in those three providers.

Two original-source capsules preserve the actual retained 14/15 entry and
the Node18 artifact fixture definitions. The V2 loader pins those capsules and
all thirteen unchanged Node17/18 helper modules. It checks canonical
single-link regular files, byte identities and source intervals, and restores
temporary module aliases after success or failure.

Four inert Cargo-artifact fixture definitions preserve the Node18 bodies.
Only their two version assertions explicitly admit 17 and 18. They retain all
command rosters, dedicated artifact directories, implicit-binary overwrite
checks, copied artifact checks, environment isolation, and wrong-role rejection.
The old 14/15 and current 18/19/20 artifact routes remain covered directly.

The controls check original failures, exact source and function bodies, every
fixed-input byte mutation, unsupported versions, linked-file rejection,
partial-import cleanup, source changes during import, unchanged historical
test files, and the finite provider-pin transition.

Discovery and inert artifact tests do not qualify a Node binary. The original
qualification suites still require their previously built selected ELF,
publication and store inputs. No native product runs during these controls.
