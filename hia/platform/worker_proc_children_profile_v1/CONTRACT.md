# Ordinary Worker child-list with Profile publications

This downstream consumer joins the fixed ordinary child-list Worker commit
`92bb1ffc7bae2567ec53fc2da89fb618e920a473` (tree
`e80f77025317dffda2c9063089aa94f8569b5d76`) and the current committed
Profile/child-list source envelope. It does not modify the historical
`worker_proc_children_consumer_v1` modules or five original native producers.
Current admission calls
`worker_proc_children_profile_source_v1.publish.verify_existing(root, head, baseline_root)`.

## Publication scope and ordering

The current Worker publication contains 18 native archives in 56 files. The
child-list publication adds one archive in two files. Collector, pipe drain,
pidfd, waitid and group signal are five groups inside the 56 Worker files:
their 15 files are not counted again. This reader verifies 58 distinct files
and 19 distinct archives. ARM and whole-chain qualification are outside its scope.

The producer source commit, actual upstream production, and publication commit
must exist before a positive current read. The new reader verifies committed
source and output bytes through the upstream reader and verifies its own six
downstream source identities against the current commit. It cannot admit
uncommitted candidate outputs by substituting a head or projecting edited files
into a historical tree.

A separate genuine W worktree is mandatory. An isolated Python subprocess
executes the unchanged historical coexist reader there. Its complete source
and output map is checked against the real W commit and held stable through
the current read. Its Git top-level and full tracked/untracked status must be clean;
historical Git calls remove inherited GIT_* redirections. Its five complete archives, ordered members and public ABI
rosters must equal the current archives. The original 74-source child/coexist
domain must also remain equal to W. The current envelope and typed Rust bindings
are validated by the current committed Worker reader, including every current
source row, manifest byte and complete archive.

These six consumer files are downstream verification inputs. They are not
injected into an upstream emitter or a later-emitted authority. Old source
contracts and old manifest rejection behavior remain unchanged.

## Qualification scope

`qualify.py` retains the ordinary Worker's default and selected all-target
tests, strict Clippy, actual CLI native text and exported symbols, actual Cargo
loader refusals, four profile refusals, and six child-plus-existing-profile
combinations. It calls unchanged original helper functions without replacing
their module globals. A complete invocation retains the original 43 commands
and budgets and adds one command for the 17 new Profile source controls.
Original 15 coexist controls execute in the real W worktree and are reported
as historical controls. Current positives use the current committed publication.

The qualifier captures the full physical state of all current sources, outputs
and its six own files, plus the genuine W reader's complete source/output domain,
before the first of the 44 commands. It retains these states in an external
report and compares them again after the last command. Device, inode, ownership,
links, size, mode, mtime and ctime remain bound; read-induced atime is excluded.
Changing a source and restoring its original bytes and mtime is still refused.
The qualifier enforces this interval itself, independently of any outer launcher.

Both default and selected complete ordinary Worker ELF files are copied while
their verified Cargo images are still present. The held complete read must
match the original image identity; Cargo's actual hardlink relationship is
verified before and after. Both binaries remain retained when Cargo later
replaces its ordinary output path.

`ProfileDataControls` contains ten precommit controls.
`ProfileCurrentControls` contains seven controls requiring the explicit
committed current head, genuine C1, genuine W, and current committed Worker
publication. Missing context is a failure, not a skipped or synthesized result.

After the real source and publication commits:

```sh
python3 -B -m hia.platform.worker_proc_children_profile_v1.qualify \
  --head "$CURRENT_HEAD" \
  --baseline-root "$GENUINE_C1_ROOT" \
  --worker-root "$GENUINE_W_ROOT" \
  --output "$EXTERNAL_EVIDENCE_ROOT" \
  --target-dir "$EXTERNAL_CARGO_TARGET" \
  --extended
```

The manual workflow checks out current, C1 and W as separate real Git trees,
uses pinned Hepta and Rust, and retains outputs outside all three source roots.
Current checkout mode v2 must be frozen against actual current publication
authorities; its unfrozen placeholder is rejected. C1 retains its original v1
mode authority. W's ordinary child/coexist inputs use committed regular-file modes.

This contract records no successful native execution by itself. Qualification
requires an actual completed run. The 14 caller registrations add no native
source, foundation, retired package, whole-chain or production activation claim.
