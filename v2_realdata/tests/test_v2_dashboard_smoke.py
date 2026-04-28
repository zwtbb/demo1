from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest


ROOT = Path(__file__).resolve().parents[2]


def test_v2_dashboard_smoke() -> None:
    app = AppTest.from_file(str(ROOT / "v2_realdata" / "dashboard" / "app.py"))
    app.run(timeout=30)
    assert not app.exception
    assert app.title
    assert app.metric or app.dataframe
