import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["COPILOT_MODE"] = "demo"
os.environ.pop("COPILOT_BUG", None)


@pytest.fixture(autouse=True)
def fresh_call_budget():
    """The model-call budget is per process; every test starts with an unused one."""
    from copilot import llm

    llm.BUDGET.reset()
    yield
    llm.BUDGET.reset()


@pytest.fixture()
def copilot():
    from copilot import store
    from copilot.service import Copilot

    c = Copilot(store.connect(":memory:"))
    c.reindex()
    return c


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """The HTTP app on a fresh database file."""
    from fastapi.testclient import TestClient

    monkeypatch.setenv("COPILOT_DB", str(tmp_path / "t.db"))
    from copilot import app as app_module

    app_module._copilot = None
    yield TestClient(app_module.app)
    if app_module._copilot:
        app_module._copilot.conn.close()
    app_module._copilot = None
