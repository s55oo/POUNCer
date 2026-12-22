//! Display-only evidence is independent of selection and repeat suppression.
use pyo3::prelude::*;
use std::collections::HashMap;

struct Report {
    khz: f64,
    at: f64,
    quality: i64,
    validated: bool,
}
type Station = (String, Option<String>);
#[pyclass]
pub struct Evidence {
    stations: HashMap<Station, HashMap<String, Report>>,
    window: f64,
    tolerance: f64,
    limit: usize,
    next_prune: f64,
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
            next_prune: f64::NEG_INFINITY,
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
        self.stations.entry(station).or_default().insert(
            receiver,
            Report {
                khz,
                at,
                quality,
                validated,
            },
        );
        if self.stations.len() > self.limit && at >= self.next_prune {
            self.prune(at)
        }
    }
    fn prune(&mut self, now: f64) {
        self.next_prune = now + 1.0;
        self.stations.retain(|_, reports| {
            reports.retain(|_, r| now - r.at <= self.window);
            !reports.is_empty()
        });
    }
    fn count(&self, station: Station, khz: f64, now: f64) -> (usize, i64, bool) {
        self.stations
            .get(&station)
            .into_iter()
            .flat_map(|m| m.values())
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
            let cmp = x.partial_cmp(&y).unwrap_or(std::cmp::Ordering::Equal);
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
