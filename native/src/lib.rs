mod display;
use pyo3::{
    exceptions::PyValueError,
    prelude::*,
    types::{PyBytes, PyDict},
};
use spot_engine::*;
use std::sync::{Arc, Mutex};

#[pyclass(frozen)]
struct Record(Obs);
#[pymethods]
impl Record {
    #[getter]
    fn spot(slf: PyRef<'_, Self>) -> PyRef<'_, Self> {
        slf
    }
    #[getter]
    fn sequence(&self) -> u64 {
        self.0.sequence
    }
    #[getter]
    fn source(&self) -> &str {
        &self.0.source
    }
    #[getter]
    fn role(&self) -> &str {
        match self.0.role {
            Role::Local => "local",
            Role::Rbn => "rbn",
            Role::Gc => "gocluster",
            Role::Cluster => "cluster",
        }
    }
    #[getter]
    fn at(&self) -> f64 {
        self.0.at
    }
    #[getter]
    fn raw<'p>(&self, py: Python<'p>) -> Bound<'p, PyBytes> {
        PyBytes::new(py, &self.0.raw)
    }
    #[getter]
    fn receiver_base(&self) -> &str {
        &self.0.base
    }
    #[getter]
    fn origin(&self) -> &str {
        &self.0.origin
    }
    #[getter]
    fn call(&self) -> &str {
        &self.0.call
    }
    #[getter]
    fn mode(&self) -> &str {
        &self.0.mode
    }
    #[getter]
    fn frequency_hz(&self) -> f64 {
        self.0.hz
    }
    #[getter]
    fn observed_at(&self) -> Option<i64> {
        self.0.stamp
    }
    #[getter]
    fn band(&self) -> &str {
        BANDS[self.0.band as usize].2
    }
}
type ResultRow<'p> = (
    Option<Record>,
    Option<Bound<'p, PyDict>>,
    Vec<Bound<'p, PyBytes>>,
);
fn row(py: Python<'_>, o: Option<Obs>, d: Decision) -> PyResult<ResultRow<'_>> {
    let out = d.output.map(|b| PyBytes::new(py, &b)).into_iter().collect();
    let rec = o.map(Record);
    if d.reason.is_empty() || d.reason == "pass" {
        return Ok((rec, None, out));
    }
    let v = PyDict::new(py);
    v.set_item("call", d.call.as_str())?;
    v.set_item("frequency_hz", d.hz)?;
    v.set_item("frequency_basis", d.basis)?;
    v.set_item("held", d.held)?;
    v.set_item("reason", d.reason)?;
    if let Some(r) = rec.as_ref().filter(|_| d.reason != "local-call-stale") {
        v.set_item("receiver", r.origin())?;
        let pending = d.reason.starts_with("pending-local-call");
        if !pending {
            v.set_item("required", d.required)?;
            v.set_item("support", d.support)?;
            v.set_item("candidate_hz", d.proposal)?;
            v.set_item("anchor_hz", d.anchor)?;
            v.set_item(
                "reference_basis",
                (!d.reference.is_empty()).then_some(d.reference),
            )?;
        }
        if r.0.role == Role::Local {
            v.set_item(
                "call_candidate",
                (!d.candidate.is_empty()).then_some(d.candidate.as_str()),
            )?;
            v.set_item("call_support", d.call_support)?;
            v.set_item("call_required", 2)?;
            if !pending {
                v.set_item("call_reason", d.call_reason)?;
            }
        }
        if !d.occupant.is_empty() {
            v.set_item("occupant", d.occupant.as_str())?;
            v.set_item("occupant_support", d.occupant_support)?;
        }
    }
    Ok((rec, Some(v), out))
}
fn record_failure(
    py: Python<'_>,
    state: &Bound<'_, PyDict>,
    failed: Obs,
    d: Decision,
) -> PyResult<()> {
    let (_, evaluation, _) = row(py, Some(failed), d)?;
    if let Some(v) = evaluation {
        v.del_item("reason")?;
        state.set_item("evaluation", v)?;
    }
    Ok(())
}
#[pyclass(unsendable)]
struct Processor(Engine);
impl Processor {
    fn run<T>(
        &mut self,
        trust: f64,
        callback: Option<Py<PyAny>>,
        f: impl FnOnce(&mut Engine) -> T,
    ) -> PyResult<T> {
        let (result, failure) = self.run_captured(trust, callback, f);
        failure.map_or(Ok(result), |(err, _)| Err(err))
    }
    fn run_captured<T>(
        &mut self,
        trust: f64,
        callback: Option<Py<PyAny>>,
        f: impl FnOnce(&mut Engine) -> T,
    ) -> (T, Option<(PyErr, Obs)>) {
        self.0.trust_quality = Some(trust);
        let errors = Arc::new(Mutex::new(None));
        if let Some(cb) = callback {
            let slot = errors.clone();
            self.0.admission = Some(Box::new(move |spot, line, call, hz| {
                let mut obs = spot.clone();
                obs.raw = line.to_vec();
                let obs = Arc::new(obs);
                Python::attach(|py| {
                    match cb
                        .call1(py, (Record(obs.clone()), call, hz))
                        .and_then(|v| v.is_truthy(py))
                    {
                        Ok(x) => Some(x),
                        Err(e) => {
                            *slot.lock().unwrap() = Some((e, obs));
                            None
                        }
                    }
                })
            }));
        }
        let result = f(&mut self.0);
        self.0.admission = None;
        let error = errors.lock().unwrap().take();
        (result, error)
    }
}
#[pymethods]
impl Processor {
    #[new]
    fn new(config: &str) -> PyResult<Self> {
        let cfg =
            serde_json::from_str(config).map_err(|e| PyValueError::new_err(format!("{e}")))?;
        Ok(Self(Engine::new(cfg).map_err(PyValueError::new_err)?))
    }
    #[allow(clippy::too_many_arguments)]
    fn receive<'p>(
        &mut self,
        py: Python<'p>,
        source: &str,
        role: &str,
        line: &[u8],
        now: f64,
        history: bool,
        admit: bool,
        replay: bool,
        contest_cw: bool,
        trust: f64,
        received_at: Option<f64>,
        callback: Option<Py<PyAny>>,
        failure_state: Option<&Bound<'p, PyDict>>,
    ) -> PyResult<ResultRow<'p>> {
        self.0.set_contest_cw(contest_cw);
        let role = match role {
            "local" => Role::Local,
            "rbn" => Role::Rbn,
            "cluster" => Role::Cluster,
            "gocluster" => Role::Gc,
            _ => return Err(PyValueError::new_err("unknown source role")),
        };
        let (d, failure) = self.run_captured(trust, callback, |e| {
            e.receive(
                source,
                role,
                line,
                now,
                history,
                Options {
                    admit,
                    replay,
                    received_at,
                },
            )
        });
        if let Some((err, failed)) = failure {
            if let Some(state) = failure_state {
                // A due hold can fail before the incoming observation is accepted.
                record_failure(py, state, failed, d)?;
                state.set_item("observation", self.0.observation.clone().map(Record))?;
            }
            return Err(err);
        }
        row(py, self.0.observation.clone(), d)
    }
    #[allow(clippy::too_many_arguments)]
    fn drain<'p>(
        &mut self,
        py: Python<'p>,
        now: f64,
        force: bool,
        trust: f64,
        keys: Option<Vec<HoldKey>>,
        through: Option<f64>,
        callback: Option<Py<PyAny>>,
        failure_state: &Bound<'p, PyDict>,
    ) -> PyResult<
        Vec<(
            ResultRow<'p>,
            std::collections::HashMap<&'static str, usize>,
        )>,
    > {
        let ((events, decision), failure) = self.run_captured(trust, callback, |e| {
            e.drain_matching_captured(now, force, keys.as_deref(), through)
        });
        if let Some((err, failed)) = failure {
            if let Some(d) = decision {
                record_failure(py, failure_state, failed, d)?;
            }
            return Err(err);
        }
        events
            .into_iter()
            .map(|(o, mut d)| {
                let delta = std::mem::take(&mut d.delta);
                Ok((row(py, Some(o), d)?, delta))
            })
            .collect()
    }
    fn confirm<'p>(
        &mut self,
        py: Python<'p>,
        w: &Record,
        c: &Record,
        now: f64,
        trust: f64,
        callback: Option<Py<PyAny>>,
    ) -> PyResult<Option<ResultRow<'p>>> {
        self.run(trust, callback, |e| e.confirm(&w.0, &c.0, now))?
            .map(|d| row(py, Some(w.0.clone()), d))
            .transpose()
    }
    fn confirmed(&mut self, call: &str, band: &str, hz: f64, now: f64, trust: f64) -> bool {
        self.0.trust_quality = Some(trust);
        self.0.confirmed_cw(call, band, hz, now)
    }
    fn reset(&mut self, source: &str, t: f64) {
        self.0.reset(source, t)
    }
    fn hold(&self, key: HoldKey) -> Option<(Record, f64, bool)> {
        self.0.hold(key).map(|(o, d, r)| (Record(o), d, r))
    }
    fn holds(&self) -> Vec<(HoldKey, Record, f64, bool)> {
        self.0
            .holds()
            .map(|(k, o, d, r)| (k, Record(o), d, r))
            .collect()
    }
    fn enable_continuity_trial(&mut self, calls: Vec<String>) {
        self.0.continuity_trial = Some(calls.into_iter().collect());
    }
    fn enable_alias_trial(&mut self) {
        self.0.trial_alias_guard = true;
    }
    fn clear_repeats(&mut self) {
        self.0.clear_repeats()
    }
    fn repeats(&self) -> Vec<(String, String, String)> {
        self.0.repeat_keys()
    }
    fn records(&self, which: &str) -> Vec<Record> {
        self.0.records(which).into_iter().map(Record).collect()
    }
    fn snapshot(&mut self, t: f64) -> std::collections::HashMap<&'static str, usize> {
        self.0.snapshot(t)
    }
    #[pyo3(signature = (t, sources=None))]
    fn align(&mut self, t: f64, sources: Option<Vec<String>>) -> PyResult<String> {
        let rows = match sources {
            Some(ids) => self
                .0
                .alignment(t, &ids.iter().map(String::as_str).collect::<Vec<_>>()),
            None => self.0.all_alignments(t),
        };
        serde_json::to_string(&rows).map_err(|e| PyValueError::new_err(e.to_string()))
    }
}
#[pymodule]
fn _pouncer(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add("API_VERSION", 2)?;
    m.add_class::<display::Evidence>()?;
    m.add_function(wrap_pyfunction!(display::score, m)?)?;
    m.add_function(wrap_pyfunction!(display::rank, m)?)?;
    m.add_class::<Processor>()
}
