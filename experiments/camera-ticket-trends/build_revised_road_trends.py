"""Refresh the existing road dashboard from issue-58 outputs; retain legacy queries."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
import pandas as pd
from threadpoolctl import threadpool_limits
from data.reader import read_lion_road_attributes
from preprocessing.camera_road_features import match_camera_roads
from preprocessing.camera_road_refresh import road_matching_input, refreshed_road_panels
from validation.camera_road_refresh import summarize_road_refresh, validate_road_refresh
from viz.style import CATEGORICAL, MUTED
from build_shared_analysis import rows_json


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(inputs, lion_gdb):
    output = HERE / 'outputs/road_features_revised'
    output.mkdir(parents=True, exist_ok=True)
    report = json.loads((inputs / 'result.json').read_text(encoding='utf-8'))
    config = report['config']
    outcomes = pd.read_csv(inputs / 'camera_outcomes.csv')
    corrected = pd.read_parquet(inputs / 'corrected_first_year.parquet')
    calendar = pd.read_parquet(inputs / 'corrected_calendar_weeks.parquet')
    panels = refreshed_road_panels(outcomes, calendar, corrected, config)
    print(f"Aligning {len(panels['raw'])} complete histories; matching revised locations.", flush=True)
    roads, aliases, receipt = read_lion_road_attributes(lion_gdb)
    features, segments = match_camera_roads(road_matching_input(outcomes), roads, aliases)
    features = features.merge(outcomes[['camera_id', 'geocode_method', 'geocode_confidence',
        'activation_confidence', 'left_censored', 'outcome_status', 'anchor']], on='camera_id', validate='one_to_one')
    features['eligible_52w'] = features.camera_id.isin(panels['raw'].index)
    features['match_status'] = features.match_status.mask(features.geocode_confidence.ne('high'), 'Unverified shared location')
    with threadpool_limits(limits=2):
        trends, coverage, members = summarize_road_refresh(features, panels, config)
    checks = validate_road_refresh(outcomes, panels, features, trends, coverage, members)
    if not checks.passed.all():
        raise AssertionError(checks[~checks.passed].to_string(index=False))
    anchors = outcomes.set_index('camera_id').anchor
    series = pd.DataFrame([{'camera_id': camera_id, 'anchor': anchors[camera_id],
        'weekly_payload': json.dumps(rows_json(pd.DataFrame({key: frame.loc[camera_id]
                      for key, frame in panels.items()}).rename_axis('week').reset_index()), allow_nan=False)}
        for camera_id in panels['raw'].index])
    tables = dict(trends=trends, coverage=coverage, camera_features=features, series=series)
    for name, frame in {**tables, 'memberships': members, 'matched_segments': segments, 'validation_checks': checks}.items():
        frame.to_csv(output / f'{name}.csv', index=False)
    generated = datetime.now(timezone.utc).isoformat()
    files = ['camera_outcomes.csv', 'corrected_first_year.parquet', 'corrected_calendar_weeks.parquet', 'result.json']
    hashes = {name: digest(inputs / name) for name in files}
    definitions = {
        'Cohort': 'Revised speed-camera address/type groups; high/medium activation confidence, not left-censored, all 52 corrected weeks observed. A and B combined for descriptive summaries; not a new held-out test.',
        'Alignment': 'Week 1 is the first full Monday–Sunday week on or after revised activation. The same complete histories enter raw and corrected measures. Missing coverage or zero permitted hours is never filled with zero.',
        'Weekly tickets': 'Equal-camera arithmetic mean unique tickets per complete week; not traffic-adjusted.',
        'Corrected ratio': 'Reuse issue #58: tickets divided by permitted weekly enforcement hours, then by the same-calendar-week mean of established cameras (at least 52 weeks old; at least 20 references; self excluded). Permitted hours are a legal schedule proxy, not observed device uptime.',
        'Own-baseline ratio': 'Divide each camera’s raw or corrected series by its own first 13-week mean, then average cameras. 1× = own initial level. Zero baselines are excluded only from that normalized measure.',
        'Road categories': 'Reuse the existing first-named-street classifier and fixed lane/width/direction bins at high-confidence shared-locator coordinates. All adjoining candidate segments must agree. Unknown is retained; no nearest-segment guesses. This differs from the intersection-wide feature summaries in the issue-58 model.',
        'Uncertainty': 'Pointwise 95% bootstrap intervals from 500 whole-history resamples, seed 42; not a spatial/causal model and does not propagate estimated reference means or location uncertainty.',
        'Freshness': 'Updated processing and registry, not a newer ticket extract: October 14, 2026 snapshot, issue-date cutoff August 30, 2026. Supplied LION release unverified; current road attributes are not reconstructed at activation.',
    }
    source = {'name': 'Issue #58 road-category refresh', 'type': 'file',
        'provider': 'Reviewed issue-58 outputs + supplied NYC DCP LION', 'executedAt': generated,
        'files': [f'issue58/{name}' for name in files] + ['lion.gdb/lion', 'lion.gdb/altnames'],
        'metricDefinitions': [{'label': k, 'definition': v} for k, v in definitions.items()],
        'evidenceFlow': [{'title': 'Pinned input checksums', 'detail': json.dumps(hashes)},
            {'title': 'Validation', 'detail': f'{int(checks.passed.sum())} cohort, join and aggregation checks passed.'},
            {'title': 'Reproduction', 'detail': 'uv run python experiments/camera-ticket-trends/build_revised_road_trends.py --issue58-dir <outputs/issue58> --lion-gdb <lion.gdb>'}]}
    target = HERE / 'browser/src/data.json'
    app = json.loads(target.read_text(encoding='utf-8'))
    unchanged = {key: hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()
                 for key, value in app['queries'].items() if not key.startswith('road_updated_')}
    for name, frame in tables.items():
        app['queries']['road_updated_' + name] = {'rows': rows_json(frame), 'source': source}
    app['queries']['road_updated_metadata'] = {'rows': [{'groups': len(features),
        'cohort_n': len(panels['raw']), 'cutoff': config['cutoff'], 'generated_at': generated,
        'colors': list(CATEGORICAL[:4]) + [MUTED], 'checks_passed': int(checks.passed.sum())}], 'source': source}
    app.update(buildStatus='updating', generatedAt=generated)
    app['exportPreferences']['selected'] = None
    target.write_text(json.dumps(app, ensure_ascii=False, separators=(',', ':'), allow_nan=False), encoding='utf-8')
    manifest = dict(generated_at=generated, inputs_sha256=hashes, definitions=definitions,
        groups=len(features), cohort_n=len(panels['raw']), checks=rows_json(checks),
        unchanged_queries_sha256=unchanged, lion_receipt=receipt)
    (output / 'analysis_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print(coverage.query("policy == 'intersection_only' and baseline_min == 0 and measure == 'corrected_index'").to_string(index=False), flush=True)
    print(f'{len(checks)} validation checks passed; legacy queries preserved.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--issue58-dir', type=Path, default=HERE / 'outputs/issue58')
    parser.add_argument('--lion-gdb', type=Path, required=True)
    args = parser.parse_args()
    run(args.issue58_dir, args.lion_gdb)
