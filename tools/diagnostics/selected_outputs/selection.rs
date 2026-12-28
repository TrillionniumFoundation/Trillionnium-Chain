//! Process-local, single-stream inference selection for a development harness.
//! The caller verifies both model and environment before installing a snapshot.
//! No external effects in scoring callbacks. Results are released by score().

use std::sync::{Arc, Condvar, Mutex};
use std::time::Duration;

struct Entry<T> {
    generation: u64,
    value: T,
}

struct State<T> {
    active: Option<Arc<Entry<T>>>,
    closed: bool,
    readers: usize,
}

pub struct Selection<T> {
    state: Mutex<State<T>>,
    drained: Condvar,
    max_readers: usize,
}

#[derive(Debug, Eq, PartialEq)]
pub enum Error {
    Waiting,
    Closed,
    Capacity,
    Sequence,
}

pub struct Answer<R> {
    pub generation: u64,
    pub value: R,
}

struct Guard<'a, T> {
    selection: &'a Selection<T>,
    snapshot: Option<Arc<Entry<T>>>,
}

impl<T> Drop for Guard<'_, T> {
    fn drop(&mut self) {
        // Release the payload before reporting that the reader has left.
        drop(self.snapshot.take());
        let mut state = self.selection.state.lock().unwrap();
        state.readers -= 1;
        if state.readers == 0 {
            self.selection.drained.notify_all();
        }
    }
}

impl<T> Selection<T> {
    pub fn new(max_readers: usize) -> Self {
        assert!(max_readers > 0);
        Self {
            state: Mutex::new(State {
                active: None,
                closed: false,
                readers: 0,
            }),
            drained: Condvar::new(),
            max_readers,
        }
    }

    // Publish a fully prepared generation. No loader or scorer holds the lock.
    pub fn install(&self, generation: u64, value: T) -> Result<(), Error> {
        let entry = Arc::new(Entry { generation, value });
        let retired = {
            let mut state = self.state.lock().unwrap();
            if state.closed {
                return Err(Error::Closed);
            }
            let previous = state.active.as_ref().map_or(0, |p| p.generation);
            if previous.checked_add(1) != Some(generation) {
                return Err(Error::Sequence);
            }
            state.active.replace(entry)
        };
        drop(retired);
        Ok(())
    }

    pub fn score<R>(&self, f: impl FnOnce(&T) -> R) -> Result<Answer<R>, Error> {
        let guard = {
            let mut state = self.state.lock().unwrap();
            if state.closed {
                return Err(Error::Closed);
            }
            if state.readers == self.max_readers {
                return Err(Error::Capacity);
            }
            let snapshot = state.active.clone().ok_or(Error::Waiting)?;
            state.readers += 1;
            Guard {
                selection: self,
                snapshot: Some(snapshot),
            }
        };
        let snapshot = guard.snapshot.as_ref().unwrap();
        let value = f(&snapshot.value);
        // Decide release at a separate point. A withdrawal between selection
        // and this check suppresses the computed output.
        if self.state.lock().unwrap().closed {
            return Err(Error::Closed);
        }
        Ok(Answer {
            generation: snapshot.generation,
            value,
        })
    }

    // Stop admission before applying the external registry transaction.
    // A failed or inconclusive transaction leaves the local gate closed.
    pub fn close(&self) {
        let retired = {
            let mut state = self.state.lock().unwrap();
            state.closed = true;
            state.active.take()
        };
        drop(retired);
    }

    pub fn drain(&self, limit: Duration) -> bool {
        let state = self.state.lock().unwrap();
        if !state.closed {
            return false;
        }
        let (state, _) = self
            .drained
            .wait_timeout_while(state, limit, |s| s.readers != 0)
            .unwrap();
        state.readers == 0
    }
}
