use super::*;
fn strength(mut reports: Vec<(f64, S, bool)>, r: f64) -> (usize, usize) {
    reports.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let mut bases = HashMap::<&S, usize>::new();
    let mut active = 0;
    let mut left = 0;
    let mut best = (0, 0);
    for (hz, base, fresh) in &reports {
        *bases.entry(base).or_default() += 1;
        active += *fresh as usize;
        while hz - reports[left].0 > r {
            let (_, old, recent) = &reports[left];
            let n = bases.get_mut(old).unwrap();
            *n -= 1;
            if *n == 0 {
                bases.remove(old);
            }
            active -= *recent as usize;
            left += 1;
        }
        let count = bases.len();
        if count >= 2 {
            let need = if active == 0 {
                2
            } else {
                match count {
                    2..=4 => 2,
                    5..=15 => 3,
                    16..=30 => 4,
                    _ => 5,
                }
            };
            best = best.max((need, count))
        }
    }
    best
}
impl Engine {
    fn fresh(&self, o: &Spot, t: f64) -> bool {
        let window = self.cfg.cw_conflict_seconds;
        o.stamp.is_some_and(|s| {
            let age = t - s as f64;
            (0.0..window).contains(&(t - o.at))
                && (0.0..window + 60.).contains(&age)
                && age <= self.cfg.max_age_seconds
        })
    }
    pub(super) fn record_cw(&mut self, o: &Obs, prior: Option<&Obs>, now: f64) {
        let Some(stamp) = o.stamp else { return };
        if !o.skimmer {
            return;
        }
        self.cw
            .put(o.key(), o.clone(), o.at, [self.bin(o), Index::Id(o.id())]);
        if self.cfg.contest_cw && self.fresh(o, now) {
            let mut key = (o.ep(), o.source.clone(), stamp, o.hz.to_bits(), None);
            if self.history.get(&key).is_some() {
                let moved = if self.trust_quality.is_some() {
                    self.history
                        .group(&o.ep())
                        .last()
                        .is_some_and(|(_, v)| (v.hz - o.hz).abs() > 300.)
                } else {
                    prior.is_some_and(|v| v.skimmer && (v.hz - o.hz).abs() > 300.)
                };
                if !moved {
                    return;
                }
                key.4 = Some(o.at.to_bits())
            }
            self.history.put(
                key,
                Point {
                    at: o.at,
                    stamp,
                    hz: o.hz,
                },
                o.at,
                [o.ep()],
            );
        }
    }
    fn activity(&self, o: &Spot, before: f64) -> (bool, bool) {
        let stamp = o.stamp.unwrap();
        let mut points: Vec<_> = self
            .history
            .group(&o.ep())
            .map(|x| x.1)
            .filter(|p| p.at <= o.at && p.at < before && (0..900).contains(&(stamp - p.stamp)))
            .collect();
        points.sort_by(|a, b| (a.stamp, a.at).partial_cmp(&(b.stamp, b.at)).unwrap());
        let mut channels: Vec<f64> = vec![];
        let mut previous = None;
        let mut returned = false;
        let mut owner = false;
        for p in points {
            if !returned {
                let i = if let Some(i) = channels.iter().position(|f| (f - p.hz).abs() <= 300.) {
                    returned = previous != Some(i);
                    i
                } else {
                    channels.push(p.hz);
                    channels.len() - 1
                };
                previous = Some(i);
            }
            if (p.hz - o.hz).abs() > 125. {
                owner = false
            } else if p.stamp < stamp && (90.0..=300.).contains(&(o.at - p.at)) {
                owner = true
            }
        }
        (owner, channels.len() >= 4 && !returned)
    }
    // Used only after ordinary admission has succeeded. Repeated sightings
    // must span minutes. A distant intervening report breaks continuity.
    fn established(&self, o: &Spot, hz: f64, before: f64, historical: bool) -> bool {
        let Some(stamp) = o.stamp else { return false };
        let mut minutes = HashSet::new();
        let mut last_move = f64::NEG_INFINITY;
        for (_, p) in self.history.group(&o.ep()) {
            if p.at >= before || p.at > o.at || p.stamp > stamp {
                continue;
            }
            if (p.hz - hz).abs() > 500. {
                last_move = last_move.max(p.at);
            }
        }
        for (_, p) in self.history.group(&o.ep()) {
            if p.at > last_move
                && p.at < before
                && p.stamp < stamp
                && (90.0..=420.).contains(&(o.at - p.at))
                && (p.hz - hz).abs() <= 250.
            {
                minutes.insert(p.stamp);
            }
        }
        minutes.len() >= 2 || historical && !minutes.is_empty()
    }

    // Score each coherent frequency window independently. For a mirrored
    // receiver take only its freshest contribution, in quarter-vote units.
    fn rival_weight(&self, o: &Spot, d: &Decision, now: f64, before: f64) -> usize {
        let r = self.cfg.cw_conflict_hz;
        let mut reports = vec![];
        for (_, v) in self
            .cw
            .group(&Index::Id((o.band, o.mode.clone(), d.occupant.clone())))
        {
            if v.at >= before || !self.fresh(v, now) || (v.hz - d.hz).abs() > r {
                continue;
            }
            let age = (now - v.at).max(now - v.stamp.unwrap() as f64 - 59.);
            reports.push((
                v.hz,
                &v.base,
                if age < 60. {
                    4
                } else if age < 120. {
                    2
                } else {
                    1
                },
            ));
        }
        reports.sort_by(|a, b| a.0.total_cmp(&b.0));
        let mut best = 0;
        let mut bases = HashMap::new();
        for (i, (low, _, _)) in reports.iter().enumerate() {
            if i > 0 && reports[i - 1].0 == *low {
                continue;
            }
            bases.clear();
            for &(hz, base, weight) in &reports[i..] {
                if hz - low > r {
                    break;
                }
                let score = bases.entry(base).or_insert(0);
                *score = weight.max(*score);
            }
            if bases.len() >= 10 && bases.values().filter(|&&w| w == 4).count() >= 3 {
                best = best.max(bases.values().sum::<usize>());
            }
        }
        best
    }

    pub(super) fn contest(
        &mut self,
        o: &Spot,
        d: &mut Decision,
        now: f64,
        before: f64,
    ) -> Option<Label> {
        let r = self.cfg.cw_conflict_hz;
        let contest = self.cfg.contest_cw;
        let fresh = self.fresh(o, now);
        let mut trusted = self.trusted(o);
        let mut calls = IndexMap::<S, Vec<_>>::new();
        let mut votes = HashSet::new();
        let mut discovery = HashSet::new();
        for v in self.nearby(
            &self.cw,
            o,
            &o.mode,
            d.hz,
            if contest { r.max(300.) } else { r },
        ) {
            if v.at >= before || !self.fresh(&v, now) {
                continue;
            }
            let dist = (v.hz - d.hz).abs();
            let age = (now - v.at).max(now - v.stamp.unwrap() as f64 - 59.);
            if o.call == v.call && fresh {
                if dist <= r {
                    trusted |= self.trusted(&v)
                }
                let sep = dist.max((v.hz - o.hz).abs());
                if sep <= r {
                    votes.insert(v.base.clone());
                }
                if contest && age < 120. && sep <= 300. {
                    discovery.insert(v.base.clone());
                }
            } else if v.call != o.call && dist <= r {
                calls
                    .entry(v.call.clone())
                    .or_default()
                    .push((v.hz, v.base.clone(), age < 60.))
            }
        }
        let mut best = (0, 0);
        for (call, v) in calls {
            let score = strength(v, r);
            if score > best {
                best = score;
                d.occupant = call
            }
        }
        let held = self
            .conflicts
            .group(&o.ep())
            .find(|x| (x.1.hz - d.hz).abs() <= r)
            .map(|x| x.1.occupant.clone());
        if best.0 == 0 {
            if let Some(call) = &held {
                best.0 = 2;
                d.occupant = call.clone()
            }
        }
        if !trusted && votes.len() < best.0 {
            if held.is_none() {
                self.conflicts.put(
                    (o.ep(), d.hz.to_bits()),
                    Conflict {
                        source: o.source.clone(),
                        occupant: d.occupant.clone(),
                        hz: d.hz,
                    },
                    o.at,
                    [o.ep()],
                )
            }
            d.support = votes.len();
            d.required = best.0;
            d.occupant_support = best.1;
            self.inc("cw_conflicts_held");
            return Some("cw-conflict-unconfirmed");
        }
        // A live, very strong near-spelling may produce a systematic
        // decoder error across more than the usual 3-5 receivers. Wait for
        // stronger evidence, never rewrite the call. A quiet run yields.
        if (self.trial_alias_guard || self.continuity_trial.is_some())
            && contest
            && !trusted
            && best.0 >= 3
            && best.1 >= 10
            && votes.len() * 3 <= best.1
            && process::edit_one(&o.call, &d.occupant)
        {
            let required = if let Some(calls) = &self.continuity_trial {
                let weight = self.rival_weight(o, d, now, before);
                if weight < 12 * votes.len() {
                    self.inc("trial_freshness_release");
                    0
                } else if self.established(o, d.hz, before, calls.contains(o.call.as_str())) {
                    self.inc("trial_continuity_release");
                    0
                } else {
                    weight / 12 + 1
                }
            } else {
                best.1 / 3 + 1
            };
            if required > votes.len() {
                d.support = votes.len();
                d.required = required;
                d.occupant_support = best.1;
                self.inc("trial_alias_held");
                return Some("trial-alias");
            }
        }
        d.occupant.clear();
        if contest {
            let (owner, hopping) = if fresh {
                self.activity(o, before)
            } else {
                (false, false)
            };
            if !owner && (hopping || (!trusted && discovery.len() < 2)) {
                d.support = discovery.len();
                d.required = 2;
                self.inc("cw_contest_held");
                return Some(if hopping {
                    "cw-hopping"
                } else {
                    "cw-awaiting-confirmation"
                });
            }
        }
        None
    }
}

impl Engine {
    fn trusted(&self, o: &Spot) -> bool {
        self.trust_quality
            .is_some_and(|n| n > 0. && (f64::from(o.quality) >= n || o.confidence == Some(b'V')))
    }
    pub fn confirmed_cw(&self, call: &str, band: &str, hz: f64, now: f64) -> bool {
        let Some(b) = BANDS.iter().position(|v| v.2.eq_ignore_ascii_case(band)) else {
            return false;
        };
        let r = self.cfg.cw_conflict_hz.min(100.);
        let mut reports = vec![];
        for (_, o) in self.cw.group(&Index::Id((
            b as u8,
            "CW".into(),
            call.to_ascii_uppercase().into(),
        ))) {
            if (o.hz - hz).abs() > r
                || !self.fresh(o, now)
                || (now - o.at).max(now - o.stamp.unwrap() as f64 - 59.) >= 60.
            {
                continue;
            }
            if self.trusted(o) {
                return true;
            }
            reports.push((o.hz, o.base.clone(), true))
        }
        strength(reports, r).1 >= 3
    }
    pub fn confirm(&mut self, w: &Obs, c: &Obs, now: f64) -> Option<Decision> {
        let r = if self.cfg.contest_cw {
            self.cfg.cw_conflict_hz.max(300.)
        } else {
            self.cfg.cw_conflict_hz
        };
        if self.cw.get(&w.key())?.sequence != w.sequence
            || !self.fresh(w, now)
            || !self.fresh(c, now)
            || !c.skimmer
            || w.call != c.call
            || w.band != c.band
            || w.base == c.base
            || (w.hz - c.hz).abs() > r
            || (w.stamp? - c.stamp?).abs() as f64 >= self.cfg.cw_conflict_seconds + 60.
        {
            return None;
        }
        Some(self.reselect(w, now))
    }
}
