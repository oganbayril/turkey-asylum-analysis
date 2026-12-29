"""The whole page runs and shows the totals."""
import streamlit as st
from streamlit.testing.v1 import AppTest

from utils.config import PROJECT_ROOT
from utils.metrics import accepted


def refugees_in_2025(refugees):
    return refugees[refugees['Year'] == 2025]['Refugees'].sum()


def test_dashboard_runs(clean, monkeypatch):
    # AppTest cannot run custom components, so the theme watcher is replaced.
    monkeypatch.setattr(st.components.v2, 'component', lambda *args, **kwargs: lambda **kw: None)

    app = AppTest.from_file(str(PROJECT_ROOT / 'dashboard.py'), default_timeout=60).run()

    assert not app.exception
    assert {metric.label: metric.value for metric in app.metric} == {
        'First-Time Applications TO Turkey': f"{clean['apps_to_turkey']['Number of Applications'].sum():,}",
        'First-Time Applications FROM Turkey': f"{clean['apps_from_turkey']['Number of Applications'].sum():,}",
        'Accepted BY Turkey': f"{accepted(clean['decisions_turkey']).sum():,}",
        'From Turkey, Accepted ABROAD': f"{accepted(clean['decisions_others']).sum():,}",
        'Refugees Living IN Turkey, End of 2025': f"{refugees_in_2025(clean['refugees_in_turkey']):,}",
        'Refugees FROM Turkey Living Abroad, End of 2025': f"{refugees_in_2025(clean['refugees_from_turkey']):,}",
    }
