# Local publication of a complete native generation

Test the [two-step synthetic consumer](public_step.md) on a fresh isolated directory. Use the same compiled Rust probe and the same inputs. Before testing, require the original results to reproduce byte for byte.

Assume cooperating clients, one local lock, one filesystem supporting atomic directory rename, a readable local filesystem after process exit, and no readers of staging directories. Only a published generation is authoritative here. Its native log and full external checkpoint must agree. A temporary copy of a log is a computation with no application effect. This definition cannot be applied retroactively to an authority whose native compare is already binding externally.

The existing native compare must operate on an isolated copy validated by the last published checkpoint. Publish a complete directory only after checking the successor against the expected target and synchronizing its files. Keep predecessor generations and abandoned staging untouched. No recovery by guessing a missing pin or choosing a staging copy. Refuse a missing predecessor in the published sequence, an incomplete published pair or conflicting native state. Do not issue an acknowledgement until the parent directory has been synchronized.

Exercise both directions, a cold read and two identical retries at each exit. Include before native compare, before export, after export, before directory rename, after rename before parent sync, and after publication without reply. Also race identical and distinct requests. Record bytes of the retained generations and abandoned work separately. Contrast the original in-place probe in its pre-export failure window. Reproduce each deterministic result twice before reporting.

No power-loss claim, no independent external custody or network fault tolerance, no activation, no rewards and no modification of running services. A local rollback that removes the latest complete generation remains outside this guarantee.
