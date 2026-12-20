import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["COPILOT_MODE"] = "demo"
os.environ.pop("COPILOT_BUG", None)


@pytest.fixture()
def copilot():
    from copilot import store
    from copilot.service import Copilot

    c = Copilot(store.connect(":memory:"))
    c.reindex()
    return c
