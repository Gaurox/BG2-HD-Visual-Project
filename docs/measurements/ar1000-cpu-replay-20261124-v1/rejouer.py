"""Replay AR1000 map-open traces with fixed presentation groups and a bounded CPU queue."""

import csv
import hashlib
import itertools
import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parent
MEASUREMENTS = ROOT.parent
INDEX = MEASUREMENTS / 'ar1000-cpu-refine-20261124-v1/refined.pages.index'
TRAIN = 'ar1000-cpu-deferred-20261124-v2'
VALIDATION = ('ar1000-cpu-hold-20261124-v1', 'ar1000-gpu30-20261124-v1',
              'ar1000-zoom-qualification-20261124-v1')
BUDGET = 64 * 1024**2
SCRATCH = 1024**2
PRESENTATIONS = 24
CADENCE = 1000 / 30
MAX_REPLACEMENTS = 4
TARGET_GAIN = 0.15
PILOT_PAGES = ('A100001', 'A100002', 'A100069', 'A100097')
PILOT_REPLACEMENTS = ('A100010', 'A100012', 'A100048', 'A100050')


@dataclass(frozen=True)
class Page:
    name: str
    decoded_bytes: int
    admission_bytes: int


@dataclass(frozen=True)
class Trace:
    trial: str
    mode: str
    present: tuple[float, ...]
    requests: tuple[dict, ...]
    row: dict


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def load_trials(series):
    directory = MEASUREMENTS / series
    by_frame = defaultdict(list)
    by_request = defaultdict(list)
    for row in read_csv(directory / 'par-image.csv'):
        by_frame[row['trial']].append(row)
    for row in read_csv(directory / 'par-texture.csv'):
        by_request[row['trial']].append(row)
    traces = []
    for row in read_csv(directory / 'comparaison-en-jeu.csv'):
        trial = row['trial']
        if int(row['requested_fps']) != 30 or int(row['validated_preloads_at_narrow_view_exit']):
            continue
        if series != TRAIN and not trial.startswith('a'):
            continue
        frames = sorted(by_frame[trial], key=lambda frame: int(frame['offset']))
        aligned_frames = {int(frame['offset']): frame['frame'] for frame in frames}
        requests = by_request[trial]
        assert list(aligned_frames) == list(range(PRESENTATIONS)), (series, trial)
        assert all(aligned_frames[int(item['offset'])] == item['frame'] for item in requests), (series, trial)
        assert len(requests) == sum(float(frame['timed']) + float(frame['invalid']) for frame in frames)
        present = tuple(float(frame['present_ms']) for frame in frames)
        assert max(present) == float(row['first_24_max_present_ms']), (series, trial)
        traces.append(Trace(trial, row['mode'], present, tuple(requests), row))
    return traces


def read_plan():
    lines = INDEX.read_text(encoding='utf-8').splitlines()
    assert lines[:2] == ['IEE_PRIVATE_PVRZ_V3', 'AREA AR1000 5']
    ordinary, priority = [], []
    for line in lines[3:]:
        kind, name, compressed, decoded, _ = line.split()
        size = int(decoded)
        assert kind in ('PAGE', 'PRIORITY') and size == 4 * 1024**2 + 52
        page = Page(name, size, int(compressed) + size + SCRATCH)
        (ordinary if kind == 'PAGE' else priority).append(page)
    resident_bytes = 0
    ready = []
    for page in ordinary:
        if resident_bytes + page.admission_bytes <= BUDGET:
            ready.append(page)
            resident_bytes += page.decoded_bytes
    return ready, priority


def percentile(samples, ratio):
    return float(np.quantile(samples, ratio))


def fit_costs(traces, pages):
    eligible = {page.name for page in pages}
    decode, copy = defaultdict(list), defaultdict(list)
    for trace in traces:
        for row in trace.requests:
            name = row['resref']
            if name not in eligible:
                continue
            if row['path'] == 'L' and int(row['inflate_ns']) > 0:
                decode[name].append(int(row['inflate_ns']) / 1e6)
            if row['path'] in ('H', 'P'):
                copy[name].append((int(row['crc_ns']) + int(row['copy_ns'])) / 1e6)
    pooled_decode = [sample for samples in decode.values() for sample in samples]
    pooled_copy = [sample for samples in copy.values() for sample in samples]
    return {
        name: {
            'decode_samples': len(decode[name]),
            'copy_samples': len(copy[name]),
            'decode_ms': [percentile(decode[name] or pooled_decode, q) for q in (.5, .9)],
            'copy_ms': [percentile(copy[name] or pooled_copy, q) for q in (.5, .9)],
        } for name in sorted(eligible)
    }


def effects(traces, targets, victims, costs, estimate):
    shape = (len(traces), PRESENTATIONS)
    gains = {page.name: np.zeros(shape) for page in targets}
    losses = {page.name: np.zeros(shape) for page in victims}
    for trace_index, trace in enumerate(traces):
        requested, consumed = set(), set()
        for row in trace.requests:
            name, path = row['resref'], row['path']
            offset = int(row['offset'])
            if name in gains and name not in requested:
                if path == 'L' and int(row['inflate_ns']) > 0:
                    gains[name][trace_index, offset] = costs[name]['copy_ms'][estimate] - int(row['inflate_ns']) / 1e6
                requested.add(name)
            if name in losses and path in ('P', 'H') and name not in consumed:
                spent = (int(row['crc_ns']) + int(row['copy_ns'])) / 1e6
                losses[name][trace_index, offset] = max(0, costs[name]['decode_ms'][estimate] - spent)
                consumed.add(name)
    return gains, losses


def scenarios(traces, targets, victims, costs):
    measured = np.asarray([trace.present for trace in traces])
    floor = np.minimum(measured, CADENCE)
    cases = {}
    for estimate, name in enumerate(('median', 'p90')):
        gains, losses = effects(traces, targets, victims, costs, estimate)
        cases[name] = (gains, losses)
    return measured, floor, cases


def placement(ready, selected, evicted):
    """One decode at a time. Include compressed bytes and scratch until publication."""
    remaining = sum(page.decoded_bytes for page in ready)
    peak = remaining
    reclaim = iter(evicted)
    for target in selected:
        while remaining + target.admission_bytes > BUDGET:
            victim = next(reclaim, None)
            if victim is None:
                return None
            remaining -= victim.decoded_bytes
        peak = max(peak, remaining + target.admission_bytes)
        remaining += target.decoded_bytes
    if next(reclaim, None) is not None:
        return None
    return peak


def search(traces, ready, priority, model, late_controls):
    measured, floor, cases = model
    baseline = measured.max(axis=-1)
    late = np.asarray([trace.mode == 'late' for trace in traces])
    quick = ~late
    target_peak = np.median(baseline[late]) * (1 - TARGET_GAIN)
    limits = {'0 ms': 0.0, '1 ms': 1.0, '2 ms': 2.0, '4 ms': 4.0, 'unconstrained': np.inf}
    counters = {label: {'plans': 0, 'median_hits': 0, 'p90_hits': 0,
                        'p90_hits_all_late_series': 0} for label in limits}
    best = {}
    minimum_quick_delta = np.inf
    best_common_gain = None
    for count in range(1, MAX_REPLACEMENTS + 1):
        victim_sets = list(itertools.combinations(ready, count))
        penalties = {label: np.stack([sum(loss[page.name] for page in group)
                                      for group in victim_sets]) for label, (_, loss) in cases.items()}
        control_penalties = {
            series: np.stack([sum(controls[2]['p90'][1][page.name] for page in group)
                              for group in victim_sets])
            for series, controls in late_controls.items()
        }
        # All eviction penalties, zero promotion credit. This also covers a partial
        # batch whose pages have been recycled but whose reads have not completed.
        quick_delta = np.max((measured[quick] + penalties['p90'][:, quick]).max(axis=-1) - baseline[quick], axis=-1)
        for targets in itertools.combinations(priority, count):
            capacity = np.asarray([placement(ready, targets, group) or 0 for group in victim_sets])
            feasible = capacity > 0
            if not feasible.any():
                continue
            minimum_quick_delta = min(minimum_quick_delta, float(np.min(quick_delta[feasible])))
            predicted = {}
            for label, (gain, _) in cases.items():
                saving = sum(gain[page.name] for page in targets)
                present = np.maximum(floor[late], measured[late] + saving[late] + penalties[label][:, late])
                predicted[label] = np.median(present.max(axis=-1), axis=-1)
            primary_hits = np.flatnonzero(feasible & (predicted['p90'] <= target_peak))
            full_late_pass = np.zeros(len(victim_sets), dtype=bool)
            if primary_hits.size:
                common = 1 - predicted['p90'][primary_hits] / np.median(baseline[late])
                for series, (control_present, control_floor, control_cases) in late_controls.items():
                    control_gain = sum(control_cases['p90'][0][page.name] for page in targets)
                    estimate = np.maximum(control_floor, control_present + control_gain +
                                          control_penalties[series][primary_hits])
                    measured_median = np.median(control_present.max(axis=-1))
                    common = np.minimum(common, 1 - np.median(estimate.max(axis=-1), axis=-1) / measured_median)
                full_late_pass[primary_hits[common >= TARGET_GAIN - 1e-12]] = True
                best_here = float(common.max())
                if best_common_gain is None or best_here > best_common_gain:
                    best_common_gain = best_here
            order = np.lexsort((capacity, quick_delta, predicted['median'], predicted['p90']))
            for label, limit in limits.items():
                eligible = feasible & (quick_delta <= limit + 1e-8)
                counters[label]['plans'] += int(eligible.sum())
                counters[label]['median_hits'] += int((eligible & (predicted['median'] <= target_peak)).sum())
                counters[label]['p90_hits'] += int((eligible & (predicted['p90'] <= target_peak)).sum())
                counters[label]['p90_hits_all_late_series'] += int((eligible & full_late_pass).sum())
                if not eligible.any():
                    continue
                index = int(order[np.flatnonzero(eligible[order])[0]])
                rank = (float(predicted['p90'][index]), float(predicted['median'][index]),
                        float(quick_delta[index]), count, int(capacity[index]))
                result = (rank, tuple(page.name for page in targets), tuple(page.name for page in victim_sets[index]))
                if label not in best or result < best[label]:
                    best[label] = result
    return best, {'minimum_quick_regression_ms': round(minimum_quick_delta, 3),
                  'late_target_ms': round(float(target_peak), 3), 'by_quick_limit': counters,
                  'best_minimum_late_gain_among_primary_p90_hits_percent': (
                      round(100 * best_common_gain, 3) if best_common_gain is not None else None)}


def replay(series, traces, model, selected, evicted, plan):
    measured, floor, cases = model
    late = np.asarray([trace.mode == 'late' for trace in traces])
    outputs = {}
    for label, (gains, losses) in cases.items():
        gain = sum(gains[name] for name in selected)
        loss = sum(losses[name] for name in evicted)
        adjusted = np.maximum(floor, measured + loss + np.where(late[:, None], gain, 0))
        outputs[label] = adjusted.max(axis=-1)
    return [dict(series=series, trial=trace.trial, mode=trace.mode, plan=plan,
                 measured_peak_ms=max(trace.present),
                 replay_median_peak_ms=round(float(outputs['median'][i]), 3),
                 replay_p90_peak_ms=round(float(outputs['p90'][i]), 3))
            for i, trace in enumerate(traces)]


def summarize(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[(row['plan'], row['series'], row['mode'])].append(row)
    output = []
    for (plan, series, mode), group in groups.items():
        base = np.asarray([row['measured_peak_ms'] for row in group])
        central = np.asarray([row['replay_median_peak_ms'] for row in group])
        prudent = np.asarray([row['replay_p90_peak_ms'] for row in group])
        output.append(dict(plan=plan, series=series, mode=mode, trials=len(group),
                           measured_median_ms=round(float(np.median(base)), 3),
                           replay_median_ms=round(float(np.median(central)), 3),
                           replay_p90_ms=round(float(np.median(prudent)), 3),
                           p90_gain_percent=round(float(100 * (1 - np.median(prudent) / np.median(base))), 3),
                           p90_worst_pair_regression_ms=round(float(np.max(prudent - base)), 3)))
    return output


def optimistic_extension(calibration, late_groups, priority):
    # Admit any AR1000 page observed on the synchronous path and give the four
    # selections free space. Pages absent from the fit use measured pooled CRC/copy.
    names = {page.name for page in priority}
    names.update(row['resref'] for traces in late_groups.values() for trace in traces
                 for row in trace.requests if row['path'] == 'L' and row['resref'].startswith('A1000'))
    pages = [Page(name, 0, 0) for name in sorted(names)]
    costs = fit_costs(calibration, pages)
    by_series = {series: scenarios(traces, pages, [], costs) for series, traces in late_groups.items()}
    best = {}
    combinations = itertools.combinations(range(len(pages)), MAX_REPLACEMENTS)
    while batch := list(itertools.islice(combinations, 2048)):
        picks = np.asarray(batch)
        for label in ('median', 'p90'):
            gains_by_series = []
            for measured, floor, cases in by_series.values():
                gains = np.minimum(0, np.stack([cases[label][0][page.name] for page in pages]))
                delta = sum(gains[indices] for indices in picks.T)
                predicted = np.median(np.maximum(floor, measured + delta).max(axis=-1), axis=-1)
                gains_by_series.append(1 - predicted / np.median(measured.max(axis=-1)))
            gains = np.asarray(gains_by_series)
            minimum = gains.min(axis=0)
            index = int(np.lexsort((gains.mean(axis=0), minimum))[-1])
            rank = (float(minimum[index]), float(gains[:, index].mean()))
            if label not in best or rank > best[label][0]:
                best[label] = (rank, picks[index], gains[:, index])
    return {'pages_considered': len(pages),
            'best_by_cost': {label: {
                'prepared': [pages[index].name for index in indices],
                'minimum_gain_percent': round(100 * rank[0], 3),
                'gain_by_series_percent': {series: round(float(gain) * 100, 3)
                                           for series, gain in zip(by_series, gains, strict=True)},
            } for label, (rank, indices, gains) in best.items()}}


def main():
    calibration = load_trials(TRAIN)
    assert (len(calibration), sum(len(trace.requests) for trace in calibration)) == (18, 1383)
    control = [trace for trace in calibration if trace.trial.startswith('a')]
    ready, priority = read_plan()
    staged_bytes = sum(page.decoded_bytes for page in ready)
    assert all(int(trace.row['cpu_worker_reservation_before_opening_bytes']) == staged_bytes
               for trace in control if trace.mode == 'late')
    costs = fit_costs(calibration, ready + priority)
    model = scenarios(control, priority, ready, costs)
    validated = {series: load_trials(series) for series in VALIDATION}
    validation_models = {series: scenarios(traces, priority, ready, costs) for series, traces in validated.items()}
    late_groups = {series: [trace for trace in traces if trace.mode == 'late']
                   for series, traces in {TRAIN: control, **validated}.items()}
    late_controls = {series: scenarios(traces, priority, ready, costs) for series, traces in late_groups.items()
                     if series in VALIDATION}
    best, grid = search(control, ready, priority, model, late_controls)
    rows = replay(TRAIN, control, model, PILOT_PAGES, PILOT_REPLACEMENTS, 'known-pilot')
    seen = set()
    for label, (_, selected, evicted) in best.items():
        if (selected, evicted) in seen:
            continue
        seen.add((selected, evicted))
        rows.extend(replay(TRAIN, control, model, selected, evicted, label))
        for series, traces in validated.items():
            rows.extend(replay(series, traces, validation_models[series], selected, evicted, label))
    summaries = summarize(rows)
    pilot_measured = {mode: float(np.median([max(t.present) for t in calibration
                      if t.mode == mode and t.trial.startswith('b')])) for mode in ('early', 'transition', 'late')}
    inputs = [INDEX] + [MEASUREMENTS / series / filename for series in (TRAIN, *VALIDATION)
                          for filename in ('par-image.csv', 'par-texture.csv', 'comparaison-en-jeu.csv')]
    evidence = {'inputs_sha256': {str(path.relative_to(MEASUREMENTS)).replace('\\', '/'): hashlib.sha256(path.read_bytes()).hexdigest()
                                  for path in inputs},
                'maximum_bytes': BUDGET, 'scratch_bytes': SCRATCH, 'staged_ordinary_bytes': staged_bytes,
                'ready_hypothesis': [page.name for page in ready], 'grid': grid,
                'selected': {label: {'prepared': selected, 'evicted': evicted,
                                    'worst_quick_regression_ms': round(rank[2], 3), 'peak_reserved_bytes': rank[4]}
                             for label, (rank, selected, evicted) in best.items()},
                'optimistic_extension_no_eviction': optimistic_extension(calibration, late_groups, priority),
                'per_texture_costs': costs, 'known_pilot_measured_peaks_ms': pilot_measured,
                'summary': summaries}
    (ROOT / 'resultats.json').write_text(json.dumps(evidence, indent=2) + '\n', encoding='utf-8')
    with (ROOT / 'par-essai.csv').open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps({key: evidence[key] for key in ('grid', 'selected', 'summary')}, indent=2))


if __name__ == '__main__':
    main()
