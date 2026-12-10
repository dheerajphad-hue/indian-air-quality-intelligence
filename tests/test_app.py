"""Streamlit application smoke test for the empty-data startup state."""
from streamlit.testing.v1 import AppTest

def test_dashboard_starts_without_uploaded_data():
    app = AppTest.from_file("app.py", default_timeout=20).run()
    assert not app.exception
    assert any("Choose CSV upload or connect OpenAQ" in item.value for item in app.info)
