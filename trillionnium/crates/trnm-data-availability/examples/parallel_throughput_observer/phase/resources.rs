//! Bounded, read-only bookends. These are not atomic or per-device latency probes.
use serde_json::{json, Value};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs::File,
    io::Read,
    path::{Component, Path, PathBuf},
    time::Instant,
};

const MAX_BYTES: u64 = 65_536;

struct Captured {
    raw: Option<String>,
    error: Option<String>,
}

impl Captured {
    fn read(path: &Path) -> Self {
        let mut text = String::new();
        let result = File::open(path).and_then(|f| f.take(MAX_BYTES).read_to_string(&mut text));
        match result {
            Ok(_) if (text.len() as u64) < MAX_BYTES => Self {
                raw: Some(text),
                error: None,
            },
            Ok(_) => Self {
                raw: None,
                error: Some("resource text reached original observation bound".into()),
            },
            Err(error) => Self {
                raw: None,
                error: Some(format!("{}: {error}", path.display())),
            },
        }
    }

    fn unavailable(reason: &str) -> Self {
        Self {
            raw: None,
            error: Some(reason.to_owned()),
        }
    }

    fn json(&self) -> Value {
        json!({"raw":self.raw, "error":self.error, "available":self.raw.is_some()})
    }

    fn counters(&self, nested: bool) -> Result<BTreeMap<String, u64>, String> {
        let raw = self
            .raw
            .as_ref()
            .ok_or_else(|| self.error.clone().unwrap_or_default())?;
        let mut counters = BTreeMap::new();
        for line in raw.lines().filter(|line| !line.trim().is_empty()) {
            let fields: Vec<_> = line.split_whitespace().collect();
            if nested {
                let device = fields.first().ok_or("empty device line")?;
                for field in &fields[1..] {
                    let (key, value) = field.split_once('=').ok_or("device counter format")?;
                    if !matches!(
                        key,
                        "rbytes" | "wbytes" | "rios" | "wios" | "dbytes" | "dios"
                    ) {
                        continue;
                    }
                    let value = value.parse::<u64>().map_err(|_| "device counter value")?;
                    if counters.insert(format!("{device}/{key}"), value).is_some() {
                        return Err("duplicate device counter".into());
                    }
                }
            } else {
                if fields.len() != 2 {
                    return Err("flat counter format".into());
                }
                let key = fields[0].trim_end_matches(':').to_owned();
                let value = fields[1].parse::<u64>().map_err(|_| "flat counter value")?;
                if counters.insert(key, value).is_some() {
                    return Err("duplicate flat counter".into());
                }
            }
        }
        Ok(counters)
    }
}

pub(super) struct Sample {
    started: Instant,
    finished: Instant,
    path: Result<PathBuf, String>,
    cpu: Captured,
    cpu_local: Captured,
    cgroup_io: Captured,
    process_io: Captured,
}

impl Sample {
    pub(super) fn read() -> Self {
        let started = Instant::now();
        let path = (|| -> Result<PathBuf, String> {
            let cgroup = Captured::read(Path::new("/proc/self/cgroup"));
            let raw = cgroup.raw.ok_or_else(|| cgroup.error.unwrap_or_default())?;
            let entries: Vec<_> = raw
                .lines()
                .filter_map(|line| line.strip_prefix("0::"))
                .collect();
            if entries.len() != 1 {
                return Err("one unified cgroup path is required".into());
            }
            let relative = Path::new(entries[0].trim_start_matches('/'));
            if relative
                .components()
                .any(|p| !matches!(p, Component::Normal(_)))
            {
                return Err("cgroup path is not ordinary relative components".into());
            }
            Ok(Path::new("/sys/fs/cgroup").join(relative))
        })();
        let read = |name| match &path {
            Ok(path) => Captured::read(&path.join(name)),
            Err(error) => Captured::unavailable(error),
        };
        let cpu = read("cpu.stat");
        let cpu_local = read("cpu.stat.local");
        let cgroup_io = read("io.stat");
        let process_io = Captured::read(Path::new("/proc/self/io"));
        Self {
            started,
            finished: Instant::now(),
            path,
            cpu,
            cpu_local,
            cgroup_io,
            process_io,
        }
    }

    fn json(&self) -> Value {
        json!({
            "cgroup_path":self.path.as_ref().ok().map(|p| p.to_string_lossy()),
            "cgroup_path_error":self.path.as_ref().err(),
            "sampling_wall_ns":self.finished.duration_since(self.started).as_nanos(),
            "cpu_stat":self.cpu.json(), "cpu_stat_local":self.cpu_local.json(),
            "cgroup_io":self.cgroup_io.json(), "process_io":self.process_io.json()
        })
    }
}

fn delta(before: &Captured, after: &Captured, nested: bool) -> Value {
    let (left, right) = (before.counters(nested), after.counters(nested));
    let (Ok(left), Ok(right)) = (&left, &right) else {
        return json!({
            "status":"UNAVAILABLE_OR_UNPARSED",
            "before_error":left.err(), "after_error":right.err(),
            "counters":Value::Null
        });
    };
    let keys: BTreeSet<_> = left.keys().chain(right.keys()).cloned().collect();
    let mut values = BTreeMap::new();
    let mut missing = Vec::new();
    let mut regressed = Vec::new();
    for key in keys {
        match (left.get(&key), right.get(&key)) {
            (Some(before), Some(after)) => match after.checked_sub(*before) {
                Some(value) => {
                    values.insert(key, value);
                }
                None => regressed.push(key),
            },
            _ => missing.push(key),
        }
    }
    json!({
        "status":if missing.is_empty() && regressed.is_empty() {"COMPLETE"} else {"INCOMPLETE"},
        "counters":values, "missing_at_one_bookend":missing,
        "regressed_counters":regressed, "missing_counters_assumed_zero":false
    })
}

pub(super) fn pair(before: Sample, after: Sample, start: Instant, complete_ns: u64) -> Value {
    let end = start + std::time::Duration::from_nanos(complete_ns);
    let same_path = before.path.is_ok() && before.path == after.path;
    let cpu = delta(&before.cpu, &after.cpu, false);
    let cpu_local = delta(&before.cpu_local, &after.cpu_local, false);
    let cgroup_io = delta(&before.cgroup_io, &after.cgroup_io, true);
    let process_io = delta(&before.process_io, &after.process_io, false);
    let local_runqueue_counter_available = same_path
        && cpu_local["status"] == "COMPLETE"
        && cpu_local["counters"].get("throttled_usec").is_some();
    let before_gap = start.checked_duration_since(before.finished);
    let after_gap = after.started.checked_duration_since(end);
    let bookends_bracket_transfer = before_gap.is_some() && after_gap.is_some();
    let declared_complete = same_path
        && bookends_bracket_transfer
        && cpu["status"] == "COMPLETE"
        && process_io["status"] == "COMPLETE"
        && cpu["counters"].get("nr_throttled").is_some()
        && cpu["counters"].get("throttled_usec").is_some()
        && process_io["counters"].get("read_bytes").is_some()
        && process_io["counters"].get("write_bytes").is_some();
    json!({
        "scope":"this job cgroup CPU; this native process I/O; no atomic sample or per-phase physical I/O attribution",
        "declared_cpu_and_process_io_complete":declared_complete,
        "same_cgroup_path":same_path, "atomic_snapshot":false,
        "sample_order":["proc_self_cgroup","cpu.stat","cpu.stat.local","io.stat","proc_self_io"],
        "maximum_bytes_per_file":MAX_BYTES,
        "bookends_bracket_transfer":bookends_bracket_transfer,
        "before_sample_end_to_transfer_start_ns":before_gap.map(|gap| gap.as_nanos()),
        "transfer_end_to_after_sample_start_ns":after_gap.map(|gap| gap.as_nanos()),
        "before":before.json(), "after":after.json(),
        "cgroup_cpu_delta":cpu, "cgroup_cpu_local_delta":cpu_local,
        "cgroup_io_delta":cgroup_io, "process_io_delta":process_io,
        "cgroup_io_available":before.cgroup_io.raw.is_some() && after.cgroup_io.raw.is_some(),
        "local_runqueue_throttling_counter_available":local_runqueue_counter_available,
        "local_runqueue_throttling_scope":"local runqueue throttling, which may include inherited limits; not independently measured ancestor elapsed time",
        "missing_io_is_zero":false,
        "cgroup_io_delta_keys":["rbytes","wbytes","rios","wios","dbytes","dios"],
        "other_device_fields_retained_raw_without_counter_assumptions":true,
        "process_io_write_bytes_is_durable_write_completion":false
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn normal_counter_bookends_keep_each_documented_unit() {
        let before = Captured {
            raw: Some("usage_usec 20\nnr_throttled 2\nthrottled_usec 5\n".into()),
            error: None,
        };
        let after = Captured {
            raw: Some("usage_usec 29\nnr_throttled 3\nthrottled_usec 8\n".into()),
            error: None,
        };
        let result = delta(&before, &after, false);
        assert_eq!(result["status"], "COMPLETE");
        assert_eq!(result["counters"]["usage_usec"], 9);
        assert_eq!(result["counters"]["nr_throttled"], 1);
        assert_eq!(result["counters"]["throttled_usec"], 3);
    }
}
