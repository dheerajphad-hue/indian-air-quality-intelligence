"""Streamlit application smoke test for the empty-data startup state."""
from pathlib import Path
from streamlit.testing.v1 import AppTest

def test_dashboard_starts_without_uploaded_data():
    app_path = Path(__file__).resolve().parents[1] / "app.py"
    app = AppTest.from_file(str(app_path), default_timeout=20).run()
    assert not app.exception
    assert any("Choose CSV upload or connect OpenAQ" in item.value for item in app.info)
