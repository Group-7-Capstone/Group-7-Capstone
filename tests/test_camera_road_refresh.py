import numpy as np
import pandas as pd
import pytest

from preprocessing.camera_road_refresh import road_matching_input, refreshed_road_panels


def fixture():
    meta = pd.DataFrame({'camera_id': ['a', 'b', 'c', 'd'], 'camera_type': ['Speed'] * 4,
        'activation_confidence': ['high', 'high', 'low', 'medium'],
        'left_censored': [False, True, False, False], 'anchor': ['2020-01-06'] * 4,
        'geocode_confidence': ['high', 'low', 'high', 'high'],
        'latitude': [40.7] * 4, 'longitude': [-73.9] * 4,
        'Latitude': [41.] * 4, 'Longitude': [-74.] * 4})
    calendar = pd.DataFrame([{'camera_id': cid, 'week_start': week, 'ticket_count': count}
        for cid in meta.camera_id for week, count in zip(pd.date_range('2020-01-06', periods=4, freq='7D'), [0., 4., 6., 2.])])
    corrected = pd.DataFrame([[0., 2., 3., 1.]] * 4, index=meta.camera_id, columns=[1, 2, 3, 4])
    corrected.loc['d', 4] = np.nan
    config = dict(horizon_weeks=4, baseline_weeks=2, activation_confidences=['high', 'medium'])
    return meta, calendar, corrected, config


def test_revised_alignment_preserves_real_zero_and_excludes_ineligible_histories():
    panels = refreshed_road_panels(*fixture())
    assert panels['raw'].index.tolist() == ['a']
    assert panels['raw'].loc['a'].tolist() == [0, 4, 6, 2]
    assert panels['corrected_index'].loc['a'].tolist() == [0, 2, 3, 1]


def test_duplicate_calendar_or_missing_raw_week_fails_instead_of_zero_filling():
    meta, calendar, corrected, config = fixture()
    with pytest.raises(ValueError, match='unique'):
        refreshed_road_panels(meta, pd.concat([calendar, calendar.iloc[:1]]), corrected, config)
    with pytest.raises(ValueError, match='missing raw weeks'):
        refreshed_road_panels(meta, calendar.iloc[1:], corrected, config)


def test_shared_locator_confidence_and_inputs_are_preserved():
    meta, *_ = fixture()
    matched = road_matching_input(meta)
    assert matched.loc[0, 'Latitude'] == 40.7
    assert pd.isna(matched.loc[1, 'Latitude'])
    assert (meta.Latitude == 41.).all()
    assert matched.detection_confidence.equals(meta.activation_confidence)
