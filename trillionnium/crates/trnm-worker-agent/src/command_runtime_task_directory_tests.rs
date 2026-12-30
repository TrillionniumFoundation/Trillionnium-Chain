// Included as a separate module inside the original descendant_owner.
use super::*;

#[cfg(all(feature = "worker-task-directory-candidate", worker_task_directory_hia))]
#[test]
fn task_directory_native_is_selected_in_the_actual_complete_scan() {
    let before = super::super::super::native_task_directory::call_count();
    let (_, changed) = child_ids(Instant::now() + Duration::from_secs(3)).unwrap();
    assert!(!changed);
    assert_eq!(
        super::super::super::native_task_directory::call_count(),
        before + 1,
        "the complete ordinary child_ids scan must open the native iterator once"
    );
}

#[cfg(all(feature = "worker-task-directory-candidate", worker_task_directory_hia))]
#[test]
fn task_directory_expired_deadline_keeps_the_original_error_and_releases_fd() {
    let descriptors = || fs::read_dir("/proc/self/fd").unwrap().count();
    let count = descriptors();
    let before = super::super::super::native_task_directory::call_count();
    let error = child_ids(Instant::now()).unwrap_err();
    assert_eq!(error.to_string(), "worker descendant cleanup deadline");
    assert_eq!(
        super::super::super::native_task_directory::call_count(),
        before + 1
    );
    assert_eq!(
        descriptors(),
        count,
        "the early return must drop its owned directory"
    );
}
