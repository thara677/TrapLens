import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from app import create_app


@pytest.fixture
def client():
    return create_app().test_client()
