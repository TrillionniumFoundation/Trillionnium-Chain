# Worker process-I/O HIA components

This commit contains the separately validated borrowed pipe, waitid, pidfd acquisition, and process-group signal components.

The actual Git parent is `4fa93f305488edd3adb7192d3d4683c93f53e6af`. Descriptor ownership, deadlines, error types, and cleanup order retain their original behavior.

## Actual validation scope

```json
{
  "actual_parent_source_count": 6605,
  "changed_source_files": 50,
  "complete_original_migration_gate_passed": true,
  "components": [
    "borrowed_pipe",
    "waitid",
    "pidfd_acquisition",
    "process_group_signal"
  ],
  "default_collector_tests": 15,
  "default_native_symbols_absent_in_each_binary": 9,
  "fresh_metadata_files": 12,
  "fresh_native_archives": 4,
  "fresh_native_objects": 8,
  "full_worker_crate_unit_builds": 2,
  "initial_component_source_count": 6637,
  "locked_cargo_graphs": 2,
  "modified_parent_files": 6,
  "new_source_files": 44,
  "ordinary_worker_binary_builds": 2,
  "production_activation": false,
  "qualified_source_count": 6649,
  "retired_packages": 0,
  "selected_collector_tests": 38,
  "selected_ordinary_complete_rx_objects": 8,
  "selected_unit_complete_rx_objects": 8,
  "strict_clippy_commands": 2,
  "whole_chain_qualified": false,
  "whole_node_qualified": false,
  "whole_worker_9_27_36_executed": false,
  "whole_worker_qualified": false
}
```

Ordinary executable configurations and unit collector configurations are recorded separately. Complete Worker 9/27/36 qualification and whole-chain completion remain open. The byte-preserved original reports retain their actual scope.
