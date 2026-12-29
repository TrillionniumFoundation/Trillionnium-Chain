use std::alloc::{GlobalAlloc, Layout, System};
use std::sync::atomic::{AtomicU64, AtomicUsize, Ordering};
extern "C" {
    fn bounded_watch_active_on_current_thread() -> i32;
}
const ROWS: usize = 4096;
static LEN: AtomicUsize = AtomicUsize::new(0);
static ATTEMPTS: AtomicU64 = AtomicU64::new(0);
static FAIL_AT: AtomicU64 = AtomicU64::new(0);
static DATA: [AtomicU64; ROWS * 4] = [const { AtomicU64::new(0) }; ROWS * 4];
fn record(kind: u64, layout: Layout, new_size: usize) -> bool {
    if unsafe { bounded_watch_active_on_current_thread() } == 0 {
        return false;
    }
    let index = LEN.fetch_add(1, Ordering::SeqCst);
    if index < ROWS {
        for (offset, value) in [
            kind,
            layout.size() as u64,
            layout.align() as u64,
            new_size as u64,
        ]
        .into_iter()
        .enumerate()
        {
            DATA[index * 4 + offset].store(value, Ordering::SeqCst);
        }
    }
    if kind == 3 {
        return false;
    }
    let attempt = ATTEMPTS.fetch_add(1, Ordering::SeqCst) + 1;
    let selected = FAIL_AT.load(Ordering::SeqCst);
    selected != 0 && attempt == selected
}
pub struct ObservedAllocator;
unsafe impl GlobalAlloc for ObservedAllocator {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        if record(1, layout, 0) {
            std::ptr::null_mut()
        } else {
            unsafe { System.alloc(layout) }
        }
    }
    unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
        if record(4, layout, 0) {
            std::ptr::null_mut()
        } else {
            unsafe { System.alloc_zeroed(layout) }
        }
    }
    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        if record(2, layout, size) {
            std::ptr::null_mut()
        } else {
            unsafe { System.realloc(ptr, layout, size) }
        }
    }
    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        record(3, layout, 0);
        unsafe {
            System.dealloc(ptr, layout);
        }
    }
}
#[global_allocator]
static ALLOCATOR: ObservedAllocator = ObservedAllocator;
#[no_mangle]
pub extern "C" fn bounded_alloc_begin(failure: u64) {
    LEN.store(0, Ordering::SeqCst);
    ATTEMPTS.store(0, Ordering::SeqCst);
    FAIL_AT.store(failure, Ordering::SeqCst);
}
pub fn rows() -> Vec<[u64; 4]> {
    let count = LEN.load(Ordering::SeqCst);
    assert!(count < ROWS, "complete allocation trace exceeded capacity");
    (0..count)
        .map(|n| std::array::from_fn(|i| DATA[n * 4 + i].load(Ordering::SeqCst)))
        .collect()
}
pub fn attempts() -> u64 {
    ATTEMPTS.load(Ordering::SeqCst)
}
