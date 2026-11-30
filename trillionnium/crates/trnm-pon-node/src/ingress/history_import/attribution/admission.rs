//! Four bounded observations inside the original admission transaction.
//! Missing spans and failed telemetry never authorize persistence or CPU credit.
use super::{HistoryNativeSpan, NativeAttribution, Span};
use crate::Result;
use serde::Serialize;

pub(super) const MAX_ADMISSION_SUBSTEPS: usize = 4;

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum HistoryAdmissionSubstep {
    BeginImmediate,
    TransactionBodyReadback,
    NativeCompletion,
    SqliteCommit,
}

#[derive(Clone, Copy, Debug, Serialize)]
pub struct HistoryAdmissionSubstepObservation {
    pub substep: HistoryAdmissionSubstep,
    pub entered: bool,
    pub returned: bool,
    /// Native structured code remains in span.error_code. SQLite failures
    /// retain their original native conversion and have no invented code.
    pub error_source: Option<&'static str>,
    pub sqlite_extended_error_code: Option<i32>,
    pub span: HistoryNativeSpan,
}

#[derive(Clone, Debug, Serialize)]
pub struct HistoryAdmissionPersistenceSnapshot {
    pub schema: &'static str,
    pub substeps: Vec<HistoryAdmissionSubstepObservation>,
    pub substep_capacity: usize,
    pub observation_has_consensus_authority: bool,
    pub scope: &'static str,
}

pub(crate) struct AdmissionGuard<'a> {
    recorder: &'a NativeAttribution,
    substep: HistoryAdmissionSubstep,
    span: Span,
    recorded: bool,
    error_source: Option<&'static str>,
    sqlite_extended_error_code: Option<i32>,
}
impl<'a> AdmissionGuard<'a> {
    pub(crate) fn new(recorder: &'a NativeAttribution, substep: HistoryAdmissionSubstep) -> Self {
        let span = Span::start(recorder.epoch);
        let recorded = if let Ok(mut slots) = recorder.shared.slots.try_lock() {
            let row = &mut slots.admission[substep as usize];
            if row.is_none() {
                *row = Some(HistoryAdmissionSubstepObservation {
                    substep,
                    entered: true,
                    returned: false,
                    error_source: None,
                    sqlite_extended_error_code: None,
                    span: span.value,
                });
                true
            } else {
                recorder.fail();
                false
            }
        } else {
            recorder.fail();
            false
        };
        Self {
            recorder,
            substep,
            span,
            recorded,
            error_source: None,
            sqlite_extended_error_code: None,
        }
    }

    pub(crate) fn finish<T>(mut self, result: &Result<T>) {
        self.span.returned(result);
        self.error_source = result.as_ref().err().map(|_| "native");
    }

    pub(crate) fn finish_sql_result<T>(mut self, result: &rusqlite::Result<T>) {
        self.span.value.completed = true;
        self.span.value.accepted = Some(result.is_ok());
        self.error_source = result.as_ref().err().map(|_| "sqlite");
        self.sqlite_extended_error_code = match result {
            Err(rusqlite::Error::SqliteFailure(error, _)) => Some(error.extended_code),
            _ => None,
        };
    }
}
impl Drop for AdmissionGuard<'_> {
    fn drop(&mut self) {
        self.span.end(self.recorder.epoch);
        if self.recorded {
            if let Ok(mut slots) = self.recorder.shared.slots.try_lock() {
                slots.admission[self.substep as usize] = Some(HistoryAdmissionSubstepObservation {
                    substep: self.substep,
                    entered: true,
                    returned: self.span.value.completed,
                    error_source: self.error_source,
                    sqlite_extended_error_code: self.sqlite_extended_error_code,
                    span: self.span.value,
                });
            } else {
                self.recorder.fail();
            }
        }
    }
}

#[cfg(test)]
mod tests;
