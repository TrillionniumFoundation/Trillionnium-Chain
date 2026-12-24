# Node TCP frame HIA providers

This commit integrates the local TCP frame provider and the canonical selfhost TCP frame provider across four Node configurations: neither, local, canonical, and both.

The actual Git parent is 4fa93f305488edd3adb7192d3d4683c93f53e6af. Each current configuration has a separately recorded unit executable, ordinary Node binary, strict Clippy result, and Cargo graph.

## Actual validation scope

```json
{
  "actual_cargo_graphs": 4,
  "actual_tcp_tests": 40,
  "full_node44": false,
  "full_node52": false,
  "full_worker9_27_36": false,
  "generated_metadata_files": 5,
  "native_object_groups": {
    "canonical": 2,
    "local": 2
  },
  "native_producer_executions": 2,
  "open_global_gates": 9,
  "ordinary_node_binary_builds": 4,
  "profiles": [
    "neither",
    "local",
    "canonical",
    "both"
  ],
  "retired_packages": 0,
  "strict_clippy_configurations": 4,
  "whole_chain_native": false,
  "whole_node_crate_test_builds": 4
}
```

The current source view was executed for all 40 TCP tests. The captured original reports preserve their own source identities and execution histories. Native archive and complete object checks are bound to the current build outputs.

Full Node 44/52 qualification, Worker 9/27/36 qualification, package retirement, and whole-chain completion remain open.
