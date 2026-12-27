"""Many visitors share the public demo."""

from concurrent.futures import ThreadPoolExecutor

from django.db import connection

from modules.core import demo


def test_resets_at_the_same_moment_take_turns(committed_world, settings):
    settings.DEMO_MODE = True

    def reset(_: int) -> None:
        try:
            demo.reset()
        finally:
            connection.close()

    with ThreadPoolExecutor(6) as people:
        assert list(people.map(reset, range(6))) == [None] * 6
