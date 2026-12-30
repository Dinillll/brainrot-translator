import pytest

from brainrot.db import Database


@pytest.fixture
def db():
    d = Database(":memory:")
    yield d
    d.close()
