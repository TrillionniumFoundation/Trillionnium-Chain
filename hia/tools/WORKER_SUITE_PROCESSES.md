# General worker qualification processes

The existing `general-worker` CI group runs its complete selected test roster
in at most two fresh Python module processes. The outer 37 groups, original
1,200-second budget, test selection, required original Rust oracles, pinned HIA
compiler and all post-test acceptance gates remain in force.

Tests from one module stay together, including their class setup and cleanup.
The controller uses a dynamic queue ordered by descending selected case count,
then module name. A process receives only the exact IDs discovered and selected
by the existing partition logic. Fresh process imports are included in the same
native build and call observer previously installed by the serial entry point.
Before loading a suite, this observer calls the existing strict pinned-toolchain
initializer. It verifies the clean upstream revision and actual loaded package
path, then makes that exact toolchain available to the fresh process. Tests do
not depend on an earlier module having initialized the Python import path.
No forked interpreter state or shared unittest/native-runner monkeypatches cross
module processes. Existing native helpers may create their own bounded children.

Each process retains its request, PID, exit status, stdout, stderr and receipt.
The receipt records actual unittest starts and finishes, all failure categories,
native build provenance, shared-runner calls, linked-artifact observations and
source/HEAD checks before and after execution. The parent validates these against
the request, actual Popen identity, complete source map and unchanged build
provenance validators. Missing or incomplete observations produce errors, never
replacement successful results. Every pending module still runs after an
ordinary test failure, retaining its independent evidence.

The parent merges actual observations and applies the existing complete-roster,
source/HEAD, oracle file identity, oracle pin, compiler and no-skip gates. Module
receipts supplement the normal qualification report. They are kept beside that
report in its existing always-uploaded observation directory. Controller
qualification retains deliberate failure, setup failure, skip, unexpected
success and missing-receipt fixtures, plus a two-process overlap and real HIA
native call. These fixture modules are explicitly loaded by their tests and are
not selected by the `test_*.py` discovery pattern. Their nested process receipts
retain their own native observations; they are not added again to the outer
shared-runner counts.

This is a scheduling change for qualification. It does not execute a production
worker, certify the whole chain, retire original Rust code or change a native
admission rule.
