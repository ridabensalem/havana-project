import pytest


@pytest.fixture(autouse=True)
def private_cache(settings, request):
    """Each test gets an empty cache, so tests never touch the running system's Redis cache."""
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": request.node.nodeid,
        }
    }
