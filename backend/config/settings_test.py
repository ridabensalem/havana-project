"""Only makes password hashing quick. conftest.py explains the database users."""

import os

from config.settings import *  # noqa: F403
from config.settings import DATABASES

# Two runs at the same time need a database each: TEST_PART=1 pytest modules
DATABASES["default"]["TEST"] = {"NAME": "test_havana" + os.environ.get("TEST_PART", "")}

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
