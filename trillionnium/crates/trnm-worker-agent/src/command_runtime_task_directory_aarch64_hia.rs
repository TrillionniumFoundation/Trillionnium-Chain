//! Representation adapter for the independent HIA task-directory iterator.
#[path = "../../../../hia/platform/worker_task_directory_aarch64_consumer_v1/directory.rs"]
mod directory;

use std::{
    cell::RefCell,
    ffi::OsString,
    io,
    iter::FusedIterator,
    path::{Path, PathBuf},
    rc::Rc,
};

#[cfg(test)]
static CALLS: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);

#[cfg(test)]
pub(crate) fn call_count() -> usize {
    CALLS.load(std::sync::atomic::Ordering::Relaxed)
}

/// Keep the original spelling of the opened path, as std::fs::DirEntry does.
/// Entries retain the directory owner, matching the original DirEntry FD lifetime.
/// No UTF-8, numeric, inode or type decision belongs to this representation.
#[derive(Debug)]
pub(crate) struct Entry<'a> {
    parent: &'a Path,
    name: OsString,
    _owner: Rc<RefCell<directory::DirectoryNames>>,
}

impl Entry<'_> {
    pub(crate) fn file_name(&self) -> OsString {
        self.name.clone()
    }

    pub(crate) fn path(&self) -> PathBuf {
        self.parent.join(&self.name)
    }
}

#[derive(Debug)]
pub(crate) struct Entries<'a> {
    parent: &'a Path,
    names: Rc<RefCell<directory::DirectoryNames>>,
}

pub(crate) fn read_dir(path: &str) -> io::Result<Entries<'_>> {
    #[cfg(test)]
    CALLS.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
    let parent = Path::new(path);
    Ok(Entries {
        parent,
        names: Rc::new(RefCell::new(directory::open(parent)?)),
    })
}

impl<'a> Iterator for Entries<'a> {
    type Item = io::Result<Entry<'a>>;

    fn next(&mut self) -> Option<Self::Item> {
        let next = self.names.borrow_mut().next();
        next.map(|value| {
            value.map(|name| Entry {
                parent: self.parent,
                name,
                _owner: Rc::clone(&self.names),
            })
        })
    }
}

impl FusedIterator for Entries<'_> {}
