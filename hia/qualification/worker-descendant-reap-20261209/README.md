# Complete native descendant reaper observation

[The retained report](qualification.json) is the exact final Linux execution
report, SHA-256
`c1ad1065d092a937c54dd01aceb1c3df517e946d63db58a76a731947a64e2d46`.
Its 39 captured source inputs match the integrated files byte for byte.
The fixed 193,432-byte HIA-emitted image has SHA-256
`504dc756947c2d8f282864dd4bd9213dba6aa5fdb7d94f2a1d05462582d57045`.

All four [complete test methods](../../tests/test_worker_descendant_reap.py)
passed on actual Linux procfs in 3.598 seconds. The report retains all 24
unchanged-original/native process observations, nine normal ELF protocol
controls, nine emitter refusal controls, actual descriptor and mapping results,
complete native build inputs and ten unchanged original declarations. The fresh
original observer hash is
`b1e09a0833c5d2a966528d8f8d2b966f8b185096559b9279d12a87339949ccb2`.

Complete raw compilation/execution evidence is retained at the report's observed
host paths. CI executes the full gate and uploads its whole evidence directory
inside the existing always-retained Worker observation artifact. This checked-in
report is a historical execution record, not a claim that every later source
revision or hosted run has passed.

The earlier cloud-host attempt lacked actual task `children` files and failed
the host gate. It was not converted into a successful empty scan. This component
does not establish the complete Worker spawn/signal/collector lifecycle, Node
integration, other target architectures, production activation or package
retirement; see [the operation contract](../../platform/worker_descendant_reap/README.md).
