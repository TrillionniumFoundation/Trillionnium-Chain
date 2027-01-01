//! Choose the explicit M05 v3 reader while retaining the complete v2 reader.
use std::env;
const PROFILE: &str = "TRNM_MEMPOOL_CURRENT_SOURCE_PROFILE";

pub(crate) fn profile() -> bool {
    if env::var_os(PROFILE).as_deref() == Some(std::ffi::OsStr::new("typed-v3")) {
        crate::current_source_build_v3::profile()
    } else {
        crate::current_source_build::profile()
    }
}

#[cfg(any(
    feature = "hia-mempool-qos-native",
    feature = "hia-mempool-durable-native",
    feature = "hia-mempool-typed-metadata-native"
))]
pub(crate) fn select(label: &str) -> bool {
    if env::var_os(PROFILE).as_deref() == Some(std::ffi::OsStr::new("typed-v3")) {
        crate::current_source_build_v3::select(label)
    } else {
        crate::current_source_build::select(label)
    }
}
