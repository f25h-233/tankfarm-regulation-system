# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_dockerfile_copies_m3_csvs_and_supports_data_source_switch():
    text = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "COPY docs/m3-*.csv ./docs/" in text
    assert "ARBITER_DATA_SOURCE=m3" in text
    assert "scripts/import_m3.py" in text
    assert "scripts/seed.py" in text
