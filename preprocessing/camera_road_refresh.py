"""Align the road dashboard with the reviewed issue-58 cohort and locations."""
import numpy as np
import pandas as pd

from preprocessing.camera_shared_trends import normalize_baseline


def road_matching_input(outcomes):
    """Reuse the shared locator; only high-confidence locations enter road matching."""
    rows = outcomes.copy()
    rows['detection_confidence'] = rows.activation_confidence
    trusted = rows.geocode_confidence.eq('high')
    rows['Latitude'] = rows.latitude.where(trusted)
    rows['Longitude'] = rows.longitude.where(trusted)
    return rows


def refreshed_road_panels(outcomes, calendar, corrected, config):
    """Keep the same complete eligible histories for raw and corrected measures."""
    if not outcomes.camera_id.is_unique or not corrected.index.is_unique:
        raise ValueError('Camera identifiers must be unique')
    if calendar.duplicated(['camera_id', 'week_start']).any():
        raise ValueError('Camera-week keys must be unique')
    meta = outcomes.set_index('camera_id')
    weeks = list(range(1, config['horizon_weeks'] + 1))
    corrected = corrected.reindex(index=meta.index, columns=weeks)
    eligible = (meta.camera_type.eq('Speed') & ~meta.left_censored
                & meta.activation_confidence.isin(config['activation_confidences'])
                & corrected.notna().all(axis=1))
    ids = meta.index[eligible]
    selected = calendar[calendar.camera_id.isin(ids)].copy()
    selected['week'] = ((pd.to_datetime(selected.week_start)
                         - pd.to_datetime(selected.camera_id.map(meta.anchor))).dt.days // 7) + 1
    raw = selected.pivot(index='camera_id', columns='week', values='ticket_count').reindex(index=ids, columns=weeks)
    if not np.isfinite(raw.to_numpy()).all():
        raise ValueError('Corrected cohort has missing raw weeks; do not zero-fill')
    adjusted = corrected.loc[ids]
    baseline = list(range(1, config['baseline_weeks'] + 1))
    return {'raw': raw, 'index': normalize_baseline(raw, baseline) / 100,
            'corrected': adjusted, 'corrected_index': normalize_baseline(adjusted, baseline) / 100}
