# Source gate archive navigation

The two v1 transfers captured 66 and 58 reviewed inputs. Links inside four of those
files referenced documentation, configuration, and implementation files outside
the captured sets. Each archive has 123 such references to 55 distinct targets.

This supplement resolves those links while preserving every original path and
byte. Each expanded directory now contains **80 additional navigation files**.
Use the original transfer and its reviewed-input list to reproduce the historical
run. A recursive listing of the expanded directory includes the supplement.
The a5 manifest describes the original 97 files other than that manifest itself.

| Directory | Historical files | Reviewed inputs | Extra files |
| --- | ---: | ---: | ---: |
| [384220a](../source-gates-384220a-v1/README.zh-CN.md) | 100 | 66 | 80 |
| [a5c88c2](../source-gates-a5-v1/README.zh-CN.md) | 98 | 58 | 80 |

Each set adds 30 original source or configuration files and 25 original Markdown
files saved with a further `.source` suffix. An adjacent Markdown view of each
document pins outgoing links to the corresponding historical commit. The two
large development plans use linked section indexes and complete offline originals.
None of the added files was reviewed in those historical runs. These are reference
materials only. Do not compile or deploy fragments from an archive.

Run `python3 -B verify.py` here to check the complete expanded file sets,
original transfers, reviewed input identities, historical snapshot object IDs,
and the [supplemental SHA-256 inventory](overlay.json). From the repository root,
run `python3 -B scripts/ci/check_repository.py` for the standard local link check.
Neither check executes tests on behalf of the earlier runs.
