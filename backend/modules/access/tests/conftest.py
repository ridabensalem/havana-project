import pytest

from modules.access.tests.helpers import World


@pytest.fixture
def world(db):
    return World()
