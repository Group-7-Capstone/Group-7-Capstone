"""Tests for preprocessing.base.cached_frames: built tables are reused until their
inputs, settings or code change."""

import pandas as pd

import preprocessing.base as base


def test_cached_frames_reuses_then_rebuilds_on_new_key(tmp_path, monkeypatch):
    monkeypatch.setattr(base, "_RAW_DIRS", [])  # keep the test off the real data
    calls = []

    def build():
        calls.append(1)
        return pd.DataFrame({"a": [1, 2]}), pd.DataFrame({"d": pd.to_datetime(["2020-01-06"])})

    first = base.cached_frames("t", ["config A"], build, cache_dir=tmp_path)
    again = base.cached_frames("t", ["config A"], build, cache_dir=tmp_path)
    assert len(calls) == 1  # second call read the copy
    pd.testing.assert_frame_equal(first[0], again[0])
    assert again[1].d.dtype.kind == "M"  # dates survive the round trip

    base.cached_frames("t", ["config B"], build, cache_dir=tmp_path)
    assert len(calls) == 2  # new key, new build
    # both variants are kept
    assert len(list(tmp_path.glob("t_*_0.parquet"))) == 2


def test_fingerprint_changes_with_raw_files(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "x.parquet").write_bytes(b"1")
    monkeypatch.setattr(base, "_ROOT", tmp_path)
    monkeypatch.setattr(base, "_RAW_DIRS", ["raw"])
    monkeypatch.setattr(base, "_CODE_DIRS", [])
    before = base._fingerprint(["k"])
    (raw / "x.parquet").write_bytes(b"22")
    assert base._fingerprint(["k"]) != before
