"""Summaries and reconciliation for the refreshed road-category dashboard."""
import numpy as np
import pandas as pd

from preprocessing.camera_road_features import GROUPS, road_cohort_ids
from preprocessing.camera_shared_trends import descriptive_rows
from validation.camera_shared_trends import bootstrap_mean


def summarize_road_refresh(features, panels, config):
    curves, coverage, members = [], [], []
    horizon, window = config['horizon_weeks'], config['baseline_weeks']
    for policy in ['intersection_only', 'include_street_only']:
        for baseline_min in [0, 5]:
            for dimension, groups in GROUPS.items():
                for order, group in enumerate(groups):
                    ids = road_cohort_ids(features, panels['raw'], 'Speed', horizon, dimension, group, policy, baseline_min)
                    common = dict(policy=policy, baseline_min=baseline_min, dimension=dimension,
                                  group=group, group_order=order, cohort_n=len(ids))
                    members.extend({**common, 'camera_id': camera_id} for camera_id in ids)
                    for measure, panel in panels.items():
                        matrix = panel.loc[ids]
                        result = descriptive_rows(matrix).rename(columns={'time': 'week'})
                        low, high = bootstrap_mean(matrix, config['bootstrap_repeats'], config['seed'])
                        result['ci_low'], result['ci_high'] = low, high
                        result['mean_4w'] = result['mean'].rolling(config['block_weeks'], min_periods=config['block_weeks']).mean()
                        result['baseline_reference'] = 1.0
                        for key, value in {**common, 'measure': measure}.items():
                            result[key] = value
                        curves.append(result)
                        coverage.append({**common, 'measure': measure,
                            'n': int(matrix.notna().all(axis=1).sum()),
                            'first_mean': matrix.iloc[:, :window].mean().mean(),
                            'last_mean': matrix.iloc[:, -window:].mean().mean()})
    return pd.concat(curves, ignore_index=True), pd.DataFrame(coverage), pd.DataFrame(members)


def validate_road_refresh(outcomes, panels, features, trends, coverage, members):
    checks = []
    def check(name, passed):
        checks.append({'check': name, 'passed': bool(passed)})
    check('One directory row per revised speed-camera group', features.camera_id.is_unique
          and set(features.camera_id) == set(outcomes.camera_id))
    check('Cohort matches the reviewed full-curve issue-58 population',
          set(panels['raw'].index) == set(outcomes.loc[outcomes.cluster.notna(), 'camera_id']))
    check('All measures share the same 52-week cohort', all(
        frame.index.equals(panels['raw'].index) and frame.columns.equals(panels['raw'].columns)
        for frame in panels.values()))
    check('Unverified locations have no resolved road match',
          not features.loc[features.geocode_confidence.ne('high'), 'any_match'].any())
    keys = ['policy', 'baseline_min', 'dimension']
    check('A history occurs once per characteristic and selection', not members.duplicated(keys + ['camera_id']).any())
    counts_ok, means_ok = True, True
    for selection, rows in members.groupby(keys):
        policy, minimum, dimension = selection
        wanted = panels['raw'].index[panels['raw'].iloc[:, :13].mean(axis=1).ge(minimum)]
        counts_ok &= set(rows.camera_id) == set(wanted)
        for measure, panel in panels.items():
            curve = trends[(trends.policy == policy) & (trends.baseline_min == minimum)
                           & (trends.dimension == dimension) & (trends.measure == measure)]
            # Weighted category means must recover an independently computed pooled mean.
            pooled = curve.assign(total=curve['mean'].fillna(0) * curve.n).groupby('week')
            rebuilt = pooled.total.sum() / pooled.n.sum()
            means_ok &= np.allclose(rebuilt, panel.loc[wanted].mean(), equal_nan=True)
    check('Known plus unknown categories retain every eligible history', counts_ok)
    check('Category means reconcile to independent pooled means', means_ok)
    check('Missing estimates remain null, not zero', coverage.loc[coverage.n.eq(0), ['first_mean', 'last_mean']].isna().all().all())
    return pd.DataFrame(checks)
