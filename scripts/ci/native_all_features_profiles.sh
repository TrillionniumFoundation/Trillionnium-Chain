#!/usr/bin/env bash
# Source-only helper: scope the eleven required x64 native profiles to exact Cargo commands
# that actually select their corresponding optional features. Never selects
# Worker shell/auth, changes feature rosters or converts unsupported ARM to pass.
trnm_ci_select_native_profiles() {
  unset TRNM_NODE_INIT_IO_PROFILE TRNM_TCP_FRAME_PROFILE TRNM_SOCKET_NONBLOCKING_PROFILE TRNM_SOCKET_NODELAY_PROFILE TRNM_SOCKET_PEER_ADDR_PROFILE TRNM_SOCKET_TIMEOUT_PROFILE TRNM_SQLITE_RESERVE_GROWTH_PROFILE TRNM_MEMPOOL_QOS_PROFILE TRNM_MARKET_REPUTATION_PROFILE TRNM_REQUEST_STATUS_PROFILE TRNM_WORKER_JOURNAL_READ_FRAMING_PROFILE
  TRNM_CI_NATIVE_PROFILE_SELECTION=not_selected
  TRNM_CI_NATIVE_SELECT_NODE=0
  TRNM_CI_NATIVE_SELECT_TCP=0
  TRNM_CI_NATIVE_SELECT_MEMPOOL=0
  TRNM_CI_NATIVE_SELECT_MARKET=0
  TRNM_CI_NATIVE_SELECT_WORKER=0
  [ "$#" -gt 0 ] && [ "${1##*/}" = cargo ] || return 0
  shift
  # Cargo's explicit +toolchain prefix is not a subcommand.
  if [ "$#" -gt 0 ] && [[ "$1" = +* ]]; then shift; fi
  [ "$#" -gt 0 ] || return 0
  case "$1" in test|clippy|build|check|doc) ;; *) return 0 ;; esac
  shift
  local all=0 workspace=0 node=0 tcp=0 mempool=0 market=0 worker=0 arg
  while [ "$#" -gt 0 ]; do
    arg="$1"; shift
    case "$arg" in
      --) break ;;
      --all-features) all=1 ;;
      --workspace) workspace=1 ;;
      -p|--package)
        [ "$#" -gt 0 ] || return 1
        arg="$1"; shift
        case "$arg" in
          trnm-pon-node) node=1; tcp=1; mempool=1 ;;
          trnm-sqlite-io-boundary) node=1 ;;
          trnm-transport) tcp=1 ;;
          trnm-mempool) mempool=1 ;;
          trnm-types) market=1 ;;
          trnm-worker-agent|trnm-worker-task-state-boundary) worker=1 ;;
        esac
        ;;
      --package=trnm-pon-node|-ptrnm-pon-node) node=1; tcp=1; mempool=1 ;;
      --package=trnm-sqlite-io-boundary|-ptrnm-sqlite-io-boundary) node=1 ;;
      --package=trnm-transport|-ptrnm-transport) tcp=1 ;;
      --package=trnm-mempool|-ptrnm-mempool) mempool=1 ;;
      --package=trnm-types|-ptrnm-types) market=1 ;;
      --package=trnm-worker-agent|-ptrnm-worker-agent|--package=trnm-worker-task-state-boundary|-ptrnm-worker-task-state-boundary) worker=1 ;;
    esac
  done
  [ "$all" -eq 1 ] || return 0
  if [ "$workspace" -eq 1 ]; then node=1; tcp=1; mempool=1; market=1; worker=1; fi
  [ "$node" -eq 1 ] || [ "$tcp" -eq 1 ] || [ "$mempool" -eq 1 ] || [ "$market" -eq 1 ] || [ "$worker" -eq 1 ] || return 0
  TRNM_CI_NATIVE_SELECT_NODE="$node"
  TRNM_CI_NATIVE_SELECT_TCP="$tcp"
  TRNM_CI_NATIVE_SELECT_MEMPOOL="$mempool"
  TRNM_CI_NATIVE_SELECT_MARKET="$market"
  TRNM_CI_NATIVE_SELECT_WORKER="$worker"
  if [ "$(uname -s)" = Linux ] && [ "$(uname -m)" = x86_64 ]; then
    TRNM_CI_NATIVE_PROFILE_SELECTION=requested_not_qualified
    if [ "$node" -eq 1 ]; then
      export TRNM_NODE_INIT_IO_PROFILE=selfhost TRNM_SQLITE_RESERVE_GROWTH_PROFILE=selfhost
    fi
    if [ "$tcp" -eq 1 ]; then
      export TRNM_TCP_FRAME_PROFILE=selfhost TRNM_SOCKET_NONBLOCKING_PROFILE=selfhost
      export TRNM_SOCKET_NODELAY_PROFILE=selfhost TRNM_SOCKET_PEER_ADDR_PROFILE=selfhost TRNM_SOCKET_TIMEOUT_PROFILE=selfhost
    fi
    if [ "$mempool" -eq 1 ]; then
      export TRNM_MEMPOOL_QOS_PROFILE=selfhost
    fi
    if [ "$market" -eq 1 ]; then
      export TRNM_MARKET_REPUTATION_PROFILE=selfhost TRNM_REQUEST_STATUS_PROFILE=selfhost
    fi
    if [ "$worker" -eq 1 ]; then
      export TRNM_WORKER_JOURNAL_READ_FRAMING_PROFILE=selfhost
    fi
  else
    TRNM_CI_NATIVE_PROFILE_SELECTION=unsupported_not_selected
  fi
}

trnm_ci_native_profile_receipt() {
  [ "${TRNM_CI_NATIVE_PROFILE_SELECTION:-not_selected}" != not_selected ] || return 0
  (
    set -o noclobber
    {
      printf 'selection=%s\nnode_profile=%s\ntcp_profile=%s\nnonblock_profile=%s\nnodelay_profile=%s\npeer_addr_profile=%s\ntimeout_profile=%s\nreserve_growth_profile=%s\nmempool_qos_profile=%s\nmarket_reputation_profile=%s\nrequest_status_profile=%s\nworker_journal_read_framing_profile=%s\n' \
        "$TRNM_CI_NATIVE_PROFILE_SELECTION" \
        "${TRNM_NODE_INIT_IO_PROFILE:-unset}" "${TRNM_TCP_FRAME_PROFILE:-unset}" \
        "${TRNM_SOCKET_NONBLOCKING_PROFILE:-unset}" "${TRNM_SOCKET_NODELAY_PROFILE:-unset}" "${TRNM_SOCKET_PEER_ADDR_PROFILE:-unset}" "${TRNM_SOCKET_TIMEOUT_PROFILE:-unset}" \
        "${TRNM_SQLITE_RESERVE_GROWTH_PROFILE:-unset}" "${TRNM_MEMPOOL_QOS_PROFILE:-unset}" "${TRNM_MARKET_REPUTATION_PROFILE:-unset}" "${TRNM_REQUEST_STATUS_PROFILE:-unset}" "${TRNM_WORKER_JOURNAL_READ_FRAMING_PROFILE:-unset}"
      printf 'source='; git rev-parse HEAD
      uname -sm
      if [ "${TRNM_NODE_INIT_IO_PROFILE:-}" = selfhost ]; then
        sha256sum trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.manifest.json \
          trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.hex \
          trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.manifest.json \
          trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.hex
      fi
      if [ "${TRNM_SQLITE_RESERVE_GROWTH_PROFILE:-}" = selfhost ]; then
        sha256sum trillionnium/crates/trnm-sqlite-io-boundary/native/reserve_growth_selfhost.manifest \
          trillionnium/crates/trnm-sqlite-io-boundary/native/reserve_growth_selfhost.hex
      fi
      if [ "${TRNM_TCP_FRAME_PROFILE:-}" = selfhost ]; then
        sha256sum trillionnium/crates/trnm-transport/native/tcp_frame_selfhost.manifest \
          trillionnium/crates/trnm-transport/native/tcp_frame_selfhost.hex
      fi
      if [ "${TRNM_SOCKET_NONBLOCKING_PROFILE:-}" = selfhost ]; then
        sha256sum trillionnium/crates/trnm-transport/native/socket_nonblocking_selfhost.manifest \
          trillionnium/crates/trnm-transport/native/socket_nonblocking_selfhost.hex
      fi
      if [ "${TRNM_SOCKET_NODELAY_PROFILE:-}" = selfhost ]; then
        sha256sum trillionnium/crates/trnm-transport/native/socket_nodelay_selfhost.manifest \
          trillionnium/crates/trnm-transport/native/socket_nodelay_selfhost.hex
      fi
      if [ "${TRNM_SOCKET_PEER_ADDR_PROFILE:-}" = selfhost ]; then
        sha256sum trillionnium/crates/trnm-transport/native/socket_peer_addr_selfhost.manifest \
          trillionnium/crates/trnm-transport/native/socket_peer_addr_selfhost.hex
      fi
      if [ "${TRNM_SOCKET_TIMEOUT_PROFILE:-}" = selfhost ]; then
        sha256sum trillionnium/crates/trnm-transport/native/socket_timeout_selfhost.manifest \
          trillionnium/crates/trnm-transport/native/socket_timeout_selfhost.hex
      fi
      if [ "${TRNM_MEMPOOL_QOS_PROFILE:-}" = selfhost ]; then
        sha256sum trillionnium/crates/trnm-mempool/native/mempool_qos_selfhost.manifest \
          trillionnium/crates/trnm-mempool/native/mempool_qos_selfhost.hex
      fi
      if [ "${TRNM_MARKET_REPUTATION_PROFILE:-}" = selfhost ]; then
        sha256sum trillionnium/crates/trnm-types/native/market_reputation_selfhost.manifest \
          trillionnium/crates/trnm-types/native/market_reputation_selfhost.hex
      fi
      if [ "${TRNM_REQUEST_STATUS_PROFILE:-}" = selfhost ]; then
        sha256sum trillionnium/crates/trnm-types/native/request_status_selfhost.manifest \
          trillionnium/crates/trnm-types/native/request_status_selfhost.hex
      fi
      if [ "${TRNM_WORKER_JOURNAL_READ_FRAMING_PROFILE:-}" = selfhost ]; then
        sha256sum trillionnium/crates/trnm-worker-task-state-boundary/native/journal_read_framing_archive.hex \
          trillionnium/crates/trnm-worker-task-state-boundary/native/journal_read_framing_binding.rs \
          trillionnium/crates/trnm-worker-task-state-boundary/native/journal_read_framing_manifest.json
      fi
    } > "$1"
  )
}

# A subprocess confines all eleven profiles to the single original Cargo invocation.
trnm_ci_native_cargo() (
  trnm_ci_select_native_profiles "$@"
  "$@"
)
