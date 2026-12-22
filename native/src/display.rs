//! Display-only evidence is independent of selection and repeat suppression.
use pyo3::prelude::*;
use std::collections::{BTreeMap, HashMap};

struct Report {
    khz: f64,
    at: f64,
    quality: i64,
    validated: bool,
}
type Station = (String, Option<String>);
#[pyclass]
pub struct Evidence {
    stations: HashMap<Station, (u64, HashMap<String, Report>)>,
    recency: BTreeMap<u64, Station>,
    window: f64,
    tolerance: f64,
    limit: usize,
    sequence: u64,
}

#[pymethods]
impl Evidence {
    #[new]
    fn new(window: f64, tolerance: f64, limit: usize) -> Self {
        Self {
            stations: HashMap::new(),
            window,
            tolerance,
            limit,
            sequence: 0,
            recency: BTreeMap::new(),
        }
    }
    fn note(
        &mut self,
        station: Station,
        receiver: String,
        khz: f64,
        at: f64,
        quality: i64,
        validated: bool,
    ) {
        // Evict one least recently updated station without scanning all live reports.
        self.sequence += 1;
        self.recency.insert(self.sequence, station.clone());
        let (previous, reports) = self.stations.entry(station).or_default();
        self.recency.remove(previous);
        *previous = self.sequence;
        reports.insert(
            receiver,
            Report {
                khz,
                at,
                quality,
                validated,
            },
        );
        if self.stations.len() > self.limit {
            let (_, oldest) = self.recency.pop_first().unwrap();
            self.stations.remove(&oldest);
        }
    }
    fn prune(&mut self, now: f64) {
        self.stations.retain(|_, (sequence, reports)| {
            reports.retain(|_, r| now - r.at <= self.window);
            if reports.is_empty() {
                self.recency.remove(sequence);
                return false;
            }
            true
        });
    }
    fn count(&self, station: Station, khz: f64, now: f64) -> (usize, i64, bool) {
        self.stations
            .get(&station)
            .into_iter()
            .flat_map(|(_, m)| m.values())
            .filter(|r| now - r.at <= self.window && (khz - r.khz).abs() <= self.tolerance)
            .fold((0, 0, false), |(n, q, v), r| {
                (n + 1, q.max(r.quality), v || r.validated)
            })
    }
}

#[pyfunction]
pub fn score(
    receivers: i64,
    quality: i64,
    validated: bool,
    backed: bool,
    corrected: bool,
    person: bool,
) -> i32 {
    let n = receivers.max(quality);
    if person && n == 0 {
        return 60;
    }
    let mut value = match n {
        0 => 20,
        1 => 35,
        2 => 60,
        3 => 72,
        4 => 80,
        5 => 85,
        _ => 90,
    };
    if validated {
        value = value.max(85)
    }
    (value + 5 * i32::from(backed) - 15 * i32::from(corrected)).clamp(5, 99)
}

#[pyfunction]
pub fn rank(values: Vec<Option<f64>>, reverse: bool) -> Vec<usize> {
    let mut order: Vec<_> = (0..values.len()).collect();
    order.sort_by(|&a, &b| match (values[a], values[b]) {
        (Some(x), Some(y)) => {
            let cmp = x.partial_cmp(&y).unwrap_or_else(|| x.total_cmp(&y));
            if reverse {
                cmp.reverse()
            } else {
                cmp
            }
        }
        (Some(_), None) => std::cmp::Ordering::Less,
        (None, Some(_)) => std::cmp::Ordering::Greater,
        _ => std::cmp::Ordering::Equal,
    });
    order
}
