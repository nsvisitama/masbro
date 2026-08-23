import sys
from pathlib import Path

# Make `import tablet_ai...` work without an editable install.
SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import pytest

from tablet_ai.agent import config
from tablet_ai.database.connection import init_db


@pytest.fixture()
def temp_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test_tablet_ai.db"
    monkeypatch.setattr(config, "DB_PATH", db_path)
    init_db(db_path=db_path)
    return db_path
